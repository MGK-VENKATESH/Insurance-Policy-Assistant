# PolicyLens V9.1 · Secure deployment and final comparison preparation

**Plan only.** Start from V9.0 commit `06a3e41`, corpus snapshot `4cf379a7671f`. Work only in the active development checkout. Preserve the CO3 backup, human decisions, original V8.1 splits and V9.0 candidate. Defer independent human validation.

## Scope

The source is `RAGS_26AD52A1E_Projects_Handbook.html`, section T13, §§3–9, common §§2.1–2.7 and Appendices A.1–A.6. Step 14 is Week 12, Milestone 6, Concepts 12.1–12.3, Labs 23–24, project step P12. The handbook specifies outcomes. V9.1 is the project’s version label. The phase order and proposed architecture below follow the [existing roadmap](../v6.4/POST-V6.4-ROADMAP.md) and [V9.0 handoff](../sync/week-11.md).

**Recommended stopping point for this iteration** — a reproducible, access-controlled deployment candidate on a private endpoint, automated evidence and a tested comparison runner. A public deployment, externally processed questions, publication of traces and final sign-off are separate decisions. The handbook still requires those final deliverables.

### Starting evidence

| Area | Verified from the repository | Implication |
| --- | --- | --- |
| Core workflow | [V9 report](../v9/REPORT.md) records 215 tests passed, 29/30 draft regressions, 174/220 expected actions, 43/60 operational probes | Reuse the current assistant and dashboard. Investigate remaining errors without changing expectations to fit results. |
| Citations and exclusions | 476 records linked to returned sources. All 101 coverage-flagged turns entering retrieval logged searches. [Verifier](../../agent/verify9.py) quotes up to three related restrictions | Source identity, claim support and complete exclusion mention need separate metrics. |
| Retrieval quality | [Control comparison](../v9/comparison.json) and [ADR](../v9/ADR.md) record five empty final text rankings after visual fallback. NDCG@10 on the fixed 90 cases fell from 0.8026 to 0.7831 when misses scored zero | Preserve first and final results separately. Keep the same denominator. |
| Speed | [Probe comparison](../v9/comparison.json) shows 3,360.01 ms retrieval-attempt p99 and 3,437.08 ms whole-request p99. [Serial HTTP](../v9/http.json) shows 6,448.54 ms traced p99 on 14 pairs | These diagnostics use different worker setups. Run a fresh load test at the declared rate before making a deployment claim. |
| Deployment | [Compose](../../docker-compose.yml) binds locally and mounts the development data directory. [Security notes](../security.md) describe a research installation. [Access](../../agent/tools8.py) has one reader role | Keep the academic workspace private. Build a dedicated serving configuration. |
| Evaluation | [V8.1](../../eval/v81/synthesize.py) already selects 160 comparison IDs. [V9 paired protocol](../v9/PROTOCOL.md) reserves a different 60-case experiment | Reuse the 160 IDs subject to clearance. Leave the 60 protected cases sealed. |

## Phase 1 · Preserve the baseline and define release checks

**Owners** — both engineers. **Sources** — §2.4, T13 Steps 13–14.

- Verify the [V9 manifest](../v9/manifest.json) before edits. Preserve its code revision, metrics, prompts, model fingerprints and private predictions. Use separate versioned V9.1 outputs, writable storage, test credentials and cache keys. Run any later V9.0 formal test against the frozen candidate.
- Update the [existing PR workflow](../../.github/workflows/check.yml) for the V9.1 pipeline. Run unit tests and the same 30 questions. Bind private evaluation evidence to the reviewed commit. Keep private data off public runners. Record NDCG@10, judged faithfulness status and p99. Measure run-to-run noise and require an ADR for regressions beyond tolerance.
- Keep T13-08 open. The current title and UIN evidence points to pages 1 and 17, while draft references use pages 1 and 5. Preserve both until adjudication.

**Exit evidence** — reproducible baseline, V9.1 manifest, separate rollback procedure, versioned regression comparison and explicit pending status for unavailable judgments.

## Phase 2 · Improve recovery, citations and exclusion completeness

**Owners** — retrieval and agentic engineers. **Sources** — T13 §§3, 6, 8 and Step 14.

