# PolicyLens V9.2 · Private engineering checkpoint

**Decision** · Keep the candidate local. Repeated mixed traffic passed the performance targets. Cold visual inference and the broader probes still missed them. All retrieval judgments below are provisional. No reviewer or provider decision is implied.

**Scope** · T13 development snapshot `4cf379a7671f`, based on V9.1 `0869311`. The [manifest](manifest.json) records the model, code, question set and result identities. Use the [operator guide](README.md) for reproduction, the [decision record](ADR.md) for architecture and rollback considerations and the [protocol](PROTOCOL.md) for the future blinded study.

## Phases 1 and 2 · Serving and latency

The [archived V9.1 run](../v9.1/load.json) reported 2,050.89 ms mixed p99 at 4.68 requests/s. In the [fresh V9.1 rerun](baseline.json), the visual route reached 3,959.25 ms p99 and hybrid requests in the same queue reached 2,775.96 ms. A slow visual call could hold up text. V9.2 separates initial text and image queues within each authorized role and reuses bounded page rankings and transcriptions. Citation checks still run. The experiment changes both scheduling and caching, so it cannot isolate their individual effects.

| Workload | Requests | V9.1 rerun p99 ms | V9.2 p99 ms | V9.2 requests/s |
| --- | ---: | ---: | ---: | ---: |
| Warm retrieval | 100 | 33.29 | 30.89 | 5.04 |
| Warm text | 100 | 60.26 | 67.68 | 5.04 |
| Warm mixed | 104 | 2,775.96 | 367.38 | 5.04 |

Both mixed runs returned 96 answers and eight abstentions without errors. The fresh V9.1 run sustained 4.69 requests/s. Warm text and mixed SQL p99 increased. All eight V9.2 mixed visual requests reused cached features. The first visual request took 8,097.70 ms. [Per-route measurements](load.json) cover request through final byte, including the local Docker gateway. These are local quotation-mode results.

[Three five-minute trials](trials.json) each completed 1,500 requests at 5/s, with 1,385 answers, 115 abstentions, zero errors and zero late requests. Their p99 values were 255.29, 237.11 and 236.90 ms. Page and image cache hits were 113/115, 115/115 and 115/115. The [more varied 60 probes](probes.json) measured 3,294.65 ms overall p99 and 3,292.36 ms retrieval p99 including visual work. These miss the respective 2,000 and 100 ms limits. A fresh-query workload and live deployment remain unverified.

## Phases 3 through 5 · Retrieval, visual evidence and exclusions

| Fixed development check | V9.1 | V9.2 |
| --- | ---: | ---: |
| Expected action | 174/220 | 186/220 |
| All required draft sources | 128/190 | 146/190 |
| False abstentions | 45/190 | 33/190 |
| Operational probes | 43/60 | 49/60 |
| Draft regressions | 29/30 | 29/30 |
| Open visual pages at five | 41/50 | 47/50 |
| Open exact cells | 23/44 | 39/44 |
| Original visual pages at five | 36/40 | 36/40 |
| Original exact cells | 30/32 | 30/32 |

The [220-case replay](development.json) yielded 157 answers, 52 abstentions and 11 refusals. The [paired changes](changes.json) show no losses on the listed checks. On 90 text questions, initial, last-attempt and retained NDCG@10 were 0.8026, 0.7981 and 0.8246. Among five loan switches, two had a unique principal limit. Three still needed additional annuity or interest conditions. The [regression](regression.json) held NDCG@10 at 0.8462 on 18 ranked cases. Both [repeats](repeat.json) preserved the scores and T13-08 mismatch. p99 varied from 6,871.25 to 8,436.53 ms. Run the clean-commit check separately and retain its result under the exact commit ID.

The original 40-question [paired visual study](visual.json) checked literal answers on the reference page. Text found 6/40 and Automatic found 37/40. For tables the counts were 4/32 and 31/32, with a paired bootstrap 95% difference interval of 0.719 to 0.969. Exact cell coordinates use a stricter test. Automatic used 4,480 reported image tokens and had 2,733.4 ms p99 against 1,364.25 ms for text. Paid API cost was zero. Four fields, two paragraphs, one scan, one photograph and no verified charts give little evidence about other layouts. The [30 new proposals](candidates.json) have zero verified labels. No corpus rebuild was needed.

The source-image check for edition `46915f85ad9db8` identified the combined daily room and intensive-care row on page 8 and the six-month short-period rate on page 17. Keep the overall cap and no-claim condition with the corresponding wording. Ambiguous subcolumns still require a plan or schedule. An exact SQL match can cite its source even when the reader cannot confirm the transcription.

