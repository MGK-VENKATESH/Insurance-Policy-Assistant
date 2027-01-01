# PolicyLens V9.0 · Corrective retrieval

[Development results](REPORT.md) · [Design decision](ADR.md) · [Paired protocol](PROTOCOL.md) · [Plan](IMPLEMENTATION-PLAN.md)

## Try it on this Mac

Use the active development checkout with its existing Python 3.11 environment, public snapshot, retrieval shards and V7 visual worker. Keep the CO3 installation on its own ports. The default quotation workflow has no paid provider dependency. Qwen explanations in Automatic chat use local Ollama when available. Existing visual questions require the V7 local models and index. See the [V7 setup](../v7/README.md) and [V8 guide](../v8/README.md).

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v8_serve.sh
```

This is the retained development launcher. Wait for startup, then open [PolicyLens](http://127.0.0.1:8130/). Check the V9.0 badge. Stop the server with Control+C before starting it again.

1. Open **AI Assistant → Automatic**. Select the exact edition ending in the short ID `06ce9d` (full ID `06ce9d2853da81`). Use a new chat for each example.
2. Ask “Quote the policy definition of hospitalisation, please.” Open **How I checked** to see the evidence grade, search mode and source count. If the optional explanation cannot be verified, the original wording is shown with an insufficient status.
3. Ask “What waiting period and portability exception apply to pre-existing diseases?” Inspect **Followed clause links**, the quoted passages, the exclusion search and the cited page. A related clause is a lead for review. Its presence alone does not establish applicability.
4. Try “After 7 months how many months remain for pre-existing disease waiting?” Compare the inputs in the calculation against the cited clause. Try a claim prediction separately to see the refusal path.
5. Open **Research & Experiments → Evaluation & Quality**. The first panel compares the earlier open replay and V9. Expand the details for round counts and remaining failures. Under **Evidence checks**, switch from live traffic to synthetic probes. Performance and request traces include per-stage details. The API for the fixed aggregate reports is [correction](http://127.0.0.1:8130/api/correction).

For a temporary rollback, stop the dashboard and run `POLICY_CORRECTIVE=0 bash ops/v8_serve.sh`. This switches the Automatic engine to V8.2 while retaining the V9 dashboard. Restart normally to re-enable correction. The archived V8.2 monitoring wrapper points at its own spool.

## Reproduce the automated work

Use a second terminal in the same root. These commands use local models and isolated chat paths. Keep benchmark jobs serial. The manifest check needs Git history, local model caches and the exact release files. The baseline and replay also require the existing V8 and V8.1 private development captures.

```bash
bash ops/v9.sh manifest
bash ops/v9.sh baseline
bash ops/v9.sh development
bash ops/v9.sh probes
bash ops/v9.sh http
bash ops/v9.sh compare
bash ops/v9.sh verify
bash ops/v9.sh test
bash ops/v9_preview.sh
```

- Development reuses per-case files only when both release and input digests match. It reads the open split, the 30 draft regressions and 40 visual questions. The baseline command regenerates the local 30-case V8.2 comparison.
- Probes repeat all 60 synthetic requests. The live monitor window includes repeat runs, while daily checks and published comparisons use the latest result per probe. The side-by-side comparison also requires the original 60 V8.2 synthetic events to remain available. Keep the saved [comparison](comparison.json) when the local retention window expires.
- HTTP runs use a temporary loopback server and normal per-request vision worker. The browser smoke test needs Chrome, Playwright and port 8190. It copies the latest synthetic events into a disposable spool and uses a separate chat database.
- The local spool is `.runtime/v9/live.sqlite`. Reports under `docs/v9` contain public metrics, public regression IDs and synthetic aliases. Keep raw outputs, labels, chat text, private identifiers and traces out of Git. Optional Langfuse export is separate. No background job is installed.
- No script above releases the protected set. The [paired protocol](PROTOCOL.md) records later human steps and the conditions for a formal claim.
