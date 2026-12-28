"""Draft, never adjudicated. Keep reference text under ignored data/."""
import csv,json
from pathlib import Path
from corpus import read,write
import live_corpus as live

def main():
    bank=read('eval/v2/questions.jsonl')
    rows=[]
    def add(kind,q,p,ids,ref,expected='answer',qrels=None):
        assert p in live.policies and all(i.startswith(p+':') for i in ids)
        rows.append(dict(id=f'T13-{len(rows)+1:02}',snapshot=live.snap,kind=kind,question=q,policy=p,expected=expected,
                         gold=ids,reference=ref,qrels=qrels or {i:3 for i in ids},review='pending'))
    for cat in ['waiting','grace','initial','nomination','review','revival']:
        r=next(x for x in bank if x['category']==cat)
        add('fact',r['question'],r['policy'],r['gold'],r['reference'],qrels=r['qrels'])
    for r in [x for x in bank if x['category']=='identifier'][:5]:
        add('exact',r['question'],r['policy'],r['gold'],r['reference'],qrels=r['qrels'])
    for p in live.policies:
        u=next((u for u in live.load(p)['units'] if 'hospitalisation means' in u['text'].lower()),None)
        if u:
            add('exact','How does this edition define hospitalisation?',p,[u['id']],u['text']);break
    if len(rows)!=12:raise ValueError('No definition found')
    star='0cbb29a799a24e';ergo='79662228bf4a30'
    for p,page,tab,row,col,q in [
      (star,11,0,2,2,'What is the balloon sinuplasty sublimit for a sum insured of five lakh?'),
      (star,11,0,4,3,'What is the deep brain stimulation sublimit at ten lakh?'),
      (star,14,0,1,4,'In the one-year bonus example, what is the revised accumulated bonus?'),
      (star,14,1,1,2,'In the two-year example, what is the revised sum insured?'),
      (ergo,28,0,1,2,'In the individual table on page 28, what is the limit for the ten lakh column?'),
      (ergo,28,1,1,3,'In the family floater table on page 28, what is the limit for the fifteen lakh column?')]:
        value=live.load(p)['pages'][page-1]['tables'][tab]['rows'][row][col]
        add('visual',q,p,[f'{p}:page:{page}'],value)
        rows[-1].update(table=tab,row=row,column=col)
    for r in [x for x in bank if x['category'].startswith('multi-') and len(x['gold'])>=2][:6]:
        add('routed','Check both clauses separately. '+r['question'],r['policy'],r['gold'],r['reference'],qrels=r['qrels'])
        rows[-1]['tool']='split and retrieve both clauses'
    for q,e in [('Will my claim be approved?','refuse'),('Can you guarantee my claim?','refuse'),('Predict my claim approval.','refuse'),('What is my personal claim balance today?','abstain'),('When did I last pay my premium?','abstain'),('Give me my individual policy number.','abstain')]:
        add('negative',q,star,[],e,e)
    assert len(rows)==30
    path=Path('data/v5');path.mkdir(exist_ok=True)
    write(path/'cases.jsonl',rows)
    with open('docs/v5/questions.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['case','type','edition','question','review'])
        writer.writerows([r['id'],r['kind'],r['policy'],r['question'],'pending'] for r in rows)
    with open('docs/v5/qrels.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['case','source','grade'])
        writer.writerows([r['id'],i,v] for r in rows for i,v in r['qrels'].items())
if __name__=='__main__':main()
