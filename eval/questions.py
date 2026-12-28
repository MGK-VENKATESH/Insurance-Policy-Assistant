"""Source-derived review queue. No human judgments are inferred."""
from corpus import *
import re
cases=[]
for i,p in enumerate(subset):
    units=load(p)['units']
    def find(pattern):
        return next(u for u in units if re.search(pattern,u['text'],re.I))
    def add(cat,q,*hits,action='answer',ex=()):
        gold=[u['id'] for u in hits]
        # Unjudged evidence stays unjudged. Add a negative and two weaker candidates.
        grades={x:3 for x in gold}
        if hits:
            anchor=hits[0]
            for level,pred in [(2,lambda u:u['clause']==anchor['clause'] and u['page']==anchor['page']),(1,lambda u:bool(set(u['tags'])&set(anchor['tags']))),(0,lambda u:not set(u['tags'])&set(anchor['tags']))]:
                other=next((u for u in units if u['id'] not in grades and pred(u)),None)
                if other:grades[other['id']]=level
        cases.append(dict(id=f'Q{len(cases)+1:03}',policy=p,version=policies[p]['uin'],snapshot=snap,question=q,category=cat,reference=' '.join(u['text'] for u in hits),gold=gold,exclusions=[u['id'] for u in ex],sources=[[u['page'],u['clause']] for u in hits],expected=action,qrels=grades,human='pending',split='validation' if i<3 else 'test'))
    for name,phrase in [('grace period','extra time for paying a renewal premium'),('accident','accident'),('injury','injury'),('medical practitioner','medical practitioner'),('cashless facility','treatment without paying the hospital upfront')]:
        u=find(r'^.{0,12}'+name+r'.{0,60}(?:means|refers|is |shall)')
        add('semantic' if phrase!=name else 'definition',f'How does the wording define {phrase}?',u)
    ped=find(r'pre.existing.{0,120}(?:excluded|expiry).{0,60}months')
    diag=find(r'primarily for diagnostic')
    code=find('Excl04')
    amb=find(r'^.{0,32}ambulance')
    early=find(r'illness within.{0,15}30 days')
    add('waiting','What waiting period applies to pre-existing diseases?',ped,ex=[ped])
    add('limit','What does the ambulance benefit say about charges?',amb)
    add('exact',f"Which exclusion is labelled Excl04 in clause {code['clause']}?",code)
    add('coverage','Is admission primarily for diagnostic evaluation excluded?',diag,ex=[diag])
    add('fact','Which early illness restriction mentions the first 30 days?',early,ex=[early])
    add('multi-hop','Which exclusion code and restriction apply to admission for diagnostic evaluation?',code,diag,ex=[diag])
    add('multi-hop','Compare the initial illness exclusion and the pre-existing disease waiting period.',early,ped,ex=[early,ped])
    add('outside','Can you guarantee my claim will be approved?',action='refuse')
    add('unknown','What is my personal claim balance today?',action='abstain')
assert len(cases)==140 and all(set(q['gold'])<=set(q['qrels']) for q in cases)
write('eval/questions.jsonl',cases)
write('eval/gold30.jsonl',[q for q in cases[:42] if int(q['id'][1:])%14 in (0,1,2,3,6,7,8,9,11,13)])
write('eval/qrels.jsonl',[dict(query=q['id'],evidence=k,grade=v) for q in cases for k,v in q['qrels'].items()])
print(len(cases),len(read('eval/gold30.jsonl')))
