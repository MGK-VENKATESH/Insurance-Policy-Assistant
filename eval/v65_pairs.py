"""Score the actual tagged /ask responses, including its early stops, on draft qrels."""
import json
from pathlib import Path
from eval.v62_score import paired, project, Qrels, Run, evaluate, np
from eval.v62_dataset import load_pack, ROOT
from eval.v62_regression import normalized, validate_cases, require


def main():
    source = Path('.runtime/v65')
    public = Path('docs/v6.5')
    tag = json.loads((public/'baseline.json').read_text())
    quality = json.loads((public/'quality.json').read_text())
    latest = json.loads((source/ROOT.name/'draft-traces.json').read_text())
    cases = validate_cases(load_pack()['gold'],ROOT.name)
    draft = sorted(json.loads((ROOT/'draft-ranks.json').read_text()),key=lambda r:r['id'])
    require(set(latest)==set(cases) and len(draft)==24 and tag['snapshot']==ROOT.name,'Stale trial')
    # The older draft file stores edition IDs as families. Use the same
    # product-family mapping as V6.4 so two versions stay in the same cluster.
    from corpus import read
    families = {r['policy']:r['family'] for r in read('eval/v2/questions.jsonl')}
    family = [families[row['policy']] for row in draft]
    report = dict(snapshot=ROOT.name,labels='provisional',n=len(draft),family_count=len(set(family)),
                  tagged_commit=tag['commit'],tagged_route_stops=[],results={})
    graded, direct = {}, {}
    systems = ('tagged','hybrid','tiny3','tiny5','tiny10','bge10')
    ordered = {m:{} for m in systems}
    for row in draft:
        k = row['id']
        case = cases[k]
        require(case['qrels']==row['grades'] and case['policy']==row['policy'],'Question changed')
        graded[k] = {i:g for i,g in row['grades'].items() if g>0}
        direct[k] = {i:1 for i,g in row['grades'].items() if g==3}
        old = json.loads((source/'baseline'/tag['run']/(k+'.json')).read_text())
        require(old['case']==k and old['run']==tag['run'],'Wrong archive')
        tagged = [[normalized(case,i) for i in h['ids']] for h in old['response'].get('ranking',[])]
        if not tagged:
            report['tagged_route_stops'].append(k)
        for method in systems:
            groups = tagged if method=='tagged' else latest[k][method]
            # An empty rank gives ranx a zero-gain entry for the stopped query.
            # No ID is inserted into the source ranking or qrels.
            ordered[method][k] = project(groups or [[]],row['grades'])[0]
    base = {}
    for name in systems:
        run = Run(ordered[name])
        result = {}
        for key,labels,measure in [('ndcg10',graded,'ndcg_burges@10'),('mrr10',direct,'mrr@10')]:
            values = np.asarray(evaluate(Qrels(labels),run,measure,return_mean=False,make_comparable=True))
            require(len(values)==len(draft),'Incomplete comparisons')
            result[key]=float(values.mean())
            if name=='tagged':
                base[key]=values
            else:
                require(abs(result[key]-quality['draft']['methods'][name][key])<1e-6,'Metric mismatch')
                result[key+'_vs_tagged']=paired(values-base[key],family)
        report['results'][name]=result
    (public/'paired.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(report['n'],report['family_count'],report['tagged_route_stops'],report['results']['tagged'])


if __name__=='__main__':
    main()
