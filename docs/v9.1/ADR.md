# V9.1 decision record

The [original ADR register](../adr/decisions.md) remains historical. This table records the impact of private deployment on each decision.

| Decision | V9.1 application |
| --- | --- |
| ADR-001 | Retrieve only within the role and exact edition. Preserve rankings separately from cited evidence. |
| ADR-002 | Serve checked wording without a remote generator. Retain optional local generation in the dashboard. |
| ADR-003 | Keep the MLX worker on the Mac. Containerize the ingress proxy alone. Validate SQL and visual page coordinates through that proxy. |
| ADR-004 | Match every rendered claim to a verified source, page and answer character range. Surface candidate restrictions without a three-item cap. |
| ADR-005 | Keep the hybrid RRF contract and top-ten scoring. Report the initial, final and retained text score on one fixed denominator. |
| ADR-006 | Keep read-only snapshot-local indexes. Give each role a separate serial worker and in-memory cache. |
| ADR-007 | Retain the existing small reranker with its non-reranked fallback. Keep the same question mix when profiling. |
| ADR-008 | Keep graph experiments private. Do not authorize graph writes or expose the graph API through the gateway. |
| ADR-009 | Retain one local dashboard. Add a separate restricted FastAPI profile with an allowlist, bounded worker lifetime and no chat storage. |

## Recovery and performance decisions

The previous five missing text rankings followed unsuccessful visual switches. Keep the last usable text search visible to retrieval diagnostics. A missing verified cell still forces an abstention. Score missing final rankings as zero and track the three measures side by side. The difference between retained and final scores reflects a reporting change, not an improvement in verified answer quality.

The first open replay checked 101 flagged retrieval cases. Comparing draft coverage labels against the actual search path revealed ten more retrieval cases involving suicide and loan conditions. The expanded rule also covers self-inflicted events, foreclosure, surrender, lapse and revival. Rerun every open case after the change. The measure of an applicable exclusion remains separate from candidate discovery.

Compare the 30 draft cases to V9.0 on unchanged labels. Two independent reruns within the same text process estimate descriptive NDCG and p99 spread. The private gate uses those absolute differences as provisional tolerances. Two sweeps cannot establish a robust noise distribution. Investigate any newly failed case or drift beyond tolerance before attestation. The first diagnostic observed 8,512.72 ms regression p99 against 6,508.46 ms in V9.0. A later sweep reproduced the same action and ranking results at different timings. Cold vision startup, shared GPU pressure and queueing affect the tail. Keep the cold path open until isolated repeated measurements and sustained load meet the target. Do not tune labels or remove slow routes.

A public release would need separately cleared data, authenticated identities, network protection, bounded logging and a tested rollback artifact. Rehearsal in a loopback VM cannot establish those properties.
