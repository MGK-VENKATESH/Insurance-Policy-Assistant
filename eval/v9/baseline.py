"""Reproduce the V8.2 comparison before running development diagnostics."""
from agent import graph9,automatic8
from eval.v8 import baseline,report
from eval.v81 import common
from eval.v9.development import ROOT,worker


def main():
    common.manifest()
    source=common.read(baseline.ROOT/"baseline.json")
    if source["manifest"]!=baseline.manifest():
        raise ValueError("Historical case manifest mismatch")
    historical={r["id"]:r for r in source["rows"]}
    rows=[]
    graph9.install()
    with worker():
        for case in baseline.cases()[1]:
            p=case["policy"]
            result=automatic8.execute(case["question"],p,[p],settings={"generator":"quotes","_corrective":False})
            if "correction" in result:
                raise ValueError("Wrong baseline adapter")
            rows.append(report.regression(case,result,historical[case["id"]]))
    common.write(ROOT/"baseline.json",dict(runtime=common.runtime_id(),rows=rows))


if __name__=="__main__":
    main()
