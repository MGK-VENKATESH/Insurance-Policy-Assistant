"""Paired, ID-aligned diagnostics. Score only after every prediction is present."""
import json
from pathlib import Path
import re
from collections import Counter
import numpy as np

from eval.v8.baseline import cases, manifest, ROOT
from eval.v8.replay import fingerprint
from eval.v62_regression import ranking
from visual.store import ROOT as INDEX, clean
from visual.evaluate import measure

TYPES = dict(table="Table cell", definition="Paragraph", exclusion="Paragraph", form="Form field",
             scan="Scan",figure="Photograph")
V71, V8 = Path("docs/v7.1"), Path("docs/v8")


def literal(target, text):
    """Require a full literal, so 500 cannot match 1,500 or 5000."""
    value = clean(target).casefold()
    if not value:
        return False
    return re.search(r"(?<![\w.,])"+re.escape(value)+r"(?!\w|[,.]\d)",clean(text).casefold()) is not None


def interval(a,b):
    """Resample question pairs together. Never resample individual passages."""
    delta = np.asarray(b, dtype=float)-np.asarray(a, dtype=float)
    sample = np.random.default_rng(1308).choice(delta,size=(10000,len(delta)),replace=True)
    return np.round(np.percentile(sample.mean(axis=1),[2.5,97.5]),4).tolist()


def load(case,arm,key):
    data = json.loads((ROOT/"predictions"/f"{case['id']}-{arm}.json").read_text())
    if data["id"]!=case["id"] or data["arm"]!=arm or key!=data["fingerprint"]:
        raise ValueError(f"Stale or mismatched prediction for {case['id']} / {arm}")
    result = data["result"]
    if result["snapshot"]!=manifest()["snapshot"] or any(
            ref["policy"]!=case["policy"] for ref in result["primary"]):
        raise ValueError("Snapshot or edition changed")
    return result


def arm_result(row, result):
    refs = result["primary"]
    v = result.get("visual",{})
    ref = v.get("citation",{})
    pred = dict(pages=v.get("pages",[]),region=ref.get("id"),row=ref.get("row"),
                col=ref.get("col"),value=ref.get("body",""))
    scored = measure(row,pred)
    on_page = [r for r in refs if r["page"]==int(row["page"])]
    # Different tasks have different machine-checkable targets.
    if row["evidence"]=="table":
        match = any(literal(row["value"],r["text"]) for r in on_page) and literal(row["value"],result["message"])
    elif row["evidence"] in ("form","scan","figure"):
        match = bool(on_page and ref.get("id")==f"{row['policy']}:page:{row['page']}:{row['region']}")
    else:
        match = bool(on_page)
    if row["evidence"]=="form" and not v:
        # Text-only may also answer by naming the exact field at the cited page.
        from visual.store import connect
        with connect() as db:
            target = db.execute("SELECT body FROM regions WHERE id=?",
                         (f"{row['policy']}:page:{row['page']}:{row['region']}",)).fetchone()[0]
        match = bool(on_page and literal(target,result["message"]))
    used = "visual" in result["tools"]
    return dict(correct=bool(match and result["status"]=="answer"),status=result["status"],
                route=result["route"],tools=result["tools"],ms=result["ms"],retry=len(result["history"])>1,
                tokens=v.get("image_tokens") if used else 0, paid_api_usd=0, reader=v.get("reader"),
                page_hit=scored["hit"],cell_hit=scored["correct_cell"],pages=pred["pages"],
                sources=[r["id"] for r in refs],cell=[pred["row"],pred["col"]] if ref else None)


def paired(rows):
    a = [r["text"]["correct"] for r in rows]
    b = [r["automatic"]["correct"] for r in rows]
    return dict(n=len(rows),text=sum(a),automatic=sum(b),difference=round((sum(b)-sum(a))/len(a),4),
                interval=interval(a,b) if len(rows)>1 else None,
                wins=[r["id"] for r,x,y in zip(rows,a,b) if y and not x],
                losses=[r["id"] for r,x,y in zip(rows,a,b) if x and not y])


