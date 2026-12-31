# PolicyLens V8.0 · Development verification

**31 December 2026 · public snapshot `4cf379a7671f` · V7 reference commit `65d01a5`**

The V8 workflow ran locally with the V7 indexes. All results below use development questions or draft labels. No human grades were inferred, changed or submitted. Independent answer correctness, exclusion recall and formal milestone acceptance remain open.

## What the tests measured

| Check | Result | Interpretation |
| --- | --- | --- |
| [Routing](calibration.json) | 40/40 expected routes | Scripted examples written alongside the rules. No independent accuracy estimate. |
| [Tool execution](tools.json) | 21/21 required exclusion scans completed | All 40 cases replayed in the permitted October 2021 edition. No required tool missing and no unexpected calls on stopped requests. |
| [Grading](calibration.json) | 36/40 expected actions | In-sample score on a separate set of 40 question and passage pairs. Four answerable examples retried. |
| [V7.1 visual comparison](../v7.1/REPORT.md) | 6/40 text only, 37/40 Automatic | Page, value or region match conditional on an answer. A source match cannot establish full correctness. |
| [T13 regression](regression.json) | 29/30 combined checks | 23/24 source matches and all six negative checks. All 30 expected actions and applicable literal or arithmetic checks matched. |
| Timing | 36.55 ms median and 14,833.92 ms p99 | Workflow time on the 30 cases. The under-two-second target remains unmet. |

The 40 routing examples returned 10 answers, 22 abstentions, four clarifications and four refusals. The test checks that the requested tool ran even when the selected edition lacked evidence. In a separate local smoke test the day-one maternity text screen checked 274 editions and found no explicit qualifying wording in a single interval. It abstained. This cannot determine which policies provide that benefit.

### Routing matrix

Each row is the expected primary action and the columns are observed actions. SQL means a direct calculation. A page search that subsequently verifies a cell in SQL retains its initial visual route.

| Expected | Hybrid | Visual | SQL | Duration | Aggregate | Clarify | Refuse | Personal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hybrid | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Visual | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| SQL | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 |
| Duration | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 |
| Aggregate | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| Clarify | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| Refuse | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| Personal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |

### Grading and recovery

The [calibration script](../../eval/v8/calibrate.py) pairs unique questions with real clauses and tests thresholds in 0.05 increments. It maximizes correct actions minus three times the number of answers given on insufficient evidence. Ties favour more correct actions, then higher thresholds. The selected boundaries were 0.25 and 0.90. The scoring signal combines lexical and structural matches. Calibration focused on text, so visual and SQL confidence remain provisional.

| Expected | Answer | Retry | Abstain |
| --- | ---: | ---: | ---: |
| Answer | 12 | 4 | 0 |
| Retry | 0 | 12 | 0 |
| Abstain | 0 | 0 | 12 |

The four extra retries involved day care, ambulance, illness and death benefits. The retry limit is one. Tests simulated a temporary search failure followed by successful recovery, persistent failure followed by abstention and a failed exclusion search that blocked the answer. V7.1 also recorded one successful fallback from text to visual plus SQL and one unsuccessful text retry.

## T13 regression and catalogue

The [baseline](../../eval/v8/baseline.py) used the earlier hybrid quotation path. V8 used the same 30 prompts, selected editions and local sources with quotes enabled. The replay excludes browser rendering and optional conversational generation. A positive check requires all reference IDs among primary evidence. For the six visual cases the target is a page plus a literal value. For the six duration cases the reference arithmetic and units are checked. Negative cases require the specified refusal or abstention and have no gold source IDs.

| T13 group | Earlier source matches | V8 source matches | Newly matched IDs |
| --- | ---: | ---: | --- |
| Facts | 4/6 | 6/6 | 02, 04 |
| Exact wording and identity | 2/6 | 5/6 | 07, 11, 12 |
| Visual values | 2/6 | 6/6 | 13, 14, 17, 18 |
| Duration calculations | 0/6 | 6/6 | 19–24 |
| All positive cases | 8/24 | 23/24 | 15 additional matches, no lost matches |