All 1,122 citation locations matched. All 128 flagged retrieval turns ran a restriction search. Duplicate text under the same clause is grouped with its source IDs preserved. Of 143 coverage questions, 26 abstained, 11 refused and [106 need independent review](exclusions.json). Search and location checks cannot establish complete exclusion mention or claim support.

## Phases 6 and 7 · Scope and evaluation

The [restricted gateway checks](security.json) denied 20 cross-role requests and blocked three canaries. The matrix covered nine protected paths and both roles, with zero foreign payloads observed. Research can screen two permitted editions for day-one maternity wording. Reader cannot run that operation. No production credentials, public ingress or secondary provider were provisioned.

The [tagged comparison](retrieval.json) used 129 provisional queries across 14 families. One further query lacked a direct judgment. At depth ten the tagged baseline and candidate respectively scored 0.5527 and 0.7865 NDCG, 0.5608 and 0.8302 direct MRR, 0.7248 and 0.9690 Recall@5, and 0.9109 and 0.9690 Recall@10. The family interval for the last difference includes zero. The separate [routing and grader checks](controls.json) scored 40/40 and 36/40.

The [review inventory](review.json) holds 33 audit cases, 157 claim packets and 50 calibration cases with no new human labels. Judged metrics remain locked. The [local trace inventory](traces.json) has 60 distinct synthetic probes and zero published traces. Missing token and model fields remain explicit. The protected 60-case study stays sealed. The [160 external pairs](comparison.json) await rights, model and budget approval, including 19 ERGO prompts. No external inference was run.

## Phase 8 · Failure catalogue and handoff

| # | Finding | Handling or next check |
| ---: | --- | --- |
| 1 | Four definition probes missed anchors | Select a unique edition definition. All four recovered. |
| 2 | Principal limits triggered visual retries | Two unique quotes recovered. |
| 3 | Three annuity constraints remain ambiguous | Retain evidence and abstain. |
| 4 | PL82-21 combined daily limits | Read the combined row and header. |
| 5 | PL82-27 short-period schedule | Match elapsed risk and premium axes. |
| 6 | Four multi-level header misses | Require the correct plan subcolumn. |
| 7 | One repeated heading miss | Withhold the ambiguous amount. |
| 8 | PL82-40 missing time inputs | Ask for frequency and elapsed days. |
| 9 | PL82-41–50 request claim decisions | Preserve safeguards and count all ten misses. |
| 10 | T13-08 returned pages 1 and 17 against draft 1 and 5 | Leave unchanged for the Lead. |
| 11 | Duplicated exclusions obscure exceptions | Group by clause and keep source links. |
| 12 | A missing endorsement can change the answer | Ask for the missing document or abstain. |
| 13 | Four grader disagreements | Preserve thresholds for independent review. |
| 14 | Visual work delayed text | Separate queues and measure timing per route. |
| 15 | First image request exceeds target | Report startup separately and test warming later. |
| 16 | Diverse probes exceed both targets | Keep slow cases in the workload. |
| 17 | Photo miss and missing charts | Obtain cleared examples before generalizing. |
| 18 | Visual reader unavailable | Verify the source independently or abstain. |
| 19 | Comparison table overflow on phones | Stack wide rows with labels and test each table at 390 px. |

**Weekly engineering handoff** · The retrieval owner should prioritize the five unresolved cells and uncached requests. The agentic owner should inspect the four grading disagreements and the 106 coverage packets after review resumes. Both should check the private gate, branch protection, validator identity and mapping of T13 to `MGK-VENKATESH/Insurance-Policy-Assistant`. Owner confirmation, peer sign-off and remote settings remain unverified.

**Four-minute rehearsal** · Spend the first minute in Evaluation & Quality comparing the two fixed visual sets. Use the second minute to open the page 8 daily-limit example and inspect the region and conditions. In minute three ask about an overdue premium without the payment frequency and show the clarification. Finish by showing the caught T13-08 mismatch and the cold-start timing. Leave review forms and protected questions closed.

## Verification before the commit

The full integration suite passed 251 tests with five SWIG deprecation warnings. The Playwright check passed the three monitoring views, empty live traffic, synthetic traces, chat evidence and desktop and mobile layouts. The private manifest, portable scorecard, V6.5 report, shell syntax, JavaScript syntax and whitespace checks passed. The clean-commit result is stored separately under `.runtime/v92/ci/<commit>/` to avoid changing the revision it describes. Only a matching successful status file can support a subsequent maintainer attestation.
