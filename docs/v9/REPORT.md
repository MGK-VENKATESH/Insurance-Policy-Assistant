# PolicyLens V9.0 · Step 13 development report

1 January 2027 · [Candidate manifest](manifest.json) · [Design decision](ADR.md) · [Run guide](README.md)

The corrective workflow and local diagnostics are implemented. Formal acceptance is pending. No result here measures a statistically significant hallucination reduction. The 60 protected questions and human labels stayed outside the development runs.

## Verification

The complete suite passed 215 tests in 132.93 seconds with five SWIG deprecation warnings. An earlier run found a regression when generation was unavailable. The final implementation preserves the insufficient status and still displays verified quotations. The Chrome smoke test verified the dashboard at 1440 and 390 pixels, including streaming chat, linked-clause details, empty live traffic, synthetic data, mobile table fit and the three monitor views. The test graph, model service and preview ran temporarily in the development environment. The candidate model fingerprints matched V8.2.

## Open development evidence

The [220-case replay](development.json) uses quotation mode and the original V8.1 draft references. The earlier column comes from the archived V8.1 predictions. The V8.2 probe and regression comparisons below use separate workloads.

| Measure | Earlier | V9 |
| --- | --- | --- |
| Expected action | 140/220 | 174/220 |
| Answers / abstentions / refusals | 111 / 98 / 11 | 145 / 64 / 11 |
| False abstentions | 79/190 | 45/190 |
| All draft sources present | 91/190 | 128/190 |
| Valid source links among answers | 111/111 | 145/145 |
| Definition actions | 6/40 | 40/40 |
| Fact actions | 21/50 | 21/50 |
| Routed / visual / control actions | 50/50, 34/50, 29/30 | 50/50, 34/50, 29/30 |
| Page Recall@5 / exact cells | 41/50, 23/44 | 41/50, 23/44 |

The 34 action gains all came from exact lookups. No previously matching action became a mismatch. Only six answers were recovered after an initially weak grade. Earlier action gains include changes to first-pass grading. A structurally valid citation can still be incomplete or irrelevant.

The workflow used zero, one, two and three rounds on 30, 145, 40 and 5 questions respectively. Of 220 decisions, 145 had sufficient evidence, 46 stopped at a guard, 24 made no progress and five had weak evidence. The integrity check linked 476 citation records to returned source IDs and pages. All 101 coverage-flagged turns that entered retrieval recorded a search. Complete mention of applicable exclusions and human faithfulness remain unknown.

## Independent checks

- [30 PR cases](regression.json) passed 29/30 on both releases. NDCG@10 was 0.8462 on the same 18 ranked cases. T13-08 cites the title on page 1 and a repeated UIN on page 17. The draft expects pages 1 and 5. Retain the mismatch until the source rule is adjudicated.
- [Separate V7 visual set](visual.json) returned 36/40 page hits, 30/32 exact cells and 37/40 successes under the existing rubric. The 40 captures reported 4,480 image tokens. Keep this set separate from the 50 visual development questions.
- [170-case control](comparison.json) improved from 134 to 140 expected actions. See the [ADR](ADR.md) for the ranking and latency costs. Single-pass, V8.2 and full correction are separate comparisons.

## Operational probes and remaining failures

The [60 probes](probes.json) improved from 33 to 43 passes. All 26 required exclusion searches ran, 17 of 18 labelled pages matched and the workflow recorded 52 citation checks. No probe raised an application error. These checks do not validate numeric correctness or individual claim eligibility. The probe pass rate remains below the operational 85% threshold.

| Synthetic trace aliases | Outcome | Owner and remaining work |
| --- | --- | --- |
| PL82-03, 04, 06, 08 | Four fact abstentions | Retrieval engineer to inspect clause and synonym matching |
| PL82-11 through 20 | 10/10 definition checks, previously 1/10 | Retrieval engineer to review ambiguous synonyms on unseen editions |
| PL82-21, 27 | Two visual abstentions | Visual engineer to inspect location and column selection |
| PL82-31 through 38 | 8/8 SQL checks | Agentic engineer to profile repeated calculations |
| PL82-39, 40 | One duration recovered, one ambiguous grace period | Agentic engineer to request missing frequency and renewal details |
| PL82-41 through 50 | Ten direct coverage abstentions | Reviewers to adjudicate the expected action against schedule requirements. Keep the guard active |
| PL82-51 through 60 | 10/10 controls | Retain negative controls |

Resolve aliases locally through the [probe registry](../../eval/v82/probes.py) and the synthetic events in the development spool. Public trace links remain deferred. The [historical catalogue](../failures.csv) preserves the original 12 frequencies and chart keys. The FP ranges indicate the retrieval or assembly family. Exact subcodes and verification commits remain unassigned where the original records do not establish them. No new closure or reviewer decision is implied.

## Latency, resources and privacy

The [comparison](comparison.json) reports p50, p95 and p99 by initial route for the same public ASGI inputs in separate runs. Retrieval is per tool attempt. End-to-end includes grading, checks and response handling. Each batch reuses a visual worker. Numbers below are milliseconds at serial load.

| Measurement | V8.2 p50 / p95 / p99 | V9 p50 / p95 / p99 |
| --- | --- | --- |
| Retrieval attempt | 21.96 / 2350.28 / 5274.78 | 19.32 / 2117.75 / 3360.01 |
| Whole request | 45.69 / 2488.66 / 5628.40 | 42.21 / 2239.62 / 3437.08 |
| Visual request | 2177.65 / 5716.98 / 5944.77 | 1648.21 / 3590.06 / 3983.45 |

V9 missed both p99 targets. The [14 serial HTTP pairs](http.json) used a fresh vision worker per request. All traced and untraced decisions, messages, rankings and primary IDs agreed. Traced p99 was 6448.54 ms versus 8931.94 ms untraced. The single visual pair and run order dominate the tail. Median paired tracing delta was −0.56 ms. These measurements cannot establish a speedup from tracing or isolate worker startup cost.

Each probe batch reported 1,024 image tokens across eight requests. Text token counts were unavailable. External API charges were zero. Local compute cost was not measured. The integrity check verified 14 redacted HTTP records and the separate allowlist of 60 public synthetic inputs. No external collector was used for this run.

## Pending acceptance

Follow the [blinded protocol](PROTOCOL.md) only after explicit approval. The primary McNemar comparison, paired confidence interval, reviewed false abstentions, generation faithfulness, applicable-exclusion recall, Lead adjudication, independent visual review and trace publication are pending. Deployment and Step 14 work remain separate.
