# Corpus profile and evidence audit

Snapshot `4cf379a7671f`. [Source conditions and download procedure](../DATA.md) · [Per-edition profile](PROFILE.csv) · [Counts and review pairs](DATA-COUNTS.json)

## Verified locally

The audit covered every edition in the active manifest. It checks the file hash, extracted page and unit digests, exact source offsets, page sequence, matching IDs in each sparse and dense shard, and the shape, type and norm of every vector. The four issuers contribute 167 LIC, 82 New India Assurance, 24 HDFC ERGO and one Star Health edition.

| Inventory | Observed |
|---|---:|
| PDF editions | 274 |
| Wordings / riders | 248 / 26 |
| Source pages | 5,822 |
| Unique normalized text hashes | 274 |
| Text spans and matching 384-dimensional vectors | 112,605 |
| Extracted words | 3,029,530 |
| Pages containing extracted table rows | 1,814 |
| Pages with images | 1,558 |
| Pages with fewer than 90 normalized characters | 74 |
| Sparse pages with an image occupying at least 65% of page area | 2 |
| Possible figure pages after repeated image filtering | 29 |
| Spans without an inherited heading | 22,507 |

The source language is recorded as English detected. The check found no text in the tested Indic Unicode range. A language signal can miss text in an image. The scan and figure counts are screening signals. Table grids can contain merged cells or repeated headers. The page tags are useful for inspection and do not establish extraction accuracy.

## Inspect the separate structural index

The private SQLite file under `data/v62/4cf379a7671f/elements.sqlite` uses FTS5 to find pages, whole table grids and image records. The build keeps page coordinates, edition links, section and clause hints from mapped source rows, and adjacent text blocks for manual checks of units or footnotes. It records page-only locations when no heading can be justified. The 2,288 grids include 1,978 with source row links. The 2,979 image occurrences include logos. None count as extra semantic chunks. Page image embeddings and a validated visual answer path belong to the later T13 extension.

```bash
.venv/bin/python -m ingest.provenance62 check
.venv/bin/python -m ingest.elements62 check
.venv/bin/python -m ingest.elements62 find --policy 189d691d73a98d --kind table --query premium --limit 2
```

Use `build` instead of `check` on an authorized fresh installation with the existing snapshot. It verifies the new database before replacing the previous structural index. Use `--full` only locally. Edition `4c020b462198ab` lists zero tables in the manifest and eleven in its extracted JSON. Verify those pages against the PDF before promoting a corrected manifest.

## Human review

1. Use the profile's page ID columns to inspect flagged pages in the original PDF. Record header scope, plan variants, units, footnotes and visible figures. Keep observations separate from the reference text for the ten blind OCR pages.
2. Inspect the 47 pairs in the counts file. Seventeen share a UIN and 34 reach a Jaccard similarity of at least 0.90 on sets of five-word shingles. Four pairs meet both conditions. Preserve editions with materially different conditions and record your reasons. No document was deleted.
3. Verify the 18 missing UIN/version entries, all 274 unknown effective dates and the undated Star copy using issuer evidence. A retrieval date is a different field. Record unavailable values as unknown. Obtain any required reuse clearance before redistribution.
4. Rebuild a new version if any source content or evidence ID changes. Retain the previous snapshot and review record for audit.
