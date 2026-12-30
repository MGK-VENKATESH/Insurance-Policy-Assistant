"""Reproducible Locust workload. Start a fresh loopback server before each run."""
from locust import HttpUser, constant, constant_throughput, task
from locust.env import Environment
import gevent
import hashlib
import json
import math
import os
import random
import statistics
import time
from pathlib import Path

HOST = "http://127.0.0.1:" + str(int(os.getenv("POLICY_LOAD_PORT", "8162")))
USERS = 3
TARGET = 5
STAGGER = os.getenv("POLICY_LOAD_STAGGER") == "1"


class Reader(HttpUser):
    wait_time = constant(0) if STAGGER else constant_throughput(TARGET / USERS)

    def on_start(self):
        plan = self.environment.plan
        self.next_request = plan["started"] + plan["clients"] / TARGET
        plan["clients"] += 1

    @task
    def retrieve(self):
        plan = self.environment.plan
        if STAGGER:
            # Each client sends one request every 600 ms, at offsets 0/200/400 ms.
            gevent.sleep(max(0, self.next_request - time.perf_counter()))
            self.next_request += USERS / TARGET
        # Avoid measured requests crossing the boundary between two stages.
        if not plan["pending"]:
            gevent.sleep(0.05)
            return
        row = plan["pending"].pop()
        data = {"policy": row["policy"], "query": row["question"], "rerank": plan["rerank"]}
        if plan["rerank"] and os.getenv("POLICY_LOAD_BGE_DEPTH"):
            data["rerank_depth"] = int(os.environ["POLICY_LOAD_BGE_DEPTH"])
        if plan["rerank"] and os.getenv("POLICY_LOAD_TINY"):
            data.update(reranker="tiny", rerank_depth=int(os.environ["POLICY_LOAD_TINY"]))
        start = time.perf_counter()
        record = {"id": row["id"], "start_ms": round(1000 * (start - plan["started"]), 3)}
        with self.client.post("/api/v6/retrieve", json=data, catch_response=True, timeout=90) as response:
            record["ms"] = round((time.perf_counter() - start) * 1000, 3)
            try:
                body = response.json()
                assert response.status_code == 200
                assert body["snapshot"] == row["snapshot"]
                assert body["hits"] and all(h["id"].startswith(row["policy"] + ":") for h in body["hits"])
                assert body["ranking_cache_hit"] == plan["repeat"]
                record.update(body["stages_ms"])
                if os.getenv("POLICY_LOAD_COMPARE") == "1":
                    # Compare the same ordered results, metadata and restrictions
                    # across fresh servers. Do not write document text or user queries.
                    result = [body["hits"], body["restrictions"]]
                    record["facets"] = hashlib.sha256(json.dumps(body["restrictions"],sort_keys=True).encode()).hexdigest()
                    record["output"] = hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
            except (ValueError, KeyError, AssertionError, TypeError):
                response.failure("Unexpected status, snapshot, scope or cache state")
                record["failure"] = response.status_code
        plan["results"].append(record)


def phase(rows, name, rerank):
    env = Environment(user_classes=[Reader], host=HOST)
    runner = env.create_local_runner()
    env.plan = dict(pending=list(reversed(rows)), results=[], repeat="repeat" in name, rerank=rerank)
    start = time.perf_counter()
    env.plan.update(started=start, clients=0)
    runner.start(user_count=min(USERS, len(rows)), spawn_rate=10)
    results = env.plan["results"]
    with gevent.Timeout(300, TimeoutError("Load stage exceeded five minutes")):
        while len(results) < len(rows):
            gevent.sleep(0.01)
    seconds = time.perf_counter() - start
    runner.quit()
    durations = sorted(r["ms"] for r in results)
    metrics = {"requests": len(rows), "failures": sum("failure" in r for r in results),
               "seconds": round(seconds, 3), "rps": round(len(rows) / seconds, 3)}
    starts = sorted(r["start_ms"] for r in results)
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    if gaps:
        metrics.update(min_gap_ms=round(min(gaps), 3), median_gap_ms=round(statistics.median(gaps), 3),
                       max_gap_ms=round(max(gaps), 3))
    for percent in (50, 95, 99):
        metrics[f"p{percent}_ms"] = durations[math.ceil(len(rows) * percent / 100) - 1]
    for stage in ("hybrid", "rerank", "queue", "restrictions"):
        metrics[f"mean_{stage}_ms"] = round(statistics.mean(r.get(stage, 0) for r in results), 3)
    print(name, metrics, flush=True)
    return {"metrics": metrics, "samples": results}


