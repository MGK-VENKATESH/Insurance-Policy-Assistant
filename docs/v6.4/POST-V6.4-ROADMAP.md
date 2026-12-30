# PolicyLens after V6.4 | T13 completion plan

**Starting point** · Commit `340293a` on `main`, corpus snapshot `4cf379a7671f`. The local *RAGS_26AD52A1E Projects Handbook* (November 2026), §2, T13 steps 1–14 and Appendix A define the requirements. Version names below are proposals. The project uses CO1–CO3 for steps 1–7. The handbook itself organizes acceptance by milestone.

**Recommended next release** · V6.5 should close the most consequential retrieval gaps and deliver one end-to-end room-rent lookup. A student should be able to open the source PDF at the selected row and column, see the applicable conditions, and observe a safe response when an input is missing.

## Where the project stands

| Area | Evidence available | Remaining gap |
|---|---|---|
| Corpus | 248 wording editions, 26 riders, four insurers, 5,822 pages, 112,605 indexed text units. [Audit](../v6.2/DATA-AUDIT.md) | The counts clear both scale thresholds. Some permissions, metadata and near-duplicate decisions remain open. |
| Baseline and regression | [Frozen settings](../../config/baseline.yaml), baseline tag `6d11f87`, FastAPI, 30 cases in five groups, 16 catalogue entries, dashboard and CI checks | The baseline was replayed through a later application. Reproduce the tagged baseline separately. Several catalogue entries lack eligible judgments. |
| Retrieval | Prepared exact vector search, BM25, RRF, optional BGE, filters, source verification and timing. [V6.4 report](REPORT.md) | 175 hybrid misses reached p99 92.152 and 99.497 ms in two runs. Prepared search on 238 distinct editions reached 63.217 ms after startup. Uncached BGE took 934.148 and 1,071.727 ms in the full runs. Three candidates still took 629.038 ms in a separate trial. The 100 ms target remains open for the full path. |
| Quality | [Draft scorecard](draft-scores.json) reproduces 120 rankings across 24 positive cases and five methods, plus six correct safety actions | NDCG@10 / MRR@10 for fixed, hybrid and BGE were 0.5724 / 0.6129, 0.8077 / 0.8530 and 0.8579 / 0.9236. These are provisional. A complete set of retrieved IDs alone cannot prove a complete answer. |
| Visual and agentic | OCR, a separate [SQLite element index](../../ingest/elements62.py), 2,288 table grids, 2,979 displayed image records, conversational routing, duration calculations and citation checks | Full visual search, header-aware cell answers, measured tool routing, evidence grading and exhaustive exclusion handling remain open. The existing graph features are supplementary. T13 specifies Visual Document RAG. |
| Evaluation and operation | 1,860 historical draft cases, a separate 120-query benchmark, local traces, Langfuse export checks, Docker files and local dashboards | Final evaluation needs a frozen, audited suite with validated judges. Local setup alone cannot demonstrate a deployed endpoint, live observability or the final comparisons. |

## Engineering phases to start now

Keep the active corpus and all sealed decisions immutable. Pin and test the handbook dependency versions in an isolated environment. Store new indexes and trial outputs under separate versioned paths. Use development or synthetic evidence while reviews are deferred. Add trace fields from phase 1 so later experiments have comparable evidence.

### 1. V6.5 | Finish the retrieval work and protect the baseline

**Handbook steps 1–7 · Milestones 1–2**

- Reconcile the [source register](../DATA.md) with the manifest. Flag the undated Star copy, 18 missing UIN/version entries, 274 unknown effective dates, 47 similar-edition pairs, 22,507 spans lacking inherited headings and the table count discrepancy for `4c020b462198ab`. Preserve unknowns and record source evidence before changing any field.
- Reproduce the frozen 512-token, zero-overlap MiniLM top-five baseline and version the current configuration. Keep the historical question sets intact. Generate a separate Appendix A.3 export and graded qrels for the 30 cases when adjudicated. Resolve the historical `eval/questions.jsonl` naming conflict with a versioned export or release staging directory.
- Benchmark bm25s or Elasticsearch/OpenSearch against the current rank-bm25 substitution. Retain identifier and Indic token tests. Profile exact vector search and document why ANN parameters do not apply. Test smaller or quantized reranking and constrained batching against the same ordered inputs, with paired quality and exclusion checks. A faster setting changed 34 of 36 response digests in the [depth study](depth.json).
- At the project's declared five requests/s, record achieved rate, failures, p50/p95/p99 for new queries, repeats and startup separately. Include the reranked route. Preserve the [private CI gate](../v6.2/CI.md), prepare its validator configuration, and generate the README scorecard from measured files.

