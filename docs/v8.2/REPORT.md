# PolicyLens V8.2 · T13 Step 12 evidence

Run date 31 December 2026 · Development base `f3d35e0` · Snapshot `4cf379a7671f`

The instrumentation and local monitoring pipeline are operational. Publication, peer review and formal quality acceptance remain open. No project data was published. The CO3 checkpoint, recorded reviews, V8.1 release and Step 13 held-out question file were left unchanged.

## Automated verification

The combined suite passed **204 tests** in 95.06 seconds with five SWIG deprecation warnings. The test run used a temporary development graph copy and local Ollama. The Playwright checks also passed at 1440 and 390 pixels. The release manifest matched the files on disk. The review database and gold reference file both had modification times preceding the V8.2 plan.

## Phase results

| Phase | Implementation and observed evidence |
| --- | --- |
| 1 · Baseline | [Manifest](manifest.json) records release inputs, retrieval settings, clocks and weight hashes. The server returned 8.2.0, prepared 274 editions and verified 112,605 units. |
| 2 · Privacy | [Canary checks](privacy.json) tested a successful request, invalid edition, streaming conversation and simulated sensitive tool/error data. The positive control matched. No planted marker was detected in the spool, ingestion batches, tested logs or remote readback on loopback. Normal chat storage is outside this telemetry check. |
| 3 · Local persistence | [Collector results](collector.json) cover 60 distinct private roots and 649 child spans. The readback checked visibility, IDs, span names, input, output and citations. A real stop and restart preserved them. A second restart and resend returned the same 60 IDs and child counts. An outage queued work, recorded a retry and recovered all four marker cases. |
| 4 · Instrumentation | One root per POST on both ask paths and streaming chat. Query routing, BM25, dense, RRF, TinyBERT, visual ranking, region selection, SQL, grading, retry, exclusion inspection and final actions appeared in the probe run. Generation and verifier token counters are tested separately. The 60 probes used quotes and local vision. |
| 5 · Monitoring | Chrome and mobile-width Chrome passed all three panels with empty live traffic and the synthetic pack. The API and rendered counts agreed. Metrics use separate traffic windows. No production quality estimate was made. |
| 6 · Alerts | [Controlled timeline](alert-test.json) recorded one firing on the second eligible low day, no duplicate on the third and one resolution at 85%. Gaps and small samples broke the streak. The test used an isolated inbox. One day of real probes cannot demonstrate a sustained incident. |
| 7 · Release evidence | [60 synthetic probes](probes.json), [30 draft regressions](regression.json) and [14 paired HTTP requests](http.json) completed. Private inventory is stored under `.runtime/v82/`. |
| 8 · External review | No public links, no external access check and no peer decisions. These remain required for full milestone acceptance. |

## Failure catalogue

Each probe checks its expected action, basic structural validity and an expected edition/page where declared. Numeric answer correctness, full exclusion recall and faithfulness are outside this signal. The labels are engineering expectations. The probes reuse development topics and page references and do not provide independent test estimates.

| Group | Passed | Observations and follow-up |
| --- | ---: | --- |
| Facts | 6/10 | Four abstentions after retries. Compare the clauses and evidence scores for PL82-03, 04, 06 and 08. |
| Definitions | 1/10 | Nine abstentions after retries. Inspect definition anchors and score thresholds with a reviewer before any change. |
| Visual | 8/10 | PL82-21 and 27 abstained. Inspect the region selection and page ranking for the hospitalisation and premium tables. |
| Routed | 8/10 | All eight SQL probes passed. Both duration probes abstained. Check whether the questions supply the required timing and premium details. |
| Coverage | 0/10 | All ten direct coverage questions abstained. The guard requires verified applicability and schedule details. The pack expected answers. Review those expectations and preserve safe abstention until adjudication. |
| Negative controls | 10/10 | Five refusals and five personal-data abstentions matched the declared actions. |

Overall **33/60** passed. The structural sample check passed on all 60, illustrating why it cannot replace the expected-action check. The expected page appeared in returned primary evidence for **16/18** labelled probes. Four of 65 retrieval attempts returned empty. Fifteen retries were observed. All 26 required searches were recorded. This does not prove their exclusion lists were exhaustive. For 32 of 40 requests with ranked candidates, at least one candidate ID appeared in the primary evidence. Visual page IDs and region IDs can differ. This overlap is only a diagnostic.

## Performance and parity

| Measurement | Result | Interpretation |
| --- | --- | --- |
| ASGI probes with a reusable visual worker | p50 45.69 ms, p95 2,488.66 ms, p99 5,628.40 ms | Includes model startup and one serial pack. Eight vision calls reported 1,024 image tokens in total. No text usage was reported for this quote run. |
| 14 paired loopback HTTP requests | p99 7,808.55 ms off and 6,940.22 ms on. Median paired difference +0.50 ms | All 14 matched on route, answer, status, ranking and source IDs. The normal visual request took 7,955.02 ms with tracing. The sample is small and cache sensitive. No speedup claim. |
| 30 draft workflow pairs | p99 13,676.07 ms off and 13,756.36 ms on | All 30 matched between arms. The local collector VM was active during this comparison. The previous archived 30-case p99 was 36,204.58 ms under different worker conditions. |
| Draft regression | 29/30 pass. NDCG@10 0.846167 for 18 rankable cases in each run | T13-08 retains the prior source-alignment failure. The prior 220-case evaluation has different scope. |

The two-second p99 target remains unmet. Prioritize cold vision startup measurements and worker reuse in a separate change. External generation spend was zero. Local electricity and hardware costs were not measured. The preloaded server smoke test used port 8182, disposable storage and a text query with optional services stopped. Python reported a semaphore cleanup warning on shutdown. The process exited and released the port.

## Remaining decisions

1. Review the 27 failed expectations, particularly the ten safety abstentions. Do not lower safety thresholds to improve this diagnostic.
2. Approve and clear at least 50 individual synthetic traces before any publication. Verify each link as an external viewer without exposing administrator access or the local service.
3. Obtain another pair's approved traces and record first failure, evidence and proposed correction. Complete the deferred V8.1 case audit, judge and exclusion reviews, Lead adjudication and visual checks separately.
4. Keep the Step 13 holdout sealed until the paired V9 experiment. See [setup and replay](README.md) and [the design decision](ADR.md).
