"""Private release checks. No uploads, review imports or calls to external providers."""
import json
import sqlite3
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from eval.v92.replay import ROOT,DOC,revision,worker,SETTINGS
from eval.v91 import exclusions
from eval.v9 import bench,manifest
from eval.v81 import common
from eval.v8 import baseline,report
from eval.v9.development import stats
from agent import graph9,automatic8

CFG=common.read("config/v92.json")


def probes():
    # Keep the previous release's reports, spool and predictions immutable.
    with patch.multiple(bench,ROOT=ROOT,DOC=DOC,run_id=revision):
        bench.run("probes")


def repeat():
    graph9.install()
    _,cases=baseline.cases()
    frozen=common.read(baseline.ROOT/"baseline.json")
    by_id={row["id"]:row for row in frozen["rows"]}
    if frozen["manifest"]!=baseline.manifest() or len(cases)!=30:
        raise ValueError("Wrong inputs")
    runs=[]
    for _ in range(2):
        rows=[]
        with worker():
            for c in cases:
                r=automatic8.execute(c["question"],c["policy"],[c["policy"]],settings=SETTINGS)
                rows.append(report.regression(c,r,by_id[c["id"]]))
        runs.append(stats(rows))
        print(runs[-1],flush=True)
    output=dict(run=revision(),runs=runs,scope="Fresh predictions, two sweeps, warm text process")
    for k in ("ndcg10","p99_ms"):
        output[k+"_spread"]=abs(runs[1][k]-runs[0][k])
    common.write(DOC/"repeat.json",output)
    return output


