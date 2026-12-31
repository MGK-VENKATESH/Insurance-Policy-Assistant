# PolicyLens V8.1 · Evaluation suite and judge validation

**Planning only** · Development commit `7dfd116` · Public corpus snapshot `4cf379a7671f`

The source is the November 2026 `RAGS_26AD52A1E_Projects_Handbook.html`, common rules §§2.4–2.5, T13 §§5–8, Step 11 (Week 9, Concepts 9.1–9.3, Labs 17–18) and Appendix A.3. The [project roadmap](../v6.4/POST-V6.4-ROADMAP.md) assigns V8.1 to Step 11. Step 12 follows in V8.2. Together they contribute to Milestone 5.

**Goal** · Measure how often the assistant retrieves useful evidence, answers faithfully, cites the correct edition and includes every applicable exclusion. Keep the V8.0 dashboard, retrieval tools and corpus. Leave CO3 and all existing reviewer decisions untouched.

## Starting evidence

- [V8.0 regression](../v8/REPORT.md) passed 29/30 draft checks. Preserve T13-08 as a citation discrepancy. The UIN occurs on multiple pages. Do not change its reference to increase the score.
- [V7.1 comparison](../v7.1/REPORT.md) found 37/40 Automatic source matches and 6/40 text-only matches. The cases informed debugging. Keep their original IDs in development. A page or value match is insufficient to establish answer correctness.
- [V8.0 tool checks](../v8/tools.json) completed 21/21 required exclusion scans on scripted examples. The complete list of relevant exclusions still needs independent labels.
- The 1,860 historical drafts, [120 retrieval questions](../v6.2/REPORT.md), 30 regression cases, 40 visual cases, 40 routing examples and 40 grading fixtures may overlap. Inventory and flag prior use before selecting new examples. Existing retrieval grades measure passage relevance. V8.1 needs separate judgments of answer support.
- The current application environment has no installed RAGAS module. Isolate the evaluation environment and keep the running application dependencies stable.

## Phase 1 · Freeze the evaluation protocol

**Both partners.** Record the corpus, code revision, model identifiers, prompts, generation settings, routing thresholds, score definitions and sampling seed. Preserve the V8.0 reference reports. Define exactly how to handle abstentions, timeouts, unsupported citations and missing labels. Reuse [checkpointed replay](../../eval/v8/replay.py) and the [existing regression gate](../v6.2/CI.md).

**Exit check** · A versioned manifest and exclusion list identify material used to build or debug V8.0. The runner rejects mismatched snapshots and stale results.

## Phase 2 · Generate, filter and reserve cases

**Retrieval engineer.** Pin a compatible RAGAS 0.4.x release in an isolated environment. Test corpus-based generation on a small local sample before expanding. Use cleared public wordings and local models. Keep provenance, generation settings and rejection reasons. Preserve old IDs. Assign stable new IDs to new questions. Map every case to Appendix A.3 with question, type, answerability, reference answer, gold evidence and relevance grades, expected behaviour, author and source. Add the exact edition, UIN, product family, page, region or cell, units, applicable exclusion IDs and review state.

Remove duplicates and near-paraphrases across splits. Check edition consistency, supporting references, ambiguous values, answer leakage, private data and answerability. Treat “cannot be answered from the selected policy” and “must refuse to predict a claim decision” as distinct behaviours. Retain at least 20 genuinely unanswerable questions after filtering, even if other refusal cases are removed.

| Proposed Week 9 allocation | Cases | Examples |
| --- | ---: | --- |
| Single facts | 50 | Waiting periods, renewal and exceptions |
| Exact wording and identifiers | 40 | Definitions, UIN and edition matching |
| Visual evidence | 50 | Benefit tables, waiting-period tables, forms, scans and genuine charts where present |
| Routed or multi-step | 50 | Room-rent calculations, remaining duration and cross-policy searches |
| Unanswerable or refusal | 30 | At least 20 missing facts plus claim-decision and scope controls |
| **Total** | **220** | The handbook minimum is 200 |

These counts are a proposed distribution. Apply a separate coverage flag across categories. Include benefits and exclusions on different pages, linked definitions, waiting periods, exceptions, endorsements and explicit cases with no relevant exclusions. Record any missing evidence category. A photograph cannot supply a chart value.

**Split rule** · Keep an additional 60 cases sealed for Step 13 and a separate proposed 50-answer pool for judge validation. Preselect at least 160 of the 220 for the later same-question frontier comparison and freeze the evaluated configuration. If later tuning uses their outcomes, reserve a fresh untouched comparison set. The earlier roadmap suggested dividing 220 into 160 and 60. Reserving the 60 separately lets Week 9 evaluate all 220 without opening the Step 13 holdout.

**Exit check** · At least 200 eligible evaluation cases remain after filtering. Separate manifests cover development, evaluation, judge validation and the unopened holdout. Report overlaps and policy-family exceptions. Prepare a stratified random sample of 15% of generated cases for later manual audit, rounding up. For 220 generated cases that is 33. Regenerate the sample if the underlying set changes.

