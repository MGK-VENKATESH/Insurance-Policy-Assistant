# Corpus audit and source verification

Release 4cf379a7671f uses [active.csv](upgrade/active.csv) and data/manifest-4cf379a7671f.json. The manifest is authoritative. A document ID is the first 14 SHA-256 characters. Evidence IDs append the one-based PDF page and zero-based character offset. Use end offsets from the extracted JSON to reconstruct quotations. Units are unique normalized source spans within each edition. Clause numbers, inherited headings, categories, English detection and tags are heuristic. Null dates and codes remain unknown. Product sector is separate from insurer registration sector. Some legacy file titles remain generic.

## Source decisions

[Registry of 31 leads](../config/insurers.json) · [IRDAI directory](https://bimabharosa.irdai.gov.in/Home/UnclaimedAmount) · [Galaxy issuer details](https://www.galaxyhealth.com/contact-us). The directory supports identity checks. Current registration and permission for every lead have not been independently certified. No permission is inferred from public availability. Keep study materials local, preserve copyright notices and check permissions before sharing or retraining.

- [LIC](https://www.licindia.in/web/guest/copyright-policy) and [New India](https://wwwtr.newindia.co.in/terms-and-conditions) supplied the prior attributed corpus. See data/history/original/docs for the original source review.
- [HDFC ERGO terms](https://customer-portal.hdfcergo.com/terms-conditions). Private non-commercial study only. Of 27 downloads, 24 were admitted. Two were a customer information sheet and a prospectus. Business Secure had 405 spans with control characters. It requires OCR or font recovery.
- [Star Health terms](https://www.starhealth.in/terms-of-usage/). Automated collection stopped at unavailable crawler rules. The [issuer PDF](https://cdn.starhealth.in/assets/uploads/website-v5/Policy%20Wordings%20-%20Star%20Comprehensive%20Insurance%20Policy_20261210154221.pdf) matches one local coursework copy by filename, UIN SHAHLIP27044V102627 and 53 pages. There was no remote byte comparison. The original download date is unknown. Review provenance before redistribution.
- The other 27 registry entries have no active documents. Restrictions, unclear reuse rights or incomplete verification prevented inclusion. [Collection attempts](upgrade/collection.log) record skips, including 27 Star URL attempts with HTTP 403 on crawler checks.

## Audit trail

The [prior audit](upgrade/audit.jsonl) covers 253 PDF hashes, text hashes checked during processing, issuer domains, readable pages, contractual markers, nearest prior five-token shingle similarity and dependent case IDs. The similarity search considered comparable lengths, so it can miss partial duplicates. Four earlier LIC versions with at least 98% similarity were marked superseded. No raw files were deleted. Version changes still need subject-matter review. [Inactive candidates](upgrade/inactive.jsonl) includes those four and the three new rejections. [Backup hash](upgrade/backup.sha256) was verified.

The 996 previous draft questions were matched by policy, reference and evidence IDs. Fifteen depended on inactive versions. See [question audit](../eval/v2/question-audit.jsonl). The new set contains 981 retained and 879 additional cases. These are edition-specific templates and guard checks. Repeated wording can overstate generalisation. The audit verifies spans, not semantic correctness.

[Distribution](upgrade/distribution.json) · [Review queue](upgrade/review-pages.jsonl) · [Evidence checks](upgrade/checks.json). There are 74 low-text page flags. A flag can indicate a cover or a scan. No OCR quality claim is made. Tables use contiguous source rows where available. Verify split rows and column alignment against the original page.