- Retain first-pass ranks, fallback ranks and evidence provenance. Inspect the five empty fallback cases. Preserve usable earlier evidence for diagnostics while keeping the rule that a text hit alone cannot confirm a table cell.
- Test the four factual abstentions, ambiguous duration and two visual misses in the [probe report](../v9/REPORT.md). Ask for missing payment frequency, edition, plan tier or sum insured when appropriate. Preserve refusal of claim approval predictions.
- Carry sentence-to-source mappings through both `/ask` and streaming chat. Inspect citations from the existing dashboard. Verify edition, page, paragraph or region, table row and column, arithmetic, units, negation and exceptions. Remove unsupported claims or abstain when removing them changes the conclusion.
- Recheck coverage and exclusions after every relevant retrieval. Separate candidates from restrictions established as applicable. Never hide an applicable exclusion behind the three-item preview. When applicability depends on a missing schedule, ask for clarification or abstain.
- Report citation coverage, valid locations, independently supported claims and fabricated sources separately. Compute T13 exclusion recall as the share of evaluated coverage answers mentioning **all** relevant exclusions. Track missing labels, empty applicable sets, refusals and false abstentions separately. Keep human-dependent metrics pending.

**Exit evidence** — fixed-denominator retrieval report, tests for wrong or missing sources and omitted restrictions, automated citation audit with no invented links, and a pending independent review queue.

## Phase 3 · Isolate deployment and enforce permissions

**Owners** — both engineers. **Sources** — T13 Steps 1 and 14, Appendix A.5.

- Derive a serving allowlist from [DATA.md](../DATA.md). Separate permission to index, quote, serve PDFs or images, and publish traces. Exclude unapproved content. Record coverage lost to filtering.
- Keep the current single local dashboard. Use a restricted serving profile with authenticated, server-assigned roles and edition permissions. A proposed test pair is a public reader and a restricted reader. Keep reviewer and administrative routes private.
- Enforce authorization before retrieval and when returning evidence, including PDFs, page images, SQL, graph results, cached results, chat history and follow-up requests. Use separate cache keys for snapshot, identity scope and edition. Keep uploads private or disable them in the public profile.
- Add request limits, read-only tools by default, explicit permissions for actions, safe error messages, redacted logs and expiry for temporary content. Keep credentials outside images and source control.

**Exit evidence** — role and resource matrix, permitted-route inventory, cleared release manifest, and tests confirming that denied evidence never reaches the model or response.

## Phase 4 · Package and harden the service

**Owners** — retrieval engineer for runtime and agentic engineer for fallback. **Sources** — T13 Step 14 and Appendix A.5.

- Adapt [Dockerfile](../../Dockerfile) and Compose. Pin compatible dependencies. Mount only cleared read-only indexes, approved source files and model artifacts. Use isolated writable storage, non-root execution, startup checks, health and readiness endpoints, and a rollback image.
- Test the V7 visual backend on the deployment hardware. The current Mac path uses MLX and Metal. Verify a supported worker or a separately validated portable backend. Do not assume a Linux container can load the Mac artifacts. Compare page and cell results before enabling visual answers.
- Add per-tool timeouts and a total request deadline including queueing, retrieval, generation and verification. Stop late work. Bound retries and concurrency. Use an approved secondary provider only within the same data boundary. If unavailable, return verified wording with a clear status or abstain.
- Exercise startup with missing indexes, model outages, slow workers and unavailable evidence. Keep the production service separate from the validation dashboard and telemetry administration.

**Exit evidence** — clean-start and restart tests, real cited text, SQL and visual answers from the packaged service, timeout and failure tests, rollback demonstration and resource requirements.

## Phase 5 · Run the security and privacy review

**Owner** — agentic engineer with retrieval engineer cross-check. **Sources** — T13 §8 and Appendix A.5.

- Test **two roles and 20 cross-role prompts**, with permitted controls. Include document access, cached responses, conversation continuity, visual citations and tool boundaries. Record any leakage and retest fixes.
- Use controlled fixtures to test untrusted document text and tool outputs, personal-data canaries, unauthorized tool actions, contradictory evidence and missing exclusions. Confirm that only trusted application logic initiates permitted operations.
- Inspect local traces, export payloads, history and errors for canaries. Verify rate limits, provider fallback, timeouts and the two-consecutive-low-days alert. Keep all test traces private.
- Update [security.md](../security.md) and [failures.csv](../failures.csv) with evidence, severity, owner, mitigation, residual risk and verified revision. Retain at least ten failure modes.

