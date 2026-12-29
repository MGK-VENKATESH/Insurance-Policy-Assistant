# PolicyLens V5 · T13 project audit through CO3

**Decision — ready for a local engineering demonstration. Academic acceptance remains open.** The corpus clears both scale targets. Reranking improved the historical benchmark on draft judgments. The most important unresolved risk is giving a coverage answer without all applicable restrictions.

Reviewed local main at 53bb3ad (v5.0.0), baseline 6d11f87, active snapshot 4cf379a7671f. Scope follows the project’s [V5 report](REPORT.md) and the course handbook 26AD52A1E, common §2 and T13 §§2–8, steps 1–7. The CO grouping below follows project documents. The handbook specifies milestones and steps. Separate classroom notebooks are excluded.

## 1. What is implemented and what remains

| Project area | Evidence of implementation | Outstanding acceptance work |
|---|---|---|
| CO1 · Charter, data and architecture, step 1 | [Charter](../charter.md), [source terms](../DATA.md), [274-document profile](profile.csv), [decision register](DECISIONS.md), CODEOWNERS and versioned configuration exist. | Confirm source permissions and reproducible acquisition, named contributors, main branch protections and mentor review. Complete the numerical cost comparison including local hardware and review effort. |
| CO1 · Baseline, step 2 | [Configuration](../../config/baseline.yaml) specifies 512 tokens, zero overlap, MiniLM, five results and Qwen2.5 3B. FastAPI /ask exposes baseline mode. Local baseline tag exists. [Trace test](trace-check.txt) captured six spans in an isolated receiver. | Demonstrate a fresh setup by another person in under 30 minutes and capture the required stage fields in a working Langfuse instance. GitHub’s synthetic demo does not reproduce the private corpus by itself. |
| CO1 · Questions and failures, steps 3–4 | [30 cases](questions.csv), [graded evidence](qrels.csv), local data/v5/cases.jsonl, six questions per category. [12 failure modes](../failures.csv) have priorities, trace references and fixes. | All 30 reviews pending. Cross-check both sets of 15, validate answers and IDs, include genuine aggregation or tool cases, reconcile V5 cases with the older eval/questions.jsonl and update all 12 review statuses against current traces. |
| CO2 · Parsing, chunking and contract, step 5 | PDF extraction, structure and page metadata, scan detection, OCR review, table supplements, fixed/overlap/structure comparisons and [retrieval API](../openapi.json). Filters include issuer, version, date, role and language. | Verify ten real pages against independent transcripts, audit numbers, headers and exceptions. Confirm whole-table and figure linkage. Show context recall change on the same 30 cases with consistent denominators. Boxes are approximate or absent and roles share local access. |
| CO2–CO3 · Measurement, step 6 | 1,860 draft questions, 180 paired cases across 19 editions, graded relevance data, ranx replay, confidence intervals, paired tests and generated README results. [Regression code](../../eval/v5/gate.py) replays frozen ranks. | Establish at least 100 reviewed retrieval queries, independently double-grade at least 20%, calculate agreement and adjudicate. The existing binary kappa helper measures answerability only. Add agreement on graded relevance. Make judged faithfulness and fresh latency part of PR acceptance. |
| CO3 · Hybrid retrieval and latency, step 7 | BM25, MiniLM, reciprocal rank fusion, optional BGE, [validation grid](../../config/current.json), depth experiments, exact edition-filtered vectors and Locust evidence. ADR-005/006 record the choices. | Re-evaluate with frozen human labels. Document weighting experiments, identifier and Indic token handling, and backend deviations. Measure the BGE-enabled endpoint at the same load as hybrid. Quantify contextual prefix cost. Justify exact search in place of ANN tuning. |
| CO3 · Application and domain controls | Local chat, follow-ups, edition selection and comparison, private PDF upload and OCR, evidence inspection, citation locations, refusal paths, history, settings, graph and experiment APIs and dashboard. | Independently verify each factual claim, page, edition, numerical value and applicable exclusion. Test incomplete evidence, truncation and reranking. Validate the experimental graph against independent relation labels. |

## 2. Corpus verification

I recomputed SHA-256 for all 274 original PDFs against the active manifest. All matched and hashes were distinct. All 274 structure indexes referenced the same source ID sets as their respective extracted documents. All 274 BM25 files were present. I counted 112,605 structure vectors, including 109,426 wording units and 3,179 rider units. The manifest records 5,822 pages and 248 wording editions plus 26 riders. Both handbook thresholds are met even excluding riders. These are source intervals, not rendered visual pages. Distinct files may represent editions of the same product.

| Insurer | Active documents including riders |
|---|---:|
| LIC | 167 |
| New India Assurance | 82 |
| HDFC ERGO | 24 |
| Star Health | 1 |

Representation is uneven. Check issuer-specific results before generalizing. Hash checks establish file consistency only. The public source release excludes private originals and local evaluation files. Keep private research artifacts backed up separately and document how an authorized reviewer can reproduce them.

