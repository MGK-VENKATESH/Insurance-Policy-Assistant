# V9.1 private release report

**Scope** · T13 Step 14 rehearsal on the development Mac. Only the open 220 evaluation cases, the existing 30 regression cases, 40 visual cases and public synthetic workloads were exercised. The prior release at 06a3e41 and human decisions remain separate. This report makes no claim of academic acceptance or public availability.

## Recovery, claims and restrictions

| Measure | Observed | Interpretation |
| --- | --- | --- |
| Draft regression | 29/30 with NDCG@10 0.8462 on 18 ranked cases | T13-08 still cites pages 1 and 17 against the draft pages 1 and 5. Adjudication remains open. |
| Open 220 | 145 answers, 64 abstentions, 11 refusals | Expected action on 174/220. All draft sources on 128/190. False abstention on 45/190. |
| Text NDCG@10 on the same 90 cases | First 0.8026, final 0.7831, retained 0.8239 | Each missing ranking scores zero. Five three-hop cases retained a text ranking and all five still abstained. |
| Source locations | All 145 answers had citations. All 1,079 records matched their source, edition, page, applicable row and column and rendered text range. | Zero failed location checks. The verifier reuses source lookup code. Entailment and fabricated claims require independent review. |
| Restriction searches | 128/128 flagged retrieval cases | [Exclusion counts](exclusions.json) also include flagged questions intercepted before retrieval. Of the combined 143, 96 answers need applicable-exclusion labels, 36 abstained and 11 refused. |
| Visual checks | 36/40 page hits, 30/32 exact cells in the V7 sample | Separately, the 50 visual development cases had 41/50 page hits and 23/44 exact cells. These sets must not be pooled. |

[Open results](development.json) · [Regression](regression.json) · [Repeated measures](repeat.json) · [Decisions](ADR.md)

The first 220-case replay identified ten implicit coverage questions without a search. The expanded rule accounts for the additional life policy terms. It leaves action accuracy unchanged. The quote renderer lists all deduplicated topical restriction candidates. In the final replay 72 answers had over three candidate restrictions and the longest included 46. These are possible restrictions, not confirmed applicable exclusions. Review readability and unsupported omissions before release.

The initial regression p99 was 5,693.38 ms. Independent repeated predictions returned 5,379.34 ms and 5,090.11 ms with the same mismatch and zero NDCG spread. A cold worker and the load client measure different tasks. See [repeat.json](repeat.json) for the raw values.

## Operational checks

The [60 synthetic dashboard probes](probes.json) passed 43/60. The 17 misses comprise four factual abstentions, two visual misses, one ambiguous grace-period calculation and ten direct coverage questions. The ten keep the coverage guard active. The per-tool retrieval p99 was 3,278.82 ms. Whole-request p99 was 3,405.30 ms. Both miss the stated latency goals. Eight reported vision calls used 1,024 image tokens. Missing token fields remain unmeasured. No paid calls were made.

[Role checks](security.json) cover 20 attempts to cross editions after valid warmups and nine blocked paths. The gateway served only three private study editions, excluded document downloads and returned verified quotation or calculation outputs. The [trace inventory](traces.json) covers the latest record for 60 distinct synthetic examples. No real user traces were published.

## Gateway measurements

The [final workload](load.json) used Locust 2.48.0, three clients and a proposed five requests per second on the 8 GB Apple Silicon Mac. Nginx ran in the isolated Linux VM. The Mac ran separate reader and research workers and the visual models. We measured complete JSON responses with tools and citation checks enabled. The gateway does not expose streaming. Desktop streaming was tested separately. The earlier [pilot](load-pilot.json) used a much smaller mixed sample.

Warmup used one retrieval, one text answer, one SQL answer, one visual answer and ten text questions. The first requests took 2,939 ms for retrieval, 2,022 ms for a text answer, 229 ms for SQL and 8,128 ms for the visual answer. Each is a single first-use observation.

| Repeated traffic | Requests | Seconds | Actual requests/s | p50 ms | p95 ms | p99 ms | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Text retrieval | 100 | 19.85 | 5.04 | 25.36 | 29.59 | 31.22 | 0 |
| Text answers | 100 | 19.86 | 5.04 | 33.57 | 57.90 | 58.96 | 0 |
| Mixed answers | 104 | 22.25 | 4.68 | 35.24 | 1,575.19 | 2,050.89 | 0 |

Text passed the warm targets in this narrow scenario. Mixed traffic missed both the proposed rate and two-second goal. Of the 104 mixed requests, 88 used text with eight expected abstentions, eight used SQL and eight used visual retrieval. The visual subset peaked at 3,235 ms, SQL at 343 ms and text p99 reached 2,051 ms when it shared the role queue with other work. An 8-sample p99 is the maximum. Observe per-role queue delays and isolate visual capacity before a production claim. The goal should also be tested on unseen prompts, a larger cleared inventory, longer runs and deployment hardware. A sustained live SLA remains unverified.

The verification harness checks role, citation presence, expected actions and table positions. Repeated prompts exercise warm caches. These timings exclude generation by an external provider. The gateway uses quotation mode and reports no text-generation tokens. The operational probes provide separate vision-token accounting.

## Remaining gates

The [operator guide](README.md) includes startup, verification and rollback. The [comparison manifest](comparison.json) fixes 160 original IDs and the [offline protocol](PROTOCOL.md) covers blinding, failures, cost and significance. Actual external inference, judgments and any claim of superiority await authorization. The protected 60 remain separate. See the [week 12 checklist](../sync/week-12.md) for independent review, security approval and publication.

## Verification record

- All 233 tests passed in 87.75 seconds using the development test graph and a temporary offline Ollama process. Five SWIG deprecation warnings remain. The earlier CI status-name mismatch was fixed while preserving the existing private-30 context and requiring a V9.1 SHA match.
- The 29 focused tests and Chrome checks passed, including mobile layout, synthetic traffic, streamed citation details and the archived T13-08 discrepancy. Python reported one semaphore cleanup warning when the disposable Chrome preview server exited.
- Public aggregate validation, V5 and V6 portable gates, the V6.5 scorecard, shell syntax, JavaScript syntax and the private [manifest](manifest.json) checks passed. No private status was posted. The working tree still requires a reviewed commit for SHA-bound CI attestation.
- Temporary services were stopped. No human labels were entered, no protected Step 13 questions were evaluated and no deployment was published.
