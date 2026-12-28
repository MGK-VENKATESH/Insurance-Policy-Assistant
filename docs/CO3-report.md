# PolicyLens V2 | CO3 implementation report

T13 · 26AD52A1E · Local academic evaluation · Release `4cf379a7671f`

**Decision.** Use policy-scoped Hybrid by default, offer BGE for deliberate review and keep GraphRAG in the laboratory. Never confirm a claim or infer that no exclusion exists from an empty search. The user must check the full wording and schedule.

## Corpus reconciliation

| Measure | Previous | Current |
|---|---:|---:|
| Insurers represented | 2 | 4 |
| Insurer sectors | 2 | 3 |
| Product category labels using current rules | 16 | 26 |
| Active documents | 253 | 274 |
| Previous files retained | 253 | 249 |
| Newly admitted documents in this upgrade | 0 | 25 |
| Previous files superseded | 0 | 4 |
| New candidates excluded or quarantined | 0 | 3 |
| Policy wording editions | 229 | 248 |
| Riders | 24 | 26 |
| PDF pages | 5,311 | 5,822 |
| Indexed spans | 103,863 | 112,605 |
| Spans in wordings alone | 101,126 | 109,426 |
| Draft evaluation cases | 996 | 1,860 |
| Neo4j nodes / relationships | 326 / 482 | 13,988 / 14,576 |
| Executed notebooks | 6 | 6 |
| Automated tests passed | 14 | 24 |
| Dashboard views exercised | 12 | 12 |

The earlier graph covered a ten-document laboratory. The current graph uses all 274 editions, a revised schema and deterministic mention rules. Counts measure scope. They do not establish extraction quality. The older pilot is isolated by snapshot. The previous historical laboratory and the earlier 253-document service release remain recoverable.

| Issuer | Wordings | Riders | Pages | Indexed spans | Draft cases |
|---|---:|---:|---:|---:|---:|
| Life Insurance Corporation of India | 153 | 14 | 2,972 | 60,436 | 1,173 |
| The New India Assurance Company Limited | 72 | 10 | 2,257 | 41,944 | 585 |
| HDFC ERGO General Insurance Company Limited | 22 | 2 | 540 | 9,260 | 88 |
| Star Health and Allied Insurance Company Limited | 1 | 0 | 53 | 965 | 14 |

The two original issuers still supply 249 of 274 documents. Registry membership does not establish permission or active coverage. The broad expansion targets remain open. Neither scores nor coverage should be generalized to the Indian insurance market. See [data and sources](DATA.md) and [counts by category](upgrade/distribution.json).

## Experimental protocol

The master index and all six notebooks share the active release. Seed 13, up to two validation and four test editions per insurer, favoring multiple clauses and distinct categories, gave 6 LIC, 6 New India, 6 HDFC ERGO and 1 Star. Star was held out. Grouping uses issuer plus the UIN stem or normalized name. Missing identifiers, repeated templates and near-duplicate revisions can weaken independence. The larger collection has 130 development, 498 validation and 1,232 test cases. The laboratory has 45 validation and 135 test cases, including 132 answerable test cases and three guards. All arms see identical questions and automatic relevance grades.

NDCG discounts graded evidence gains by log rank. MRR uses the first grade-three hit. A hit on any part of a source interval credits retrieval once. The generator quotes at most three intact retrieved spans from the top five chunks. Complete means every expected ID was quoted. Citation match checks literal inclusion. These are automatic proxies. Neither entails correct interpretation, applicability or exhaustive exclusions.

| Architecture | Original NDCG / MRR @10 | Current NDCG / MRR @10 | Complete | Exclusion recall | Multi-hop complete | Median ms |
|---|---|---|---:|---:|---:|---:|
| Naive fixed | .512 / .512 | .513 / .539 | 36.4% | 3.7% | 0% | 12.5 |
| Hybrid | .582 / .628 | .531 / .502 | 59.8% | 44.4% | 5.6% | 17.5 |
| Hybrid + BGE | .635 / .714 | .604 / .643 | 69.7% | 44.4% | 22.2% | 317.3 |
| GraphRAG | .625 / .679 | .492 / .465 | 63.6% | 40.7% | 16.7% | 318.5 |

Only compare architectures **within** each benchmark. Changed editions and labels prevent a causal before-and-after interpretation. BGE gained 0.0724 NDCG over Hybrid (paired 2,000-resample 95% interval 0.0378 to 0.1076, Wilcoxon p=0.00026). Graph versus BGE won 4 cases and lost 59, delta −0.1113 (−0.1428 to −0.0779). Against Hybrid, graph won 35 and lost 61. Query-level intervals are exploratory because templates and policies recur. No multiple-testing correction. In 35 paired cross-insurer comparisons assembled from matching same-category questions, both arms were complete for 5 naive, 16 Hybrid, 19 BGE and 19 graph pairs. This measures evidence on each side separately.