The earlier path produced 13 partial responses, 14 abstentions and three refusals. V8 produced 24 answers, three refusals and three personal-record abstentions. The old p99 was 71.73 ms. It omitted the visual reader and often returned partial answers or abstentions. The new p99 includes model startup and local visual processing. These timings are diagnostic and do not constitute a concurrent load test.

For all 12 retrieved questions flagged as coverage-related, the output contains a completed exclusion scan. T13-13 found zero candidates. An empty candidate set leaves applicability unresolved. The six stopped requests needed no search. The [per-case audit](regression.json) includes scan counts, candidate counts, ranking diagnostics where available, tool paths and evidence IDs. Exclusion recall needs an independently adjudicated set of all applicable exclusions per question.

### First failures and follow-up

| Case or risk | First stage | Evidence and action |
| --- | --- | --- |
| T13-08 | Citation selection | Both runs missed the exact draft source set. The returned title on page 1 and UIN on page 17 identify the expected edition. The draft specifies the repeated UIN on page 5, ranked third. Retain the discrepancy for independent adjudication. |
| Clause plus explicit UIN | Query preparation | Confirmed a premium question could be diverted by a matching identifier. The API and chat adapter now check the UIN before removing it from clause search. A regression test checks both correct and conflicting editions. |
| Wrong rate or year | Cell selection | Explicit plan, amount, year, page and column checks avoid selecting a similar bonus grid. The six original T13 visual values now match. Uncertain grids still need inspection. |
| V7-18 | Retrieval and retry | The text path located page 53 but could not establish the table condition. A second text pass abstained. A future fallback should distinguish a row-specific exception from ordinary duration text. |
| V7-36 and V7-38 | Region alignment | The pages matched, but Docling returned different IDs from the draft form and image references. Verify bounding boxes before declaring equivalent regions. |
| Reader uncertainty | Transcription | 12 of 36 visual calls confirmed the string. The other 24 were labelled source-only. Inspect highlighted evidence, especially OCR and exceptions. |
| Latency | Visual inference | The 40 automatic comparisons had a median of 10,799.78 ms and p99 of 21,200.18 ms. Profile reusable reader processes and measure cold and warm calls separately before claiming performance readiness. |
| Missing evidence types | Dataset | Only one scan and one photograph were available in the 40 cases. A real chart-value case and a fresh held-out set remain needed. |
| Privacy and scope | Data access | Scope, wrong-edition requests, unsafe passage filtering, private upload IDs, API log redaction and SQL address checks have automated tests. The application remains a single-user loopback system. The reader role is a local access boundary. There is no multi-user isolation guarantee. |

## Verification and deferred review

- All 178 Python tests passed. Five existing SWIG deprecation warnings were reported. Dependency checks, compilation, launcher syntax, JavaScript parsing, Git whitespace checks and the historical V6.5 report check passed.
- Chrome on disposable local storage verified the Automatic answer against the API, exclusion details, evaluation panel, reload, visual sidebar, original PDF page, highlighted crop and mobile width. Both local preview processes were stopped. Python reported a resource-tracker semaphore warning on preview shutdown. The servers released their ports.
- The prepared development service reported version 8.0.0 with 274 editions, 112,605 text units, 5,822 visual pages, TinyBERT and prepared retrieval. Ollama and Neo4j responded to local port checks. The V7 image index was reused. Chrome verified Overview, Evaluation & Quality, reload and Visual Document RAG on the live port 8130 after restart.
- The [run instructions](README.md) describe reproduction. For future independent review, copy `.runtime/v8/routing-blank.csv` and `.runtime/v8/grading-blank.csv` to separate private reviewer files. Keep proposed labels hidden during annotation. Adjudicate remaining T13 disagreements, verify the 40 visual cases and inspect the 46 uncertain grid regions on 34 pages. No review is required to run the development dashboard.