## Phase 3 · Capture real answers and evidence

**Both partners.** Replay each evaluation question through the same Automatic path used by the application. Supply only the question and permitted user scope. Keep all gold labels outside the assistant. Capture the ranked contexts actually passed to generation, final answer, citation links, table cells, actions, retries, exclusions, elapsed times, model versions and failures. Retain both raw and final candidates for diagnosis. Compare representative cases with the dashboard. Use disposable chat storage, never the reviewer database.

**Exit check** · Resume interrupted runs by case ID and configuration fingerprint. A missing tool, parser failure or timeout has a recorded outcome. No silent row removal. Keep raw evidence and response text private.

## Phase 4 · Implement scoring and uncertainty

**Both partners.** Build the RAGAS suite for context precision, context recall, faithfulness and answer relevancy. Add answer correctness against reference answers. Report citation accuracy, exact table values and units, refusal accuracy, abstention rate, false abstentions and answer rate separately. Use the original graded references for NDCG@10, MRR and Recall@k where applicable. Retain the existing 30-case PR gate.

**Exit check** · Unit tests cover perfect and wrong evidence, a changed edition, bad numbers, missing references, empty answers and failed scoring calls. Report eligible, attempted, scored, failed and excluded counts per metric. A refusal cannot earn faithfulness merely because it contains no factual claims. While validation is pending, test the judge with diagnostic fixtures and keep its scores out of acceptance decisions.

## Phase 5 · Prepare and validate the faithfulness judge

**Agentic engineer.** Freeze a support rubric, judge prompt, model and decision rule. Prepare a blind worksheet with the question, answer and exactly the evidence the generator saw. Hide predicted labels. Sample diverse answer types, including supported, unsupported and numerical claims. Keep model tuning examples outside this set.

**Later with people** · Obtain 40–60 independent human faithfulness labels. The proposed count is 50. Compare model and human decisions with a confusion matrix, Cohen’s κ and false-pass rate. Define false-pass rate as human-failed answers passed by the judge divided by all human-failed answers. Report the denominator and any undefined statistic. Agree on validation criteria before seeing results. The handbook specifies the measures without a numerical κ or false-pass cutoff for this step.

**Exit check** · Produce a judge validation report with prompt and model versions, agreement, errors and limitations. Use the judge for formal scoring only after validation. Revalidate a changed judge on independent labels.

## Phase 6 · Measure exclusion recall

**Both partners.** Score the user-visible response against each coverage case’s independently verified list of applicable exclusions. Check the scope, exceptions and supporting citations. Searching for or returning a candidate clause alone earns no credit for mentioning it in an answer.

**Exclusion recall** = coverage answers mentioning every applicable exclusion ÷ eligible coverage answers with reviewed applicable exclusions.

For example, mentioning two of three applicable exclusions fails the complete-answer check. Report missed IDs, incorrect extra exclusions, cases with a confirmed empty set, missing labels, abstentions and failed requests separately. Also report complete coverage responses across all eligible coverage questions so that abstention cannot conceal failures.

**Exit check** · Tests distinguish full, partial, irrelevant, overridden, empty and unreviewed sets. The dashboard shows pending when the required human references are absent.

## Phase 7 · Generate reports and integrate the dashboard

**Both partners.** Show per-category counts, scores and 95% bootstrap intervals in the existing **Evaluation & Quality** view. Use reproducible resampling by question, paired draws for comparisons and a product-family sensitivity check when many questions share a wording. Distinguish measured results, provisional diagnostics, unavailable scores and reviewed results. Keep held-out cases, individual judgments, private answer text and reviewer keys out of public exports.

| T13 acceptance check | Decision |
| --- | --- |
| Context precision | Lower 95% confidence bound must exceed 0.70 |
| Faithfulness | Lower 95% confidence bound must exceed 0.85 using a validated judge |
| Exclusion recall | Report the measured fraction, numerator, denominator and omissions |
| Remaining metrics | Report point estimates, intervals, missing values and limitations |

**Exit check** · Generate the case manifest, judge validation report, evaluation report with intervals, per-type breakdown, exclusion audit and updated failure catalogue. Recheck the original regression, test the dashboard and record timing separately from quality. V8.0 workflow p99 was 14.83 seconds on 30 cases. The final under-two-second target remains open.

## Work that can proceed before human review

Implement the registry, filtered draft suite, leak checks, replay, metric adapters, tests, blank worksheets, reporting and pending-state dashboard. Do not submit judgments or silently promote development results. Keep the earlier Lead adjudication, visual review and uncertain grid inspections separate.

When reviewers return, audit the generated sample, resolve disputed references and applicable exclusions, and validate the judge on independent answers. Freeze approved data, rerun affected cases, calculate intervals and publish the decision for each target. A missing review leaves the corresponding decision pending. Step 12 observability and alerts belong to V8.2.
