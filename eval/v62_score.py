"""Use the isolated ranx environment. No model weights or private text are needed."""
import argparse
import json
import os
from pathlib import Path
os.environ.setdefault('NUMBA_NUM_THREADS','2')
import numpy as np
from ranx import Qrels, Run, evaluate
from scipy.stats import wilcoxon
from eval.v62_dataset import ROOT,load_pack
from corpus import read
from eval.v62_rank import METHODS, fingerprint

def project(groups,grades):
    # One rank can span several clauses. Count the best *new* grade once
    # for ranking, but all newly reached direct IDs for context coverage.
    seen=set()
    order={}
    coverage=[]
    direct={i for i,g in grades.items() if g==3}
    if not direct:raise ValueError('Expected direct evidence')
    for n,group in enumerate(groups[:10]):
        fresh=set(group)-seen
        best=max(sorted(fresh),key=lambda i:grades.get(i,0),default='miss-'+str(n))
        order[best]=float(10-n)
        seen.update(group)
        coverage.append(len(direct & seen)/len(direct))
    if not coverage:raise ValueError('Empty ranking')
    return order,coverage[min(4,len(coverage)-1)],coverage[-1]

def paired(delta,families):
    # Resample whole policy families to avoid counting editions as independent.
    inverse=np.unique(families,return_inverse=True)[1]
    counts=np.bincount(inverse)
    sums=np.bincount(inverse,weights=delta)
    rng=np.random.default_rng(62)
    sample=rng.integers(0,len(counts),size=(4000,len(counts)))
    intervals=np.percentile(sums[sample].sum(axis=1)/counts[sample].sum(axis=1),[2.5,97.5])
    group_means=np.round(sums/counts,12)
    p=wilcoxon(group_means,alternative='two-sided').pvalue if group_means.any() else 1.
    return dict(delta=float(delta.mean()),ci95=intervals.tolist(),family_wilcoxon_p=float(p),
                wins=int((delta>1e-10).sum()),losses=int((delta< -1e-10).sum()))

def score(rows):
    rows=sorted(rows,key=lambda r:r['id'])
    graded=Qrels({r['id']:{i:g for i,g in r['grades'].items() if g>0} for r in rows})
    direct=Qrels({r['id']:{i:1 for i,g in r['grades'].items() if g==3} for r in rows})
    families=[r['family'] for r in rows]
    results={}
    for method in METHODS:
        rankings={}
        r5,r10=[],[]
        for r in rows:
            order,c5,c10=project(r['rankings'][method],r['grades'])
            rankings[r['id']]=order
            r5.append(c5)
            r10.append(c10)
        run=Run(rankings)
        ndcg=evaluate(graded,run,'ndcg_burges@10',return_mean=False,make_comparable=True)
        mrr=evaluate(direct,run,'mrr@10',return_mean=False,make_comparable=True)
        values=dict(ndcg10=np.asarray(ndcg),mrr10=np.asarray(mrr),context_recall5=np.array(r5),
                    context_recall10=np.array(r10),complete10=np.array(r10)==1)
        if method=='fixed':baseline=values
        result={k:float(v.mean()) for k,v in values.items()}
        result['vs_fixed']={k:paired(values[k]-baseline[k],families) for k in ('ndcg10','mrr10','context_recall10')}
        results[method]=result
    return results

