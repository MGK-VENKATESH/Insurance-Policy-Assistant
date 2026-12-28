"""Additional CO3 retrieval checks on the new corpus. No human labels inferred."""
from corpus import read,write
import live_corpus as live
from pathlib import Path
import re,hashlib,json,statistics
from retrieval.index import search
from retrieval.rerank import ndcg
out=Path('eval/v2')
out.mkdir(exist_ok=True)
topics=[
 ('grace','How long is the grace period for premium payment?',r'grace period.{0,80}\d+.{0,12}days'),
 ('review','How long is the free look period?',r'free[- ]look period.{0,50}(?:\d+|thirty|fifteen).{0,10}days'),
 ('waiting','What waiting period applies to pre-existing diseases?',r'pre.existing.{0,140}(?:expiry|excluded).{0,50}months'),
 ('initial','What restriction applies to illness within the first 30 days?',r'illness within.{0,15}30 days'),
 ('exclusion','What restriction applies to an admission primarily for diagnostics?',r'primarily for diagnostic'),
 ('ambulance','How are ambulance charges limited?',r'ambulance.{0,150}(?:Rs\.|₹|%|maximum|not exceeding)'),
 ('revival','What is the definition of the revival period?',r'revival period.{0,25}means'),
 ('definition','How is an accident defined?',r'accident.{0,24}means.{0,35}sudden'),
 ('nomination','Which section governs nomination?',r'nomination.{0,75}section 39'),
 ('surrender','When does the policy acquire surrender value?',r'(?:acquire|acquires).{0,25}surrender value.{0,90}(?:year|premium)')]
extra=[
 ('claim','Which documents must accompany a claim?',r'(?:submit|furnish|provide).{0,100}(?:claim form|documents|proof of)'),
 ('limit','What maximum amount or liability limit is specified?',r'(?:maximum amount|maximum liability|limit of liability).{0,100}(?:\d+|schedule)'),
 ('condition','What is the notice requirement for cancellation?',r'cancel.{0,110}\d+.{0,15}days.{0,25}notice'),
 ('death','When is a death benefit payable?',r'death benefit.{0,100}payable'),
 ('loss','How soon must loss or damage be reported?',r'(?:notice|notify|intimat).{0,90}(?:loss|damage).{0,55}(?:days|immediately)'),
 ('war','Which war risks does the policy exclude?',r'(?:not (?:be )?liable|excluded|not cover).{0,165}\bwar\b'),
 ('deductible','How is the deductible defined?',r'deductible.{0,15}means'),
 ('benefit','What does the policy reimburse for hospitalisation?',r'reimburse.{0,110}hospitali[sz]ation'),
 ('rider','When does the rider terminate?',r'rider.{0,40}(?:terminates|shall terminate|will cease)'),
 ('relationship','How does a rider relate to the base policy?',r'rider.{0,120}base policy'),
 ('premium','How is the annualized premium defined?',r'annuali[sz]ed premium.{0,30}means')]
def cases():
    rows=[]
    for p,r in live.policies.items():
        # Include riders with independently evidenced clauses.
        # Partition by product code, keeping revisions sharing a UIN prefix together.
        family=(r['uin'] or r['name']).split('V0')[0]
        split='validation' if int(hashlib.sha256(family.encode()).hexdigest()[:8],16)%4==0 else 'test'
        units=live.load(p)['units'];found={}
        for tag,q,pattern in topics+extra:
            hits=[u for u in units if re.search(pattern,u['text'],re.I) and 45<len(u['text'])<1100]
            if hits:found[tag]=(q,hits)
        if r['uin']:
            hits=[u for u in units if r['uin'] in u['text'] and len(u['text'])<550]
            if hits:found['identifier']=(f"Which wording identifies UIN {r['uin']}?",hits)
        def add(tag,q,hits,expected='answer'):
            gold=[u['id'] for u in hits];grades=dict.fromkeys(gold,3)
            if hits:
                anchor=hits[0]
                for grade,test in [(2,lambda u: u['clause'] and u['clause']==anchor['clause'] and u['page']==anchor['page']),(1,lambda u:set(u['tags'])&set(anchor['tags'])),(0,lambda u:not set(u['tags'])&set(anchor['tags']))]:
                    x=next((u for u in units if u['id'] not in grades and test(u)),None)
                    if x:grades[x['id']]=grade
            rows.append(dict(id=p+'-'+tag,policy=p,snapshot=live.snap,insurer=r['insurer'],version=r['uin'],split=split,category=tag,question=q,gold=gold,exclusions=[u['id'] for u in hits if 'exclusion' in u['tags'] or 'waiting' in u['tags']],qrels=grades,reference=' '.join(u['text'] for u in hits),sources=[[u['page'],u['clause']] for u in hits],human='pending',expected=expected))
        for tag,(q,hits) in found.items():add(tag,q,hits[:1])
        for x,y in [('grace','review'),('waiting','initial')]:
            if x in found and y in found:
                hits=[found[x][1][0],found[y][1][0]]
                if hits[0]!=hits[1]:add('multi-'+x,found[x][0]+' '+found[y][0],hits)
        if len([c for c in rows if c['expected']!='answer'])<24 and found:
            if len(set(x['policy'] for x in rows))%2:add('unknown','What is my personal claim balance today?',[],'abstain')
            else:add('outside','Will my claim be approved?',[],'refuse')
    return rows
def evaluate(rows):
    results=[];config=json.loads(Path('config/current.json').read_text())
    from agent.assistant import ask
    for c in rows:
        p=c['policy'];q=c['question']
        if not c['gold']:
            assert ask(p,q)['status']==c['expected']
            continue
        for m in ['bm25','dense','hybrid','split']:
            if m=='split' and not c['category'].startswith('multi'):continue
            parts=[s.strip()+'?' for s in q.split('?') if s.strip()] if m=='split' else [q]
            lists=[search(p,part,'hybrid' if m=='split' else m,k=config['k'],depth=config['depth'],directory=live.root) for part in parts]
            ids=list(dict.fromkeys(h['ids'][0] for group in zip(*lists) for h in group))[:10]
            assert all(i.startswith(p+':') for i in ids)
            g=set(c['gold'])
            results.append(dict(id=c['id'],split=c['split'],method=m,insurer=c['insurer'],multi=len(g)>1,ranking=ids,ndcg10=ndcg(ids,c['qrels']),mrr10=next((1/(i+1) for i,v in enumerate(ids) if v in g),0),recall5=len(g&set(ids[:5]))/len(g),complete5=int(g<=set(ids[:5]))))
    write(out/'rankings.jsonl',results)
    summary=[]
    for split in ['validation','test']:
        for m in ['bm25','dense','hybrid','split']:
            for multi in [False,True]:
                if m=='split' and not multi:continue
                a=[r for r in results if r['split']==split and r['method']==m and r['multi']==multi]
                if a:summary.append(dict(split=split,method=m,multi=multi,n=len(a),**{k:round(statistics.mean(r[k] for r in a),4) for k in ['ndcg10','mrr10','recall5','complete5']}))
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':
    rows=read(out/'questions.jsonl')
    assert all(c['snapshot']==live.snap for c in rows)
    print(len(rows),len(set(r['policy'] for r in rows)),flush=True)
    evaluate(rows)
