# PolicyLens V9.2 · Mixed traffic performance and evidence quality

**Proposed implementation plan only.** The handbook calls this project T13 and defines 14 steps. V9.2 is a development milestone for the remaining work across Steps 5–14. Keep the frozen CO3 submission and its services outside every step.

**Basis** · [T13 handbook on this Mac](file:///Users/mgkvenky/Documents/KLU-MTech/Trimester%202/RAG/RAGS_26AD52A1E_Projects_Handbook.html#T13), T13 §§2–9, common §2.4 and Appendices A.3–A.6. Start at [V9.1 commit 0869311](https://github.com/MGK-VENKATESH/Insurance-Policy-Assistant/commit/0869311525272ee70deea37b45151d1594f6c4f5), snapshot `4cf379a7671f`. The [charter](../charter.md) supplies the local five requests/s target. The handbook requires a stated load and strict p99 thresholds. It does not prescribe five requests/s.

## What to carry forward

Reuse the 248 wording editions, 26 riders, 112,605 indexed units, hybrid and visual indexes, SQL tables, bounded corrective graph, dashboard, local Langfuse stack and private study API. Keep room-rent questions in the assistant. Keep the existing comparison view, which the handbook treats as optional. No corpus rebuild or additional graph architecture is proposed.

| Evidence from V9.1 | Consequence for V9.2 |
| --- | --- |
| [Load test](../v9.1/load.json) recorded warm retrieval at 31.22 ms p99 and warm text answers at 58.96 ms p99. Mixed traffic reached 4.68 requests/s and 2,050.89 ms p99. Eight visual requests reached 3,235.31 ms p99. | Test the complete mixed path and actual throughput. A small repeated sample cannot establish live performance. |
| [Development replay](../v9.1/development.json) recorded 174/220 expected actions, 128/190 complete draft source matches and 45/190 false abstentions. | Track answer quality and refusals alongside speed. The action metric alone cannot establish correctness. |
| [Regression](../v9.1/regression.json) passed 29/30. [Operational probes](../v9.1/probes.json) passed 43/60. | Preserve T13-08 for adjudication. Separate missing evidence from appropriate safeguards. |
| [Coverage audit](../v9.1/exclusions.json) has 96 answers pending labels. All 128 flagged retrieval turns ran a check. [Citation checks](../v9.1/REPORT.md) located 1,079 records. | Search execution, source location, claim support and complete exclusion mention are four different measures. |
| [Staging policy](../../config/v91.json) allows three editions across two roles. [Serving code](../../agent/serve91.py) rejects aggregate results. | The trusted dashboard supports a broader library. The restricted API still needs a safe way to answer the handbook’s cross-policy example. |

## Engineering phases to complete before human validation

### 1. Freeze the comparison and instrument the slow path
**Both engineers · common §2.4 and Steps 6, 7, 12, 14**

- Verify the [V9.1 manifest](../v9.1/manifest.json) at the saved revision. Put new configurations, aggregate reports and private outputs in `config/v92.json`, `docs/v9.2/` and `.runtime/v92/`. Keep the original question IDs, labels, split membership and model fingerprints.
- Reproduce the original 100 retrieval, 100 text and 104 mixed requests. Record client scheduling delay, gateway overhead, role queue wait, search, reranking, page ranking, image reading, SQL, exclusion checks and verification separately. Measure through the final response byte.
- Preserve the original V9.1 result even if the new machine run differs. Record memory, cold starts, traffic mix, timeouts, route, action, page, cell and cost. Use redacted timing data.

**Exit evidence** · A reproducible baseline and latency breakdown. Identify the dominant stage before changing concurrency.

### 2. Reduce mixed-workload latency
**Retrieval engineer with agentic engineer · Steps 7, 8, 14**

- Test whether the single serial worker per role delays text behind visual requests. Compare a bounded text path with a separate visual queue. Retain per-role authorization, cache isolation, total deadlines and cancellation. Avoid duplicating large models on the 8 GB Mac.
- Warm the models and indexes needed for readiness. Test reuse of validated table coordinates within one request and bounded page-feature caching keyed by authorized scope, snapshot, edition, page digest and model version. Keep independent arithmetic and citation checks.
- Repeat the exact baseline mix, then run a longer set of varied questions with cache hits and misses reported separately. Proposed acceptance run is three five-minute trials with five scheduled requests/s. Track completed throughput, errors and late requests. Report first-use, per-route and overall p50/p95/p99 independently.

**Exit evidence** · At the stated load, retrieval p99 below 100 ms and complete response p99 below 2,000 ms. Report a miss if the service cannot sustain the offered rate. Keep slow questions in the sample. Compare actions and source accuracy to Phase 1 to detect speed gains caused by extra abstentions.

### 3. Repair factual retrieval and clarify ambiguous questions
**Both engineers · Steps 5–7, 10, 13**

- Inspect PL82-03, 04, 06 and 08 for surrender value, revival, maturity and loan wording. Determine whether parsing, ranking, anchor selection or grading fails before adding synonyms, heading matches or linked conditions.
- Replay the five hybrid-to-visual switches. Keep first, final and retained rankings distinct. Require actual table evidence before quoting a value. On the same 90 text cases V9.1 final NDCG@10 was 0.7831 and retained NDCG@10 was 0.8239.
- For PL82-40 ask for the relevant frequency and timing when the grace-period calculation is ambiguous. For PL82-41–50 explain the pertinent clauses or request missing schedule details. Preserve the ban on predicting claim approval.
- Recheck the router confusion matrix and grader thresholds on their separate 40-example development sets. Test paraphrases and wrong-edition controls. Keep the protected 60 cases sealed.

**Exit evidence** · Per-case changes, wins and losses for the 30 regression cases, 60 operational probes and 220 open questions. No new unsafe answers or silent expectation changes. T13-08 still compares pages 1 and 17 with draft pages 1 and 5.

### 4. Improve visual table accuracy
**Retrieval engineer · Steps 5, 8 and 9**

- Diagnose PL82-21 and PL82-27. Split failures into wrong page, missing region, merged header, shifted row or column, plan tier, unit, OCR and unsupported interpretation. Verify row headers and exact amounts against the source image. Re-index only affected artifacts in development storage.
- Test benefits, waiting periods, exclusions, definitions and the room-rent calculation through the same assistant. Ask for missing plan details when multiple cells remain plausible.
- Rerun the original 40 visual cases separately from the 50 visual development cases. The respective baselines are 36/40 and 41/50 page hits, 30/32 and 23/44 exact table cells. Preserve both denominators.
- Repeat the [text-only versus visual comparison](../v7.1/REPORT.md) on identical cases with per-type paired intervals, latency, image tokens, storage and cost. Record missing genuine charts and sparse scans as evidence gaps. Prepare new cleared examples for later labeling.

**Exit evidence** · Page Recall@5, exact-cell accuracy and per-type differences with failing examples. Report small or absent categories as inconclusive.

### 5. Make exclusions and sentence evidence usable
**Agentic engineer · T13 §§3, 6, 8 and Steps 10, 11, 14**

- Resolve definitions, general exclusions, benefit-specific exclusions, exceptions, endorsements and linked clauses within the same edition. Keep conditions attached to their exceptions. Distinguish established restrictions from candidates requiring the schedule.
- In V9.1, 72 answers contained more than three candidates and one had 46. Group duplicates by clause, show decisive wording and exceptions next to the answer, and keep every candidate accessible. Do not truncate applicable restrictions. Ask for missing inputs or abstain if unresolved evidence changes the conclusion.
- Validate sentence offsets, evidence IDs, page or paragraph, region, cell, negation, units and calculations across the assistant and API. Add contradiction, missing-exception and wrong-edition tests. Build private claim-review packets without assigning grades.

**Exit evidence** · Every coverage retrieval includes an exclusion search. Invalid sources and contradicted claims are blocked. Report search coverage and source-location validity immediately. Keep semantic citation accuracy and complete exclusion recall pending until independently labeled.

### 6. Close the deployment and security gaps
**Both engineers · Steps 1, 10, 12, 14 and Appendix A.5**

- Preserve the restricted profile and single local dashboard. Add an explicitly authorized multi-edition search for the day-one maternity example. Derive permitted editions on the server, check exclusions per edition, disclose the scope searched and avoid eligibility promises. Reject unauthorized IDs before model access and on return.
- Maintain separate permissions for indexing, quoting, PDF/image access and publication. Keep the original three-edition scope until additional rights are confirmed. Reject role overrides, cached cross-role evidence, injected tool calls and personal-data canaries.
- Test at least two roles and 20 cross-role prompts again, including mixed searches and worker restarts. Rehearse Docker startup, missing indexes, slow models, readiness, rate limits, monitoring and rollback. V9.1 containerizes ingress and uses a Mac worker. Document exactly which components run on the intended deployment hardware.
- Exercise an approved secondary inference path if available. Otherwise demonstrate verified source-only fallback or abstention and leave provider failover open. Do not expose the academic dashboard.

**Exit evidence** · No unauthorized source, count or answer leakage. A repeatable staging run with an access matrix, outage evidence, rollback procedure and explicit live-deployment gaps.

### 7. Prepare formal evaluation and observability
**Both engineers · Steps 6, 9, 11–14 and Appendices A.3–A.6**

- Reuse the tagged Week 1 baseline and the existing graded query pool. Check at least 100 retrieval queries, missing judgments, double-label coverage, qrel identity and consistent cutoffs. Prepare paired NDCG@10, MRR and recall@k comparisons. Keep provisional and adjudicated results separate.
- Version current predictions before connecting the existing RAGAS workflow. Retain the 33-case audit and 50-case judge calibration queue. Only reuse earlier judgments when the question, answer, evidence and rubric still match.
- Keep the 60 operational probes, 60 protected hallucination questions and 160 zero-shot comparison prompts distinct. Verify pairing, version pinning, missing responses, failure scoring, cost limits and the blinded import on fixtures. The [comparison selection](../v9.1/comparison.json) includes 19 HDFC ERGO cases requiring clearance. No external inference in this phase.
- Recheck the [60 synthetic traces](../v9.1/traces.json) against Appendix A.4, including missing fields and canary redaction. Test the two-low-days alert, recovery and restart. Prepare a private publication inventory. Retain the SHA-bound PR gate and mark absent judged faithfulness as pending.

**Exit evidence** · Reproducible private evidence, interval and paired-test runners, no protected-set leakage and no substituted human scores.

### 8. Integrate and verify the release candidate
**Both engineers · common §§2.4–2.7 and T13 §9**

- In the existing Evaluation & Quality view show V9.1 versus V9.2, per-route p99, actual rate, cold starts, retrieval quality, visual results, exclusion checks and outstanding approvals. Mark measured, missed and pending outcomes separately.
- Run the full suite, desktop and mobile checks, streaming/API parity, deployment tests and security matrix. Re-run the 30-case gate on the candidate commit. Document regressions beyond measured noise in an ADR before acceptance.
- Refresh the README scorecard, architecture and ADR-001–009 review, security record, 19-entry failure catalogue, operator guide and weekly sync. Confirm role ownership, branch protection and the existing repository’s mapping to the handbook name. Prepare the 3–5 minute demo with one success, one abstention and one caught failure.

**Exit evidence** · A private release candidate with reproducible tests, a measured gap report and rollback instructions. Keep any missed targets visible. No public deployment, tag or automatic review submission.

## Later work requiring people or separate authorization

| Gate | Remaining evidence |
| --- | --- |
| Ground truth | Resolve T13-08 and outstanding Lead decisions. Double-label 20% of the graded retrieval set and report Cohen’s κ. Validate visual examples and evidence types. |
| Judge and RAGAS | Complete the 33/220 audit and independent judge labels on 40–60 cases, with agreement and false-pass rate. Run context precision, context recall, faithfulness, answer relevancy and correctness with bootstrap intervals. The lower 95% bounds must exceed 0.70 for context precision and 0.85 for faithfulness. |
| Exclusions and citations | Assess the 96 pending V9.1 coverage answers and any changed V9.2 outputs on their respective versions. Measure the share mentioning every applicable exclusion. Report missing labels, empty sets, refusals and false abstentions separately. Verify claim support and fabricated-source counts. |
| Formal comparisons | Freeze thresholds and candidate identity before the separate 60-case Step 13 McNemar study. Confirm whether the frozen V9.0 protocol or a newly registered candidate is under test. Obtain approval, model version, budget and rights for the 160+ same-question frontier comparison. Report paired wins, losses and significance without assuming superiority. |
| Publication | Approve and verify the live endpoint at the declared load, publish at least 50 cleared Langfuse traces, complete peer triage, finalize reports, record the demo and tag the reviewed release. |
