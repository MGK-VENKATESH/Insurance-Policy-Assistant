# PolicyLens V6.2 checkpoint

## Start here now

Run `bash ops/v62_validate.sh status` in the existing project, then follow [Reviewer A setup](REVIEW.md). No installation or dataset refresh is needed on this Mac for evidence review. The first new case is `f0394154256de4-waiting`. Keep draft answers hidden during independent grading. For outstanding engineering work see [the report](REPORT.md) and [performance](PERFORMANCE.md). The numbered phases below are a historical record. Later results supersede earlier in-progress notes.

## Phase 0 · Saved before changing the working tree
Base commit `52ba439`, live snapshot `4cf379a7671f`. CO1–CO3 follow the project's mapping of T13 steps 1–7. V6.1 has 274 indexed editions and 112,605 units. The original V6 review store had zero sealed rows at inspection. Preserve V2/V5 questions, previous reviews, existing credentials, historical reports and unrelated untracked files. No publication requested.

## Initial plan
Read the latest section of this file first. Run `git status --short` from the project root. Use `.venv/bin/python`. Do not recreate the corpus or sign as a reviewer. Planned work includes source and baseline evidence, versioned review sets, retrieval contract and performance, evaluation and regression checks, documentation and manual validation. Changes are saved to this working tree as each phase proceeds.

## Phase 1 · Review set and version saved
Reproduced the draft from V2/V5 sources using `.venv/bin/python -m eval.v62_dataset`. The private pack is in `data/v62/4cf379a7671f` and contains 30 regression questions and 120 separate retrieval questions from 101 editions and 94 families. Corrected three identifier references, revised six routed cases and tested all six table cells against stored extractions. Generated separate reviewer keys via `agent.review` and verified zero labels with `eval.v6_review`. Older V6 stores are untouched. Use the V6.2 keys for this pack. Dashboard, retrieval tokenization and role separation changes are on disk. Performance, evaluation, source audit and release checks are in progress.

## Phase 2 · Retrieval and regression saved
Added the bounded elapsed-duration tool, with six draft two-clause questions. Unit-level checks matched the six expected source pairs. The ranking script writes one checkpoint per completed case. If interrupted, resume with `HF_HUB_OFFLINE=1 .venv/bin/python -m eval.v62_rank draft`. V6.2 review sets load from the new database path. CI and failure extraction are being tested independently. Early latency results distinguish repeated questions from new rankings. Full review is pending.

## Phase 3 · Source and test artifacts saved
The local provenance audit covered 274 editions and the SQLite element index passed the integrity check for 5,822 pages, 2,288 table grids and 2,979 displayed images. See PROFILE.csv and DATA-COUNTS.json. A table-count discrepancy requires review for edition 4c020b462198ab. Draft rankings were recorded locally, then UIN lookup was enhanced with page-one titles. An independent fresh replay is in progress. See .runtime/v62/rank2.log and repeat.log. The Langfuse SDK sent six spans for the synthetic exercise to the loopback test receiver. No real Langfuse project was connected. Local Neo4j runs on port 17687. If resuming, check rank logs then run `.runtime/v5/tools/bin/python -m eval.v62_score draft`, `bash ops/v62_ci.sh draft` and pytest. Do not publish or sign for a reviewer.

## Phase 4 · Reproduction and test suite saved
Run `bash ops/v62_validate.sh status` to resume. New ranking fingerprint ffbb00ae reproduced all positions for 24 positives. The provisional scorecard and failure catalogue are refreshed and all six safety routes passed. The initial test run failed one graph test when Neo4j exited. Restarting its foreground process on 17687 fixed it. A full run passed 112 tests with six dependency warnings. An additional Appendix A.3 test and the optional prepared-server experiment were added afterward. The 36 private answers are checkpointed individually by `bash ops/v62_validate.sh capture`. Review decisions are still empty. The drafts are under data/v62/4cf379a7671f/draft/eval, preserving historical question IDs.

## Phase 5 · Dashboard and final checks

The V6.2 UI, scorecard, responsive layout and read-only logins for A, B and Lead passed browser checks. The release run passed all 113 tests with six dependency warnings. See `.runtime/v62/release-tests.log`. The optional prepared-server run finished. Fresh hybrid and BGE rankings still miss the 100 ms p99 requirement. See [performance](PERFORMANCE.md). The temporary dashboard and Neo4j processes were stopped after verification. The existing Ollama service was left running.

## Phase 6 · Saved for independent validation

Snapshot `4cf379a7671f` has 36 captured answers, zero sealed decisions and only provisional draft scores. A and B each have 120 independent retrieval cases, 30 regression cases and 12 coverage cases. The Lead also has source, OCR and answer work. Preserve the pack and the existing keys. Do not regenerate the corpus or supply automated human labels. The blank coordinator log is `data/v62/4cf379a7671f/SIGNOFF.md`.

The working files are saved in the project. The local archive `.runtime/v62/PolicyLens-v6.2-checkpoint.zip` contains the V6.2 code and documentation changes relative to `52ba439` plus file hashes. It excludes the private database, keys, PDFs, models, environment and pre-existing untracked files. Retain the original project directory and separately back up the review store with the server stopped. No GitHub publication has been performed.