def update_readme(split,report):
    path=Path('README.md')
    text=path.read_text()
    start=f'<!-- v62-{split} -->'
    end=f'<!-- end v62-{split} -->'
    title={'draft':'Regression development results · draft labels','gold':'Adjudicated regression',
           'benchmark':'Adjudicated retrieval benchmark'}[split]
    lines=[start,'### '+title,'',f"{report['n']} answerable cases. "
           'NDCG uses graded relevance. MRR and context recall use direct evidence. '
           'Safety decisions are scored separately.','',
           '| Method | NDCG@10 | MRR@10 | Recall@5 | Recall@10 | NDCG wins / losses |',
           '|---|---:|---:|---:|---:|---:|']
    for name,r in report['results'].items():
        paired=r['vs_fixed']['ndcg10']
        comparison=f"{paired['wins']} / {paired['losses']}" if name!='fixed' else '—'
        lines.append(f"| {name} | {r['ndcg10']:.4f} | {r['mrr10']:.4f} | {r['context_recall5']:.4f} | {r['context_recall10']:.4f} | {comparison} |")
    lines+=['',f'[Paired comparisons and uncertainty](docs/v6.2/{split}-scores.json). '
            'The Week 1 fixed retriever uses five hits for generation. Rankings are extended to ten for a common evaluation depth.',end]
    block='\n'.join(lines)
    if start in text:
        text=text[:text.index(start)] + block + text[text.index(end)+len(end):]
    else:
        text=text.replace('## CO1–CO3 evidence','## CO1–CO3 evidence\n\n'+block+'\n')
    path.write_text(text)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('split',choices=['draft','gold','benchmark'])
    args=ap.parse_args()
    split=args.split
    rows=json.loads((ROOT/(split+'-ranks.json')).read_text())
    pack=load_pack()
    bank={r['id']:r for r in pack['benchmark' if split=='benchmark' else 'gold']}
    if split=='draft':
        wanted=[(r,r['qrels']) for r in bank.values() if r['expected']=='answer']
    else:
        # Each frozen case needs A, B and Lead. This environment does not import
        # the main FastAPI application or load any ML models.
        import sqlite3
        from contextlib import closing
        store=Path(os.getenv('POLICY_REVIEW_DIR','data/v62'))/ROOT.name
        if (store/'review-pack.json').read_bytes()!=(ROOT/'pack.json').read_bytes():
            raise SystemExit('Mismatched review database')
        with closing(sqlite3.connect((store/'review.sqlite').resolve().as_uri()+'?mode=ro',uri=True)) as db:
            labels={role:{k:json.loads(v) for k,v in db.execute(
                'SELECT item,body FROM labels WHERE role=? AND queue=?',(role,split))} for role in ('A','B','Lead')}
        if any(r.keys()!=bank.keys() for r in labels.values()):raise SystemExit('Incomplete reviews')
        wanted=[(r,labels['Lead'][k]['grades']) for k,r in bank.items() if labels['Lead'][k]['decision']=='yes']
        if len(wanted)<(100 if split=='benchmark' else 24):raise SystemExit('Check adjudicated positives')
    stamp=fingerprint(wanted)
    if [r['id'] for r in rows]!=[r['id'] for r,_ in wanted] or any(
        row['run']!=stamp or row['grades']!=grades or row['policy']!=case['policy']
        for row,(case,grades) in zip(rows,wanted)):
        raise SystemExit('Stale or mixed replay. Recompute rankings.')
    repeat=ROOT/(split+'-repeat.json')
    verified=repeat.exists() and json.loads(repeat.read_text()).get('fingerprint')==stamp
    if split!='draft' and not verified:raise SystemExit('Run --repeat before scoring adjudicated ranks')
    # The regression pack predates the family field. Cluster different
    # editions of the same product together, using the V2 release's mapping.
    family={r['policy']:r['family'] for r in read('eval/v2/questions.jsonl')}
    for row in rows:
        row['family']=family[row['policy']]
    report=dict(snapshot=ROOT.name,split=split,n=len(rows),fingerprint=stamp,repeat_verified=verified,
                family_clusters=len({r['family'] for r in rows}),labels='provisional' if split=='draft' else 'Lead adjudicated',
                inference='Exploratory family-level two-sided Wilcoxon, paired family bootstrap, no multiplicity adjustment.',
                results=score(rows))
    out=Path('docs/v6.2')/(split+'-scores.json')
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    update_readme(split,report)
    for name,m in report['results'].items():
        print(name,*(round(m[k],4) for k in ('ndcg10','mrr10','context_recall5','context_recall10')))
if __name__=='__main__':
    main()
