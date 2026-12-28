"""Independent human review. Refuse to invent missing annotations."""
import csv,json
from pathlib import Path
from collections import Counter

def agreement(a,b):
    if not a or set(a)!=set(b) or any(v not in ('0','1') for v in [*a.values(),*b.values()]):
        raise ValueError('Independent complete binary labels required on identical cases.')
    n=len(a);observed=sum(a[k]==b[k] for k in a)/n
    chance=sum(Counter(a.values())[k]*Counter(b.values())[k] for k in ('0','1'))/n**2
    return dict(n=n,agreement=observed,kappa=(observed-chance)/(1-chance) if chance<1 else None,
                disagreements=[k for k in a if a[k]!=b[k]])

def graph_metrics(truth,pred):
    if not truth or any(not isinstance(x,list) for x in truth.values()):raise ValueError('Every span needs a relation list, including empty lists.')
    gold={(i,r) for i,rels in truth.items() for r in rels}
    guessed={(r['id'],r['rel']) for r in pred if r['id'] in truth}
    tp=len(gold&guessed)
    return dict(tp=tp,fp=len(guessed-gold),fn=len(gold-guessed),precision=tp/len(guessed) if guessed else None,
                recall=tp/len(gold) if gold else None,f1=2*tp/(len(guessed)+len(gold)) if guessed or gold else None)

def main():
    def sheet(name):
        rows=list(csv.DictReader(open(f'eval/v2/annotation-{name}.csv')))
        answers={r['snapshot']+'/'+r['id']:r['answerable_0_1'] for r in rows}
        if len(answers)!=len(rows) or len(rows)<20:raise ValueError('Incomplete or repeated case identifiers.')
        return answers
    a,b=sheet('A'),sheet('B')
    result={}
    try:result['agreement']=agreement(a,b)
    except ValueError as e:result['agreement']=str(e)
    truth={r['id']:r['relations'] for r in map(json.loads,open('eval/v2/review-spans.jsonl'))}
    try:result['graph']=graph_metrics(truth,map(json.loads,open('eval/v2/triples.jsonl')))
    except ValueError as e:result['graph']=str(e)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
