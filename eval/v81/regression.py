"""Run the existing 30 draft checks in private V8.1 storage. Never update V8 references."""
from eval.v8.baseline import ROOT as V8, cases, manifest as previous
from eval.v8.report import regression
from eval.v81.common import ROOT, DOC, CONFIG, read, write, runtime_id, manifest
from agent.graph8 import run


def main():
    manifest()
    baseline=read(V8/"baseline.json")
    if baseline["manifest"]!=previous():
        raise ValueError("Baseline inputs changed")
    by_id={r["id"]:r for r in baseline["rows"]}
    results=[]
    for c in cases()[1]:
        r=run(c["question"],c["policy"])
        row=regression(c,r,by_id[c["id"]])
        results.append(row)
        print(row["id"],row["first_failure"] or "pass",flush=True)
    write(ROOT/"runs"/runtime_id()/"regression.json",results)
    write(DOC/"regression.json",dict(snapshot=CONFIG["snapshot"],run=runtime_id(),
          count=len(results),passed=sum(not r["first_failure"] for r in results),
          failures=[dict(id=r["id"],reason=r["first_failure"]) for r in results if r["first_failure"]],
          scope="Draft action and source checks only"))


if __name__=="__main__":
    main()