**Exit evidence** · A reproducible baseline, updated failure catalogue and load report. Require retrieval p99 below 100 ms at the stated load. Keep independent significance and human-judged gates pending.

### 2. V7.0 | Build the visual document pipeline

**Handbook step 8 · Weeks 5–8**

- Pilot a benefit table with a room-rent cap, a waiting-period table, an exclusion list and a definition. Select a layout-aware parser such as Docling 2.x. Preserve page images, table boundaries, merged headers, row and column names, units, footnotes, page numbers and PDF coordinates. Keep whole tables and header-linked row chunks.
- Index rendered pages using ColPali (colpali-engine 0.3.x). Measure memory, time and storage on a small batch before indexing the full eligible corpus. Evaluate binarized vectors if storage becomes a constraint. Keep uploads and the public library separate.
- Load normalized cells into a read-only SQL store. Give a vision model the top one or two permitted pages and parsed text. Require page and region citations. If edition, sum insured, units or footnotes cannot be verified, clarify or abstain.

**Exit evidence** · For a named edition and sum insured, return the room-rent cap with the exact highlighted cell, calculation, qualifiers and page. Test a second sum insured, a footnote exception and an incomplete question. Prepare 40 visual cases, the page Recall@5 and cell accuracy scorers, parsing report and updated ADR-003. Final labels can wait.

### 3. V7.1 | Compare visual and text-only retrieval

**Handbook step 9 · Milestones 3–4**

- Tag each question by paragraph, table cell, chart value, form field or scan. Verify genuine examples exist. The audit identifies only two likely scan pages. Track unsupported categories explicitly and identify additional cleared material if needed.
- Run the same questions through text-only and visual-routed answering. Save both predictions, citations, per-type accuracy deltas, paired bootstrap intervals, latency, image tokens, storage and measured or estimated cost. Report regressions and sample sizes.

**Exit evidence** · Integrated visual routing, comparison report and a reproducible cost breakdown. Reserve the claim of a significant visual gain for the labelled comparison.

### 4. V8.0 | Route, grade and check exclusions

**Handbook step 10 · Milestone 4**

- Build a LangGraph 1.2.x workflow around the existing chat, retrieval and calculation components. Expose typed, permission-checked hybrid, visual and read-only SQL tools. Test both the dashboard and `/ask` against the same controls.
- For each coverage question, fetch the relevant definition, benefit, waiting period, exclusion, exception, endorsement and limit within the correct edition. Link every applicable exclusion to supporting evidence. Block unsupported positive coverage conclusions if a required check fails. Refuse claim approval predictions.
- Implement a two-threshold CRAG grader with answer, retry/fallback and abstain actions. Prepare 40 labelled routing cases for a confusion matrix and a separate 40-query calibration set for thresholds. Record grader scores, actions and reasons. Include scoped cross-policy aggregation, such as day-one maternity coverage.

**Exit evidence** · At least two working sources, typed tool tests, an exclusion audit per coverage answer, routing and grading reports, and a 30-case rerun with first-failure stages.

### 5. V8.1 | Prepare the evaluation suite and judge

**Handbook step 11 · Week 9**

- Establish a versioned case registry before tuning. Deduplicate across prior question sets and separate related policy families where possible. Reserve a minimum 200-case evaluation suite including at least 20 unanswerable questions. Use RAGAS 0.4.x generation and filtering with an explicit audit trail. Preserve original IDs and label provenance.
- One practical allocation is 220 final cases, with 60 held out for the agent comparison and 160 for the frontier comparison. Include the 40 visual cases within the 160 if kept unseen. This allocation is a proposal. Keep regression, tuning and judge calibration independent of final scoring.
- Implement context precision, context recall, faithfulness, answer relevancy, answer correctness and citation accuracy with bootstrap intervals. Define exclusion recall as the fraction of eligible coverage answers mentioning **every** relevant exclusion. Report denominators, abstentions and missed applicable conditions separately.
- Prepare a judge validation report with Cohen’s κ and false-pass rate. Keep model judgments provisional until checked against 40–60 human labels.

**Exit evidence** · Frozen splits and a reproducible report generator. Final acceptance requires the lower 95% confidence bounds to exceed 0.70 for context precision and 0.85 for faithfulness.

### 6. V8.2 | Instrument the system and test alerts

**Handbook step 12 · Milestone 5**

- Self-host Langfuse 3.x. Capture Appendix A.4 fields across routing, retrieval, retries, tool calls, evidence grading, generation and verification. Include per-span latency, tokens and cost. Track recall proxies, empty-result rate and sampled online quality.
- Test two consecutive low-quality days with controlled events. Verify the alert fires and record recovery. Seed canaries and check stored traces for leaks. Prepare 50 or more synthetic or explicitly cleared traces. Keep real chats, PDFs, reviewer records, credentials and private evidence out of public traces.

