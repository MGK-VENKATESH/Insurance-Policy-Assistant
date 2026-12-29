# Corpus audit and source verification

Release 4cf379a7671f uses [active.csv](upgrade/active.csv) and data/manifest-4cf379a7671f.json. The manifest is authoritative. A document ID is the first 14 SHA-256 characters. Evidence IDs append the one-based PDF page and zero-based character offset. Use end offsets from the extracted JSON to reconstruct quotations. Units are unique normalized source spans within each edition. Clause numbers, inherited headings, categories, English detection and tags are heuristic. Null dates and codes remain unknown. Product sector is separate from insurer registration sector. Some legacy file titles remain generic.

## V6.2 reproducibility and reuse record

The [release profile](v6.2/PROFILE.csv) lists every source URL, retrieval date if known, issuer, edition ID, file digest, language signal, and page flags. The [audit](v6.2/DATA-AUDIT.md) gives the counts and review procedure. The [cost decision](v6.2/ADR-001.md) uses this release. No extra publication permissions or customer data were supplied for this work.

The project revisited the following website terms on **29 December 2026**, the project Mac's local date. These are short excerpts and operational decisions. A web page cannot establish clearance for every individual file.

| Issuer key | Evidence | Project decision |
|---|---|---|
| lic | [LIC copyright policy](https://www.licindia.in/web/guest/copyright-policy) says “Material featured on this site may be reproduced free of charge in any format or media without requiring specific permission.” | Check each edition for separate notices. Retain accuracy, attribution and context. Exclude third-party material unless independently permitted. |
| nia | [New India terms](https://wwwtr.newindia.co.in/terms-and-conditions) include “Material featured on this site may be reproduced free of charge in any format or media without requiring specific permission.” | Keep attribution, context and accuracy. Exclude separately owned content. The prior review on 28 December and the indexed issuer page agree. Direct access timed out during this recheck. |
| ergo | [HDFC ERGO portal terms](https://customer-portal.hdfcergo.com/terms-conditions) specify “my own personal, non-commercial use.” | Keep to private study. Automated reacquisition is disabled here. Seek approval before sharing or extending use. |
| star | [Star Health terms](https://www.starhealth.in/terms-of-usage/) specify “own personal, non-commercial use.” | The local study copy lacks independent byte verification and an acquisition date. Keep it out of redistributed materials. Resolve provenance and use rights with the issuer. |

**Public traces.** Use synthetic example data and aggregate measurements only. Exclude policy text, original files, screenshots of wordings, live user queries, answer payloads, personal details, review records and credentials from shared traces. No upload folders, chats or review databases feed the corpus profile. User submissions remain separate from this frozen inventory. Do not share documents or derived datasets until the owners confirm the permitted scope. Keep the source ledger and checksum history even if access later changes.

### Reproducing this inventory

From the project root, use the project Python environment with PyMuPDF 1.26.4, NumPy 1.26.4, requests and pytest. The report uses the active data already on the Mac.

```sh
.venv/bin/python -m ingest.provenance62 check
.venv/bin/python -m pytest -q tests/test_v62_provenance.py
```

The first command recomputes the [release counts](v6.2/DATA-COUNTS.json) and CSV in memory and fails on a difference. Run `profile` in place of `check` only to regenerate both reports deliberately. Review the resulting diff. Neither operation rewrites the active index.

**Independent source checks.** A mentor can take a clean copy of the code and the profile alone. Confirm the issuer terms and access rules first. Use the `source` column for manual acquisition. Place a permitted copy at `data/verification62/<id>.pdf` using the 14-character document ID from the same row. The following commands first stage an example from the LIC allowlist and then verify its exact bytes. Skip the first command when using a manual copy.

```sh
.venv/bin/python -m ingest.provenance62 fetch --issuer lic --id 189d691d73a98d
.venv/bin/python -m ingest.provenance62 verify-copies --id 189d691d73a98d
```

Omit `--id` to process all rows for an allowed issuer (`--issuer lic` or `--issuer nia`). The downloader checks robots rules and pauses between requests. Unavailable rules, disallowed URLs, redirects, HTTP errors and checksum changes halt the run. Resolve these with the issuer. Do not bypass restrictions, substitute a newer edition or overwrite the historical file. For HDFC ERGO and Star Health use only individually permitted manual copies. Run `verify-copies` without filters to check the entire staged inventory. These commands verify source PDFs only. They never install a snapshot, rebuild indexes or modify labels. A complete re-download on a separate computer remains unverified.

## Historical source decisions

[Registry of 31 leads](../config/insurers.json) · [IRDAI directory](https://bimabharosa.irdai.gov.in/Home/UnclaimedAmount) · [Galaxy issuer details](https://www.galaxyhealth.com/contact-us). The directory supports identity checks. Current registration and permission for every lead have not been independently certified. No permission is inferred from public availability. Keep study materials local, preserve copyright notices and check permissions before sharing or retraining.

- [LIC](https://www.licindia.in/web/guest/copyright-policy) and [New India](https://wwwtr.newindia.co.in/terms-and-conditions) supplied the prior attributed corpus. See data/history/original/docs for the original source review.
- [HDFC ERGO terms](https://customer-portal.hdfcergo.com/terms-conditions). Private non-commercial study only. Of 27 downloads, 24 were admitted. Two were a customer information sheet and a prospectus. Business Secure had 405 spans with control characters. It requires OCR or font recovery.
- [Star Health terms](https://www.starhealth.in/terms-of-usage/). Automated collection stopped at unavailable crawler rules. The [issuer PDF](https://cdn.starhealth.in/assets/uploads/website-v5/Policy%20Wordings%20-%20Star%20Comprehensive%20Insurance%20Policy_20261210154221.pdf) matches one local coursework copy by filename, UIN SHAHLIP27044V102627 and 53 pages. There was no remote byte comparison. The original download date is unknown. Review provenance before redistribution.
- The other 27 registry entries have no active documents. Restrictions, unclear reuse rights or incomplete verification prevented inclusion. [Collection attempts](upgrade/collection.log) record skips, including 27 Star URL attempts with HTTP 403 on crawler checks.

## Audit trail

The [prior audit](upgrade/audit.jsonl) covers 253 PDF hashes, text hashes checked during processing, issuer domains, readable pages, contractual markers, nearest prior five-token shingle similarity and dependent case IDs. The similarity search considered comparable lengths, so it can miss partial duplicates. Four earlier LIC versions with at least 98% similarity were marked superseded. No raw files were deleted. Version changes still need subject-matter review. [Inactive candidates](upgrade/inactive.jsonl) includes those four and the three new rejections. [Backup hash](upgrade/backup.sha256) was verified.

The 996 previous draft questions were matched by policy, reference and evidence IDs. Fifteen depended on inactive versions. See [question audit](../eval/v2/question-audit.jsonl). The new set contains 981 retained and 879 additional cases. These are edition-specific templates and guard checks. Repeated wording can overstate generalisation. The audit verifies spans, not semantic correctness.

[Distribution](upgrade/distribution.json) · [Review queue](upgrade/review-pages.jsonl) · [Evidence checks](upgrade/checks.json). There are 74 low-text page flags. A flag can indicate a cover or a scan. No OCR quality claim is made. Tables use contiguous source rows where available. Verify split rows and column alignment against the original page.
