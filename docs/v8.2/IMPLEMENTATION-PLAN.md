# PolicyLens V8.2 · Observability, alerts and trace evidence

**Implementation plan only** · Development baseline `f3d35e0` · Snapshot `4cf379a7671f`

The November 2026 RAGS 26AD52A1E Projects Handbook, T13 §§3–9, assigns **Step 12** to Week 10, Concepts 10.1–10.3, Labs 19–20 and P10. Use common rules §§2.4–2.7 and Appendices A.4–A.6. The [development roadmap](../v6.4/POST-V6.4-ROADMAP.md) calls this release V8.2. Milestone 5 combines Step 11 evaluation with Step 12 operational evidence. The rubric allocates 20 of 100 points to evaluation and observability together.

Keep all changes in the development checkout. Keep CO3, existing judgments, the V8.1 release and the 60 Step 13 holdout cases untouched. No upgrades to retrieval thresholds or changes to draft answers are needed to measure the system.

## Starting position

| Evidence inspected | Reuse | Gap |
| --- | --- | --- |
| [Baseline telemetry](../../agent/telemetry.py), [exporter](../../ops/traces.py) and [OTLP check](../v5/trace-check.txt) | Allowlisted metadata, a synthetic example, six locally captured spans and a pinned Langfuse Python client 3.15.0 | Verify persistence on a real self-hosted Langfuse 3.x server and trace the full Automatic workflow. Six spans do not equal six public traces. |
| [FastAPI](../../app.py), [chat](../../agent/conversations.py), [workflow](../../agent/graph8.py) and [studio](../../web/studio.js) | Redacted request history, timing percentiles, tool and grade history, visual citations and research views | Correlate operations with one trace ID. Add per-stage time, usage, retrieval health and alert state. |
| [V8.1 measurement](../v8.1/summary.json) and [regression](../v8.1/regression.json) | 220 replays, 50 machine predictions and 29/30 draft regression checks | Online quality is unmeasured. The 4.04 s replay p99 used a warm local worker and excludes HTTP. T13-08 remains a source discrepancy. |
| [Compose](../../docker-compose.yml) and [source reuse decisions](../DATA.md) | Local dashboard and per-provider terms | Compose currently defines only the dashboard. No Docker, Podman or Colima CLI was detected on the inspected PATH. Verify runtime access before scheduling live persistence checks. |

## Phases and exit checks

### 1. Agree on the trace contract and freeze the baseline

**Both partners.** Record source revision, snapshot, prompts, model digests, routing and retrieval configuration, units, clock, sample policy and retention rules. Define one root trace per user turn, including retries and streamed completion. Distinguish real, synthetic, regression and alert-test traffic. Preserve the 30-question PR gate.

Map every Appendix A.4 field before writing the exporter.

| Group | Required fields |
| --- | --- |
| Identity and routing | `trace_id`, pseudonymised `user_role`, `query`, `rewritten_query`, `route`, `retriever_config_version` |
| Evidence and grading | `candidates[{id, score, stage}]`, `reranked[{id, score}]`, `grader_score`, `action` |
| Generation and cost | `prompt_version`, `model_id`, `input_tokens`, `output_tokens`, `cost`, `latency_ms_per_span` |
| Response | `answer`, `citations`, `verification_status` |

**Exit check.** Validate successful, abstained, refused, retried and failed examples against a versioned schema. Mark missing and inapplicable data explicitly. Use safe redacted values for private text and full synthetic values for demonstrations.

### 2. Protect data before exporting anything

**Agentic engineer.** Extend the allowlist before adding capture. Remove user identifiers, chat text, uploads, file paths, policyholder numbers, tokens, keys, private PDF content and reviewer data before persistence. Suppress raw error bodies. Do not enable automatic prompt capture. Use a separate synthetic collection for any sharing. Keep public examples independent of real conversations, private evaluations and the holdout.

**Exit check.** Seed unique harmless markers in questions, rewrites, retrieved passages, tools, answers and error paths. Exercise successful and failed requests. Scan the local queue, payloads and logs, then repeat on stored Langfuse traces after Phase 3. A positive control must prove the scanner detects a planted marker in a disposable test fixture. Require zero leaks in actual stored traces. Record counts, paths tested and exceptions without echoing sensitive values.

### 3. Bring up isolated self-hosted Langfuse 3.x

**Agentic engineer.** Check the Mac's container runtime, free ports, memory and storage. Pin a compatible server stack, worker and backing services in a separate local Compose project. Use project-specific volumes, private environment variables and loopback access. Reuse the verified client where compatible. Keep the existing dashboard independently runnable.

**Exit check.** Submit a synthetic root and child spans, retrieve them by ID, restart the stack, confirm persistence and rerun the canary scan. Simulate a collector outage. Requests must continue without exporting sensitive fallback logs. Record dropped or retried events and prevent duplicate traces on recovery. An OTLP test sink alone cannot pass this phase.

