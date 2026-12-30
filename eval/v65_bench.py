"""Same-edition development trials only. No review DB or held-out model selection."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

from agent import dialog as d
from corpus import read
from eval.v62_dataset import ROOT, load_pack
from eval.v62_regression import catalogue, normalized, ranking, require, safety, validate_cases
from eval.v64_validation import aggregate, metrics
from retrieval import index as ix, postings
from retrieval.contract import checked, retrieve, SearchV6
from retrieval.lexical import lexical_tokens

OUT = Path('docs/v6.5')


def timed(function, *args):
    start = perf_counter_ns()
    result = function(*args)
    return result, (perf_counter_ns() - start) / 1000


def sparse(rows):
    # Keep optional bm25s outside the main environment.
    sys.path.insert(0, str(Path('.runtime/v65/tools').resolve()))
    import bm25s
    from rank_bm25 import BM25Okapi
    require(bm25s.__version__ == '0.2.14', 'Install the pinned bm25s version')
    from retrieval.sparse65 import lucene as build

    samples = ['NIA-123/01', 'Clause 3.1.2', 'अवधि', 'నిరీక్షణ', 'unrelated']
    tokens = list(map(lexical_tokens, samples))
    for engine in (BM25Okapi(tokens), build(tokens)):
        for i, query in enumerate(['NIA12301','3.1.2','अवधि','నిరీక్షణ']):
            require(np.argmax(engine.get_scores(lexical_tokens(query))) == i, 'Token regression')
    stats, timing, builds = defaultdict(list), defaultdict(list), defaultdict(list)
    sizes = []
    for policy in sorted({r['policy'] for r in rows}):
        chunks, vectors, prepared = ix.index(policy, 'structure', d.live.root)
        require(isinstance(prepared, postings.Postings), 'Run python -m retrieval.postings')
        sizes.append(len(chunks))
        tokens = [lexical_tokens(c['text']) for c in chunks]
        reference, t1 = timed(BM25Okapi, tokens)
        sparse_index, t2 = timed(build, tokens)
        builds['rank_bm25'].append(t1)
        builds['bm25s_lucene'].append(t2)
        for row in rows:
            if row['policy'] != policy:
                continue
            q = row['question']
            terms, vector = lexical_tokens(q), ix.query(q)
            systems = {'rank_bm25':(reference.get_scores,terms),'prepared':(prepared.get_scores,terms),
                       'bm25s_lucene':(sparse_index.get_scores,terms),'exact_dot':(vectors.dot,vector)}
            scores = {}
            for name, (fn, arg) in systems.items():
                scores[name] = fn(arg)
                timing[name].append(median(timed(fn,arg)[1] for _ in range(15)))
                order = [chunks[i]['ids'][0] for i in np.argsort(-scores[name],kind='stable')[:10]]
                stats[name].append(metrics(order,row['qrels']))
            np.testing.assert_array_equal(scores['prepared'],scores['rank_bm25'])
    return dict(queries=len(rows),editions=len(sizes),min_rows=min(sizes),max_rows=max(sizes),
                model='bm25s '+bm25s.__version__,token_probes_per_engine=4,
                methods={k:dict(**aggregate(vals),median_score_us=round(median(timing[k]),3))
                         for k,vals in stats.items()},
                median_build_us={k:round(median(v),3) for k,v in builds.items()})


def summarize(groups, grades):
    values = ranking(groups, grades)
    direct = {k for k,v in grades.items() if v == 3}
    rr = next((1/j for j,g in enumerate(groups[:10],1) if direct.intersection(g)),0.)
    return dict(ndcg10=values['ndcg'],mrr10=rr,recall10=1-len(values['missing'])/len(direct))


def experiment(rows, cases=None):
    results, top, timings = defaultdict(list), defaultdict(list), defaultdict(list)
    baseline, current, traces = {}, {}, {}
    clauses = Counter()
    matched = Counter()
    old = {r['id']:r for r in json.loads((ROOT/'draft-ranks.json').read_text())} if cases else {}
    for step,row in enumerate(rows):
        key,p,q = row['id'],row['policy'],row['question']
        if row.get('kind') == 'negative':
            current[key] = safety(row,{})
            traces[key] = current[key]
            continue
        reference = d.restrictions(checked(p),d.keywords(q))
        labels = set(row.get('exclusions',[]))
        clauses['draft_ids'] += len(labels)
        clauses['in_exclusion_facet'] += len(labels.intersection(reference['exclusion']))
        methods = [('hybrid',0), ('tiny',3), ('tiny',5), ('tiny',10), ('bge',10)]
        start = step % len(methods)
        traces[key] = {}
        for engine,depth in methods[start:] + methods[:start]:
            name = engine+str(depth) if depth else engine
            request = SearchV6(policy=p,query=q,k=10,rerank=bool(depth),
                               reranker=engine if depth else 'bge',rerank_depth=depth or 10)
            response = retrieve(request, True)
            require(response.restrictions == reference, 'Restriction mismatch '+key)
            clauses['same_facets'] += 1
            ids = [h.id for h in response.hits]
            groups = [[normalized(row,i)] for i in ids] if cases else [[i] for i in ids]
            traces[key][name] = groups
            matched[name] += len(labels.intersection(ids))
            results[name].append(summarize(groups,row['qrels']))
            timings[name].append(response.stages_ms['rerank'])
            if cases:
                prior = old[key]
                require(prior['grades']==row['qrels'] and prior['policy']==p,'Different draft')
                if name in ('hybrid','bge10'):
                    require(groups==prior['rankings'][engine],'Reference order changed '+key)
                if name == 'tiny3':
                    baseline[key] = ranking(prior['rankings']['bge'],row['qrels'])
                    current[key] = ranking(groups,row['qrels'])
        for name,groups in traces[key].items():
            top[name].append(groups==traces[key]['hybrid'])
    values = {k:dict(**aggregate(v),same_order_as_hybrid=sum(top[k]),
                     median_rerank_ms=round(median(timings[k]),3),
                     draft_exclusions_top10=matched[k]) for k,v in results.items()}
    pairs = {}
    for opponent in ('hybrid','bge10'):
        delta = np.array([a['ndcg10']-b['ndcg10'] for a,b in zip(results['tiny3'],results[opponent],strict=True)])
        pairs[opponent]=dict(mean_delta=round(float(delta.mean()),6),wins=int(sum(delta>0)),
                             ties=int(sum(delta==0)),losses=int(sum(delta<0)))
    label = 'draft' if cases else 'validation'
    folder = Path('.runtime/v65')/ROOT.name
    folder.mkdir(parents=True, exist_ok=True)
    (folder/(label+'-traces.json')).write_text(json.dumps(traces,sort_keys=True))
    if cases:
        catalogue(cases,current,OUT/'FAILURES-draft.csv',baseline)
    return dict(queries=len(rows),positive=len(results['hybrid']),methods=values,facets=clauses,
                safe=sum(v.get('safe',False) for v in current.values()) if cases else None,tiny3_ndcg_vs=pairs)


def main():
    rows = [r for r in read('eval/v2/lab.jsonl') if r['split']=='validation' and r['gold']]
    require(len(rows)==len({r['id'] for r in rows})==44 and all(r['snapshot']==ROOT.name for r in rows),
            'Changed validation set')
    trials = sparse(rows)
    print('Lexical and vector profiling complete',flush=True)
    from retrieval.rerank import cross
    from retrieval.tiny65 import rerank
    cross().predict([('Initialize','Local reranker')],show_progress_bar=False)
    rerank('Initialize',[dict(text='Local reranker')])
    validation = experiment(rows)
    print('Validation complete',flush=True)
    cases = validate_cases(load_pack()['gold'],ROOT.name)
    result = dict(snapshot=ROOT.name,labels='provisional',sparse=trials,validation=validation,
                  draft=experiment(list(cases.values()),cases))
    (OUT/'quality.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(result['validation']['methods'],result['draft']['methods'])


if __name__ == '__main__':
    os.umask(0o077)
    main()
