"""Generate the course scorecard directly from experiment outputs."""
from corpus import *
import csv
R=Path('eval/reports')
summary=json.loads((R/'summary.json').read_text())
load_result=json.loads((R/'load.json').read_text())
tests=[r for r in summary if r['split']=='test']
table=['| Method | NDCG@10 | MRR@10 | Context recall | Complete | Exclusion recall | Median ms |','|---|---:|---:|---:|---:|---:|---:|']
for r in tests:
    table.append('| '+r['method']+' | '+' | '.join(f'{r[k]:.3f}' for k in ['ndcg10','mrr10','context_recall','complete','exclusion_recall','p50'])+' |')
table='\n'.join(table)
Path('docs/scorecard.md').write_text(table+'\n')
with open(R/'per-query.csv','w') as f:
    keys='id policy split category method ndcg10 mrr10 context_recall complete exclusion_recall total_ms abstention'.split()
    w=csv.DictWriter(f,keys,extrasaction='ignore');w.writeheader()
    for row in tests:w.writerows(read(R/(row['method']+'.jsonl')))
Path('docs/CO3-report.md').write_text(f"""# T13 · Insurance Policy Wording Assistant
RAG Systems and Retrieval Engineering · 26AD52A1E · CO1–CO3

## Research question
How often does an assistant preserve both an insurance provision and the exceptions needed to interpret it? This local implementation returns page-linked wording. It never adjudicates a claim. The most important finding is that a higher ranking score did not solve multi-hop evidence assembly.

## Data and implementation
Snapshot {snap} covers {len(policies)} distinct normalized documents from The New India Assurance Co. Ltd. The 64 wording candidates include historical versions. Ten riders are supplementary. Two PDFs lack usable text. {sum(x['pages'] for x in policies.values()):,} pages produced {sum(x['units'] for x in policies.values()):,} spans. Read DATA.md and profile.csv for provenance and review flags. No synthetic PDFs were counted.

All six executed notebooks under notebooks/ share ten distinct health UINs and 4,478 spans. The first three policies form validation and the remaining seven form test. Of 140 templated cases, 120 are answerable. Test includes 84 answerable and 14 negative cases. References are selected source spans. Rule-derived grades 0–3 and sparse relevance labels await review. The initial 30 are a regression sample drawn from validation. No independent double annotation, agreement score, validated judge or human gold standard is claimed.

## Held-out comparisons
{table}

The top-five context budget counts chunks. Fixed windows contain more text than clause spans. Graded gain counts the highest new judgment in each chunk. MRR uses the first grade 3 match. Context recall accepts partial span intersections. Complete requires all gold IDs in the final extractive response. The denominator for exclusion recall is the 35 held-out questions with explicitly marked exclusion IDs. Citation match checks string inclusion, which cannot establish semantic support. Refusals use deterministic rules. No formal hallucination estimate is available.

Fixed and overlap use LlamaIndex token splitting and MiniLM embeddings. The clause index supports BM25, dense retrieval and RRF. BGE5 filters the top five of the original hybrid ranking before applying cached reranking scores. BGE3 retains three context items. Both reuse the ten-candidate timing. Graph adds a parameterized Neo4j lookup to the BGE path. Generation is constant across labs. Timing sums measured stages, including saved reranker batches. Cold loads, GPU contention and repeated templates affect times. Per-query traces, CSV, validation summaries and paired intervals are in eval/reports.

The reranked NDCG gain over fixed windows is about 24% relative. Graph expansion reduced NDCG versus BGE by about .010. Neither path returned all required evidence for any of the 14 multi-hop test questions. Do not interpret higher retrieval scores as a guarantee of coverage. See architecture.md for selection rationale and graph.md for the 139-triple review queue. Structured extraction used 7,080 prompt and 1,343 generated tokens as reported by Ollama. No paid model calls. Hardware and energy cost were not priced.

## Application and tests
The twelve dashboard views expose policy search, comparison, PDF evidence, graph inspection, experiments, quality, performance, failures, local traces and settings. API contracts are in openapi.json. Run from the repository root using README.md. The app adds explicit restriction searches and partial-evidence warnings. This differs from the unguarded lab comparison. The 12 failure categories overlap. Trace references in failures.csv resolve by question ID in eval/reports/fixed.jsonl. Severity and effort are estimates.

Ten tests passed. Browser tests exercised twelve views and mobile navigation. The frozen 30-case gate checks recorded traces. On the local Apple M3 at five offered requests/s with three workers, {load_result['n']} requests reached {load_result['throughput']:.2f} requests/s. Warm hybrid quote mode measured p50/p95/p99 of {load_result['wall_ms']['p50']:.1f}/{load_result['wall_ms']['p95']:.1f}/{load_result['wall_ms']['p99']:.1f} ms. Retrieval p99 was {load_result['retrieval_ms']['p99']:.1f} ms across 120 requests. This is a short loopback test with repeated templates. It excludes cold startup, uncached model downloads and optional Qwen and BGE latency. See tests.txt, browser.txt and eval/reports/load.json.

## Gaps and roadmap
The 100-wording and 100,000-unit targets remain open. Verified source coverage under the recorded terms was insufficient. More insurers require terms review. Resolve same-UIN revisions and inspect scan flags and inherited clause labels. Prioritize manual review of multi-hop references, 20% independent relevance labels and at least 40 graph triples. The template split permits familiar wording in test. Missing evidence is never proof of absence.

CO4 should add page rendering, OCR, visual retrieval and cell-level checks. CO5 should blind-label support, validate a judge, expand to 200 cases and evaluate RAGAS with uncertainty. CO6 should implement bounded correction, access controls, redacted observability and deployment testing. Docker was unavailable on this Mac. No external publication or hosted service was attempted.
""")