### 4. Instrument the actual T13 workflow

**Retrieval engineer** owns BM25, dense search, RRF, reranking, ColPali, page selection and SQL cell lookup. **Agentic engineer** owns routing, exclusions, grading, retry, generation, verification and final action. Cover `/ask`, `/api/ask` and `/api/converse` including streaming, cancellation and early refusal. Reuse the same trace through nested calls.

Measure request latency independently of the sum of overlapping stages. Record actual text and image token usage where available. Separate external API charges from local compute estimates. Report unavailable cost or tokens explicitly. Preserve edition, page, region and table provenance through safe identifiers. For each coverage case, distinguish the required exclusion check, the search actually performed, candidate count, unresolved exceptions and user-visible mentions.

**Exit check.** Inspect one complete trace per route and failure path. Compare status, cited sources, actions and answers with tracing enabled and disabled. A missing required exclusion search must be visible. A completed search cannot establish full exclusion recall.

### 5. Add sampled online evaluation and dashboard panels

**Both partners.** Extend **Query History & Traces**, **Performance Analytics** and **Evaluation & Quality** in the existing dashboard. Keep operational summaries separate from historical and formally judged results.

- Show throughput, errors, p50/p95/p99, stage timings, token and cost coverage, export lag and missing spans.
- Show empty retrievals divided by retrieval attempts. Exclude deliberate no-search refusals. Show candidate-to-citation retention as a live diagnostic and known-source hit rates on labelled probes. Reserve true Recall@k for cases with relevance labels.
- Show grading, retries, fallbacks, abstentions, refusals, verification failures, missing exclusion checks and unresolved checks by route. Include denominators and sample sizes.
- Sample eligible traffic asynchronously using a repeatable rule. A proposed starting rate is 10%, configurable by route. Run deterministic evidence and citation checks immediately. Keep any unvalidated judge scores diagnostic and respect V8.1 approval controls. Track failed evaluations and excluded traffic. Never infer correctness from a working link.

**Exit check.** Reconcile the dashboard with known synthetic counts, including zero traffic, partial data and no eligible answers. Confirm desktop and mobile layouts. Measure instrumentation overhead on identical workloads with tracing off and on. Record end-to-end p99 against the final under-two-second target.

### 6. Configure and demonstrate alerts

**Agentic engineer.** Predeclare the daily quality signal, threshold, time zone and minimum sample count. A proposed pre-validation signal is the share of scheduled synthetic probes that satisfy the expected action and reference checks. Keep this separate from the handbook's formal RAGAS confidence-bound targets. Add a local notification destination and alert history. Optional operational warnings can cover missing exclusion checks, high latency, empty retrievals and failed exports.

**Exit check.** Use controlled dates and an isolated test source. One low day stays pending. Two consecutive eligible low days trigger one notification. Continued failure does not duplicate it. A healthy day resolves it. Missing or undersampled days are unknown and break the consecutive-day sequence. Verify delivery and retain the rule, timeline, firing and recovery evidence. Keep simulated events out of real daily metrics.

### 7. Produce 50+ shareable traces and run release checks

**Both partners.** Run real requests on synthetic or explicitly cleared inputs. A proposed 60-trace pack uses ten cases each for facts, definitions, visual evidence, routed calculations, coverage and exclusions, and negative controls. Include retries and abstention where they actually occur. These must be fresh observability examples, independent of the sealed Step 13 set. Keep failures visible.

**Exit check.** Count unique persisted root traces, verify their child spans, provenance, redaction and accessibility, and prepare a private release inventory. Run unit, integration, browser, outage, performance and 30-question regression checks. Compare NDCG@10 and p99 against the recorded baseline. Keep judged faithfulness pending where labels are missing. Document any regression beyond measured noise through the existing ADR process. Retain T13-08 for investigation.

### 8. Complete publication and peer review later

**Both partners.** After explicit sharing approval, publish at least 50 individual cleared trace links and verify access as an external viewer. Keep the administrative console, unrelated traces and service credentials private. Obtain another pair's permitted trace links, use the course triage tree and document the first failed stage, evidence and suggested fix. A local inventory alone does not satisfy public sharing.

**Exit check.** Deliver the dashboard, tested alert rules and firing evidence, redaction report, working public links, peer-review notes, failure catalogue updates and Week 10 sync note. Revisit the 33-case audit, 50 judge items, 101 coverage reviews, earlier Lead adjudication and visual reviews separately. Formal Step 11 acceptance and full Milestone 5 sign-off remain open until their evidence is complete.

## Scope after V8.2

Step 13 belongs to V9.0. Keep the 60-question holdout sealed until the paired self-correction experiment. Step 14 covers deployment, security, sentence-level citation evaluation and the zero-shot comparison. V8.2 should produce measurements for those stages without changing the evaluation references or claiming those later results.
