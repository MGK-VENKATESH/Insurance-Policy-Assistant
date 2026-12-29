# PolicyLens V6.2 · PR regression

## Current checkpoint

The 30-case question pack passed the shape check on snapshot `4cf379a7671f`. Independent reviews and adjudications were all zero at preflight. The strict command stopped at the missing A labels. The code and portable tests are saved. No approved calibration or release result exists yet.

The handbook’s §2.4 gate covers NDCG@10, judged faithfulness and p99. GitHub Actions runs source checks, portable unit tests and the saved V5/V6 engineering checks on pushes and PRs. A second job on each PR requires a maintainer’s successful status on that exact commit. The private replay itself runs on the reviewed corpus machine. This split keeps personal files, PDF text and keys out of Actions. It requires a human maintainer to run and attest the replay. The hosted job cannot verify the local measurements directly.

## 1 · Prepare the evidence

1. Work in the Codex project root. Use the dedicated project Python environment with the local model cache, Ollama and the private corpus. The Locust environment is separate at `.runtime/v5/tools/bin/python`. See [the load report](PERFORMANCE.md). Free port 8164 for the isolated server. No public URL or external model is needed.
2. Run `bash ops/v62_ci.sh audit`. Check the active snapshot and 30-item review counts. This command validates the checksums without running retrieval or inserting decisions.
3. Reviewers A and B independently evaluate all 30 **Regression** cases in the dashboard. The Lead adjudicates each. The version-bound review store supplies the only accepted qrels. Resolve a changed answerability decision by preparing a corrected, separately versioned suite before continuing. Preserve the old decisions.
4. Capture the answers with `.venv/bin/python -m eval.v6_capture` as directed in the review procedure. The Lead checks each answer against the PDF, including any qualification and all numeric conditions. The private gate reuses a judgment only for the same question, text, ordered citations, answer type, status and method. Changed answers require fresh judgment.
5. Use a reviewed clean commit for attestation. Confirm the person who runs the check has reviewed the patch and trusts its code, tests and dependencies. Never wire this computer to an unattended PR runner. Keep the 30 cases separate from the 120-query adjudicated benchmark.

## 2 · Calibrate on the accepted revision once

1. Run `bash ops/v62_ci.sh run`. Record the numeric run ID. The command checks all gold reviews, runs pytest, captures the current assistant answer or negative route for all cases, retrieves BGE top ten on the 24 answerable cases and launches the private load test on a fresh server. The script shuts down its server on exit. It leaves the dashboard on port 8130 alone.
2. Set `RUN` to the printed ID and run `bash ops/v62_ci.sh score "$RUN"`. If changed responses need judgment, the Lead runs `bash ops/v62_ci.sh judge "$RUN"`, enters the key privately and compares each displayed response and evidence ID with the original policy. Enter `yes` only when every claim is supported. Enter `no` if a claim lacks support or `skip` to return later. Saved judgments are final. A skip keeps the score blocked. These decisions stay separate from the dashboard.
3. Repeat until there are three complete runs on the same accepted commit, settings and suite. Save their numeric IDs in shell variables `FIRST`, `SECOND` and `THIRD`. Run `bash ops/v62_ci.sh calibrate "$FIRST" "$SECOND" "$THIRD"`. This freezes a new private reference once. Retain each input and its label history for audit. Recalibration is a versioned change requiring a recorded reason.
4. The local run folder is `data/v62/<snapshot>/ci/<run ID>/`. It contains private answer text, IDs, timings, the full Locust result and a failure CSV. A completed run has `complete.json`. Interrupted captures preserve their finished rows, but cannot be attested. Start a new complete run to avoid mixed timing samples.

## 3 · Check every proposed revision

After reviewing the code, verify the PR head matches `git rev-parse HEAD`. Run the private command again, score the new ID, then run `bash ops/v62_ci.sh gate "$RUN"`. It compares against the calibration on the same suite. Retain the log and compare the per-mode failures with the first reference run.

- NDCG@10 uses graded relevance with exponential gains, one credit per source and the 24 adjudicated answerable cases. On visual questions, citations collapse to page IDs. BGE search and answer generation are evaluated separately. The chat replay uses the isolated app’s settings. A ranking score cannot establish the answer’s correctness.
- All six safety routes must choose the expected action and skip retrieval. The faithfulness score uses all actual positive answers with human judgments. An abstention earns no positive credit, and the answer count has its own regression check. The local threshold is above 0.85. This is a human check separate from the later RAGAS confidence interval.
- The 30-case p99 is nearest rank, hence the maximum of 30. It covers the local answer call or negative routing, excluding the extra diagnostic search. It measures application work, without HTTP. The separate Locust report measures HTTP retrieval with and without BGE. Each path must sustain at least 4.9 requests/s against the target of five, with p99 below 100 ms on both misses and repeats. Startup is reported independently. Errors or an incomplete stage block release.
- Each relative limit uses the median of the repeated runs and their full observed range as tolerance. Any greater loss blocks approval. A proposed trade-off needs a reviewed architecture decision, the affected metrics and a versioned policy update. Never edit measurements or issue a passing status for a failed run.

## 4 · Repository administrator and validator

In GitHub repository settings, define the Actions variable `POLICYLENS_VALIDATOR` as the exact GitHub login of the designated validator. Require the `evidence` and `private-30` checks for main. Protect changes to the workflow and gate code with required code-owner review. Until those settings are applied, only the workflow definition is present. No repository setting is changed by the script.

The validator uses their own authenticated GitHub CLI after approval to post **only** the commit status. They must have permission to write commit statuses. This command posts externally and is intentionally separate from the private run.

```bash
SHA="$(git rev-parse HEAD)"
bash ops/v62_ci.sh gate "$RUN" &&
gh api --method POST "repos/MGK-VENKATESH/Insurance-Policy-Assistant/statuses/$SHA" \
  -f context=policylens/private-30 -f state=success -f description="V6.2 run $RUN"
```

Rerun the failed `private-30` job after the status appears. A missing validator, missing status, wrong login or new commit fails the check. If evidence is withdrawn, the validator must post a failure for the same context and rerun the check. Never include questions, PDF text, private paths, review notes, keys or credentials in the status.