## 3. What the evaluation supports

### V5 regression set

The current [recorded replay](replay.json) produced NDCG@10 of 0.6071 over 24 retrieval cases. Complete means all provisional gold IDs occurred in the top ten. Safety cases test the routing action separately.

| Category | Complete or correct | Mean NDCG@10 |
|---|---:|---:|
| Fact | 5/6 | 0.5436 |
| Exact | 6/6 | 0.6500 |
| Visual page lookup | 6/6 | 0.8859 |
| Two-clause routed | 1/6 | 0.3487 |
| Refuse or abstain | 6/6 | Outside retrieval scoring |

Investigate T13-01, T13-19 and T13-21 through T13-24. The [runner](../../eval/v5/replay.py) supplies the edition and explicitly splits two-part questions. Inspect the first stage losing each required ID, including interleaving, deduplication and the final top-ten cutoff. Record per-clause coverage before and after any change. Visual success verifies a page match only. It does not prove the correct row, amount or waiting period was returned.

### Historical paired test set

[Paired results](paired.json) cover 132 answerable test cases on draft labels. Repeated templates limit independence. These numbers come from a different workload than the 30-case replay.

| Retrieval method | NDCG@10 | MRR@10 |
|---|---:|---:|
| Fixed baseline | 0.5131 | 0.5388 |
| Hybrid | 0.5313 | 0.5021 |
| Hybrid plus BGE | 0.6037 | 0.6427 |

BGE versus fixed gained 0.0905 NDCG@10 (95% interval 0.0249–0.1594, p=0.0066, 69 wins and 46 losses) and 0.1039 MRR@10 (0.0139–0.1958, p=0.0313, 61 wins and 39 losses). Hybrid alone showed no significant gain on either metric. The historical context recall figures for fixed, overlap and dense structure were 0.7311, 0.7349 and 0.6477. Do not attribute reranker gains to chunking.

### Performance, OCR and evidence quality

- [Warm hybrid load](retrieval-load.csv) recorded 192 requests, zero failures, approximately 5.08 requests/s, p50 33 ms, p95 61 ms and p99 73 ms. This clears 100 ms for that workload only. BGE and generation were excluded. The separate warm 30-case replay reached 162.432 ms at p99. No full-answer p99 below two seconds has been demonstrated.
- [OCR review](scan-review.csv) flagged 74 pages. On 57, OCR added more than 20 characters. The other 17 need inspection. Extra characters do not prove accuracy. Controlled OCR results were 7.92% character error and 94.20% numeric-token recall. Research-corpus promotion remains gated by review.
- The [earlier exclusion audit](../v4/FAILURES.md) located 43 of 45 draft exclusion IDs in candidate pools. Adjudicate Q120 and Q125. Measure the share of coverage answers actually mentioning every applicable exclusion and verify the citations. A candidate hit does not guarantee a complete answer.

## 4. Recommended completion order

1. **Engineering and human review in parallel.** Trace the six incomplete cases, preserve clauses and exclusions in final context, and require a qualified answer or abstention when required evidence is missing. Independently review the 30 V5 cases and [two 120-row sheets](../upgrade/VALIDATION.md). Neither sheet currently contains an answerability label. Keep reviewers blind to predictions, freeze their work and adjudicate separately.
2. **Data and graph review.** Validate ten representative pages, review OCR and table candidates, annotate relations on 274 blind source spans and inspect the separate 100-mention sample. Report precision, recall and F1 from actual reviewed labels.
3. **Repeat controlled benchmarks.** Freeze the revised gold set. Compare fixed, overlap, structure, hybrid and BGE on identical cases. Report contextual recall, NDCG, MRR, confidence intervals, losses and answer-level exclusion recall. Load-test retrieval with BGE enabled and measure full answer latency separately.
4. **Release evidence.** Enforce the independent faithfulness gate, exercise tracing, update the failure catalogue, document reviewer roles and permissions, and demonstrate clean setup to the mentor.

## 5. Audit limits and later scope

Fresh checks included corpus reconciliation, five passing portable unit tests, JavaScript syntax checks, frozen regression, strict judged gate and annotation validation. The ordinary gate passed. REQUIRE_JUDGED=1 stopped because independent judgments are missing. The annotation validator also reported missing relation labels. [52 passing tests](checks.txt) are from the saved V5 run. Full inference, live UI, load tests, remote repository settings and external source availability were not rechecked in this audit.

T13 assigns **visual document RAG** as the extension. Steps 8–14 remain separate from this CO3 decision. They include visual page retrieval and 40-question evaluation, table computation, corrective routing, 200+ reviewed cases by Week 9, formal RAGAS evaluation, public tracing and alerts, deployment and the zero-shot comparison. The graph prototype and OCR alone do not satisfy the visual milestone.
