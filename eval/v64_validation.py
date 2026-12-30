"""Sensitivity study, separate from formal testing and live configuration."""
import argparse
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
from statistics import mean
from time import perf_counter


def weighted(lists, k, depth, dense_weight):
    # Ranking begins at 1. Preserve dense-first ties as in retrieval.fusion.
    scores = defaultdict(float)
    for ids, weight in zip(lists, (dense_weight, 1-dense_weight)):
        for position, key in enumerate(ids[:depth], 1):
            scores[key] += weight / (k+position)
    return sorted(scores, key=scores.get, reverse=True)


def metrics(order, grades):
    from retrieval.rerank import ndcg
    direct = {key for key, grade in grades.items() if grade == 3}
    if not direct:
        raise ValueError('Validation example lacks direct evidence')
    first = next((1/r for r,key in enumerate(order[:10], 1) if key in direct), 0)
    return dict(ndcg10=ndcg(order, grades), mrr10=first,
                recall10=len(direct.intersection(order[:10])) / len(direct))


def aggregate(values):
    return {k:round(mean(row[k] for row in values), 6) for k in values[0]}


def study():
    from agent import dialog as d
    from corpus import read
    from retrieval.contract import SearchV6, retrieve
    rows = [r for r in read('eval/v2/lab.jsonl') if r['split']=='validation' and r['gold']]
    if not rows or len({r['id'] for r in rows})!=len(rows) or any(r['snapshot']!=d.live.snap for r in rows):
        raise ValueError('Missing, duplicate or stale validation cases')
    grid, stages = defaultdict(list), defaultdict(list)
    for row in rows:
        p, q, grades = row['policy'], row['question'], row['qrels']
        lists = [[h['ids'][0] for h in d.retrieve(p,q,m,'structure',30)] for m in ('dense','bm25')]
        for k, depth, weight in product((20,60,100),(10,20,30),(.25,.5,.75)):
            order = weighted(lists,k,depth,weight)
            grid[k,depth,weight].append(metrics(order,grades))
        for method, order in zip(('dense','bm25'), lists):
            stages[method].append(metrics(order, grades))

    # Exercise the real V6 candidate budget with identical inputs. Rotate
    # ordering to distribute any short thermal or background effects.
    from retrieval.rerank import cross
    cross().predict([('Initialize', 'Local reranker')],show_progress_bar=False)
    for j, row in enumerate(rows):
        depths = [0,3,5,10]
        offset = j % len(depths)
        for budget in depths[offset:]+depths[:offset]:
            query = SearchV6(policy=row['policy'], query=row['question'], k=10,
                             rerank=bool(budget), rerank_depth=budget or 10)
            start = perf_counter()
            result = retrieve(query, True)
            elapsed = (perf_counter()-start)*1000
            if result.ranking_cache_hit:
                raise ValueError('Unexpected ranking cache hit in depth sweep')
            values = metrics([h.id for h in result.hits], row['qrels'])
            values.update(local_ms=elapsed, rerank_ms=result.stages_ms['rerank'])
            stages['bge'+str(budget) if budget else 'hybrid'].append(values)
    rows_grid = [dict(k=k,depth=depth,dense_weight=w,**aggregate(scores))
                 for (k,depth,w),scores in grid.items()]
    return dict(snapshot=d.live.snap, split='validation', n=len(rows), labels='provisional',
                fusion_grid=rows_grid, methods={k:aggregate(v) for k,v in stages.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = study()
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
    print(result['methods'])
