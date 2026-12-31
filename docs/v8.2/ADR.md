# Decision · Private telemetry with local Langfuse

**Scope.** Keep the existing Automatic workflow and its V8.1 source checks intact. Request middleware attaches one random trace ID. Context-local LangGraph callbacks and thin tool hooks record allowlisted fields. The exporter runs independently. No model prompt capture or automatic cloud tracing is enabled by the launcher.

## Trace contract v1

| Field group | Rule |
| --- | --- |
| Trace ID, role, query, rewrite | Random 32-character root, anonymous or synthetic role. Live questions and rewrites are redacted. Null rewrite means no observed retry. Only the in-process driver assigns a synthetic ID. The exporter obtains its question from the fixed registry. |
| Route, source versions, prompt | Route is allowlisted. The baseline revision plus [file digests](manifest.json) identify the configuration and prompt code. Multi-edition results retain per-turn checks. |
| Candidates and reranked results | Source aliases are truncated SHA-256 identifiers, useful for equality checks but still linkable. Scores are stage-specific. Cache-only ranks carry null scores. A page and a region are distinct sources. |
| Grade, retries and action | The root holds the last grade. Per-stage events include earlier decisions. Status includes refusals, abstentions, incomplete verification, errors and interrupted streams. |
| Timings and usage | Timestamps use UTC. Monotonic offsets and elapsed time use milliseconds. Per-model spans carry available provider counts. Unknown counts are null. Cost tracks external USD only. |
| Answer, citations and verification | The live answer is redacted. Synthetic output is an action and source count by design. Raw completions and copyrighted wording stay out of Langfuse. References retain hashed region and edition IDs, PDF page and available row and column numbers. A valid edition link is a structural check. |

## Operational tradeoffs

- A 512-item in-memory queue separates request handling from local SQLite writes. Overflow and write failures increment process counters. Abrupt termination may lose unsaved items. The disk spool uses a 14-day window and has no fixed byte quota.
- The exporter uses the pinned v3 server's ingestion API with deterministic IDs and explicit receipts. It sends no chat database or review fields. Failed batches back off up to 300 seconds. A successful receipt is only ingestion acknowledgement. Use readback to check persistence.
- The local dashboard inbox is the notification destination. Days with fewer than 10 distinct synthetic probes cannot trigger or clear an alert. Two consecutive closed days below 85% open one incident. A subsequent eligible day at or above 85% resolves it. Thresholds apply only to synthetic action and reference checks.
- Retain the original low-signal results for investigation. No changes to corpus selection, retrieval scoring, risk controls, reference labels or review decisions were justified by an observability exercise.
