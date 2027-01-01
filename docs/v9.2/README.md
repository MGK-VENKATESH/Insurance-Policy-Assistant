# PolicyLens V9.2 · Local operator guide

Use only the active development checkout. The [plan](IMPLEMENTATION-PLAN.md), [report](REPORT.md), [decisions](ADR.md) and [study protocol](PROTOCOL.md) apply to T13. The repository remains Insurance-Policy-Assistant. The faculty CO3 submission has no role in these commands.

## Start the dashboard

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v8_serve.sh
```

Open [PolicyLens](http://127.0.0.1:8130/) and check the V9.2 badge. Choose **Research & Experiments → Evaluation & Quality**. The newest panel compares draft checks and load measurements. Use **AI Assistant → Automatic** for the wording, document and room-rent demonstrations. Expand **Sentence sources**, **Exclusion check** and **How I checked**. Leave the Validation Workspace closed during this rehearsal. Stop the launcher with Control+C.

Use the existing Python 3.11 virtual environment, active snapshot `4cf379a7671f`, local MiniLM, TinyBERT, [V7 visual environment](../v7/README.md), MLX models, image and SQL stores. Local Qwen and Neo4j support optional dashboard features and full integration tests. The browser test needs Node, Playwright and Chrome. The Locust client uses `.runtime/v5/tools`. The separate RAGAS environment uses `requirements-v81.lock`. No downloadable private data or keys are included in Git. A bare clone cannot reproduce the private benchmarks.

## Start the restricted study service separately

```bash
bash ops/v92_stage.sh serve
```

Run the following in a second terminal in the same directory. It reads the research key locally without printing it.

```bash
POLICY_STAGE92=1 .venv/bin/python -B - <<'PY'
from agent.serve91 import credentials
import requests
url="http://127.0.0.1:8192"
auth={"Authorization":"Bearer "+credentials()["research"]}
print(requests.get(url+"/ready",headers=auth,timeout=5).json())
r=requests.post(url+"/ask",headers=auth,timeout=50,json={
    "policy":"auto","question":"Which policies cover maternity from day one?"})
r.raise_for_status()
print(r.json()["screen"])
PY
```

| Resource | Reader | Research | No key |
| --- | --- | --- | --- |
| Health version | Yes | Yes | Yes |
| Readiness and library | Own scope | Own scope | Denied |
| Retrieve and ask | One LIC edition | Two New India editions | Denied |
| Automatic maternity screening | Denied | Both permitted editions, with exclusions | Denied |
| PDF, image, history, reviews, indexing operations, public export and administration | Denied | Denied | Denied |

Use explicit IDs returned by `/library` for single-edition requests. The screen reports possible wording and keeps the eligibility decision unresolved. Approval of an answer, policy purchase or claim cannot be inferred from a matching phrase. Startup fails on an incomplete scope or mismatched snapshot. Readiness requires both worker processes for the role. The first vision request loads the model. A killed worker is recreated by the next request to that lane. The service runs only on loopback. Keep the owner-only `.runtime/v92/keys.json` private.

## Reproduce and verify

Save the original report before rerunning measurements. The following commands write V9.2 reports. They do not populate reviewer decisions.

```bash
bash ops/v92.sh replay
bash ops/v92.sh prepare
bash ops/v92.sh probes
bash ops/v92.sh repeat
bash ops/v92.sh study
bash ops/v92.sh pairs
bash ops/v92.sh judge
bash ops/v92.sh test
bash ops/v92.sh preview
```

The replay resumes only matching case and code fingerprints. The study joins previous private predictions from the development runtime by ID. The pairs runner extracts the pinned Git baseline in temporary storage and rebuilds fixed windows for the development sample. The judge checks the exact pre-existing calibration inputs and model fingerprint. The gated `bash ops/v92.sh ragas` command is reserved for after independent review. It can use only the local judge on port 11439. Keep the separate Step 13 set sealed.

Stop the standalone service before measuring the gateway. Use the existing local Lima instance and the unchanged, previously built ingress image. For a new machine follow the [gateway build instructions](../v9.1/README.md). Start and stop the VM only if it was idle before the exercise.

```bash
export PATH="$PWD/.runtime/v82/portable/bin:$PATH"
export LIMA_HOME="$(cat .runtime/v82/lima-path)"
export LIMA_CACHE_DIR="$PWD/.runtime/v82/cache"
limactl start --tty=false pl82
POLICY_LONG=1 bash ops/v92_stage.sh gateway
limactl stop pl82
bash ops/v92.sh manifest
bash ops/v92.sh verify
.venv/bin/python -B ops/v92_public.py --update
.venv/bin/python -B ops/v92_public.py
```

Docker runs the restricted Nginx ingress in Linux. The Python workers, visual inference, indexes and credentials stay on the Mac. The temporary proxy and SSH forwarding use ports 8192–8195. No live endpoint is provisioned. A direct run skips Docker and cannot satisfy the release checks. Use the original V9.1 Git revision to repeat the baseline with isolated writable storage.

Run `bash ops/v92.sh private` only on the clean reviewed commit with local integration services available and isolated test databases. It verifies digests, runs the full test suite and repeats the draft regression twice. Only the configured maintainer may post the SHA-specific status `policylens/private-30` with description `V9.2 private <full head SHA>`. The command does not update GitHub or attest faithfulness. A change in failures, ranking quality or latency outside the recorded allowance blocks the gate.

## Recovery

Stop the temporary launchers. Check the active snapshot, model and catalog checksums, key permissions and worker logs before trying again. For rollback provision a separate development checkout at `0869311525272ee70deea37b45151d1594f6c4f5` with an independent copy of its V9.1 runtime and follow its own verification guide. Never reset this checkout or use the frozen CO3 submission. No schema migration is needed.

### Repeating the private gate on a memory-limited Mac

The integration tests use Qwen before the visual replay. Follow the [timing incident decision](ADR.md) and use an isolated local model server for the test suite. If port 11434 is free, run `OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_KEEP_ALIVE=5s ollama serve` in a separate terminal. If that port is occupied, first arrange an isolated test window. Leave unrelated services alone. Use a disposable development Neo4j copy on 17687. Run `bash ops/v92.sh private` in the checkout. Afterward stop only the temporary processes you started. Retain the first attempt for comparison before repeating a check on the same revision. Inspect both timing results under `.runtime/v92/ci/$(git rev-parse HEAD)/repeat.json` and verify the command exit status.
