"""Generate README comparison from the paired report and measured Locust output."""
import json,csv
from pathlib import Path
root=Path('docs/v5')
a=json.loads((root/'paired.json').read_text())
load=list(csv.DictReader((root/'retrieval-load.csv').open()))[-1]
table=['| Method | NDCG@10 | MRR@10 | NDCG wins / losses vs fixed |','|---|---:|---:|---:|']
for m,r in a['metrics'].items():
    cmp=a['vs_fixed'].get(m,{}).get('ndcg10')
    score=f"{cmp['wins']} / {cmp['losses']}" if cmp else '—'
    table.append(f"| {m} | {r['ndcg10']:.4f} | {r['mrr10']:.4f} | {score} |")
table.extend(['',f"ranx replay of {a['n']} answerable test cases on draft labels. Query-level intervals can understate uncertainty from repeated templates. [Paired results](docs/v5/paired.json).",'',
    f"Locust measured {load['Request Count']} warm hybrid requests with {load['Failure Count']} failures. Median {load['50%']} ms, p95 {load['95%']} ms and p99 {load['99%']} ms. Excludes reranking and generation."])
p=Path('README.md');s=p.read_text()
p.write_text(s.split('<!-- metrics -->')[0]+'<!-- metrics -->\n'+'\n'.join(table)+'\n<!-- end metrics -->'+s.split('<!-- end metrics -->')[1])
