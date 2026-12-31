# PolicyLens V8.2 · Local monitoring

Use the development checkout. The frozen CO3 installation has its own ports and storage. V8.2 uses the existing Python 3.11 virtual environment, the active V8.1 snapshot, local MiniLM and TinyBERT, and the separate V7 environment and visual index. For rebuilds see the [V7](../v7/README.md) and [V8](../v8/README.md) guides. Docker is optional for dashboard use.

## Open the dashboard

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v8_serve.sh
```

Open [PolicyLens](http://127.0.0.1:8130/). You can also double-click `Start.command` in Finder. Use one launcher at a time. The server prepares the indexes before accepting requests. Stop it with Control+C.

1. In **Research & Experiments → Evaluation & Quality**, choose **Synthetic probes**. The checks cover the expected action, required searches, structural PDF links and a page match where labelled. Check the UTC daily counts and alert inbox. Older evaluation reports are below this panel.
2. Open **Performance Analytics** and select the same traffic. Compare the root p99 with the stage table. Stages overlap, so their sum can exceed the request time. Expand model usage for token reporting coverage. Missing counters are unknown.
3. Open **Query History & Traces**, select the traffic and expand one of the latest 30 requests. Compare the root ID to the HTTP `X-Trace-Id` response header. The local view hides the question, policy text, answer and user identifiers.
4. Switch to **Live requests**. Ask the assistant a public wording question in Automatic mode, then refresh the panel. Live traffic can be empty. Offline tests and simulated incidents do not seed it.

## Run the checks in a second terminal

Use the same development directory for all commands. The runner sets disposable chat and review paths. The probe pack reads public editions, uses the real ASGI endpoint with a reusable V7 worker and never reads the Step 13 question set. It works without an Ollama or Neo4j server in the default quote configuration.

```bash
bash ops/v82/monitor.sh status
bash ops/v82/monitor.sh probes
bash ops/v82/monitor.sh alerts
bash ops/v82/monitor.sh regression
bash ops/v82/monitor.sh http
bash ops/v82/monitor.sh manifest
.venv/bin/python -m pytest -q tests/test_observe82.py
```

The probes resume by ID within the UTC day. Use `probes --repeat` to deliberately rerun. The window counts every trace, while alerts count only the last result per probe per day. Reports go to `.runtime/v82/`. Historical evidence in this directory is a snapshot, never refreshed automatically.

For scheduling, run `bash ops/v82/monitor.sh daily` in a terminal. It checks hourly for unfinished probes, attempts a local export if configured, and can be stopped with Control+C. Keep the Mac awake for scheduled runs. No background job was installed. Without the scheduler, run probes manually. No traffic means unknown quality. The inbox processes closed days during probe writes and dashboard reads.

## Optional private Langfuse 3.150.0

The tested Mac has a project-specific temporary Lima VM with no project folder mounts. Use these commands while the VM exists.

```bash
bash ops/v82/preview.sh status
bash ops/v82/preview.sh up
curl -fsS http://127.0.0.1:3082/api/public/health
bash ops/v82/monitor.sh export --verify
```

Wait for the health check before exporting. Open [local Langfuse](http://127.0.0.1:3082/). The bootstrap email is `owner@policylens.invalid`. Read `PL_LOGIN` privately in `.runtime/v82/stack.env`. Never commit, screenshot or send that file. Verified private links are in `.runtime/v82/inventory.json`. Use `bash ops/v82/monitor.sh export --watch` for ongoing delivery. Allow for asynchronous ingestion before verifying again. Stop the exporter with Control+C and the test stack with `bash ops/v82/preview.sh stop`.

The VM lives under macOS temporary storage and can disappear. For a persistent local Docker installation use Docker Compose v2 and `bash ops/v82/stack.sh up` instead. Only one stack may occupy port 3082. Use a local Docker context. The project gets dedicated volumes. The helper creates private credentials on first use. On a replacement stack, run `bash ops/v82/monitor.sh export --replay-synthetic`, then `bash ops/v82/monitor.sh export --verify`. Stop with `bash ops/v82/stack.sh stop`. The replay option resets synthetic delivery flags. Normal export also sends any pending redacted live traces to the local collector. Never expose the port publicly.

## Operational boundaries

- The spool is `.runtime/v82/live.sqlite`. Set `POLICY_OBSERVE=0` before launch to disable new captures. The assistant continues without an exporter. The exporter only uses the fixed loopback URL, ignores proxy settings and does not follow redirects.
- Request events age out after 14 days on insertion or export, and the dashboard reads at most 1,000 recent rows per traffic type. Aggregate daily counts and alerts persist. Langfuse has separate storage and retention. The local cutoff does not purge collector volumes. A hard process exit can lose queued writes.
- The [configuration](../../config/v82.json) controls sampling. Live selection uses the first 32 random trace-ID bits modulo 100. Route overrides can replace the 10% default. Synthetic traces are all checked. A structural pass can accompany an abstention or wrong page.
- For the isolated outage test stop only the V8.2 collector, run `bash ops/v82/monitor.sh privacy offline`, bring the collector back up, then run `bash ops/v82/monitor.sh privacy online`. This creates disposable marker traffic. The application chat database is separate from telemetry and intentionally stores chat history.
- Run browser tests only on a disposable preview on port 8182 with a clean live spool and the recorded 60-probe fixture. See [results](REPORT.md) for limitations. No shared link or reviewer action is created by these scripts.
