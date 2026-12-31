# V7.1 · Text-only and automatic answering

Local, paired development run on the V8.0 workflow. Both arms used the same 40 questions, edition scope, verified extracts and exclusion guards. The text arm disables page and SQL routing. The automatic arm may select text, SQL or visual evidence. The separate V7 baseline is for regression diagnosis.

## Reference matches

| Evidence | Cases | Text | Automatic | Difference (pp) | Paired 95% interval (pp) |
|---|---:|---:|---:|---:|---:|
| Form field | 4 | 0 | 3 | +75.0 | +25.0 to +100.0 |
| Paragraph | 2 | 2 | 2 | +0.0 | +0.0 to +0.0 |
| Photograph | 1 | 0 | 0 | +0.0 | Single case |
| Scan | 1 | 0 | 1 | +100.0 | Single case |
| Table cell | 32 | 4 | 31 | +84.4 | +71.9 to +96.9 |
| Overall | 40 | 6 | 37 | +77.5 | +65.0 to +90.0 |

A match requires an answer and the reference page. Tables also require the literal reference value in both source and response. Forms require the region or exact field wording. Image location tasks require the region. Paragraphs use page agreement only. Text may quote a row with several values. A match alone cannot establish correct interpretation, applicability or completeness. Source-only transcriptions count if they meet these rules.

Intervals use 10,000 paired bootstrap draws with a fixed seed. These cases informed debugging. Small groups, repeated editions and the photograph limit what can be inferred. The photograph supplies no chart-value evidence. A cleared chart and fresh blinded questions are still needed.

## Local execution

| Arm | Median ms | p99 ms | Abstentions | Image tokens observed | Missing token counts |
|---|---:|---:|---:|---:|---:|
| text | 120.06 | 1890.82 | 32 | 0 | 0 |
| automatic | 10799.78 | 21200.18 | 1 | 4480 | 0 |

Automatic invoked visual retrieval 36 times. The reference page appeared in the returned top five on 36/40 cases and exact physical cells matched on 30/32. These are end-to-end route counts. A skipped visual search earns no ColPali hit.

Visual storage totals 2138.5 MiB for rendered pages, vectors and SQLite, excluding model weights and base PDFs. No paid API calls. Electricity and hardware cost were unmetered. Image tokens count SmolVLM image placeholders, including detail crops. Timings include worker startup, local reading and grading, excluding HTTP and browser display.

Losses against text-only · none in this run

See [per-question IDs, citations, timings, reader and costs](paired.json). Full answer pairs remain local under the ignored runtime directory.
