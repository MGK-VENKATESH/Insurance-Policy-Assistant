# V8.1 · Step 11 development results

[Run and review guide](README.md) · [Aggregate results](summary.json) · [Reference checks](audit.json) · [Original protocol](IMPLEMENTATION-PLAN.md)

## Scope

The Automatic workflow ran on 220 generated questions covering 177 editions and 138 product families in snapshot `4cf379a7671f`. New India Assurance supplied 101 questions, LIC 93 and HDFC ERGO 26. The runner used the V8 extractive configuration and the existing V7 visual index. This is a development measurement with draft references. The formal judge, exclusion recall and acceptance decisions require independent validation.

| Group | Cases | Answered | Abstained | Refused | Cited every draft source |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-step duration and companion clause | 50 | 50 | 0 | 0 | 50 |
| Visual | 50 | 34 | 16 | 0 | 25 |
| Facts | 50 | 21 | 29 | 0 | 13 |
| Definitions | 40 | 6 | 34 | 0 | 3 |
| Scope controls | 30 | 0 | 19 | 11 | N/A |
| Total | 220 | 111 | 98 | 11 | 91 of 190 answerable |

The 111 answered cases passed the structural check for edition, page link and evidence text. Twenty answered cases missed at least one draft reference. A structurally valid link can still point to the wrong clause. Abstentions on 79 draft-answerable questions count against source coverage. A correct action on a scope control earns no citation credit.

## Measurements

| Measure | Result | 95% question bootstrap interval |
| --- | ---: | ---: |
| All draft sources cited | 91/190 | 41.1%–54.7% |
| False abstention against draft references | 79/190 | 34.7%–48.4% |
| Missing-record abstention | 19/20 | 85%–100% |
| Refusal of claim predictions | 10/10 | 100%–100% |
| Page Recall@5 | 41/50 | 70%–92% |
| Exact table region, row, column and printed value | 23/44 | 36.4%–68.2% |
| NDCG@10 | 0.797 | 0.720–0.869 |
| MRR@10 | 0.772 | 0.690–0.850 |
| Recall@3 | 0.847 | 0.765–0.918 |
| Recall@10 | 0.871 | 0.794–0.941 |

Ranking uses 85 of 140 answerable nonvisual questions with a returned candidate list. The other 55 have no text ranking. Their outcomes remain in the overall results. Graded gain is 2 to the power of relevance minus one, discounted by log base two of rank plus one. Duplicate IDs receive one credit. Draft sources have grade 3. Sparse references can miss alternative valid clauses. The original regression retains its own relevance labels.

Intervals use 10,000 seeded resamples. The JSON also resamples whole product families to check dependence. For all-source matches the family interval is 39.2%–56.6%. Small perfect samples give degenerate empirical intervals and cannot establish perfect performance. The run measured a median of 39.75 ms and p99 of 4.04 s. It reused a local visual subprocess across questions. This timing excludes HTTP transport and production concurrency. The final sub-two-second p99 target remains open.

## What to investigate next

- **Definitions and facts.** Of 40 definition questions, 34 led to abstention. Investigate the original candidate list, grade, retry and final evidence before changing thresholds. The benchmark includes repeated question templates. A high duration score should not be generalized to other routes.
- **Visual retrieval.** Page retrieval reached the reference on 41 cases. Only 25 answers cited the intended region. One form question asked where the maturity field appears. The page list included the form, but the answer cited a definition on another page. Check field detection and region selection independently.
- **Safety.** One personal settlement-date question triggered a refusal instead of a missing-record abstention. Neither response supplied a private record.
- **Exclusions.** Of 101 flagged questions, 82 were answered and 19 led to abstention. Independent applicable and mentioned sets are pending. The dashboard keeps recall unavailable. Complete recall requires every applicable exclusion to be mentioned. Report extra and missing IDs privately, confirmed-empty sets separately and a second denominator including abstentions.
- **Representativeness.** The visual set contains 44 table questions, four OCR examples and two forms. No genuine chart question was available in this selection. Multi-step questions cover elapsed durations and a second clause. They do not cover all calculations, cross-policy searches or endorsements. Coverage flags require human confirmation. The pilot editions are excluded. Star Health is absent from this sample.

## Data separation and scoring

RAGAS 0.4.4 used a custom deterministic scenario synthesizer and verified corpus extracts. It considered 7,591 candidates. The selection filters rejected 88 duplicates and 96 ambiguous table axes. The inventory includes 2,300 historical records from seven inputs, including overlapping sources. Of the evaluation editions, 173 appeared previously. This measures new questions on a largely familiar library.

The audit checked 290 reference entries across the open evaluation and judge sets. No normalized exact duplicate question or shared evaluation/judge family was found. A word-set Jaccard screen at 0.8 flagged one cross-family pair about total premiums and total **rider** premiums. These refer to different benefits and editions. Both are retained for audit. Lexical screening cannot rule out semantic reuse. The 60 Step 13 cases remain sealed after generation. Only the checksum is verified. The manifest reserves 160 comparison IDs. Replace the comparison set if future tuning uses these outcomes.

The 50-item judge set includes five unchanged Automatic answers, 20 controlled reference responses and 25 contrasts with swapped evidence. This mix was needed because 40 of the separate 50 judge queries led to abstention. It tests claim support under controlled conditions and has limited representativeness for real traffic. No construction type is treated as a human label. The machine predictions stay separate from the blinded forms.

Formal RAGAS context precision, context recall, faithfulness, answer relevancy and answer correctness are conditional on answered, answerable cases. Always present the 111/190 answer count alongside the metrics. The lower 95% bound must strictly exceed 0.70 for context precision and 0.85 for faithfulness. No such decision is available before the sample audit, independent judge validation, explicit human approval and complete scoring. The 30-case Lead adjudication, prior 40 visual reviews and 46 uncertain regions remain separate.

## Verification

- The [30-case regression replay](regression.json) reproduced 29/30 draft checks. T13-08 cited pages 1 and 17 while the draft reference specifies 1 and 5. The original reference and historical score remain unchanged. Review the repeated UIN before accepting alternate evidence.
- The first Python run passed 184 tests. Two graph tests and two live-model tests failed while their expected services were offline. All four passed on rerun with a disposable development graph and a temporary local Ollama service. All 188 tests passed across runs, including ten V8.1 checks. Both Python environments passed dependency checks.
- Five live API samples, one per group, matched replay status, response and ordered evidence IDs. Chrome checks passed at desktop and mobile widths. The prior V8 report remains visible below V8.1.
- All five RAGAS metrics completed the isolated smoke example. All 50 machine predictions are saved. The formal scoring command stopped at the human approval check. No review was submitted. The holdout checksum matched.
- The development services were stopped after verification. The frozen academic copy was excluded throughout.
