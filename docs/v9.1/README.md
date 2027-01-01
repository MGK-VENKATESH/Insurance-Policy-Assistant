# PolicyLens V9.1 · Private release rehearsal

[Measured results](REPORT.md) · [Deployment decisions](ADR.md) · [Comparison protocol](PROTOCOL.md) · [Plan](IMPLEMENTATION-PLAN.md)

## Run on the development Mac

Use the existing Apple Silicon development environment. The full source library and models stay on this Mac. The Git repository alone cannot recreate the private runtime. Use separate terminal tabs for the dashboard and the optional restricted API.

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v8_serve.sh
```

Open [the dashboard](http://127.0.0.1:8130/). The launcher name is historical. Check the V9.1 badge. In **AI Assistant → Automatic** select the exact edition, ask a wording question and expand **Sentence sources**. **Research & Experiments → Evaluation & Quality** shows the new private deployment results alongside the archived V9.0 comparison. The dashboard remains a trusted single-user application with reviewer access. Keep it on loopback.

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v91_stage.sh serve
```

This starts a separate study API at 127.0.0.1 port 8192. First startup generates one random key per role in a local owner-only file. Never paste the tokens into shell history, screenshots or a browser. Stop each foreground service using Control+C in its own tab.

Use a third project terminal for a check that reads the reader key inside Python.

```bash
.venv/bin/python -B - <<'PY'
from agent.serve91 import credentials
import requests
url="http://127.0.0.1:8192"
headers={"Authorization":"Bearer "+credentials()["reader"]}
assert requests.get(url+"/ready",headers=headers,timeout=5).json()["ready"]
p=requests.get(url+"/library",headers=headers,timeout=5).json()["editions"][0]
r=requests.post(url+"/ask",headers=headers,timeout=50,
                json={"policy":p,"question":"Which provision explains the grace period in this edition?"})
r.raise_for_status()
print(r.json()["status"],[c["page"] for c in r.json()["citations"]])
PY
```

## Access matrix

| Resource | Reader | Research | Unauthenticated |
| --- | --- | --- | --- |
| Version at GET /health | Yes | Yes | Yes |
| GET /ready and /library | Own scope | Own scope | Deny |
| POST /retrieve and /ask | LIC 189d691d73a98d | New India 06ce9d2853da81 and 46915f85ad9db8 | Deny |
| Documents, images, history, graph APIs, uploads, review, settings, admin, trace export | Deny | Deny | Deny |

Only 3 of 274 editions enter these study scopes. That excludes 271 editions. No documents are cleared here for public distribution. [DATA.md](../DATA.md) records the source restrictions. Citation metadata includes the edition, issuer, page and source position. Inspect the original in the trusted dashboard. The service never returns a reusable PDF URL. Both roles are local test identities. It accepts explicit policy IDs only and cannot persist a conversation.

## Runtime and gateway

The test environment uses Python 3.11.11, FastAPI 0.169.1, uvicorn 0.58.0, Pydantic 2.14.4, LangGraph 1.2.25, sentence-transformers 4.1.0, NumPy 1.26.4 and PyMuPDF 1.26.4. The separate load tool uses Locust 2.48.0. Use the [existing visual environment](../v7/README.md), snapshot 4cf379a7671f, catalog, embeddings and local model fingerprints in [manifest.json](manifest.json). Run memory-intensive suites sequentially on this 8 GB machine. The restricted profile uses verified quotations and local table calculations. It does not require Ollama or Neo4j. The full integration suite also uses the existing development graph and Ollama.

The Docker component is a loopback reverse proxy. The host worker owns read access to the local index and Metal models. No data, keys, Python runtime or host disks are mounted in the image. The image is pinned by digest. On a Linux host with a compatible separately verified backend, the compose file assumes a host worker listening at 127.0.0.1 port 8192. The Linux inference path is untested. On this Mac use the existing temporary Lima environment only while available.

```bash
export PATH="$PWD/.runtime/v82/portable/bin:$PATH"
export LIMA_HOME="$(cat .runtime/v82/lima-path)"
export LIMA_CACHE_DIR="$PWD/.runtime/v82/cache"
limactl start --tty=false pl82
COPYFILE_DISABLE=1 tar --no-xattrs -C ops/v91 -cf - Dockerfile nginx.conf | limactl shell pl82 sudo docker build -t policylens-gateway:9.1 -
bash ops/v91_stage.sh gateway
limactl stop pl82
```

Stop the standalone study API before the gateway exercise. The script creates a temporary worker on Mac port 8195, an SSH reverse tunnel on guest port 8192, an unprivileged gateway on guest port 8193 and a client tunnel on Mac port 8194. It shuts down the worker, container and tunnels on exit. Stop the VM only if you started it. If the disposable VM no longer exists, use the [Docker setup](../v8.2/README.md) to provision an isolated environment first. Direct mode bypasses the gateway and produces a diagnostic only. Rerun gateway mode before inspecting packaged release evidence.

## Reproduce the evidence

Run the following in order. Use the same checkout, models and snapshot. Review the resulting Git diff because these commands update the V9.1 evidence. Private cases and credentials stay in the ignored directory.

```bash
bash ops/v91.sh replay
bash ops/v91.sh prepare
bash ops/v91.sh probes
bash ops/v91.sh repeat
bash ops/v91.sh test
bash ops/v91.sh preview
bash ops/v91_stage.sh gateway
bash ops/v91.sh manifest
bash ops/v91.sh verify
.venv/bin/python ops/v91_public.py --update
.venv/bin/python ops/v91_public.py
```

Start the temporary VM for the gateway step as described above. The replay reuses matching case and code digests, and the repeat step always recomputes the 30 cases twice. The browser check uses Chrome, Playwright and an isolated chat database. The synthetic spool remains under .runtime/v91. Restart a timed-out role with a new authenticated query. A missing key, index or snapshot mismatch requires operator correction. Never bypass startup validation.

## CI and rollback

Public CI validates the aggregate manifest and historical portable checks without private inputs. A trusted maintainer runs `bash ops/v91.sh private` from the exact reviewed clean commit with test services ready. It verifies model and file fingerprints, runs pytest and performs fresh regressions. It writes local evidence only. The PR status context remains `policylens/private-30`. Only the configured POLICYLENS_VALIDATOR may attest it, using the description `V9.1 private <full head SHA>`. A mismatch, missing evidence or new regression blocks the check. This is an engineering status only. Independent faithfulness remains pending.

To withdraw the private candidate stop its foreground process and gateway. There is no earlier approved public image to deploy. To reproduce V9.0, provision a separate development checkout at commit 06a3e4151f5046dca5921bdfe1b25f913ebcff63 with an independent copy of the V9.0 runtime, confirm snapshot 4cf379a7671f and run its own `bash ops/v9.sh verify` before startup. Never reset the active folder or use the CO3 submission for rollback. Setting POLICY_CORRECTIVE=0 runs a separate V8.2 routing diagnostic.
