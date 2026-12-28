from retrieval.index import *
root.mkdir(exist_ok=True)
for p,r in policies.items():
    if r['units'] and r['status']=='parsed':build(p,'structure')
