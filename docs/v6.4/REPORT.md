# PolicyLens V6.4 · Retrieval and regression report

Scope covers T13 CO1–CO3 on the research Mac. Corpus snapshot `4cf379a7671f` contains 274 editions and 112,605 indexed units. The handbook work for Step 7 includes retrieval throughput, fusion tuning and evidence quality. Formal acceptance remains open.

## Phase 1 · Reproduce the original search

The [load report](load.json) compares the V6.3 search path with V6.4 on fresh loopback servers. Locust ran three clients together at five requests per second. Elapsed client time includes HTTP, queueing and response handling. The first call for each method is separate. Times are nearest-rank percentiles in milliseconds.

| Version and workload | n | req/s | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|
| V6.3 hybrid misses | 175 | 5.023 | 40.354 | 181.897 | 320.635 |
| V6.4 hybrid misses | 175 | 5.025 | 24.198 | 67.218 | 92.152 |
| V6.4 hybrid repeats | 300 | 5.049 | 9.178 | 11.911 | 16.006 |
| V6.3 BGE misses | 36 | 3.461 | 768.070 | 1,477.442 | 1,523.940 |
| V6.4 BGE misses | 36 | 5.003 | 164.315 | 777.723 | 934.148 |
| V6.4 BGE repeats | 300 | 5.049 | 8.237 | 10.242 | 12.919 |

There were zero HTTP or result-check failures. SHA-256 comparisons matched all 175 hybrid and 36 BGE misses on ordered hit content and metadata, plus the full ordered restriction lists. Both startup results also matched. The 600 repeat results matched the corresponding misses. Timing and cache fields are intentionally excluded from those comparisons.

The hybrid p99 fell 71.26%. BGE p99 fell 38.70% and still exceeds 100 ms. The BGE p99 here equals the maximum of just 36 misses. The original workload has 176 unique edition/question combinations and only 33 distinct question texts. Models, query vectors and edition data can be reused. The first V6.4 hybrid and BGE HTTP calls took 2,755.508 and 2,563.070 ms respectively. These cold-start results and the BGE miss result remain outside the strict gate. The experiment excludes answer generation and cannot establish the end-to-end target.

A [second full run](load-repeat.json) used another fresh test process while the prepared dashboard was also running. It reproduced all 211 uncached response digests and all 600 repeats. Hybrid measured 24.648 / 62.207 / 99.497 ms (p50 / p95 / p99) at 5.026 requests/s. BGE measured 308.266 / 821.616 / 1,071.727 ms at 4.877 requests/s. Both tests used the same scheduled client count and rate. A laptop with other applications open can experience substantial variance. The dashboard shows the first full run.

