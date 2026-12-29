"""Freeze actual chat responses for later blinded evidence review. No private conversations."""
import json,time,os
from agent.review import ROOT,tasks,responses
from agent import dialog,routing
from agent.conversations import Prompt
from app import settings

def capture_case(r,cfg):
    start=time.perf_counter()
    x=Prompt(policy=r['policy'],question=r['question'])
    ctx=routing.route(x,{},cfg)
    item=dict(text=ctx.get('message',''),ids=[],status=ctx['status'],method=cfg['mode'])
    if ctx['status']=='ready':
        stream=dialog.run(x,ctx,cfg['mode'],cfg)
        try:
            while True:next(stream)
        except StopIteration as done:result=done.value
        doc=result['documents'][0]
        item.update(text=doc['response'],ids=doc['verified_ids'],status=result['status'],kind=doc['answer_type'])
    item['ms']=round(1000*(time.perf_counter()-start),1)
    return item

def main():
    data=responses()
    refresh=os.getenv('NEW_CAPTURE')
    if refresh in ('1','tables'):
        from agent.review import records
        if records('Lead','answers'):raise ValueError('Reviewed capture is frozen')
        if data:(ROOT/'answers.json').rename(ROOT/f'previous-{time.time_ns()}.json')
        data={k:v for k,v in data.items() if refresh=='tables' and k not in tasks()['tables']}
    cfg=settings()
    for key,r in tasks()['answers'].items():
        if key in data:continue
        item=capture_case(r,cfg)
        data[key]=item
        tmp=ROOT/'capture.tmp'
        tmp.write_text(json.dumps(data,ensure_ascii=False))
        tmp.replace(ROOT/'answers.json')
        print(key,item['status'],item.get('kind'),item['ms'],flush=True)
if __name__=='__main__':main()