def main():
    with open("eval/v2/lab.jsonl") as stream:
        rows = [r for r in map(json.loads, stream) if r["gold"]]
    assert len(rows) == len({(r["policy"], r["question"]) for r in rows}) == 176
    random.Random(62).shuffle(rows)
    report = dict(snapshot=rows[0]["snapshot"], target_rps=TARGET, users=USERS, seed=62, stagger=STAGGER, runs={})
    output = Path(os.getenv("POLICY_LOAD_OUTPUT", ".runtime/v62/locust.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    if os.getenv("POLICY_LOAD_TINY") and os.getenv("POLICY_LOAD_WIDE")!="1":
        depth = int(os.environ["POLICY_LOAD_TINY"])
        if not 2 <= depth <= 10 or os.getenv("POLICY_LOAD_BGE_DEPTH"):
            raise ValueError('Select one reranker and a depth from 2 through 10')
        report.update(workload="tiny", depth=depth, batch=os.getenv("POLICY_BATCH65")=="1")
        misses = rows[1:]
        for method in ("tiny", "hybrid"):
            for stage, batch in (("startup", rows[:1]), ("miss", misses),
                                 ("repeat", [misses[i % len(misses)] for i in range(300)])):
                name = method + "_" + stage
                report["runs"][name] = phase(batch, name, method == "tiny")
                output.write_text(json.dumps(report, indent=2))
                if report["runs"][name]["metrics"]["failures"]:
                    raise SystemExit("Check response, cache and model availability.")
        return
    if os.getenv("POLICY_LOAD_BGE_DEPTH"):
        depth = int(os.environ["POLICY_LOAD_BGE_DEPTH"])
        if not 2 <= depth <= 10:
            raise ValueError('Reranking depth must be in [2,10]')
        report.update(workload='depth', depth=depth)
        if os.getenv('POLICY_BATCH65')=='1':
            report.update(batch=True)
        # Unlike the main study this starts from an unused query cache.
        # Keep a single request separate before three simultaneous clients.
        for name, batch in (("bge_startup", rows[:1]), ("bge_miss", rows[1:37])):
            report['runs'][name] = phase(batch, name, True)
            output.write_text(json.dumps(report, indent=2))
            if report['runs'][name]['metrics']['failures']:
                raise SystemExit('Check the selected depth and cache results.')
        return
    if os.getenv("POLICY_LOAD_WIDE") == "1":
        # Independent stress check. Every request changes both query text and
        # edition. No evaluation labels, OCR, human data or user queries.
        snap = report['snapshot']
        manifest = json.loads(Path('data/manifest-'+snap+'.json').read_text())
        unique = {}
        for edition in manifest:
            uin = edition.get('uin')
            if uin:
                unique.setdefault(uin, dict(snapshot=snap, id=edition['id'], policy=edition['id'],
                    question=f"What exclusions and waiting periods apply under {uin}?"))
        rows = list(unique.values())
        random.Random(64).shuffle(rows)
        if len(rows) < 2:
            raise ValueError('Not enough UINs for the distinct-edition stress run')
        tiny = bool(os.getenv("POLICY_LOAD_TINY"))
        report.update(seed=64, workload='distinct_editions', editions=len(rows))
        if tiny:
            report.update(workload="distinct_tiny", depth=int(os.environ['POLICY_LOAD_TINY']),
                          batch=os.getenv("POLICY_BATCH65")=="1")
        for name, batch in (("wide_startup", rows[:1]), ("wide_miss", rows[1:])):
            report['runs'][name] = phase(batch, name, tiny)
            output.write_text(json.dumps(report, indent=2))
            if report['runs'][name]['metrics']['failures']:
                raise SystemExit('Check the distinct-edition responses before reporting results.')
        return
    if os.getenv("POLICY_LOAD_MISS_ONLY") == "1":
        for name, batch in (("hybrid_startup", rows[:1]), ("hybrid_miss", rows[1:])):
            report["runs"][name] = phase(batch, name, False)
            output.write_text(json.dumps(report, indent=2))
            if report["runs"][name]["metrics"]["failures"]:
                raise SystemExit("Unexpected cache state or response in the hybrid-only pass.")
        return
    for method, count in (("hybrid", 175), ("bge", 36)):
        misses = rows[1:count + 1]
        repeated = [misses[i % count] for i in range(300)]
        for stage, batch in (("startup", rows[:1]), ("miss", misses), ("repeat", repeated)):
            if stage == "repeat" and os.getenv("POLICY_LOAD_SKIP_REPEAT") == "1":
                continue
            name = method + "_" + stage
            report["runs"][name] = phase(batch, name, method == "bge")
            output.write_text(json.dumps(report, indent=2))
            if report["runs"][name]["metrics"]["failures"]:
                raise SystemExit("Inspect failures. Use a fresh server on port 8162 for each complete run.")


if __name__ == "__main__":
    main()
