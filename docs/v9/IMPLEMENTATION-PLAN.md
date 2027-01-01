# PolicyLens V9.0 · Self-correction and hallucination reduction

**Original plan.** See the [implementation report](REPORT.md) for measured results and pending acceptance. Development baseline `1d02f6a` (V8.2), snapshot `4cf379a7671f`. Keep the CO3 submission, existing reviews, V8.1 release and frozen evaluation data unchanged.

## Scope and evidence

The November 2026 RAGS 26AD52A1E Projects Handbook, T13 §§3–9, assigns Step 13 to Week 11, Concepts 11.1–11.3, Labs 21–22 and P11. Its acceptance criterion is a statistically significant reduction in hallucinations on a paired held-out comparison, accompanied by an abstention breakdown. Apply common rule §2.4 and Appendices A.2–A.6. The [project roadmap](../v6.4/POST-V6.4-ROADMAP.md) brings sentence verification forward from Step 14. The proposed budgets, comparison design and dashboard choices below are engineering decisions.

| Existing evidence | Implication for V9.0 |
| --- | --- |
| [Workflow](../../agent/graph8.py) and [thresholds](../../config/v8.json) | One retry and a limited text-to-visual fallback exist. Scores below 0.25 lead to abstention. Scores from 0.25 to below 0.90 permit a retry. Safety blocks override scores. |
| [V8.2 probes](../v8.2/collector.json) | 33/60 expectations passed. Nine definition probes and both duration probes abstained. All ten direct coverage prompts abstained. These require different diagnoses. A safe abstention may be correct. |
| [V8.1 replay](../v8.1/REPORT.md) | Only 6/40 definition requests were answered. Use the open development data for debugging, never the sealed split. |
| [Regression](../v8.2/regression.json) and [HTTP measurements](../v8.2/http.json) | 29/30 draft checks passed. T13-08 retains a source discrepancy. NDCG@10 was 0.8462 on 18 rankable cases. HTTP p99 was 6.94 s on 14 serial requests. Remeasure at a stated load. |

## Implementation sequence

### 1. Freeze the comparison protocol · Both engineers

Record the baseline commit, snapshot, model digests, prompts, allowed sources, thresholds, timeouts, scoring rubric and random seeds. Pin the current settings before tuning. Keep development diagnostics and the eventual confirmatory run in separate directories. Reuse the V8.2 manifest pattern. Add a new versioned workflow behind a switch to retain the baseline and allow rollback.

**Exit check.** Reproduce the 30-case baseline, investigate T13-08 without changing its reference and confirm the normal development runner still rejects the held-out split. No private case text in reports or traces.

### 2. Improve evidence recovery · Retrieval engineer

Give the grader separate reasons for complete, ambiguous, incorrect and blocked evidence. Rewrite weak queries around missing terms. Preserve the policy edition, UIN, negations, amounts, dates and payment frequency. Expand an incomplete clause to its parent, adjacent exceptions and linked definitions. Relax only optional search constraints within the authorized scope. Try another evidence source when the question needs a table, image or calculation.

**Exit check.** On the same open cases, compare first-pass and recovered ranks, answers, losses, extra calls and latency. No silent edition changes, bypassed access rules or text guesses for unverifiable cells. Refuse claim predictions. Ask for clarification when the edition or required amount is missing.

### 3. Add bounded multi-hop retrieval · Agentic engineer

Extend LangGraph to record the missing subquestion, confirmed facts, evidence IDs, visited states and remaining budget. Start with **three total retrieval rounds including the initial search**. Count retries toward the same cap. Stop on sufficient evidence, a repeated state, no new support, an unresolved conflict, a permission failure, deadline or budget exhaustion. Preserve required exclusion checks within each coverage attempt. Never answer a coverage question when time runs out before verification.

Use open examples such as a waiting period plus a continuity exception, or a room-rent table plus a cap and related exclusions. A second search should depend on what the first one found. Keep simple lookups on the short path.

**Exit check.** Exercise successful chains, cyclic references, missing pages, conflicting terms and exhausted budgets. Trace actual hop counts, transitions and stop reasons. Test both the ask API and streaming Automatic chat.

### 4. Verify coverage answers and citations · Both engineers

