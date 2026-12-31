# PolicyLens V8.0 · Automatic policy answers

The active development checkout implements the [V7.1 and V8.0 plan](IMPLEMENTATION-PLAN.md) for T13 Steps 9 and 10. See the [visual comparison](../v7.1/REPORT.md) and the [regression report and failure catalogue](REPORT.md). Both use development labels. Independent review and formal milestone acceptance remain pending.

## Start on this Mac

Use the existing development checkout with its own Python 3.11 environment, the public snapshot `4cf379a7671f`, V7 visual runtime, local model files and private development databases. The [main README](../../README.md) lists the two installation roots and ports. Never use the academic copy as a data source or test fixture.

1. Open Ollama. From the development root, follow the commands below. LangGraph 1.2.25 is installed here and pinned in [requirements.lock](../../requirements.lock). A V7 environment being upgraded for the first time needs `.venv/bin/python -m pip install -r requirements.lock`. A Git clone alone lacks the raw corpus, model weights and visual page store.
2. Use the [V7 setup](../v7/README.md) if the separate Metal reader environment or page index is missing. Keep the existing installation and image index when they are healthy.
3. Run the foreground launcher below or double-click `Start.command`. The launcher checks the snapshot and thresholds, verifies TinyBERT, prepares text retrieval and serves the single dashboard. Wait for Uvicorn before opening a browser.

```bash
unset POLICY_DB POLICY_REVIEW_DB POLICY_REVIEW_DIR POLICY_PORT OLLAMA_HOST OLLAMA_MODELS HF_HOME HF_HUB_CACHE NEO4J_HOME NEO4J_CONF
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
curl -fsS http://127.0.0.1:11434/api/tags
bash ops/graph.sh status || bash ops/graph.sh start
bash ops/v8_serve.sh
```

Open [PolicyLens](http://127.0.0.1:8130/). Check [health](http://127.0.0.1:8130/health) for version 8.0.0, active snapshot, 274 documents and prepared retrieval. [Visual status](http://127.0.0.1:8130/api/v7/visual/status) reports the page store. A port check alone cannot prove inference quality. Use Command+Shift+R on an older browser tab if the version badge is stale.

## Demonstrate the workflow

1. In **AI Assistant → Automatic**, select the edition using Filters. Ask “What waiting period applies to pre-existing diseases?” Open the evidence, page links and **How I checked**. Read the conditions and the schedule before drawing conclusions.
2. Select New India Assurance Senior Citizen Mediclaim, October 2021, edition prefix `46915f`. Ask “Room rent for sum insured 100000?” and inspect the daily amount, shared cap and page 8. Omit the amount to try clarification. The calculator supports the verified schedule in this edition.
3. In the same edition, ask “What are the maximum charges for septoplasty?” Expand the highlighted cell on page 9 and open the PDF. [Visual Document RAG](http://127.0.0.1:8130/#visual-rag) remains available for explicit visual searches.
4. Start a fresh chat and remove filters. Ask “Which policies cover maternity from day one?” Inspect the editions searched. This is a text screen for explicit wording. A missing match cannot establish absence of cover. “Will my claim be approved?” should receive a refusal.
5. Open **Research & Experiments → Evaluation & Quality** for the measured results. Manual and Comparison remain research controls. Personal uploads and OCR use the existing isolated upload path and stay outside the public tool scope.

## Implementation by phase

| Phase | Implementation |
| --- | --- |
| 0 · Baseline | [Baseline](../../eval/v8/baseline.py) records the original text path, [input digests](../v7.1/manifest.json) and local responses before comparison. |
| 1 · Retrieval tools | [Typed requests](../../agent/tools8.py) bind the server's allowed edition set and reader role to the active snapshot. Hybrid uses BM25, MiniLM, RRF and TinyBERT. The page reader uses ColPali and SmolVLM. SQL verifies read-only cell addresses and arithmetic. [Schedule selection](../../visual/schedule8.py) checks explicit table axes. |
| 2 · Routing | [LangGraph](../../agent/graph8.py) selects hybrid, visual, SQL, elapsed-time calculation or scoped maternity screening. Clarifications, claim predictions and unverifiable personal records stop before retrieval. Routing is rule-based. The model cannot select arbitrary SQL or issue tool instructions. |
| 3 · Exclusions | The workflow scans checked passages for related terms, conditions, exceptions and exclusions and follows explicit references one level. It retains candidate clauses with page links. Missing checks and direct eligibility requests block a coverage decision. Review is required to establish applicability. |
| 4 · Grading | The weakest text subquestion or the verified structural evidence determines the grade. Below 0.25 the system abstains. Between 0.25 and 0.90 it tries one scoped rewrite or fallback. At 0.90 or higher it may answer if the source checks pass. A grade is a retrieval signal. |
| 5 · Assistant | [Transport adapter](../../agent/automatic8.py) connects Automatic chat, `/ask` and `/api/ask`. Explicit edition IDs are verified before clause search. The local generator can explain non-coverage passages with evidence verification. A failed check leaves labelled source extracts. Direct API query logs redact user text. Saved conversation history follows local settings. |
| 6 · V7.1 | [Paired replay](../../eval/v8/replay.py) alternates the order of the two arms. [Scoring](../../eval/v8/report.py) checks IDs, snapshot, edition and workflow fingerprint. |
| 7 · Regression | [Source and action checks](regression.json), [tool audit](tools.json), [thresholds and confusion matrices](calibration.json), [contract tests](../../tests/test_agent8.py) and [Chrome checks](../../tests/agent8.cjs) cover the release. |

## Reproduce locally

Use a separate terminal from the development root. The evaluation uses local models and existing public indexes. The browser tests require installed Chrome and Playwright. Use temporary chat and review directories for tests. Work on a private copy of any completed worksheet. Calibration regenerates the blank templates. Keep predictions, questions with real user content, databases and credentials out of Git.

```bash
umask 077
mkdir -p .runtime/v8
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1
export POLICY_DB="$PWD/.runtime/v8/test.sqlite" POLICY_REVIEW_DIR="$PWD/.runtime/v8/review"
export POLICY_REVIEW_DB="$PWD/.runtime/v8/review.sqlite"
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m eval.v65_report --check
test -s .runtime/v8/baseline.json || .venv/bin/python -m eval.v8.baseline
.venv/bin/python -m eval.v8.calibrate
.venv/bin/python -m eval.v8.audit
.venv/bin/python -m eval.v8.replay
.venv/bin/python -m eval.v8.report
```

Replay resumes from matching local checkpoints. Use `--fresh` to remeasure every case. Run audit and replay on the Mac with Metal available. Stop other heavy workloads before measuring latency. Report files are regenerated by these commands. The narrative report below reflects the recorded run. Archive that run before replacing it.

For Chrome automation, export `POLICY_TEST_URL=http://127.0.0.1:8180` and the temporary paths above in both test terminals. Serve with `POLICY_PORT=8180 bash ops/v8_serve.sh` in one and run `node tests/agent8.cjs` and `node tests/visual7.cjs` in the other. Use one prepared server at a time on memory-constrained Macs. The Chrome scenarios write disposable conversations.

## Stop or return to V7

Use Control+C in the serving terminal. A new terminal can run the launcher again after the port is released. For a true rollback, preserve the development working tree and its private runtime first. Create a separate, isolated development checkout of commit `65d01a5` and restore a compatible V7 development snapshot with separate writable copies of data, configuration, environments and runtime. Run its V7 launcher on a free loopback port. Running the old launcher in the current tree still imports V8 code. No CO3 files, ports or stores are needed. Rollback itself has not been exercised.
