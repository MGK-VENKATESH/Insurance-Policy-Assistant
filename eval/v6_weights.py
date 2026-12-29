"""Fusion sensitivity on draft validation queries only, without rule boosts."""
from collections import Counter
from statistics import mean
from pathlib import Path
import json
from corpus import read
from agent.dialog import retrieve
from eval.v5.replay import gain

def main():
    rows=[r for r in read('eval/v2/lab.jsonl') if r['split']=='validation' and r['gold']]
    scores={w:[] for w in (0,.25,.5,.75,1)}
    for r in rows:
        lists=[retrieve(r['policy'],r['question'],m,'structure',20) for m in ('dense','bm25')]
        grades=r['qrels']
        for w,values in scores.items():
            merged=Counter()
            for weight,hits in zip((w,1-w),lists):
                if not weight:continue
                for rank,h in enumerate(hits[:20],1):
                    merged[h['ids'][0]]+=weight/(20+rank)
            order=[grades.get(i,0) for i,_ in merged.most_common(10)]
            values.append(gain(order)/gain(sorted(grades.values(),reverse=True)))
    result=dict(n=len(rows),split='validation',depth=20,k=20,dense_weight_ndcg10={w:mean(v) for w,v in scores.items()})
    Path('docs/v6/weights.json').write_text(json.dumps(result,indent=2))
    print(result)
if __name__=='__main__':main()
