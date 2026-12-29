# PolicyLens V6.2 · T13 CO1–CO3 implementation report

**Local implementation and development evaluation are available. Formal sign-off is open.** This report uses T13 steps 1–7, the PR requirement in §2.4 and the question format in Appendix A.3. The handbook groups work by milestones. The CO mapping follows this project's previous audits. Steps 8 onward, including the full visual extension, remain outside this checkpoint.

[Resume](PROGRESS.md) · [Reviewer guide](REVIEW.md) · [Development scores](draft-scores.json) · [Failures](FAILURES.md) · [Latency](PERFORMANCE.md) · [PR checks](CI.md)

## 1. CO1 · Corpus, baseline and cases

- The active manifest contains 248 wording editions and 26 riders across four issuers. Every one of the 274 stored PDFs matched its local digest. All 112,605 indexed intervals were traced to text offsets. The [profile](PROFILE.csv) and [source record](../DATA.md) cover licenses, source links, retrieval limits and a separate verification procedure. Resolve 47 flagged pairs, missing dates and uncertain permissions before public reuse. See [data audit](DATA-AUDIT.md) and [cost model](ADR-001.md).
- The frozen 512-token MiniLM baseline and local `baseline` tag are preserved. A synthetic run sent six spans through the Langfuse SDK to a local OTLP test receiver, including retrieval, generation and verification. A test receiver cannot prove that a real Langfuse dashboard stored the trace.
- The draft 30-case regression retains the T13 IDs, source questions, exact editions and a separate review version. It includes six each for facts, identifiers, tables, calculations and safety. The calculation tool uses source durations and elapsed whole units. It rejects ambiguous or conflicting duration evidence. It does not establish coverage. Six earlier two-clause prompts now require arithmetic. Three exact-lookup drafts now include the product name as well as the UIN. The private Appendix A.3 export lives in `data/v62/4cf379a7671f/draft/eval/`. The historical `eval/questions.jsonl` is untouched.
- [The failure catalogue](FAILURES-draft.csv) includes counts, denominators, previous and current IDs, severity, effort, owner, priority and proposed fixes. The [trace index](FAILURES-traces.json) contains ranks and IDs. Unjudged exclusions and generation failures stay unverified. The earlier 12 modes have a [residual-risk mapping](FAILURES.md).

## 2. CO2 · Extraction and review

The separate SQLite index stores pages, original extracted grids, nearby notes, source links and displayed images. It has 2,288 table grids and 2,979 image records. The main retrieval endpoint validates metadata and access before serving cached results. It returns section paths, page IDs and optional source-aligned bounding boxes. Unknown dates and failed coordinate alignment remain explicit. [OpenAPI](../openapi.json) describes both retrieval routes. A researcher must provide the configured local research token for expanded depth. This control applies only to retrieval.

The V6.2 review workspace has separate private keys, a frozen dataset fingerprint, immutable submissions, paired review, adjudication, blind OCR and answer checks. The new question pack contains 120 distinct texts from 101 editions across 94 product families. Most are paraphrases of existing templates and need human verification. Neither the old V6 labels nor any automated draft grades were carried into the human database.

The Lead can export reference answers and safety actions after independent review. The tools measure agreement, character error, numeric accuracy, citation judgments, factual support and exclusion completeness only when the relevant decisions exist. Zero sealed decisions were present during setup. There is no measured human agreement or OCR accuracy to report yet.

## 3. CO3 · Ranking and reliability

The application preserves exact per-edition dense retrieval and rank-bm25 with RRF, candidate reranking, clause handling and source checks. BM25 now accepts split policy codes, dotted clauses and Indic text. The corpus profile yielded no detected Indic text. The backend differs from the suggested bm25s or Elasticsearch stack. [Architecture decisions](DECISIONS.md) explain the choices.

The new runner evaluated five approaches twice over the same 24 provisional positives. Every source ID and rank matched on the second pass. All six negative routing checks passed. See the [generated README table](../../README.md) for every approach. Mean NDCG@10 was 0.5724 for fixed dense and 0.8579 with BGE. MRR@10 was 0.6129 and 0.9236 respectively. BGE improved NDCG on 17 cases and lost on one. The other six tied. These were development questions used to refine retrieval. The paired family comparisons are exploratory. They cannot establish performance on the independent benchmark.

The separate assistant capture contains 36 outputs. Of the 24 regression positives, the assistant supplied 3 generated answers, 9 extractive answers and 6 calculations. It abstained on all 6 visual questions. Of the 12 coverage questions it answered 4 and abstained on 8. The absence of a complete answer in these cases matters even when the correct page was retrieved. Human support and exclusion recall remain unmeasured.

The first workload met the target for repeated rankings only. New hybrid rankings measured p99 215.221 ms at 5.023 requests/s. BGE misses measured p99 1,376.529 ms at 3.730 requests/s. Prepared and evenly spaced experiments are in [the report](PERFORMANCE.md). Next, profile the slowest cross-encoder calls on the target hardware and evaluate a smaller candidate depth on validation queries. Measure the changed quality and latency together before adopting it.

The workflow now runs portable checks and requires a matching private evaluation status on PRs. The [local command](../../ops/v62_ci.sh) stops until both reviews and adjudication are complete. A maintainer must configure the validator and required checks. No status was sent to GitHub.

## 4. What still requires people or infrastructure

1. Confirm access and reuse limits, the Star source copy, the project pair, cost log, independent setup time and mentor check-ins. Record evidence privately.
2. Review the 30 cases and 120-query set independently. Confirm safety actions and proposed product evidence. Adjudicate, then rerun both scorecards. Follow the [review guide](REVIEW.md).
3. Complete blind transcription, OCR, source flags, table, coverage and answer checks. Inspect the 11-table manifest mismatch. Record disagreements and open failure modes honestly. The optional graph supplement is separate.
4. Provide a self-hosted Langfuse project on loopback. Docker and configured Langfuse credentials were unavailable at this checkpoint. In the synthetic demo folder use the local SDK test procedure below. After the coordinator configures the two project keys privately, rerun the final command without `--check` to export only the synthetic demo spans. Open the local dashboard and verify the query, candidate IDs, scores, prompt, answer and timings.

```bash
HF_HUB_OFFLINE=1 .venv/bin/python ops/demo.py --trace
cd .runtime/demo
../v5/tools/bin/python ../../ops/traces.py --check
```

5. Record independent timing and paired outcomes, pass the uncached latency objective, resolve open risks, calibrate the gate and enforce it on the repository. A release remains blocked until the evidence is complete. No remote changes, review seals or fabricated scores were made.

## 5. Final local verification

The release run passed all **113 tests** in 74.66 seconds. Six dependency deprecation warnings remain. The log is in `.runtime/v62/release-tests.log`. The run included the Appendix A.3 export test and used the local Neo4j service on port 17687. The temporary graph process was stopped afterward. The browser checks opened A, B and Lead in read-only sessions, verified the dashboard version and reviewed the scorecard on desktop and at 390 pixels. No reviewer decision was made. The final status check recorded zero sealed reviews and 36 private assistant captures.

For an immediate restart see [the checkpoint](PROGRESS.md). The private, blank evidence log is `data/v62/4cf379a7671f/SIGNOFF.md`. Enter only actual participation, costs, measurements and decisions there.