### Laboratory findings

1. **Naive.** Missing primary text, missing exceptions and incomplete multi-hop answers occurred naturally. Forced insurer, policy and version substitutions and an unsupported quote demonstrate constructed failures. See [probes](../eval/v2/reports/probes.jsonl).
2. **Chunking.** Fixed 512 tokens gave 671 windows, 128-token overlap gave 888 and source structure gave 10,904 spans. Partial span incidences were 1,214 / 1,602 / 0. Dense context recall was .731 / .735 / .648. Complete answers were 36.4% / 38.6% / 58.3%. Structure preserves evidence for quotation. Overlap had slightly better context recall. Per-shard cost and storage are in [index.tsv](../eval/v2/index.tsv). Reused vectors make rebuild times unsuitable for cold-build comparison.
3. **Fusion.** Selected RRF k=20 and depth=20 on validation only. BM25 and dense scored .467 and .488 NDCG@10. Hybrid reached .531. Metadata filtering fixes the edition before search. Zero cross-policy hits in this setup does not test unrestricted issuer detection.
4. **BGE.** Reranking the first ten candidates increased evidence completeness but left exclusion recall unchanged. Its 192-token truncation and higher latency favor optional use. The top-five ablation reuses the top-ten timing.
5. **Graph.** A bounded, relation-specific sample produced 7,340 mentions across all documents. Text patterns indicate possible relations. Entity names are scoped to an edition. A term may occur without the asserted semantic relation. No inferred rider eligibility or speculative clause links. Manual precision, recall and F1 remain open.
6. **GraphRAG.** Promoting up to three graph matches before BGE candidates sometimes displaces better evidence. Mean traversal was 1.37 ms. Ranking quality and multi-hop coverage favor the simpler BGE option on these labels.

## Wider corpus and application

The full draft set covers 270 of 274 documents. On 1,206 answerable held-out cases, policy-filtered NDCG@10 / MRR@10 was .568 / .540 for BM25, .572 / .552 for dense and .639 / .609 for Hybrid. Both references appeared in the first five hits for 4.9% of 122 two-part questions with a single Hybrid query and 50.8% with split retrieval. These are per-edition searches. No unrestricted global search benchmark was run.

The HTTP run covered all 1,860 cases. Primary quotations included all references for 835 of 1,206 answerable test cases (69.2%, previously 78.3% on 618 different cases). Two-part completeness was 73.0%, previously 68.2%. The service returned 1,025 partial responses and 181 abstentions for the answerable test set. All 39 negative checks across splits passed. Of 122 held-out cases with expected restrictions, 120 had every expected ID among exclusion candidates and 112 among primary quotes. Waiting-only labels can appear in a separate facet. Full facet lists include irrelevant candidates. Literal quotation match was 100% for cited lab responses. Human correctness remains unknown.

## Performance and validation

Apple M3, macOS arm64, local MiniLM, three HTTP workers on the client, one warmup, repeated templates and 5 requests per second offered. The local server serializes retrieval. Workloads differ and local background activity can affect timing. Throughput is capped by the offered rate.

| HTTP measure | Previously, 140 requests | Current, 180 requests |
|---|---:|---:|
| Throughput per second | 5.02 | 5.00 |
| Wall p50 / p95 / p99 ms | 25.6 / 47.0 / 57.4 | 37.3 / 69.6 / 101.0 |
| Peak sampled RSS MB | 499.6 | 457.6 |
| Process CPU, summed across cores | 615.6% | 438.0% |

Current search artifacts use 249.6 MB including JSONL, vector and sparse token files. Final structure-shard refresh totaled 2.23 seconds excluding PDF parsing, initial embedding, graph construction and validation outside each shard. BM25 scoring structures are materialized lazily. The lab composes cached stage timings. Use HTTP results for user-facing latency.

All 112,605 indexed source intervals and 7,340 graph mentions passed local text checks. The original backup checksum passed. [Pytest](upgrade/tests.txt) had one Starlette dependency deprecation warning. [Playwright](upgrade/browser-final.txt) exercised desktop views and mobile navigation. Docker, OCR recovery, registration certification, independent labeling and manuscript sign-off remain open.

### Evidence and next steps

[Summary](../eval/v2/reports/summary.csv) · [Paired statistics](../eval/v2/reports/diagnostics.json) · [Live checks](upgrade/checks.json) · [HTTP benchmark](../eval/v2/reports/load.json) · [Manual validation](upgrade/VALIDATION.md) · [Architecture](architecture.md).