**Exit evidence** · Dashboard, alert-test evidence, redaction report and trace inventory. Public trace sharing and cross-pair review happen later.

### 7. V9.0 | Harden self-correction and citations

**Handbook step 13 and part of step 14 · Week 11**

- Add bounded query rewriting, multi-hop retrieval, alternate evidence sources, stop rules and a hop log. Never broaden access or switch policy editions silently. Require a retrieved source for every factual sentence and reject contradictions, incorrect numbers and fabricated citations.
- Freeze thresholds. Compare before and after on the same 60 held-out questions. Compute McNemar’s test for hallucinations, false abstentions and the answer rate. Keep results sealed until the evaluation protocol is ready.

**Exit evidence** · A paired report and final trace-linked failure catalogue with at least ten modes. Each mode needs a verified fix or residual risk with an owner, priority and trace reference.

### 8. V9.1 | Prepare secure deployment and the final comparison

**Handbook step 14 · Milestone 6**

- Build a Docker deployment with a cleared serving corpus, isolated uploads, authentication, retrieval-time authorization, read-only tools, timeouts, rate limits and provider fallback. Separate the private validation interface from public serving. Exercise two roles with 20 cross-role prompts plus retrieved-text and tool-output injection, privacy, tool misuse and exclusion-omission tests.
- Measure sentence citation accuracy and full request-to-final-answer latency, including tool calls and verification. Test p99 below two seconds at the declared load. Report retrieval latency separately. Keep raw prompts and policy data local unless cleared for external processing.
- Freeze the zero-shot prompt, model version, scoring rubric and identical 160+ question IDs. Prepare the comparison runner and McNemar report. Run the frontier comparison once provider access, budget and data clearance are confirmed.

**Exit evidence** · Reproducible container, security review, citation report, end-to-end load report, live deployment plan and a comparison ready for final judgments.

## Deferred human work and final release

The following tasks can be scheduled after the engineering work. The review counts below come from a read-only check of the local workspace. No judgments were entered or changed.

| Order | Who and what | Acceptance evidence |
|---|---|---|
| 1 | Lead resumes the existing 30 cases. A and B each have 30/30 sealed. Lead has 0/30. | Adjudicate all 30 without resetting A or B. Export the approved cases and qrels, report pre-adjudication agreement and rerun the baseline, retrieval and failure analysis. |
| 2 | Reviewers complete the 120 retrieval cases. The handbook minimum overlap is 20% (24 of 120). The current workflow requires both reviewers and the Lead on all 120. | At least 100 graded queries, Cohen’s κ, ranx metrics, paired NDCG@10 and MRR significance against the frozen baseline. Do not reduce the current review protocol silently. |
| 3 | Validate OCR, tables, coverage and answers. Current queues include 10 blind transcriptions, 6 table cases, 12 coverage cases and 36 answer checks. | Report character error rate and numeric-token accuracy. Check cells, citations and all applicable exclusions. Expand to 40 visual cases and 40–60 judge labels with a documented overlap policy. The 36 current answer slots alone are insufficient. |
| 4 | Confirm route and grader labels, audit 15% of generated cases, and judge held-out outcomes under the frozen rubric. | Judge agreement, false passes, confidence bounds, visual comparison, hallucination reduction and frontier comparison. Keep original paired outcomes, including errors and abstentions. |
| 5 | Pair, maintainer and mentor verify provenance, contribution records and repository controls. | Confirm source permissions, second CODEOWNER, branch protection, PR checks, validator and three calibration runs on an accepted revision. Verify clean baseline setup by a third person in under 30 minutes. Record mentor check-ins and weekly contributions. Confirm whether the existing GitHub name or a course-name mapping satisfies the handbook. |
| 6 | Release owner reviews public artifacts and coordinates peer review. | Publish the approved live endpoint and 50+ cleared Langfuse links, review another pair’s traces, and record the 3–5 minute demo showing one success, one abstention and one caught failure. |

**Final release package** · Update [architecture](../architecture.md), consolidate [ADR-001 through ADR-009](../adr/decisions.md) with current decisions and superseded versions, finish [security](../security.md) and [failures](../failures.csv), generate the README scorecard and link the live endpoint, RAGAS results, exclusion recall, visual and zero-shot reports, public traces and demo. Tag the reviewed revision only after checking the evidence. Keep requirements that missed their thresholds visible.

**Scope control** · Keep the existing comparison and GraphRAG features as supporting work. The separate graph queues (274 graph checks and 100 mentions) are project-specific. The existing 74 scan candidates are screening flags. The optional comparison table, open-source contribution and Indian-language bonus should not delay visual evidence, exclusions, evaluation or deployment.
