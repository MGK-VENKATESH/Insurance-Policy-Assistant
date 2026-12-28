"""T13 Step 2. Fixed dense top five followed by cited local generation."""
from agent import dialog as d,generation
from agent.conversations import Prompt,step
from agent.routing import route
import time
def answer(policy,question,config=None):
    cfg=config or {}
    x=Prompt(policy=policy,question=question,top=5,methods=['naive'])
    c=route(x,{},cfg)
    if c['status']!='ready':return dict(answer='not found',reason=c['message'])
    start=time.perf_counter();g=d.run(x,c,'naive',cfg)
    while True:
        done,result=step(g)
        if done:break
    doc=result['documents'][0]
    # The historical scorecard measures the earlier extractive generator.
    # The generative baseline never substitutes that score for this invocation.
    trace=doc['generation']
    result=dict(snapshot=d.live.snap,policy=policy,question=question,answer=trace.get('answer') or 'not found',
        sources=trace.get('evidence',[]),trace=trace,ranking=[dict(ids=h['ids'],score=h['score']) for h in doc['ranking']],stages=result['stages'],ms=d.elapsed(start))
    from agent.telemetry import record
    result['trace_saved']=record(result)
    return result
