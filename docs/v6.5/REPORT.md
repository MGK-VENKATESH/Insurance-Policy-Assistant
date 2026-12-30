# PolicyLens V6.5 | Retrieval and room rent

Local engineering release for T13, based on 340293a and snapshot `4cf379a7671f`. [Roadmap](../v6.4/POST-V6.4-ROADMAP.md) · [Measured scorecard](../../README.md#v65-measured-results) · [Configuration](../../config/v65.json)

**Decision.** Use prepared hybrid retrieval by default. Offer TinyBERT at depth three for fast reranking and keep the ten-candidate BGE option for comparison. The warm TinyBERT experiment met the retrieval target. The full BGE path and first-request performance still need work. Development labels cannot establish formal acceptance.

## 1. Source audit

[Source register](source-register.csv) · [Inventory](inventory.json) · [Issuer and reuse notes](../DATA.md)

Checked all 274 PDF hashes and reconciled release fields with the local active CSV and V6.2 profile. The release contains 248 wording editions and 26 riders. The scan preserved 112,605 text units and 2,288 table grids. One Star copy has no collection date. Eighteen editions lack a UIN and version, and all 274 lack a confirmed effective date. The 47 candidate pairs from the [prior audit](../v6.2/DATA-COUNTS.json) are flagged, with both members retained. The local unheaded.csv work list identifies 22,507 spans by page and original character offsets. No guessed headings or dates were added.

Edition `4c020b462198ab` lists zero tables in the manifest. The original lines_strict detector reproduced 3, 2, 5 and 1 grids on pages 1, 3, 5 and 6 respectively. All eleven matched the extracted cells and coordinates within one PDF point. The general detector differed on these dense, ruled pages. A form box can also be identified as a table. Use the separate extracted count for navigation and preserve the discrepancy for a future reviewed snapshot. Do not change the hash-bound manifest in place.

## 2. Baseline and question staging

[Tagged run](baseline.json) · [Paired comparisons](paired.json) · [Draft failure catalogue](FAILURES-draft.csv)

The baseline tag resolves to `6d11f870ed5ce663488570369146ea3124b598d9`. The replay extracts that Git archive into a temporary directory, verifies its config, creates its own SQLite database and runs its own FastAPI /ask code. Only the question, edition and case ID enter from the current pack. The original application also requires its historical lab and subset files. Its fixed splitter uses 512 tokens, zero overlap, MiniLM and at most five windows. Qwen2.5 3B runs in local Ollama. The saved digest identifies the model. This checks the tagged code in the existing Python environment. Independent installation timing remains unverified.

All 30 requests completed. Twenty-four returned five windows, two had fewer available windows and four stopped before retrieval. Twenty-two produced prompts and five returned text with evidence. The answer strings matched the earlier replay, including abstentions. Twenty-three nonempty rankings matched and three routes stopped in both runs. The archive stopped on T13-13 where the earlier replay retrieved. It retrieved on T13-28, 29 and 30 where the earlier replay stopped. These differences matter when comparing the old service with the fixed-window retrieval-only experiment.

The 30 questions and graded qrels are staged in a private, content-addressed Appendix A.3 directory. Running the draft export twice verified unchanged files and the original eval/questions.jsonl checksum. The adjudicated path separately calls the existing A, B and Lead gate. It cannot silently substitute draft grades.

## 3. Retrieval experiments

[Development results](quality.json) · [bm25s API experiment](sparse.json) · [Load results](load.json)

**Labels and units.** The validation split has 44 positive questions across six editions. The 30-case draft suite has 24 positives in 12 product families plus six safety cases. Each method receives the same text and edition. Exponential-gain NDCG credits a source only once. MRR uses the first grade-three hit. A fixed window may contain multiple IDs. Visual cases use page-level relevance, which does not test cell interpretation. The current router matched all six draft safety actions without retrieval.

**Paired analysis.** Ranx cross-checked the draft rankings. The actual tagged service achieved NDCG@10 0.4772 and MRR@10 0.5535 with its original top-five limit. The stopped positive receives zero. TinyBERT top three reached 0.8246 and 0.8738. The paired gains were 0.3474 and 0.3204. With 4,000 product-family bootstrap draws, the 95% intervals were [0.2487, 0.4954] and [0.1675, 0.5228]. Two-sided Wilcoxon p-values on the 12 family means were 0.00195 and 0.00391. These exploratory tests compare complete retrieval paths with different budgets, include routing effects and use provisional labels. No multiple-comparison correction or independent academic sign-off is claimed. The earlier fixed-top-ten score answers a different question.

**Reranker trade-off.** TinyBERT top three reached validation NDCG@10 0.8130 against 0.8055 for BGE top ten. On the separate draft positives BGE reached 0.8579 against 0.8246 for TinyBERT. The failure catalogue compares BGE with TinyBERT and leaves unmeasured answer checks blank. Three positives lacked direct evidence in the first three TinyBERT hits compared with one for BGE. TinyBERT changed 82 of the 175 fresh hybrid response digests.

**Exclusions.** All 220 validation and 120 draft-positive retrieval calls reproduced the complete independently recomputed restriction lists. All five strategies retrieved ten of ten validation question–exclusion references in their top ten. Eight of those ten appeared in the exclusion list. The other two refer to the same waiting-period span, `cadabc9ef9b0a7:15:1820`. Keep that labeling issue open. The draft regression file has no independent applicable-exclusion judgments. Neither candidate retention nor a whole-page match demonstrates complete answer-level exclusion recall.

## 4. Load and startup

Three Locust clients targeted five requests per second on loopback. Each recorded HTTP duration includes queuing and response transfer. New requests use unique edition and question pairs. The query embedding may have been cached. Each engine had one separate initial request. TinyBERT ran first, then hybrid on the same process. Repeats verified cache hits against the miss fingerprints. Percentiles use nearest rank. Zero request failures occurred in the listed runs.

| Test | n | Achieved req/s | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|
| TinyBERT top three, serial encoder | 175 | 5.025 | 38.687 | 91.050 | 107.430 |
| TinyBERT top three, batched | 175 | 5.011 | 36.924 | 76.662 | 88.767 |
| TinyBERT repeat | 300 | 5.048 | 8.341 | 10.264 | 14.524 |
| Hybrid, batched | 175 | 5.025 | 21.637 | 36.474 | 40.846 |
| Hybrid repeat | 300 | 5.049 | 8.840 | 10.709 | 12.187 |
| TinyBERT on distinct editions | 238 | 5.016 | 41.391 | 55.167 | 67.114 |
| BGE top ten on a fresh server | 36 | 3.981 | 616.936 | 1489.921 | 1720.184 |

The first TinyBERT request on the batched server took 154.667 ms. The first full BGE request took 4284.317 ms including lazy model initialization. Separate fresh processes handled the distinct-edition trial and the ten-candidate BGE trial. Locust measured a smaller BGE sample, so its p99 is the maximum. There were no differences in 175 new response digests per engine across serial and batched runs. Batching groups at most three incoming library query embeddings with a 3 ms collection window. Candidate lists, filters, source verification and response caching stay per request. Rankings include the engine and depth in the cache key. These timings exclude answer generation, visual parsing, PDF uploads and human review.

## 5. Room rent pilot

Open **AI Assistant → Automatic**. Ask for the daily room rent limit and confirm the effective date. New India Senior Citizen Mediclaim has two indexed PDFs with UIN \`NIAHLIP21315V022021\`. Only the 1 October 2021 PDF has a verified calculation. The assistant gives the wording and asks for a missing sum insured. A follow-up such as “What about ICU?” uses the same confirmed edition and amount. A new chat starts without that context.

The lookup checks the edition, PDF SHA-256, SQLite snapshot, table fingerprint, header, raw PDF grid and exact source offsets. It verifies a unique rate inside the selected row and column. The preview highlights the phrase inside the shared cell on page 8. The source links cover the scope, procedure-specific limits and annexure references on pages 8, 9, 23 and 25. It declines unsupported editions and fails closed on a mismatch. The amount stays out of the preview URL. Conversation text and calculation details follow the local history setting. This is one deterministic pilot. It cannot establish a payable claim, detect endorsements or replace the broader visual retrieval benchmark.

## Decisions

**ADR-005 update.** Retain the active equal-weight RRF constant 20 and depth 20 per query part. The historical settings in the original ADR apply to an earlier experiment. Use the [prior validation sweep](../v6.4/validation.json) for sensitivity. bm25s 0.2.14 with Lucene scoring is available via the optional process flag. It scored 0.7591 NDCG@10 after fusion versus 0.7645 with prepared rank-bm25. Its sparse-only recall was 0.7614 versus 0.8182. Keep the prepared default. Its scores matched the unoptimized rank-bm25 arrays exactly. Both engines passed the alphanumeric, dotted identifier, Hindi and Telugu probes. The active release has no detected Indic text, so these are token tests. A title, section and clause prefix would add 7,174,216 UTF-8 bytes before re-embedding. No contextual LLM calls were made. The prefix remains disabled.

**ADR-006 update.** Exact normalized NumPy dot products operate inside the selected edition. The six validation partitions contained 189–914 vectors. The median score-only dot product took 6.188 microseconds on this run. This excludes encoding, sorting, I/O and HTTP. No approximate index is active, so ANN tuning parameters do not apply. Reconsider an ANN backend for much larger permitted search partitions.

## Remaining work

1. Keep the full BGE latency miss visible. Test a smaller BGE-compatible deployment or acceleration on identical inputs. Recheck startup and end-to-end latency separately.
2. Continue with the multi-edition visual pipeline and visual question suite in the [roadmap](../v6.4/POST-V6.4-ROADMAP.md). Review rights, provenance gaps and table semantics before release.
3. Resume Lead adjudication when available. Then run the 120-question retrieval protocol, coverage, OCR, table and faithfulness checks. Preserve the existing review store. Confirm the validator account and perform three calibration runs before making an academic release claim.

[Reproduction commands and CI](REPRODUCE.md) · [Checkpoint](PROGRESS.md)
