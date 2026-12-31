# PolicyLens V7.0 · Parsing quality and visual retrieval

Snapshot `4cf379a7671f` · 30 December 2026 · development measurements · human validation pending.

## Scope of the measured run

All 274 cleared public editions were checked against the active SHA-256 manifest. All 5,822 JPEGs were present and passed hash verification. The Docling and ColPali pilot covers all pages in six of those editions. Additional processing writes to the same development catalog. Use `bash ops/v7_build.sh status` for current coverage.

| Pilot wording | Edition ID | PDF pages |
| --- | --- | ---: |
| New India Senior Citizen Mediclaim, October 2021 | `46915f85ad9db8` | 27 |
| New India Yuva Bharat Health | `23c7acff75957f` | 54 |
| New India Flexi Group Mediclaim, October 2021 | `06ce9d2853da81` | 28 |
| LIC Jeevan Azad, V02 | `189d691d73a98d` | 25 |
| Good Health Policy Clause Old | `bb1896368b4b07` | 8 |
| Star Comprehensive | `0cbb29a799a24e` | 53 |
| **Total** | **6 editions** | **195** |

## Parsing quality

The [pilot audit](pilot-audit.json) is frozen at the start of expansion. The two parsers can describe the same physical table, so adding their grid counts would double-count some tables.

| Check | Native release, 5,822 pages | Docling, 195 pages |
| --- | ---: | ---: |
| Whole grids | 2,288 | 111 |
| Rows with column context, including headers | 26,281 | 1,571 |
| Nonempty cells with boxes | 61,861 | 3,873 |
| Cells with an explicit or header-derived unit | 4,809 | 429 |
| Spanning cells | 5,368 | 58 |
| Benefit table candidates | 1,432 | 82 |
| Waiting-period table candidates | 8 | 1 |

The native text pass found 6,796 definition candidates and 3,301 exclusion candidates. A further 80 native grids were classified as exclusion lists. Docling identified 303 definition and 186 exclusion candidates across its text and tables. These categories use wording patterns, so reviewers should check their semantic accuracy.

English Tesseract returned text blocks on 63 of 74 low-text pages. Eleven produced no text. Sparse pages may be blank or pictorial. The images stay available even then. Both SQL foreign-key and integrity checks passed. Among 65,734 stored cells, no value differed from its own cleaned source-grid entry and no box was outside its page under the one-point tolerance. This checks internal consistency only. A column can be assigned incorrectly in the source grid itself.

The first Docling run collided with an OCR write. Shorter OCR transactions and sequential phases resolved the lock. During expansion the Criti Protect grid on page 19 exposed a four-column declaration with five physical column offsets. Native extraction confirmed five. The parser now honours the offsets and rejects conflicting cell origins. The retry committed all 25 pages. Unresolved grids are kept as regions without numerical answers. Multi-page Docling items without one unambiguous page and rotated Docling editions are skipped in favour of native coordinates.

## Retrieval and cell identification

[Forty draft questions](../../eval/v7/questions.csv) were authored against the available policy wording. Reference cells come from the parsed sources. They have no independent human sign-off. Each run receives only the selected edition and question for ranking. The scorer uses the page and cell references after prediction. No page from a different edition can enter the ranking.

| Measurement | First run | After debugging |
| --- | ---: | ---: |
| Reference page in first five | 40/40 (100%) | 40/40 (100%) |
| Exact table cell | 28/32 (87.5%) | 32/32 (100%) |

[First run](initial-results.json) · [Re-run](results.json) · [Index and assistant checks](pilot-checks.json)

- Page Recall@5 is the fraction of the 40 single-page references appearing among the five highest ColPali scores for that edition. A question on an eight-page edition is an easier test than open-library retrieval.
- Cell accuracy requires a page hit, exact region ID, zero-based physical row and column, and a matching literal after whitespace and case normalisation. A wrong parser ID, missing answer or wrong amount counts as a miss. The eight non-table questions contribute only to page recall.
- V7-12 exposed a serial-number heading and alternative versus joint loss conditions. V7-23 could not distinguish an upper bound from an exceeding threshold. V7-27 returned the same amount in a duplicate parser grid. V7-32 selected a displaced serial number. The fixes interpret header variants, threshold and conjunction language, and prefer exact native tables where two grids overlap. The 40 page rankings stayed unchanged.
- The final scores are development-set results. The same labels informed the fixes. They cannot establish generalisation, VLM accuracy, the correctness of every extraction or independent human acceptance. A fresh, blinded sample is required for those claims.

## Reader and computation checks

Live local chat requests tested the daily room limit for one lakh, the ICU limit for 250,000, a missing sum insured, the congenital-disease exception, a septoplasty cell and Star's differential-billing footnote. The first two returned the daily and overall limits from the verified October 2021 table on page 8. The incomplete question requested the sum insured. The exception appeared in the row label on page 53 and the billing note on page 10. The page 9 septoplasty highlight was checked against the rendered source. SmolVLM exactly transcribed one of five visual requests. Four used labelled source extracts. The sixth request went through the existing room clarification. These checks expose the limitation of a small reader on dense or multiline cells.

The measured index took 565.798 seconds summed over 195 images. The minimum page-average cosine between original and restored int8 token vectors was 0.9999775. The exploratory MLX probe peaked at about 2.63 GB of MLX allocations. This excludes other services and system memory. The median warm ranking time was 73.65 ms across 40 requests and excludes worker startup, evidence selection, image checks and transcription. A separate cold local septoplasty call took approximately 7.8 seconds.

See the [decision record](ADR-003.md) and [operator guide](README.md).
## Full-library parsing update · 31 December 2026

The layout pass completed for 274 editions and 5,822 pages. Alongside the 2,288 original native grids, Docling stored 2,104 grids with 28,426 rows and 74,667 cells. The OCR recovery pass added two ruled lists with 60 physical rows and 240 cells. The SQL store therefore holds 136,768 boxed cells across parser representations. Some represent the same evidence twice. Four malformed Docling coordinates were excluded from cell lookup. No stored cell was outside its page or differed from its own parser's source string in the check after layout completion.

**Manual inspection queue.** 46 regions across 34 pages in 20 editions lack a dependable grid. Some include low-resolution factor tables where OCR gave inconsistent digits at different image scales. All 46 image previews opened in the local verification run. The interface shows the original image for an uncertain table and declines to supply an unverified figure. Two recovered procedure lists retain the OCR warning because punctuation and word spacing can still differ. Full layout coverage refers to pages processed, not a claim of perfect table extraction.

**Throughput.** The first expansion ran at reduced priority. After 555 vectors the run resumed with normal scheduling and a temporary macOS idle-sleep assertion. Fewer synchronizations between MLX operations preserved the test page's vectors exactly. Three timed runs of each scheduling approach gave medians of 2.35 and 2.22 seconds respectively. Exact equivalence across the whole corpus was not measured.
