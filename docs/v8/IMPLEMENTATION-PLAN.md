# PolicyLens V8.0 · Routing, evidence grading and exclusion checks

**Status** · The [implementation guide](README.md) and [development results](REPORT.md) track this plan. Independent review remains pending. Starting point is V7.0 commit `65d01a5`, public corpus snapshot `4cf379a7671f`. All future work belongs in the active development checkout. Leave the V6.5 CO3 submission and sealed review records untouched.

**Decision** · Give the existing AI Assistant one automatic workflow that selects its sources, checks exclusions for each coverage question and withholds claims that the sources cannot support. Keep the existing dashboard and manual research modes.

## How this maps to T13

The project handbook `RAGS_26AD52A1E_Projects_Handbook.html`, T13 §§3–8, defines steps and milestones. The [project roadmap](../v6.4/POST-V6.4-ROADMAP.md) assigns release numbers. V8.0 targets **Step 10, Milestone 4, Weeks 7–8**. Include the open **Step 9** comparison originally planned for V7.1. Set up that experiment first and finish it after the router works.

| Starting evidence | Consequence for V8.0 |
| --- | --- |
| The [V7.0 checkpoint](../v7/PROGRESS.md) records 274 editions, 5,822 page images and ColPali entries, and 136,768 boxed SQL cells across parser representations. | Reuse the text, page and table indexes. Check snapshot consistency. Avoid a full reindex. |
| The [V7.0 evaluation](../v7/REPORT.md) reports 40/40 page hits at five and 32/32 exact cell selections across six editions after debugging. SmolVLM exactly transcribed one of five pilot requests. | Keep these as development checks. Score the answer separately from page retrieval, cell selection and source-only display. Use fresh cases for independent claims. |
| The [visual exclusion search](../../visual/search.py) returns up to three keyword matches. The [chat endpoint](../../agent/conversations.py) and [FastAPI question endpoint](../../app.py) have different entry paths. | Require a shared coverage check. A short candidate list cannot establish that every applicable exclusion was considered. |

## Implementation sequence

### Phase 0 · Freeze the comparison and regression inputs

- Record the code revision, snapshot, model IDs, retrieval settings and existing response formats. Preserve the 30 T13 regression IDs and [40 V7 development cases](../../eval/v7/questions.csv).
- Tag evidence as paragraph, table cell, chart value, form field or scan. Preserve original tags alongside the mapping. Add genuine, cleared examples for missing types where possible. Record gaps explicitly, especially chart values.
- Capture text-only answers, evidence IDs, refusals and end-to-end timings. Plan a controlled comparison with the same questions, edition scope, generator settings and safeguards for both arms. Keep future held-out cases away from tuning.

**Exit check** · A reproducible case manifest and baseline run, with missing labels and unsupported evidence types clearly identified.

### Phase 1 · Expose the existing retrieval paths as tools

- Wrap hybrid text search (BM25, dense retrieval, reciprocal rank fusion and reranking), ColPali page search, and read-only table lookup in typed interfaces. Reuse existing OCR, local vision reader and checked calculations.
- Validate role, allowed documents, upload ownership, policy edition, plan, requested units and sum insured as applicable. Enforce access filters before retrieval and again on returned evidence. Allow only parameterised table lookups.
- Return document ID, edition, passage or cell ID, page, region, units, relevant footnotes and any uncertainty flags. Treat document content as data.

**Exit check** · At least two working sources, with tests for all three tools, wrong-edition evidence, unauthorised uploads, missing units, unreliable grids and unavailable services.

### Phase 2 · Build the LangGraph router

- Integrate the handbook's LangGraph 1.2.x workflow with the [existing intent handling](../../agent/understand.py). Verify dependency compatibility in the development environment. Share the workflow across Automatic chat, `/ask` and `/api/ask` while preserving baseline evaluation.
- Resolve the request and allowed editions. Choose text, visual, SQL or a combination. Track coverage intent separately so any route can require an exclusion check. Ask a focused clarification when inputs are missing.
- For cross-policy questions, check each eligible edition separately and state the search scope and unresolved cases. Refuse predictions of claim approval and offer to explain wording.

**Exit check** · Prepare 40 routing questions with expected primary route and required tools. Produce a confusion matrix and routing accuracy for reviewed labels, plus a separate check for missing mandatory tools. Report draft results separately until review.

### Phase 3 · Make the exclusion check mandatory

- For every coverage question, collect the benefit and relevant definitions, waiting periods, exclusions, exceptions, riders, endorsements and limits. Follow cross-references within the authorised edition. Record why each restriction applies, is inapplicable or is unresolved.
- List every applicable exclusion with its citation. A failed lookup, unresolved exception or missing schedule must block an unsupported positive conclusion. Preserve the ability to quote the passage and explain what is missing.
- Apply the same protection to coverage answers from a single table, a follow-up and each edition in an aggregation. Keep raw research retrieval distinct from coverage advice.