**Exit evidence** — Appendix A.5 matrix and rerunnable tests. Block public exposure if access, data clearance or privacy checks fail.

## Phase 6 · Optimize and measure at a declared load

**Owner** — retrieval engineer. **Sources** — T13 §6 and Steps 7, 12 and 14.

- Profile queueing, sparse and dense retrieval, reranking, tool calls, image reading, exclusions, generation and citation checks. Test a reusable vision worker, prewarmed models and indexes, and reuse of verified cell inputs within a request. Keep safety checks enabled.
- Use Locust or k6 against the packaged retrieval endpoint and full assistant. Start with the [charter](../charter.md) reference of five requests per second as a proposed test point. Declare the actual hardware, traffic mix, concurrency, duration, warmup, request count, throughput and errors. The handbook specifies latency at stated load.
- Report cold and warm p50, p95 and p99 per route and overall. Measure through the final verified response, including streamed output. Report timeouts, answer rate, abstentions, tokens and cost. Repeat paired quality checks to detect speed gains caused by dropping difficult questions.

**Exit targets** — retrieval p99 **below 100 ms** and end-to-end p99 **below 2 seconds**. Report any misses and contributing stages. A local demonstration or a small serial sample cannot establish the live target.

## Phase 7 · Prepare the 160+ question zero-shot comparison

**Owners** — both engineers. **Sources** — T13 §§6–7, Step 14.

- Freeze the 160 preselected IDs, exact prompts, model versions, provider rules, rubric, missing-response policy and significance threshold. Validate IDs, family counts and data clearance. Report that the questions come from the open evaluation pool used for development.
- Give both systems the same question and permitted policy identity. The frontier model receives no retrieved context, examples or tools. Keep private evidence, answers and review records local. Record cost, failures, retries and latency.
- Prepare blinded, randomized scoring and a separate correctness comparison using exact McNemar, paired counts, wins and losses, confidence intervals and breakdowns by question type. Keep the 60-case hallucination comparison separate. Test the runner on disposable fixtures, including missing outputs and no discordant pairs.
- Include the local runner and templates in V9.1. Actual external processing awaits authorization, model access, budget and data clearance. Final judgments and any superiority claim remain pending.

**Exit evidence** — comparison manifest, offline test results, cost estimate and report template. Do not substitute synthetic results for frontier responses or human labels.

## Phase 8 · Prepare release evidence and the handoff

**Owners** — both engineers. **Sources** — T13 §9, §2.5, Appendices A.1–A.6.

- Update the architecture, ADR-001 through ADR-009, generated README scorecard, weekly sync note, final failure catalogue, operator guide and release checklist. Show measured, missed and pending criteria separately in the existing dashboard.
- Prepare private staging instructions, endpoint smoke checks, monitoring, rollback, trace inventory and a 3–5 minute demo script with one success, one abstention and one caught failure. Confirm whether the existing repository needs a mapping to the handbook name `pair-13-insurance-policy-wording-assistant`.
- Prepare the publication checklist for the approved live endpoint, 50+ public Langfuse traces, peer triage, final reports, video and tag. Do not publish or tag in the planning phase.

**Exit evidence** — reproducible private release candidate and a gap-to-target report. Final acceptance still needs published and independently reviewed evidence.

## Deferred review and release dependencies

| Later work | Evidence needed |
| --- | --- |
| Retrieval and visual review | Resolve T13-08 and outstanding Lead decisions. Confirm graded qrels, significant NDCG@10 and MRR gains over Week 1, and paired gains on tables, figures and scans with cost. |
| Evaluation and exclusions | Audit 15% of the 220 cases (33). Validate the judge on 40–60 human labels with agreement and false-pass rate. Report RAGAS metrics with bootstrap intervals. Lower 95% bounds must exceed 0.70 context precision and 0.85 faithfulness. Review citation accuracy and complete exclusion mention. |
| Step 13 | Follow the [frozen protocol](../v9/PROTOCOL.md) on the 60 protected cases only after approval. Report paired hallucination results and false abstentions. |
| Step 14 | Approve externally processed inputs and costs, complete the 160+ comparison, clear public traces, peer-review another pair, verify the live deployment, record the demo and tag the reviewed release. |

V9.1 can complete local engineering while review is deferred. Passing the handbook’s final milestone depends on the remaining evidence.