A [separate depth comparison](ADR-005.md#concurrent-depth-check) measured 629.038 ms p99 with three BGE candidates versus 1,102.329 ms with ten. The median was slightly higher at depth three, and 34 of 36 response digests changed. The endpoint preserves ten candidates by default when reranking is requested.

## Phase 2 · Prepare and verify retrieval

BM25 contributions are prepared once per release and ID. Sidecars use the same normalized tokens, IDF, floating-point order and repeated terms as rank-bm25. Verification compared 822 score vectors in 274 editions exactly. Separate CPU scheduling keeps a hybrid search from waiting for unrelated generation jobs. A duplicate search can reuse one result, and every request still checks permissions, filters and edition scope. BGE now scores ten candidates in one pass. [Fusion and depth](ADR-005.md) and [vector storage](ADR-006.md) record the choices.

## Phase 3 · Development replay

Two independent Python processes reproduced all five sets of rankings on 24 answerable cases. All 120 rankings matched the previous stored development results. The other six questions exercised routing, with all six expected safety actions. No reviewer records were used to tune or score retrieval.

| Method | NDCG@10 | MRR@10 | Direct recall@5 | Direct recall@10 |
|---|---:|---:|---:|---:|
| Fixed baseline | 0.5724 | 0.6129 | 0.8125 | 0.8750 |
| Overlap | 0.5451 | 0.5866 | 0.7083 | 0.8750 |
| Structural dense | 0.5137 | 0.4792 | 0.7292 | 0.8542 |
| Hybrid | 0.8077 | 0.8530 | 0.9167 | 1.0000 |
| BGE | 0.8579 | 0.9236 | 0.9583 | 1.0000 |

These are [provisional results](draft-scores.json). The same 12 product families anchor 4,000 paired bootstrap resamples and two-sided Wilcoxon tests of family means. Against fixed windows, exploratory p-values for hybrid are 0.027344 for NDCG and 0.058594 for MRR. For BGE they are 0.003906 and 0.007812. There is no adjustment for multiple comparisons. Direct recall at ten is bounded by the provisional labels. It cannot establish coverage of every real exclusion. Visual items receive page-level credit.

The [failure catalogue](FAILURES-draft.csv) shows three BGE results without direct evidence at rank one and one outside the top five. Modes without eligible labels remain untested. The six routing cases have no answered output to grade. The earlier [review protocol](../v6.3/REVIEW.md) still applies.

## Phase 4 · Distinct-edition stress test

To test reuse of query embeddings, generate one synthetic exclusion and waiting-period question per unique nonempty UIN. Select one edition for each identifier, shuffle with seed 64, and separate the first request. Every subsequent request changes the edition and query text. This is a timing and response-equivalence test. No relevance judgments are inferred from these questions.

| Hybrid loading mode | First HTTP ms | n after startup | req/s | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| On demand | 2,855.853 | 238 | 5.016 | 64.765 | 183.823 | 319.548 |
| Prepare verified clauses and restrictions | 22.626 | 238 | 5.018 | 42.545 | 62.816 | 213.332 |
| Also prepare structural indexes | 22.442 | 238 | 5.018 | 39.963 | 53.364 | 63.217 |

The [on-demand and fully prepared results](editions.json) matched on all 239 response digests. The prepared path moves work before accepting requests. It took 5.943 seconds for model and library initialization with a recorded process peak of 928.3 MiB, before BGE, generation or the graph. This excludes the separate sidecar preparation and verification command. The full ready process caches all structural indexes, verified spans, duration rules and restriction terms. No user question, evaluation question or ranking is precomputed. Run one worker and use the on-demand entry point if memory is tight.

## Reproduce on the existing research Mac

From the project directory, use the pinned local models, Python environment, evaluation tools and verified snapshot. Run one heavy job at a time. The benchmark script starts its own loopback service, prints a new private path and stops that service on exit.

```bash
export HF_HUB_OFFLINE=1
.venv/bin/python -B -m retrieval.postings
bash ops/v64_load.sh
bash ops/v64_depth.sh
POLICY_LOAD_WIDE=1 bash ops/v64_load.sh
POLICY_READY=1 POLICY_LOAD_WIDE=1 bash ops/v64_load.sh
.venv/bin/python -B -m eval.v64_validation .runtime/v64/new-validation.json
bash ops/v64_replay.sh
```

Compare the recorded full run and the two distinct-edition runs with the following commands. These local raw logs are private. Use newly printed directories for subsequent experiments. The original V6.3 comparison used the same load client with fingerprinting and skipped repeats. It ran before the retrieval code changed. A fresh baseline requires the original implementation.

```bash
.venv/bin/python -B -m eval.v64_load .runtime/v64/load.LxQwpaVt/load.json .runtime/v64/load.GZ6NY0a7/load.json --output .runtime/v64/compare.json
.venv/bin/python -B -m eval.v64_load .runtime/v64/load.e9tzGjDl/load.json .runtime/v64/load.83Vt0i2y/load.json --output .runtime/v64/wide-compare.json
```

In the application, open **Research & Experiments → Performance Analytics**. The current server mode comes from the running process. Numerical load results come from the recorded local runs and are shown only for the matching corpus. The service health route exposes the version and whether startup preparation completed. The default entry point loads on demand. To bypass prepared lexical lookups on the next process, set `POLICY_POSTINGS=0` and use `app:app`. This leaves all indexes and reviewer records in place.

The comparison and validation commands require a new output filename. Resume a partial replay by passing its printed `.runtime/v64/replay.*` directory to `bash ops/v64_replay.sh`. The replay checks the code fingerprint, previous ranks and question pack. It writes local aggregates, leaving the older report and the sealed review workspace alone.

## Limits and deferred work

The prepared hybrid test meets the retrieval threshold for that run. Cold start and uncached BGE still fail the strict gate. The answer-generation p99, independent retrieval improvement, complete exclusion coverage, claim support and final review sign-off remain unverified. Keep the [private evaluation gate](../v6.2/CI.md) intact. Resume Lead adjudication when available. Neither validation tuning nor a successful technical test closes the human evaluation.
