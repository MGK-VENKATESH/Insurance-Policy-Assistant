# V6.3 checkpoints

- Started from `6db90d8` in the Codex folder. Reuse the immutable 6.2 question pack on snapshot `4cf379a7671f`. GitHub baseline tag verified at `6d11f87`. No publishing or changes to repository settings.
- Backed up the pre-upgrade review database and the question pack under the private snapshot's backups directory. Zero sealed decisions. The pack audit verified 30 questions, 13 editions, 74 references and the proposed 15/15 split. The independent API excludes draft answers and grades.
- Rechecked provenance and the page and table index. Edition `4c020b462198ab` still needs manual table review. A new private Step 2 replay accounts for editions with fewer than five windows. Use `.venv/bin/python -m ops.v63 status` to resume review. Do not regenerate questions or keys.
## Resume here

The V6.3 application is on disk. Read [the case guide](REVIEW.md) and run `bash ops/v63_review.sh A` in the project root to open the correct dashboard and copy the A key. Reviewer A and B both start at T13-01. The Lead waits for paired reviews. Choose Save draft to resume later. No sealed labels or reviewing accounts were created on behalf of a human.

All 30 baseline requests completed. The private failure catalogue and source ledgers are ready. The synthetic SDK check, browser checks, 117 main tests and two additional catalogue tests passed. [The coordinator report](REPORT.md) describes the results and limitations. Remaining work requires independent grades, adjudication, contributor and mentor records, source permissions, a real Langfuse instance, repository settings and an independently timed setup.

V6.3 changes remain local. `.runtime/v63/PolicyLens-v6.3-checkpoint.zip` is a source and documentation patch snapshot over commit 6db90d8. Keep the actual project, private corpus, review database, backups and login keys separately. Back up again with `.venv/bin/python -m ops.v63 backup` at each review break.
