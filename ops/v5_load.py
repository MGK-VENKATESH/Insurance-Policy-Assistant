"""Use 3 local simulated users, together targeting five requests per second."""
from locust import HttpUser,task,constant_throughput,events
import json,itertools,time
from pathlib import Path
rows=[r for r in map(json.loads,open('eval/v2/lab.jsonl')) if r['gold']]
stream=itertools.cycle(rows)
class Reader(HttpUser):
    wait_time=constant_throughput(5/3)
    @task
    def search(self):
        r=next(stream)
        with self.client.post('/api/v5/retrieve',json=dict(policy=r['policy'],query=r['question']),catch_response=True) as res:
            if res.status_code!=200:res.failure(str(res.status_code));return
            hits=res.json()['hits']
            if not hits or not all(h['id'].startswith(r['policy']+':') for h in hits):res.failure('scope')