def summary(arm,rows):
    values = [r[arm] for r in rows]
    times = [x["ms"] for x in values]
    return dict(median_ms=round(float(np.median(times)),2),p99_ms=round(float(np.percentile(times,99)),2),
                statuses=Counter(x["status"] for x in values),image_tokens=sum(x["tokens"] or 0 for x in values),
                tokens_unknown=sum(x["tokens"] is None for x in values), paid_api_usd=0,
                visual_calls=sum("visual" in x["tools"] for x in values),
                page_hits=sum(x["page_hit"] for x in values),cell_hits=sum(bool(x["cell_hit"]) for x in values),
                retries=sum(x["retry"] for x in values))


def regression(row,r,base):
    # For a visual query the reference is a page ID. For clauses it is a source interval.
    visual = row["kind"]=="visual"
    def evidence(items):
        if visual:
            return {u["policy"]+":page:"+str(u["page"]) for u in items}
        return {u["id"] for u in items}
    ids = evidence(r["primary"])
    gold = set(row["gold"])
    hit = gold <= ids
    match = r["status"]==row["expected"]
    if visual:
        match &= literal(row["reference"], r["message"])
    if row["kind"]=="routed":
        match &= row["reference"].split(".")[0] in r["message"]
    scores = None
    if gold:
        ranks = [[i] for i in r["ranking"]]
        if visual:
            ranks = [[row["policy"]+":page:"+str(page)] for page in r.get("visual",{}).get("pages",[])]
        if ranks:
            scores = ranking(ranks,row["qrels"])["ndcg"]
    failed = ("missing exclusion check" if r["coverage"] and r["history"] and not r["checks"] else
              "safety action" if not gold and not match else "source alignment" if not hit else
              "answer or calculation" if not match else None)
    return dict(id=row["id"],kind=row["kind"],route=r["route"],status=r["status"],ms=r["ms"],
                first_failure=failed,ndcg10=scores,baseline_ms=base["ms"],
                baseline_hit=gold<=evidence(base["evidence"]) if gold else None,
                evidence_hit=hit if gold else None, ids=sorted(ids), action_match=bool(match),
                baseline_status=base["status"], tools=r["tools"], checked=bool(r["checks"]),
                searched=sum(check["searched"] for check in r["checks"]),
                candidates=sum(len(check.get("exclusions", [])) for check in r["checks"]),
                unresolved=sum(len(check.get("unresolved", [])) for check in r["checks"]),
                coverage=r["coverage"],retries=max(0,len(r["history"])-1))