Use the existing restriction search and [generation checks](../../agent/generation.py). Bind every factual sentence to retrieved evidence in the correct edition. Preserve page, clause or paragraph, table cell and source IDs where available. Check amounts, units, exceptions, negation and calculations. Distinguish an explanation of wording from an individual claim decision. Suppress unsupported statements and abstain if their removal changes the conclusion.

**Exit check.** Test seeded wrong editions, citations, amounts, missing exclusions and contradictions. Report exclusion searches performed separately from the share of coverage answers mentioning every applicable exclusion. The latter requires independently established reference exclusions.

### 5. Integrate diagnostics and control latency · Both engineers

Extend [V8.2 traces](../../agent/observe82.py) and the existing dashboard. Show recovery attempts, grade changes, source switches, verified citations and stop reasons in Automatic chat and Research & Experiments. Keep live inputs redacted. Reuse verified evidence within a request, avoid duplicate model calls and measure cold versus warm vision workers. Keep edition, permission and snapshot boundaries on all caches.

**Exit check.** Compare route-level retrieval and end-to-end p50/p95/p99, token usage and cost against V8.2 under identical conditions. Track the handbook targets of retrieval p99 below 100 ms and end-to-end p99 below two seconds at stated load. Repeat privacy, desktop and mobile checks. No new standalone dashboard is needed.

### 6. Run development gates and prepare the experiment · Both engineers

Run unit and integration tests, the 30-question PR regression, the 60 operational probes and appropriate slices of the 220 open evaluation cases. Measure NDCG@10, judged faithfulness when valid labels exist, and p99. Record losses and any trade-off beyond measured noise in an ADR. Leave unvalidated scores pending. Update the [failure catalogue](../failures.csv) using Appendix A.2. Retain at least ten modes. Give every generation-side failure a verified fix or an explicit residual risk, owner and trace reference. Add the Week 11 sync note and README scorecard.

Build the paired runner and test it on disposable fixtures, including zero discordant pairs, missing outputs and unmatched IDs. Freeze the final candidate and thresholds before opening any protected cases.

**Stopping point while human validation is deferred.** Complete the software, automated checks and report templates. Keep the formal holdout sealed. Do not claim hallucination reduction from the probes.

### 7. Run the formal paired evaluation later · Both engineers

The [V8.1 split configuration](../../config/v81.json) reserves 60 cases comprising 25 exact lookups, 25 facts and 10 negative controls. This differs from the 60 V8.2 operational probes. The protected set has no dedicated visual or multi-hop stratum. Report those development results separately.

- Use identical IDs, snapshot, scope and generation settings. To measure the agentic layer, propose a fixed single-pass control with the same retriever and generator and no iterative correction. Keep mandatory safety checks in both arms. Also compare frozen V8.2 with V9.0 to isolate the incremental release effect. Declare the primary comparison in advance. V8.2 already has an agentic layer.
- Use blinded paired labels or a validated judge under the approved rubric. Mark unsupported or contradicted factual claims at question level. Check factual content even in partial answers. Preserve refusals, abstentions, errors and missing judgments separately. Never silently drop a pair or count an outage as a correct response.
- Report the full paired 2×2 table, fixes, new hallucinations, rates, paired difference with a 95% interval and a two-sided exact McNemar test. Propose a significance level of 0.05. Report false abstentions over answerable cases, answer rate, correct refusals and results by question type. If discordant pairs are scarce, report the uncertainty.
- Publish only aggregate cleared findings in the V9.0 report. Claim success only if the primary comparison shows a significant reduction and the abstention breakdown is disclosed. Report a null result or deterioration honestly. Do not retune on the held-out outcomes.

## Deferred work and next release

Resume the V8.1 human audit, judge validation, exclusion reviews, Lead adjudication and visual review separately. The 60 private Langfuse traces still require clearance, at least 50 public links and peer triage for Step 12. The [V8.2 report](../v8.2/REPORT.md) lists the outstanding evidence.

V9.1 and the final release cover Step 14 deployment, provider fallback, security review, final citation accuracy, the separate 160+ question zero-shot comparison, live endpoint, ADRs, demo and release tag. These are separate from the Step 13 paired experiment.
