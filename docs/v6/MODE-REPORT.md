# Multi-mode V6 implementation and validation

## Change from the previous build

The [baseline audit](STRICT-AUDIT.md) records the original V6 code with a V5 badge. Its default landing was chat. The interrupted intermediate build prompted for retrieval and architecture on every policy question. This release opens Overview, starts a fresh chat in Automatic, reserves the two-step choice for Comparison, and runs one locked plan in Manual. Social text streams directly from Ollama. Policy answers wait for verification.

The release snapshot remains 4cf379a7671f. Its 248 wordings and 26 riders cover 4 providers, 3 sectors, 26 categories, 5,822 pages and 112,605 indexed passages. The snapshot graph report counts 13,988 nodes and 14,576 relationships. These counts exclude the separate experimental Neo4j labels created by Lab 5. There are 1,860 draft questions. No corpus recollection, review submission or change to release labels occurred.

## CO1–CO3 laboratory audit

Original notebooks remain under notebooks. The [six V6 supplements](../../notebooks/v6) executed with nbclient and passed nbformat validation. The first six positive records in eval/v2/lab.jsonl are a small convenience sample, not independent evidence of general performance.

| Lab | Reason for supplement | Observed result |
| --- | --- | --- |
| 1 | Original fixed baseline needed explicit LlamaIndex retrieval and diagnostic probes | VectorStoreIndex with the local MiniLM vectors, one generated answer, five controlled probes. Q001 recall@5 was 0.5 |
| 2 | Original fixed, overlap and structural modes did not test the requested three boundaries | Six cases. Context recall@5 was 0.2500 fixed, 0.8333 sentence and 0.8333 semantic |
| 3 | Recheck original sparse, dense and hybrid logic on the common release subset | NDCG@5 was 0.6631 BM25, 0.5641 dense and 0.7921 hybrid |
| 4 | Repeat the original BGE comparison at the same cutoff | Hybrid NDCG@5 fell from 0.7921 to 0.5968 after reranking |
| 5 | Original release graph used lexical rules | Six model proposals passed literal-topic checks. Neo4j readback into NetworkX gave 12 nodes and 6 edges. Relation semantics remain ungraded |
| 6 | Isolate multi-hop questions and hold initial retrieval constant | 25 cases. Complete primary evidence in five results was 2/25 naive and 1/25 graph. NDCG@5 was 0.2454 and 0.2248 respectively |

Lab 1 uses a single illustrative question. A probe is not proof a failure occurs on every question. Lab 6 measures evidence retrieval, not full answer accuracy. The source interval is the evaluation unit, so large windows that include multiple parent IDs can exhaust the cutoff quickly.

## Controlled architecture replay

[Final rows and timings](studio-results.json) use hybrid retrieval, structural chunks, depth 20 and K=5 on the same six positive lab cases. Failures count as empty rankings. The times include preparation and cold loads, not final policy generation. Community report inference is part of that graph search. The sample is too small to infer a general winner.

| Architecture | Completed | Mean NDCG@5 | Median ms |
| --- | ---: | ---: | ---: |
| Naive | 6/6 | 0.7921 | 34.35 |
| Advanced | 6/6 | 0.5968 | 20771.45 |
| Modular | 6/6 | 0.7921 | 13.65 |
| GraphRAG | 5/6 | 0.6369 | 8.00 |
| Dual-level local | 5/6 | 0.5013 | 137.84 |
| LlamaIndex property | 5/6 | 0.5616 | 19.48 |
| Neo4j and vectors | 4/6 | 0.4964 | 28.51 |
| Community local | 5/6 | 0.7283 | 9484.15 |

Three community responses truncated in the [first run](studio-initial.json). After constraining the report fields and permitted IDs, five cases produced reports and one had no graph anchor. The final report retains unchanged raw rows for the other seven methods and recalculates their aggregates over all attempts. The initial success-only means cannot be compared directly to the final means. Graph searches can still miss links. Missing graph results do not invoke a substitute architecture.

## Verification

- Python regression suite ran with 67 passed and 6 warnings. After streaming changes the 12 mode tests passed again. They simulate generation unavailability for controlled abstention. Legacy browser scripts expecting chat on landing were superseded for the changed flow and were not all rerun.
- Chrome via Playwright exercised [desktop Overview](overview-modes.png), grouped navigation, eight locked configuration screens, the other dashboard pages and [mobile chat](mobile-modes.png). The isolated browser DB was separate from the user workspace. A greeting used the real local model and no search. The same LIC example returned cited answers in all modes after removing the edition code from the generation prompt. The numeric verifier was retained. The first test had rejected a number mismatch.
- Final browser run measured 12,742.21 ms for the Automatic branch, 5,492.49 ms for Manual, and 5,633.49 then 8,267.02 ms for the two Comparison branches. These are individual run times under different settings and cache states, not benchmark averages.
- [Locked API checks](locked-checks.json) exercised all eight configurations with the first successful replay case per method. Each produced an answer with support IDs. This is a positive-path test. The recorded Python RSS samples reached 492.49 MB. This excludes Ollama, Neo4j, the browser and unobserved peaks. A test-server shutdown reported a semaphore cleanup warning.
- Production loopback checks returned HTTP 200 for Overview, health, studio data, model configuration, review, modes.js and Lab 6 download. Health showed the active release, 274 indexed documents and available Ollama, Neo4j and BGE. The MiniLM cache was detected and qwen2.5:3b was listed.

## Outstanding limits and human tasks

The community and dual-level implementations are locally built equivalents. Official Microsoft GraphRAG and LightRAG packages are absent. The community implementation is bounded to an edition. Neo4j uses parameterized queries without unrestricted generated Cypher. Entity and relationship extraction in the live topic graph is rule-based. The LLM extractor runs separately in Lab 5. No remote providers are enabled under the repository's local-model requirement. No separate course syllabus was verified beyond the available handbook and assignment descriptions.

The recommendation is a validation-informed heuristic. It does not learn from reviewer feedback. Cross-encoder reranking is tied to Advanced. Only the release encoder is available. The manual model settings apply to evidence generation. Social chat uses the workspace model. Known issues include incomplete graph coverage, bounded attachment and model context, asynchronous cancellation of native work and limited ground truth. There is no independent persistent indexing service. Timings depend on load and caches. The application does not certify coverage.

Follow [the review runbook](REVIEW.md). The Lead queues showed 0 sealed on this check. Reviewers A and B must independently judge 120 benchmark, 30 gold and 12 coverage cases before adjudication. The remaining Lead queues cover 274 graph spans, 100 mentions, 10 transcriptions, 74 scans, 6 tables and 36 answer reviews. Existing answer review items refer to stored evaluation outputs. New mode answers need their own review before any human accuracy claim. Agreement, semantic relation quality, faithfulness and academic acceptance remain pending. See the [earlier project report](REPORT.md) for remaining course sign-off and latency work.
