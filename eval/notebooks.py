"""Execute notebook analysis on persisted runs, without an implicit rebuild."""
import nbformat as nb,sys,os
from pathlib import Path
from nbclient import NotebookClient
labs=[
('Naive RAG','fixed','What evidence survives top-five retrieval?','LlamaIndex packs text to a 512-token budget with zero overlap. MiniLM maps each chunk to a unit vector. A dot product ranks candidates. The generator quotes up to three intact spans.','retrieval/index.py','Split clauses, exact IDs and missing exceptions can defeat dense search.'),
('Chunking and recall','fixed overlap dense','Does preserving a clause improve recall?','Compare a fixed window with 128-token overlap and with numbered spans. Match source offsets across chunkings. Keep the top-five budget fixed.','retrieval/index.py','The number of retrieved tokens differs across strategies. Intersecting a span does not mean the entire span survived.'),
('Sparse and dense fusion','bm25 dense hybrid','Can lexical matching recover exact codes?','BM25 weights rare terms. Dense retrieval captures semantic similarity. Reciprocal rank fusion adds 1/(k + rank) per list. Tune k and depth on validation policies only.','retrieval/index.py','Unjudged passages receive zero gain. Repeated question patterns reduce independence.'),
('Cross-encoder reranking','hybrid bge5 bge3 bge','Does reranking justify its latency?','BGE jointly encodes question and passage. Compare top five versus ten input candidates, then retain three or five for generation. Timings reuse the ten-candidate batch.','retrieval/rerank.py','192 input tokens may truncate qualifiers. The five-candidate variant reuses scores and cannot estimate speedup.'),
('Insurance knowledge graph','graph','Can a constrained extractor preserve provenance?','Deterministic lexical rules classify topic mentions and cap samples by relation and edition. Validate relation types and verbatim terms before idempotent MERGE operations. Traverse only the selected policy.','retrieval/release_graph.py','Topic sampling limits recall. Manual precision, recall and F1 require independent annotations.'),
('GraphRAG comparison','fixed hybrid bge graph','Does graph expansion help multi-hop retrieval?','Prioritize Neo4j topic matches and fill remaining context from reranked candidates. Compare identical questions using the same quote generator and five chunks.','eval/benchmark.py','Sparse graph coverage can displace better text. Exact evidence inclusion is a proxy for answer correctness.')]
def build(i):
    title,methods,objective,theory,module,limit=labs[i-1]
    md=nb.v4.new_markdown_cell;code=nb.v4.new_code_cell
    cells=[md(f'# Lab {i} · {title}\n**CO{(i+1)//2} · T13 Insurance Policy Wording Assistant**\n\n{objective}\n\n## Theory and algorithm\n{theory}\n\n## Dataset and workflow\nThe seeded sample draws from the active multi-insurer release. Product families determine the split. Star is held out. Each row measures a specific edition. Two-arm comparisons require both answers to be complete. Labels await human review.\n\n`PDF → page spans → {title} → evidence IDs → paired analysis`'),
    md('## Environment and reproducibility\nUse the project Python kernel and requirements.lock. Run the documented batch commands before analysis. Inspect the actual implementation below.'),
    code("""from pathlib import Path
import os,sys,json,statistics
if Path.cwd().name=='notebooks':os.chdir('..')
sys.path.insert(0,str(Path.cwd()))
from corpus import read
from live_corpus import load,root,snap,policies
manifest=json.loads(Path('eval/v2/subset.json').read_text())
subset=manifest['documents']
print(manifest)
from IPython.display import display,HTML,Image
import matplotlib.pyplot as plt
import io
R=Path('eval/v2/reports')
print(sys.version,snap,len(subset))
# Verify that every selected document has a distinct version key.
assert len(set(subset))==len(subset) and manifest['snapshot']==snap
print(json.loads(Path('config/current.json').read_text()))"""),
    md('## Implementation\nThe shared Python module below produced the saved records. Reuse the same records to keep timings and comparisons paired.'),
    code(f"print(Path('{module}').read_text())")]
    if i!=5:
        cells += [md('## Live worked example\nRun a validation question against the local index before reading the full batch. The trace below uses the same scoring function and evidence budget.'),
        code(f"lab={i}\n"+"""from eval.benchmark import score, search, chunk, rerank, traverse, connect
# Use a diagnostic exclusion question that needs the heading and its sub-item.
case=read('eval/v2/lab.jsonl')[10]
cfg=json.loads(Path('config/current.json').read_text())
policy=case['policy']
question=case['question']
print(question)
units={u['id']:u for u in load(policy)['units']}
# Reconstruct the input segmentation in the chunking lab.
if lab==2:
    for mode in ['fixed','overlap','structure']:
        print(mode,len(chunk(policy,mode,load)))
# Keep the query and version fixed when varying retrieval methods.
for name in {1:['fixed'],2:['fixed','overlap','dense'],3:['bm25','dense','hybrid'],4:['hybrid','bge'],6:['fixed','hybrid','bge','graph']}[lab]:
    mode=name if name in ('fixed','overlap') else 'structure'
    retriever='dense' if name in ('fixed','overlap','dense') else 'bm25' if name=='bm25' else 'hybrid'
    hits=search(policy,question,retriever,mode,cfg['k'],cfg['depth'],directory=root)
    # Cross-encode only the leading ten candidates to bound compute.
    if name in ('bge','graph'):
        hits=rerank(question,hits[:10])
    if name=='graph':
        with connect() as db:
            ids=traverse(db,policy,[w for w in question.lower().split() if len(w)>3])
        hits=[dict(text=units[x]['text'],ids=[x]) for x in ids]+[h for h in hits if h['ids'][0] not in ids]
    result=score(case,hits,units)
    print(name, result['context_recall'],result['missing'])
    print(result['response'][:550])""")]
    if i==5:
        cells+=[md('## Live graph verification\nCompare policy-scoped relationship counts with the exported review queue.'),
        code("""from retrieval.graph import connect
from collections import Counter
edges=read('eval/v2/triples.jsonl')
assert all(e['id'].startswith(e['policy']+':') for e in edges)
with connect() as db:
    print(db.execute_query('MATCH (n:ReleaseItem {snap:$s})-[r]->(t) RETURN type(r),count(r)',s=snap,routing_='r').records)
counts=Counter(e['rel'] for e in edges)
print('Candidates for manual review',len(edges),edges[0])
display(HTML('<table>'+''.join(f'<tr><td>{k}</td><td>{v}</td></tr>' for k,v in counts.items())+'</table>'))
plt.barh(list(counts),list(counts.values()))
plt.xlabel('Validated schema records')
conclusion=f'{len(edges)} candidate triples have provenance. Semantic validation remains open.'""")]
    else:
        cells+=[md('## Analysis\nRecompute metrics from individual traces. Restrict comparison to the same held-out cases.'),
        code(f"methods='{methods}'.split()\n"+"""rows={m:[r for r in read(R/(m+'.jsonl')) if r['split']=='test' and r['gold']] for m in methods}
assert len(set(tuple(r['id'] for r in data) for data in rows.values()))==1
assert all(r['snapshot']==snap for data in rows.values() for r in data)
keys=['ndcg10','mrr10','context_recall','context_precision','precision5','recall5','ndcg5','citation_match','rank_ms','graph_ms','complete','exclusion_recall','multi_hop','total_ms']
def mean(data,key):
    # Only evaluate a conditional metric where its denominator is defined.
    if key=='multi_hop':return statistics.mean(r['complete'] for r in data if r['category']=='multi-hop')
    return statistics.mean(r[key] for r in data if key in r)
table={m:[mean(data,k) for k in keys] for m,data in rows.items()}
display(HTML('<table><tr><th>Method</th>'+''.join(f'<th>{k}</th>' for k in keys)+'</tr>'+''.join('<tr><td>'+m+'</td>'+''.join(f'<td>{x:.3f}</td>' for x in values)+'</tr>' for m,values in table.items())+'</table>'))
fig,ax=plt.subplots(figsize=(8,3))
for j,m in enumerate(methods):
    ax.bar([x+j*.18 for x in range(4)],table[m][:4],width=.17,label=m)
ax.set_xticks([x+.18 for x in range(4)],keys[:4])
ax.set_ylim(0,1.2)
ax.legend(ncol=len(methods))
winner=max(table,key=lambda m:table[m][0])
conclusion=f'{winner} had NDCG@10 {table[winner][0]:.3f} over {len(rows[winner])} answerable cases. Compare coverage and runtime before choosing it.'""")]
    cells+=[code("""# Persist the figure inline so the notebook can be viewed offline.
buf=io.BytesIO()
plt.savefig(buf,format='png',bbox_inches='tight')
display(Image(data=buf.getvalue()))
plt.close('all')""")]
    if i==1:cells+=[md('### Failure probes'),code("for r in read('eval/v2/reports/probes.jsonl'): print(r['scenario'],r['question'],r['missing'],r['response'][:150])")]
    if i==2:cells+=[code("print(Path('eval/v2/index.tsv').read_text())")]
    if i in [3,4,6]:cells+=[code("print({m:v for m,v in json.loads((R/'paired.json').read_text()).items() if m in methods})")]
    if i in (4,6):cells+=[md('## Paired comparisons and limitations\nAn exact reference hit measures quote inclusion. A complete comparison needs both evidence sets. Reranking timing includes the top-ten batch. The graph may displace useful text.'),code("print(json.loads((R/'diagnostics.json').read_text()))")]
    if i==2:cells+=[md('Count fragments at window boundaries. For structure, the time includes release validation and reuse of unchanged vectors. It is not a cold build. Headings and clauses remain available through evidence IDs.'),code("print([(u['page'],u['section'],u['clause'],u['tags']) for u in units.values() if u['section']][:5])")]
    cells += [md('## Observations and conclusion'),code("print(conclusion)"),md('## Limitations\n'+limit+'\n\n## References\nInsurer URLs and checksums in the active manifest. T13 handbook, 26AD52A1E. LlamaIndex core, MiniLM and BAAI model cards. Cormack et al. (2009), Reciprocal Rank Fusion. Neo4j Cypher manual.')]
    book=nb.v4.new_notebook(cells=cells)
    NotebookClient(book,timeout=180,kernel_name='python3').execute()
    if i==1:
        from eval.v4.notebook import append_demo
        append_demo(book)
    nb.write(book,f'notebooks/Lab_{i}.ipynb')
    print('Saved',i,flush=True)
if __name__=='__main__':
    for i in map(int,sys.argv[1:]):build(i)
