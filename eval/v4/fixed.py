"""Replay V3 wording rules on exactly the verified intervals supplied to V4."""
from pathlib import Path
import json,importlib.util,re,time
from statistics import mean
R=Path('docs/v4')
spec=importlib.util.spec_from_file_location('legacy','data/history/before-v4/agent/dialog.py')
legacy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
rows=[]
for t in map(json.loads,(R/'after.jsonl').open()):
    for run in t['runs']:
        for d in run['documents']:
            if not d['primary']:continue
            g=d['generation']
            us={u['id']:u for u in d['citations'] if u['id'] in g['evidence']}
            first=us[d['primary']]
            prompt=json.loads(g['prompt'])
            assert all(us[item['id']]['text']==item['text'] for item in prompt['evidence'])
            start=time.perf_counter()
            old=legacy.qualify(first,us,d['query'])[0]
            if t['context']['intent']=='benefit':old='One relevant provision in this edition follows. '+old
            elapsed=1000*(time.perf_counter()-start)
            rows.append(dict(question=t['question'],policy=d['policy'],evidence=prompt['evidence'],V3=old,V4=d['response'],kind=d['answer_type'],rule_ms=elapsed,model_ms=g.get('ms')))
(R/'fixed.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
print(len(rows),'pairs')
for k in ['V3','V4']:
    for r in rows:print(k,r[k][:110])
print('ms',mean(r['rule_ms'] for r in rows),mean(r['model_ms'] for r in rows))