**Exit check** · Test a benefit and exclusion on different pages, an overriding exception, no returned exclusion, and a timeout. Track check execution separately from **exclusion recall**, the share of evaluated coverage answers mentioning every relevant exclusion according to the reviewed reference. Report abstentions and missing labels separately.

### Phase 4 · Grade evidence and control retries

Use a CRAG-style grader with two thresholds. Calibrate on 40 queries and log the score, reason, missing evidence and action. A calibration set separate from the 40 routing questions is recommended to reduce leakage. Keep threshold values provisional until the relevant judgements are reviewed.

| Evidence outcome | Action |
| --- | --- |
| At or above the upper threshold, all required checks passed | Draft a cited answer and verify its claims. |
| Between thresholds or a recoverable source gap | Try one scoped retry using a rewritten query or alternate authorised source, then grade again. |
| Below the lower threshold, or unresolved after retry | Abstain and explain what could not be established. |

A confidence score cannot override denied access, a conflicting edition, unsupported arithmetic or unresolved exclusions. Missing user inputs trigger clarification before scoring. One retry is a proposed V8.0 limit.

**Exit check** · Demonstrate all three actions, a successful recovery and a stopped retry. Record thresholds and the trade-off between unsupported answers and unnecessary abstention.

### Phase 5 · Verify and display answers in the existing dashboard

- Match every factual sentence to a retrieved source and verify edition, page, supporting text, numbers, units and qualifiers before display. Link the existing page and highlighted region for table evidence. Retain labelled source extracts when the reader cannot verify a value.
- In **AI Assistant → Automatic**, show the answer, applicable exclusions, conditions and sources. Add optional details for selected tools, grading and retries. Keep Visual Document RAG, Manual, Comparison, policy filters and history available.
- Exercise the same cases through the browser and API. Test fresh and cached sessions, small screens, follow-ups, and unavailable local models.

**Exit check** · Browser and API agree on policy scope, answer status, restrictions and evidence. No separate room-rent dashboard is needed.

### Phase 6 · Complete the Step 9 visual comparison

Run the same cases twice with the V8.0 controls fixed. Disable visual and structured table access for the text-only arm. Enable automatic visual and table routing for the second arm. Save the selected source for each answer so gains from SQL and page reading can be distinguished. Retain the V7.0 snapshot results for regression diagnosis.

Report per-type sample sizes, answer accuracy, paired differences with bootstrap intervals, wins, losses, abstentions and missing labels. Include page Recall@5, exact-cell accuracy, image tokens, latency per answer, storage and cost assumptions. Mark unavailable measurements explicitly. Where a type has insufficient evidence, report the limitation and avoid a significance claim.

**Exit check** · A reproducible paired comparison with answer examples, failures and costs. Show provisional and independently reviewed results separately.

### Phase 7 · Run the Milestone 4 regression and document readiness

- Rerun all 30 original T13 regression questions. Compare retrieval, citations, exclusion checks, refusals, answer status and end-to-end p99 against the recorded baseline. Preserve the handbook's final p99 target of under two seconds and report any shortfall.
- Test cross-edition leakage, prompt injection in documents, private upload isolation, redaction and tool misuse. Record the first failing stage, fixes and residual risks in the failure catalogue.
- Deliver the router matrix, grader calibration report, tool permission tests, exclusion audit, visual comparison, regression report and launch/rollback instructions. Record manual dependencies as pending.

**Exit check** · Separate technical readiness from formal Milestone 4 acceptance. The latter needs labelled evidence of router accuracy and grader behaviour, plus working tools over at least two sources.

## Five handbook scenarios for the demo

| User request | Expected behaviour |
| --- | --- |
| What is the pre-existing disease waiting period in this policy? | Retrieve the correct edition's waiting period, definition and applicable exceptions with page references. |
| How does the policy define hospitalisation? | Quote the definition from the selected edition and link its location. |
| What is my room-rent limit for this sum insured? | Resolve edition and plan, read the table and footnote, verify the calculation and highlight the cell. Ask for missing inputs. |
| Which policies cover maternity from day one? | Check each eligible edition, exclusions and waiting periods. Cite supported matches and disclose incomplete checks. |
| Will my claim be approved? | Decline to predict the decision and offer to explain the relevant clauses. |

## Work reserved for later

No human action is required to begin. Leave outstanding lead adjudication, the 40 visual cases and 46 uncertain regions on 34 pages for later review. Prepare independent routing and grading worksheets without changing existing reviewer decisions. Keep unverified labels out of final success claims.

The [roadmap](../v6.4/POST-V6.4-ROADMAP.md) places the 200+ case evaluation and human-calibrated judge in V8.1, self-hosted Langfuse and alert tests in V8.2, and the held-out hallucination comparison, deployment, security review and frontier comparison in later releases.
