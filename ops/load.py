from corpus import *
import time,statistics,requests,platform,psutil,concurrent.futures
base='http://127.0.0.1:8130'
proc=psutil.Process(int(Path('.runtime/api.log').read_text().split('process [')[1].split(']')[0]))
def request(c):
    t=time.perf_counter()
    r=requests.post(base+'/ask',headers={'X-Lab':'benchmark'},json={'policy':c['policy'],'question':c['question']},timeout=45)
    r.raise_for_status()
    out=r.json()
    return dict(id=c['id'],wall_ms=(time.perf_counter()-t)*1000,status=out['status'],retrieval_ms=out['stages'].get('retrieval'),rss_mb=proc.memory_info().rss/1e6)
cases=read('eval/v2/lab.jsonl')
assert requests.get(base+'/api/settings').json()['mode']=='hybrid'
request(cases[0]);proc.cpu_percent()
start=time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    jobs=[]
    for j,c in enumerate(cases):
        time.sleep(max(0,start+j/5-time.perf_counter()))
        jobs.append(pool.submit(request,c))
    rows=[j.result() for j in jobs]
import numpy as np
import live_corpus
summary=dict(snapshot=live_corpus.snap,units=sum(x['units'] for x in live_corpus.policies.values()),platform=platform.platform(),processor='Apple M3',cache='one warmup, repeated templates',offered_rps=5,workers=3,n=len(rows),throughput=len(rows)/(time.perf_counter()-start),peak_sample_mb=max(r['rss_mb'] for r in rows),cpu_percent=proc.cpu_percent())
for k in ['wall_ms','retrieval_ms']:
    a=[r[k] for r in rows if r[k]!=None]
    summary[k]=dict(n=len(a),**{f'p{i}':float(np.percentile(a,i)) for i in [50,95,99]})
write('eval/v2/reports/load.jsonl',rows)
Path('eval/v2/reports/load.json').write_text(json.dumps(summary,indent=2))
print(summary)