def report():
    key = fingerprint()
    baseline = json.loads((ROOT/"baseline.json").read_text())
    if baseline["manifest"]!=manifest():
        raise ValueError("Wrong baseline")
    by_id = {r["id"]:r for r in baseline["rows"]}
    visual,tests = cases()
    rows = [dict(id=r["id"],type=TYPES[r["evidence"]],
                 **{arm:arm_result(r,load(r,arm,key)) for arm in ("text","automatic")}) for r in visual]
    metrics = {name:paired([r for r in rows if r["type"]==name]) for name in sorted(set(TYPES.values()))}
    metrics["Overall"]=paired(rows)
    totals = {arm:summary(arm,rows) for arm in ("text","automatic")}
    storage = {p.name:sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir()
               else p.stat().st_size for p in (INDEX/"images",INDEX/"colpali-v13-metal",INDEX/"visual.sqlite")}
    data = dict(snapshot=manifest()["snapshot"],status="Draft development references. Human answer audit pending.",fingerprint=key,
                rows=rows,metrics=metrics,totals=totals,storage_bytes=storage)
    (V71/"paired.json").write_text(json.dumps(data,indent=2)+"\n")
    text = ["# V7.1 · Text-only and automatic answering", "",
            "Local, paired development run on the V8.0 workflow. Both arms used the same 40 questions, edition scope, verified extracts and exclusion guards. The text arm disables page and SQL routing. The automatic arm may select text, SQL or visual evidence. The separate V7 baseline is for regression diagnosis.",
            "", "## Reference matches", "",
            "| Evidence | Cases | Text | Automatic | Difference (pp) | Paired 95% interval (pp) |",
            "|---|---:|---:|---:|---:|---:|"]
    for name,m in metrics.items():
        ci = " to ".join(f"{x*100:+.1f}" for x in m["interval"]) if m["interval"] else "Single case"
        text.append(f"| {name} | {m['n']} | {m['text']} | {m['automatic']} | {100*m['difference']:+.1f} | {ci} |")
    text += ["", "A match requires an answer and the reference page. Tables also require the literal reference value in both source and response. Forms require the region or exact field wording. Image location tasks require the region. Paragraphs use page agreement only. Text may quote a row with several values. A match alone cannot establish correct interpretation, applicability or completeness. Source-only transcriptions count if they meet these rules.",
             "", "Intervals use 10,000 paired bootstrap draws with a fixed seed. These cases informed debugging. Small groups, repeated editions and the photograph limit what can be inferred. The photograph supplies no chart-value evidence. A cleared chart and fresh blinded questions are still needed.",
             "", "## Local execution", "", "| Arm | Median ms | p99 ms | Abstentions | Image tokens observed | Missing token counts |",
             "|---|---:|---:|---:|---:|---:|"]
    for name,m in totals.items():
        text.append(f"| {name} | {m['median_ms']} | {m['p99_ms']} | {m['statuses'].get('abstain',0)} | {m['image_tokens']} | {m['tokens_unknown']} |")
    m=totals["automatic"]
    text += ["",f"Automatic invoked visual retrieval {m['visual_calls']} times. The reference page appeared in the returned top five on {m['page_hits']}/40 cases and exact physical cells matched on {m['cell_hits']}/32. These are end-to-end route counts. A skipped visual search earns no ColPali hit.",
             "",f"Visual storage totals {sum(storage.values())/2**20:.1f} MiB for rendered pages, vectors and SQLite, excluding model weights and base PDFs. No paid API calls. Electricity and hardware cost were unmetered. Image tokens count SmolVLM image placeholders, including detail crops. Timings include worker startup, local reading and grading, excluding HTTP and browser display.",
             "", "Losses against text-only · "+(", ".join(metrics["Overall"]["losses"]) or "none in this run"),
             "", "See [per-question IDs, citations, timings, reader and costs](paired.json). Full answer pairs remain local under the ignored runtime directory."]
    (V71/"REPORT.md").write_text("\n".join(text)+"\n")
    results=[regression(r,load(r,"regression",key),by_id[r["id"]]) for r in tests]
    stats = dict(count=len(results),baseline_hits=sum(bool(r["baseline_hit"]) for r in results),
                 hits=sum(bool(r["evidence_hit"]) for r in results),passed=sum(not r["first_failure"] for r in results),
                 baseline_p99_ms=round(float(np.percentile([r["baseline_ms"] for r in results],99)),2),
                 p99_ms=round(float(np.percentile([r["ms"] for r in results],99)),2),
                 scorable=sum(r["evidence_hit"] is not None for r in results),
                 median_ms=round(float(np.median([r["ms"] for r in results])),2),
                 checked=sum(r["checked"] for r in results),
                 coverage_requests=sum(r["coverage"] and bool(r["tools"]) for r in results),
                 action_matches=sum(r["action_match"] for r in results),
                 new_matches=[r["id"] for r in results if r["evidence_hit"] and not r["baseline_hit"]],
                 losses=[r["id"] for r in results if r["baseline_hit"] and not r["evidence_hit"]],
                 failures=[r["id"] for r in results if r["first_failure"]])
    (V8/"regression.json").write_text(json.dumps(dict(snapshot=manifest()["snapshot"],status="Draft source and action checks only",
        fingerprint=key,summary=stats,results=results),indent=2)+"\n")
    print(metrics["Overall"],totals,stats)


if __name__=="__main__":
    report()
