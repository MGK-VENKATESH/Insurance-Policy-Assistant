# PolicyLens | OCR and CO1–CO3 review

Reviewed RAGS_26AD52A1E_Projects_Handbook.html, common §§2.1–2.7 and T13 §§1–9, against release 4cf379a7671f and the local PDF application. The handbook organizes delivery by weeks and steps. The CO grouping below follows the existing six labs. Steps 1–7 are the immediate foundations. Later milestones are separated below.

## OCR delivered

Upload a readable, unlocked English scan via **Attach PDF**. The local upload route keeps the original PDF, OCR text, page number, offsets and token lists together in SQLite. The citation identifies the physical PDF page, which can differ from a printed page number. The page opens from the citation. Scans with only a sparse native header are OCR candidates. Blank or unreadable pages are flagged. Reusing an older upload upgrades its index without creating another file. Personal uploads stay outside the verified corpus, graph and benchmark.

PyMuPDF 1.26.4 runs Tesseract locally with tessdata_fast English language data. On a fresh install run `bash ops/ocr.sh` once. The installer verifies the data checksum. No document leaves the device for OCR. Do not use personal documents for public traces. Keep a redacted copy for testing.

| Check | Result |
|---|---|
| Browser, fictional three-page image-only policy | Correct 73-day value on page 2, exclusion on page 3, saved-file reuse and missing benefit tested in [browser log](browser.log) |
| Character error rate | 2,426 edits / 30,634 reference characters = 7.92% |
| Exact numeric tokens recovered | 130 / 138 = 94.20% |
| Numeric precision | 130 / 139 = 93.53% |
| OCR execution time | 10.21 seconds for ten pages, excluding rendering the test inputs |

The [reproducible check](../../eval/ocr_check.py) renders pages from ten different policy editions at 160 dpi without their text layers, then reads them with the upload OCR engine. It picks the first qualifying page with 700–5,000 normalized characters and five or more numbers per selected document. It uses three editions each from LIC, New India and HDFC ERGO and one from Star. The reference is machine-extracted native text. Character differences include reading-order changes. Numeric matching uses exact per-page token counts, so it cannot identify a correct number under the wrong column. See [measurements](quality.json) and [review queue](review.csv). These are controlled rasterizations, not independent validation on photocopies. Faint, tilted, handwritten, multilingual and complex table pages require further review.

## Prioritized updates

| Priority and area | Current evidence | Next action and acceptance check |
|---|---|---|
| P0 · T13 §8, all COs | All 180 saved hybrid rankings reproduced. 43/45 draft exclusion IDs appeared in the pool. Published CO3 paired BGE answer-level exclusion recall was 44.4% under its earlier scoring rules. | Review Q120 and Q125, label all applicable exclusions separately and score complete coverage answers. Require explicit limitations or abstention when an applicable exception cannot be established. Candidate recall and answer recall have different denominators. |
| P0 · CO1, Steps 1–2 | Charter, terms, 74-row historical profile, ADRs and a working baseline generation example exist. No local baseline tag or CODEOWNERS found. | Reconcile the profile and terms against active editions, complete the cost comparison and role assignments, verify repository protections, freeze the baseline, add Langfuse 3.x stage traces and time an independent setup. |
| P0 · CO1, Steps 3–4 | The frozen 30 and 12 failure rows exist. The cases have six negative categories combined but do not explicitly establish six questions of each required type. | Cross-check six factual, six exact, six visual, six routed and six unanswerable cases with references and graded IDs. Preserve historical files and record each failure's first missing evidence stage. |
| P0 · CO2, Step 5 | 248 wording editions, 26 riders, 5,822 pages and 112,605 source intervals. Three chunking strategies exist. Upload OCR is separate. | Audit 74 low-text page flags in the verified corpus. Run human checks on genuine scans. Record a separate new snapshot before revising corpus OCR. Distinguish source intervals from unique structured retrieval chunks and preserve tables, headers and regions. |
| P1 · CO2, Steps 5–6 | OpenAPI, edition filters, 180 lab cases and 1,860 draft questions. Local [30-case gate](gate.txt) passed on archived traces. | Add role, ACL, language and bounding-box fields to the retrieval contract. Double-label at least 20% of 100+ graded queries, calculate Cohen’s κ, verify ranx 0.3.x parity and generate the README scorecard. CI should run unit tests and evaluate current outputs, judged faithfulness and latency with tolerances. |
| P1 · CO2/CO3, Step 7 | Paired fixed vs hybrid+BGE NDCG@10 .513 → .604 and MRR .539 → .643. The published significant NDCG gain is over hybrid, a different comparison. | Test both ranking gains directly against the frozen baseline. Record depth, weights, tokenizer choices, contextual retrieval cost and revised ADRs. The handbook specifies bm25s or Elasticsearch/OpenSearch. Existing code uses rank-bm25. |
| P1 · CO3 performance | Historical 5 requests/s wall p99 was 101 ms. V4 mixed API p99 was 7.79 s on 18 requests. These measure different paths. | Repeat warmed and cold retrieval and complete generation separately at stated load using Locust or k6. Verify retrieval p99 below 100 ms and end-to-end p99 below 2 s. Exclude offline ingestion time. |
| P1 · CO3 labs 5–6 | Neo4j and GraphRAG experiments exist. | Complete blind relation review and report precision, recall, F1 and ranking losses. Retain the six labs. T13 specifically assigns the visual extension. |
| P1 · T13 domain controls | Local source checks, input guards and refusal tests exist. Uploaded OCR retrieval uses lexical search. | Test numeric corruption, injected document instructions, redaction canaries and isolation. Consider per-upload dense retrieval and reranking alongside BM25. Keep private material out of shared experiments. |

## Later T13 work

- Steps 8–9 require layout-aware tables and rows, ColPali page indexing, a vision model, page and region citations, 40 visual questions, recall@5, cell accuracy and paired comparisons with costs. OCR alone does not satisfy this requirement.
- Step 10 requires a LangGraph router and calibrated CRAG grading with typed text, table and exclusion tools.
- Steps 11–12 require 200+ audited cases, validated judges and lower 95% RAGAS bounds above 0.70 context precision and 0.85 faithfulness, alerts and 50+ approved public traces.
- Steps 13–14 require held-out self-correction and zero-shot comparisons, measured citation accuracy, a deployment and security review, release evidence and a 3–5 minute demo.

See [CO3 scores](../CO3-report.md), [V4 measurements](../v4/REPORT.md), [human validation procedure](../upgrade/VALIDATION.md) and [Python checks](tests.txt).
