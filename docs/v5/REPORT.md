# PolicyLens V5 | CO1–CO3 progress and evidence

Snapshot 4cf379a7671f. The T13 handbook assigns visual document retrieval as the extension. This release covers the first seven handbook steps and the existing six lab notebooks. It is a local research build. Independent assessment is still open.

## Phase 1 · CO1 foundation and baseline

The pre-V5 source is tagged baseline. See [baseline settings](../../config/baseline.yaml), [charter](../charter.md), [source conditions](../DATA.md) and [revised decisions](DECISIONS.md). The [current profile](profile.csv) lists all 274 documents. No original PDFs or personal chat histories are included in the repository.

POST /ask with baseline=true uses five fixed, dense LlamaIndex windows. V5 bounds the extra qualification step to those windows. Each baseline run records allowlisted stage metrics locally. The fixed synthetic example can include its reference text, candidate IDs, prompt and answer. [Langfuse 3 SDK verification](trace-check.txt) received six spans via an isolated local OTLP receiver. This tests the export path, not a running Langfuse dashboard. Stage durations are recorded as metadata during replay.

## Phase 2 · Test set and failure catalogue

The new [30-question set](questions.csv) contains six cases each for facts, exact lookup, tables, routed two-clause questions and negative requests. [Provisional grades](qrels.csv) include page IDs for tables. Reference answers stay in data/v5/cases.jsonl. The [warm replay](replay.json) measured NDCG@10 of 0.6071 for 24 retrieval cases. All six safety routes matched their intended actions. Table scores are page retrieval only. The task runner splits the two-part queries explicitly. Identifier cases use a known edition. This measures neither unscoped insurer detection nor independent semantic correctness. Preserve the [earlier failure register](../v4/FAILURES.md) and [priorities](../failures.csv).

## Phase 3 · CO2 parsing and contract

The parser inspected all 74 flagged pages. [57 candidates](scan-review.csv) gained over 20 characters, while 17 did not. Full private supplements under data/v5-review/4cf379a7671f keep the original tables, tentative headers, rows and OCR text. No OCR text was automatically promoted into the research corpus. The earlier [controlled OCR test](../ocr/quality.json) found 7.92% CER and 94.20% numeric-token recall. Real scans require review.

POST /api/v5/retrieve supports role, issuer, version, language, date, k, optional BGE and optional page coordinates. Read [the contract](../openapi.json). PDF boxes approximate the union of matching text regions. Missing boxes are null. Roles share local access and private uploads are excluded. Chat uploads use an independent keyword and dense pipeline with optional BGE. Candidate restrictions can appear verbatim with page references. Applicability still requires human review.

## Phase 4 · CO3 evaluation

The [paired replay](paired.json) matches the historical NDCG and MRR per query using ranx 0.3.21. On 132 answerable test cases, hybrid plus BGE versus fixed improved NDCG@10 by 0.0905 (95% query bootstrap 0.0249–0.1594, Wilcoxon p=0.0066, 69 wins and 46 losses). MRR@10 improved by 0.1039 (0.0139–0.1958, p=0.0313, 61 wins and 39 losses). Unadjusted paired tests and repeated templates limit inference. Hybrid without BGE did not show significant gains. The ranx projection credits one best new ID per window, so projected recall differs from full-window evidence recall.

[Locust](retrieval-load.csv) recorded 192 successful hybrid retrieval requests at about five requests/s, three simulated users, warm model, repeated questions, no BGE or generation. Wall p50/p95/p99 was 33/61/73 ms. The [cold run](cold.json) includes model startup. The 30-case warm replay includes split queries and is a separate workload. The isolated browser test observed three generated or fallback PDF answers at 9.34, 4.28 and 3.79 seconds. End-to-end p99 below two seconds is unproven and requires further work.

## Phase 5 · Tests and reproduction

The [local checks](checks.txt) include source interval, foreign edition, model outage, graph, negative routing, OCR, upload isolation and private vector deletion. The public workflow runs portable unit tests, syntax checks and RRF from frozen ordinal inputs, with recorded safety and latency checks. It does not rerun private inference on GitHub. REQUIRE_JUDGED=1 fails closed until genuine judgments exist.

Run these commands from the original project root. Regeneration updates local measurement files.

    .venv/bin/python -m ingest.v5_review
    .venv/bin/python -m eval.v5.cases
    .venv/bin/python -m eval.v5.replay
    .venv/bin/python -m eval.v5.freeze
    .venv/bin/python -m eval.v5.gate
    .venv/bin/python -m pytest -q
    .venv/bin/python -m venv .runtime/v5/tools
    .runtime/v5/tools/bin/python -m pip install -r requirements-v5.txt
    .runtime/v5/tools/bin/python -m eval.v5.benchmark
    .venv/bin/python -m eval.v5.scorecard
    .venv/bin/python ops/demo.py --trace
    (cd .runtime/demo && ../v5/tools/bin/python ../../ops/traces.py --check)

For the optional local Langfuse instance at 127.0.0.1:3000, configure LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY privately and run the last command without --check. To repeat the load test, warm the retrieval endpoint first and run the following.

    .runtime/v5/tools/bin/locust -f ops/v5_load.py --headless --host http://127.0.0.1:8130 -u 3 -r 3 -t 40s --csv .runtime/v5/load

## Work requiring review or further engineering

1. Confirm both engineers, repository protections, permissions and mentor sign-off. CODEOWNERS identifies the repository owner only.
2. Cross-check each half of the 30 cases and the graded qrels. Have two reviewers independently label the original 120 cases in eval/v2/annotation-A.csv and annotation-B.csv. Avoid exposing model answers beforehand. Use the [review procedure](../upgrade/VALIDATION.md).
3. Mark true relations for the 274 blind spans in a separate working copy of eval/v2/review-spans.jsonl, including an empty list for genuinely absent relations. Score the two frozen sheets and relation labels locally with python -m eval.v5.validate. [Current status](review-status.json) leaves unreviewed metrics unset. Also inspect the 100 mention sample.
4. Check numbers, units, exceptions, and table boundaries before approving the 57 OCR candidates. Adjudicate Q120 and Q125 and measure complete exclusion mentions on real coverage answers. The earlier candidate pool found 43 of 45 references. That is not an answer-level score.
5. Validate generated claims independently, complete the live judged CI gate, deploy and verify the self-hosted tracing dashboard, and improve full-response latency. The later visual, agentic and formal evaluation deliverables are listed in the [handbook matrix](../v4/TRACEABILITY.md).