def trace_inventory():
    from eval.v82.probes import cases
    expected={c["id"]:c["question"] for c in cases()}
    latest={}
    with sqlite3.connect((ROOT/"live.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
        for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started"):
            event=json.loads(payload)
            latest[event["probe"]]=event
    if latest.keys()!=expected.keys():
        raise ValueError("Incomplete synthetic inventory")
    fields=set("trace_id started endpoint user_role query rewritten_query snapshot version retriever_config_version prompt_version route action answer candidates reranked citations verification_status grader_score model_id cost cost_basis spans turns total_ms latency_ms_per_span input_tokens output_tokens image_tokens".split())
    if len({event["trace_id"] for event in latest.values()})!=60:
        raise ValueError("Expected unique trace IDs")
    for key,r in latest.items():
        if not fields<=r.keys() or not r["spans"]:
            raise ValueError("Missing trace schema fields")
        if (r["query"]!=expected[key] or r["version"]!=CFG["version"] or r["snapshot"]!=CFG["snapshot"]
            or r["answer"]!=dict(action=r["action"],linked_sources=len(r["citations"]))
            or r["rewritten_query"] not in (None,"[redacted]") or r["incomplete"] or r["truncated"]):
            raise ValueError("Trace release check failed")
    if sum(r["probe_pass"] for r in latest.values())!=common.read(DOC/"probes.json")["overall"]["passed"]:
        raise ValueError("Probe result drift")
    # No trace identifiers, policy text, credentials or user content in the public inventory.
    return dict(unique_synthetic=len(latest),published=0,scope="latest local record per registered probe",
                source_check="synthetic questions and summary-only answers",approved=False,
                fields=sorted(fields),null_counts={k:sum(r[k] is None for r in latest.values()) for k in sorted(fields)})


def fingerprint():
    baseline_manifest=common.read("docs/v9.1/manifest.json")
    models=manifest.weights()
    if models!=baseline_manifest["models"]:
        raise ValueError("Changed model artifacts")
    cfg=CFG["baseline"]
    subprocess.run(["git","diff","--exit-code",cfg,"--","docs/v9.1"],check=True)
    import hashlib
    for name,sha in baseline_manifest["files"].items():
        blob=subprocess.check_output(["git","show",cfg+":"+name])
        if hashlib.sha256(blob).hexdigest()!=sha:
            raise ValueError("Archived V9.1 hash mismatch for "+name)
    paths=set(baseline_manifest["files"])
    for pattern in ("eval/v92/*.py","ops/v92*.*","ops/v92/*","tests/test_release92.py","ops/v8_serve.sh","Start.command","ops/v63_review.sh",
                    "agent/serve91.py","agent/evidence92.py","agent/stage92.py","config/v92.json","web/index.html","web/app.js","web/studio.js","web/studio.css","web/chat.js",
                    ".github/workflows/check.yml","tests/correction9.cjs","tests/agent8.cjs","tests/eval81.cjs","tests/eval82.cjs",
                    "eval/v81/gates.py","eval/v81/metrics.py","eval/v81/review.py","eval/v8/calibrate.py",
                    "requirements-v81.lock","docs/v9.2/*.json"):
        paths.update(str(p) for p in Path().glob(pattern) if p.is_file() and p.name!="manifest.json")
    return dict(run=revision(),snapshot=CFG["snapshot"],baseline=cfg,
                files={p:common.sha(p) for p in sorted(paths)},models=models,
                evaluation=common.manifest()["sets"]["evaluation"],human="pending",public=False)


def evidence():
    summary=common.read(DOC/"development.json")
    d=summary["audit"]
    if (summary["fixed_n"]!=90 or d["records"]!=d["located"] or d["cited_answers"]!=d["answers"]
        or d["searched"]!=d["coverage"] or summary["open"]["n"]!=220):
        raise ValueError("Structural checks incomplete")
    for name in ("regression","development","probes","repeat","comparison","controls","changes","visual","review","retrieval","candidates"):
        if common.read(DOC/(name+".json"))["run"]!=revision():
            raise ValueError("Mixed runs")
    cases=common.split("evaluation")
    rows={}
    run=revision()
    for c in cases:
        record=common.read(ROOT/"runs"/run/(c["id"]+".json"))
        if record["case"]!=common.digest(c) or record["result"]["snapshot"]!=CFG["snapshot"]:
            raise ValueError("Stale prediction")
        rows[c["id"]]=record["result"]
    result=exclusions.measure(cases,rows,{})
    sec=common.read(DOC/"security.json")
    load=common.read(DOC/"load.json")
    if (load.get("worker")!=common.sha("agent/serve91.py") or sec["denied"]!=20 or sec["foreign_payloads"] or sec["port"]!=load["port"]
        or load["port"]!=8194 or any(v["errors"] for v in load["warm"].values())):
        raise ValueError("Inspect staging results")
    trials=common.read(DOC/"trials.json")
    if (trials["worker"]!=load["worker"] or len(trials["trials"])!=3 or
            any(t["n"]!=300*CFG["target_rps"] for t in trials["trials"])):
        raise ValueError("Incomplete load trials")
    if any(k not in sec or not sec[k] for k in ("aggregate_roles_checked","blocked_canaries")):
        raise ValueError("Incomplete staging matrix")
    if common.read(DOC/"retrieval.json")["n"]<100:
        raise ValueError("Insufficient development pairs")
    from eval.v92.judge import packet
    packet()
    return result


def private():
    # Never attest uncommitted code, a dirty checkout or cached predictions.
    def git(*args):
        return subprocess.check_output(["git",*args],text=True).strip()
    sha=git("rev-parse","HEAD")
    def clean():
        if git("status","--porcelain","--untracked-files=no") or git("rev-parse","HEAD")!=sha:
            raise ValueError("Check out the exact reviewed revision")
        for p in fingerprint()["files"]:
            if git("ls-files","--",p)!=p:
                raise ValueError("Untracked release input")
    clean()
    verify()
    subprocess.run([sys.executable,"-B","-m","pytest","-q","tests"],check=True)
    with patch.object(sys.modules[__name__],"DOC",ROOT/"ci"/sha):
        result=repeat()
    clean()
    old=common.read("docs/v9.1/regression.json")["current"]
    noise=common.read(DOC/"repeat.json")
    for r in result["runs"]:
        if (r["failures"]!=old["failures"] or r["ranked"]!=old["ranked"]
            or r["ndcg10"]<old["ndcg10"]-noise["ndcg10_spread"]):
            raise ValueError("Regression needs investigation")
        if r["p99_ms"]>old["p99_ms"]+noise["p99_ms_spread"]:
            raise ValueError("Latency beyond measured spread. Review ADR and repeat before attesting.")
    common.write(ROOT/"ci"/sha/"status.json",dict(commit=sha,run=revision(),checks=result,
                faithfulness="pending",description="V9.2 private "+sha))
    print("Local evidence only",sha)


def verify():
    if common.read(DOC/"manifest.json")!=fingerprint():
        raise ValueError("Source or result drift")
    if common.read(DOC/"traces.json")!=trace_inventory():
        raise ValueError("Trace inventory drift")
    print("Verified",revision(),evidence())


if __name__=="__main__":
    action=sys.argv[1]
    if action=="manifest":
        common.write(DOC/"exclusions.json",evidence())
        common.write(DOC/"traces.json",trace_inventory())
        common.write(DOC/"manifest.json",fingerprint())
    else:
        {"repeat":repeat,"probes":probes,"private":private,"verify":verify}[action]()
