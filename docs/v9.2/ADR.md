# V9.2 engineering decisions and security review

## Scope and ownership

The [charter](../charter.md) supplies the local load target. This implementation uses role responsibilities, with individual owner confirmation left to the team. The retrieval engineer owns ranking, clause grouping, table coordinates and reproducible timings. The agentic engineer owns abstention, source verification, scope enforcement and monitoring. Both review changes before live deployment.

## Architecture

```text
Dashboard on loopback
  Automatic → edition guard → corrective graph → text / visual / calculation
  → exclusion scan → grade → bounded retry → verified citations
  Evaluation & Quality → allow-listed aggregate reports

Local test client → SSH → containerized Nginx → Mac study API
  → bearer token → authorized role → bounded text or visual queue
  → role-specific worker → same graph in quotation mode
  → final edition and character-range checks → JSON without PDF URLs
```

The trusted dashboard and restricted service serve different audiences. No dashboard, graph, upload, trace or reviewer endpoint is exposed through Nginx. The V9.1 container is reused unchanged. Linux handles ingress only. macOS handles Python and MLX inference. This rehearsal does not establish portability to a Linux inference host.

| Earlier decision | V9.2 disposition |
| --- | --- |
| ADR-001 | Enforce exact edition and role on requests and returned references. Only the research role can screen its two editions. |
| ADR-002 | Use quotation mode for timing. Optional local generation retains independent verification and fallback. |
| ADR-003 | Preserve the existing ColPali and SmolVLM weights and scanned-page artifacts. Cache page rankings and readbacks by request, role, snapshot, page digests and model fingerprint. |
| ADR-004 | Verify source coordinates, units, text and offsets. Group duplicate restriction text under its clause and retain all source IDs. |
| ADR-005 | Preserve RRF, TinyBERT, original labels, top-ten cutoff and the separate initial, final and retained rankings. |
| ADR-006 | Keep local read-only indexes. Queue each role and initial route independently. Cap each feature cache at 64 items and each lane at 12 active or waiting requests. |
| ADR-007 | Keep existing reranking fallback. Record search time, cache state and reranking across the profile. |
| ADR-008 | Retain the research graph views. Graph writes and experiments remain outside the study API. |
| ADR-009 | Keep the existing FastAPI and JavaScript dashboard. Add the new comparison to Evaluation & Quality. |

See the [original decision register](../adr/decisions.md) and [V9.1 decisions](../v9.1/ADR.md).

## Security and release risks

- Two disjoint role lists are configured in `config/v92.json`. Authentication precedes dispatch. An explicit ID cannot widen the role. The new automatic screen checks the server-derived scope, every returned policy ID and each exclusion scan. It abstains from eligibility decisions. A positive wording match still needs review.
- Separate worker processes constrain in-memory cache reuse. A timeout cancels only work owned by that request. Process groups stop native children on cancellation. A queued caller timing out cannot stop the active request. Readiness checks worker exits and the active snapshot. Model loading can still fail after readiness.
- The PDF, page image, stored grid, original cell, unit and header are checked when grounding table evidence. A readback is advisory. A simulated visual outage tests source-only recovery. A contradictory clock, missing requested endorsement or changed citation must prevent unsupported output. No approved second model provider is configured.
- Source and question screening, denial of unknown request fields, role checks, synthetic canaries and page ownership tests reduce risk. Pattern matching can miss novel injection or personal details. Retrieved mentions are possible restrictions. The graph resolves one level of explicit links. Unresolved references and semantic exceptions need independent review.
- The local proxy, test identities, model caches and offline trace inventory do not provide public authentication, transport termination for internet clients, penetration testing, permission to distribute wording or approval to publish.
- The profiling fields are internal diagnostics. Request time includes receipt of the final byte. Transport and dispatch is the client duration minus parent-worker elapsed time. It includes serialization, proxy, tunnel and dispatch overhead. Nested tool measurements overlap. Peak RSS is the Mac worker process high-water mark in bytes and excludes separate inference children.
- Visual requests presented initially as text may switch tools within that worker. Readiness warms a text query, while the first image request incurs cold startup. Preserve this distinction when sizing the next deployment.

## Acceptance policy

The handbook requires strict p99 limits at a declared load. Warm repeated prompts can benefit from a high hit rate. The more varied dashboard probe series and the first visual request are reported separately. Never extrapolate private performance to a live deployment. The 30-case regressions keep their original expectations, including the source mismatch in T13-08. The higher first repeated p99 compared with V9.1 warrants another isolated run before release. No threshold, grading rule or branch protection was relaxed.

## Regression timing incident on the 8 GB Mac

The first commit check on `3943c47` returned 29/30 twice with NDCG@10 of 0.846167 on 18 ranked cases. The first sweep took 22,299.46 ms p99, exceeding the unchanged 7,258.66 ms comparison limit. The second measured 5,426.76 ms. The service still held a 2.1 GB Qwen model on the GPU during the first sweep after the integration suite. The idle model was unloaded at the transition into the second sweep. Memory contention is plausible, although startup costs and filesystem caches can also contribute.

**Decision** · Preserve the failed measurement and block its attestation. On the next isolated attempt use a short keep-alive for the temporary integration-test model service. The quotation-only regression has no dependency on a loaded Qwen model. Keep the visual model, both fresh sweeps, fixed questions, acceptance threshold and deadline unchanged. This setup cannot establish performance when both models must stay resident. Record the second attempt independently under its own Git revision.
