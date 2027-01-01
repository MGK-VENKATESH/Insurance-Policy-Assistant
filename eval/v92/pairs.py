"""Compare both retrieval engines on the full positive development pool, independently of generation."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from statistics import mean

TAG="6d11f870ed5ce663488570369146ea3124b598d9"


def archived():
    # This path is executed with -I in a fresh extraction of the tagged source.
    sys.path.insert(0,str(Path.cwd()))
    from agent import dialog
    if Path(dialog.__file__).resolve().parent.parent!=Path.cwd():
        raise RuntimeError("Wrong baseline")
    rows=json.loads(Path("requests.json").read_text())
    output={}
    for item in rows:
        hits=dialog.retrieve(item["policy"],item["question"],"naive","fixed",10)
        output[item["id"]]=[list(h["ids"]) for h in hits[:10]]
    Path("rankings.json").write_text(json.dumps(output))


def baseline(pool,folder):
    from eval.v81 import common
    import live_corpus as live
    if subprocess.check_output(["git","rev-parse","baseline^{commit}"],text=True).strip()!=TAG:
        raise ValueError("Unexpected baseline tag")
    requests=[{k:r[k] for k in ("id","question","policy")} for r in pool]
    path=folder/(common.digest([TAG,requests,live.snap])+".json")
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            root=Path(temp)
            archive=root/"code.zip"
            subprocess.run(["git","archive","--format=zip","-o",str(archive),TAG],check=True)
            shutil.unpack_archive(archive,root)
            if common.sha(root/"config/baseline.yaml")!=common.sha("config/baseline.yaml"):
                raise ValueError("Baseline settings changed")
            for name in ("active","snapshot","manifest-"+live.snap+".json",
                         "manifest-"+Path("data/snapshot").read_text().strip()+".json"):
                (root/"data").mkdir(exist_ok=True)
                shutil.copyfile(Path("data")/name,root/"data"/name)
            (root/"eval/v2").mkdir(parents=True,exist_ok=True)
            for name in ("subset.json","lab.jsonl"):
                shutil.copyfile(Path("eval/v2")/name,root/"eval/v2"/name)
            (root/"data"/live.snap).mkdir(exist_ok=True)
            for p in {r["policy"] for r in pool}:
                shutil.copyfile(live.root/(p+".json"),root/"data"/live.snap/(p+".json"))
            common.write(root/"requests.json",requests)
            env=dict(os.environ,HF_HUB_OFFLINE="1",EMBED_DEVICE="cpu",POLICY_DB="isolated.sqlite",PYTHONPATH="")
            subprocess.run([sys.executable,"-B","-I",str(Path(__file__).resolve()),"archive"],cwd=root,env=env,check=True)
            common.write(path,common.read(root/"rankings.json"))
    return common.read(path)


def metrics(groups,grades):
    # A 512-token chunk can span several labels. Allow only one new gain at each rank.
    seen=set()
    gains=[]
    direct={key for key,g in grades.items() if g==3}
    recall=[]
    for group in groups[:10]:
        fresh=set(group)-seen
        gains.append(max((grades.get(k,0) for k in fresh),default=0))
        seen.update(group)
        recall.append(len(seen&direct)/len(direct))
    def dcg(values):
        return sum((2**g-1)/math.log2(i+2) for i,g in enumerate(values))
    return dict(ndcg10=dcg(gains)/dcg(sorted(grades.values(),reverse=True)[:10]),
                mrr10=next((1/i for i,g in enumerate(gains,1) if g==3),0),
                recall5=recall[min(4,len(recall)-1)] if recall else 0,
                recall10=recall[-1] if recall else 0)


def main():
    from agent import tools8 as t
    from eval.v81 import common
    from eval.v81.report import interval
    from eval.v92.replay import ROOT,DOC,revision
    pool=[r for r in common.records("eval/v2/questions.jsonl") if r["split"]=="development"]
    rows=[r for r in pool if 3 in r["qrels"].values()]
    ids={r["id"] for r in rows}
    if len(ids)!=len(rows) or len(ids)<100:
        raise ValueError("Insufficient unique queries")
    folder=ROOT/"pairing"
    folder.mkdir(exist_ok=True)
    old=baseline(rows,folder)
    if set(old)!=ids:
        raise ValueError("Mismatched tagged predictions")
    pairs=[]
    for r in rows:
        p=r["policy"]
        checked=t.contract.checked(p)
        grades=r["qrels"]
        if (r["snapshot"]!=t.live.snap or set(grades)-checked.keys()
            or any(g not in (0,1,2,3) for g in grades.values())):
            raise ValueError("Invalid qrels for "+r["id"])
        req=t.Request(question=r["question"],policy=p)
        hits,method=t.hybrid(t.Access(allowed=frozenset([p])),req,req.question)
        tagged=old[r["id"]]
        if any(not key.startswith(p+":") for group in tagged for key in group):
            raise ValueError("Foreign baseline ID")
        ranked=[[h["id"]] for h in hits]
        pairs.append(dict(id=r["id"],method=method,grades=grades,baseline=metrics(tagged,grades),
                         current=metrics(ranked,grades),new_ids=ranked,old_ids=tagged))
    common.write(folder/"pairs.jsonl",pairs,lines=True)
    results={}
    for name in pairs[0]["current"]:
        a=[r["baseline"][name] for r in pairs]
        b=[r["current"][name] for r in pairs]
        results[name]=dict(tagged=mean(a),candidate=mean(b),delta=interval(
            [y-x for x,y in zip(a,b)],[r["family"] for r in rows]))
    common.write(DOC/"retrieval.json",dict(run=revision(),tag=TAG,n=len(rows),
        unscored=len(pool)-len(rows),families=len({r["family"] for r in rows}),
        qrels=common.digest({r["id"]:r["qrels"] for r in rows}),metrics=results,
        scope="Provisional retrieval only. Both depths 10. Direct relevance for RR and recall.",
        double_labels=None,kappa=None,required_double_labels=math.ceil(len(rows)*.2)))
    print(len(pairs),"pairs scored")


if __name__=="__main__":
    archived() if sys.argv[1:]==["archive"] else main()
