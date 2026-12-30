# Reproduce V6.5 locally

Use the existing research checkout with its authorized PDFs, active manifest, docs/upgrade/active.csv, historical eval/v2 inputs, V6.2 element database, lab snapshots, baseline Git tag and model cache. The repository alone omits these private inputs. Use the pinned [main environment](../../requirements.lock) and [evaluation tools](../../requirements-v5.txt). The implementation was exercised on the existing Mac virtual environments. Fresh third-party installation validation remains open.

## Dashboard

```bash
source .venv/bin/activate
bash ops/v65_model.sh
bash ops/v65_serve.sh
```

The first command after activation downloads the pinned TinyBERT files if absent. It checks [six SHA-256 hashes](../../config/tiny65.sha256) before activating the model. The launcher repeats the check. It binds only to loopback. Leave the terminal open. In a second terminal use `curl -fsS http://127.0.0.1:8130/health`. Confirm version 6.5.0, the expected snapshot and the two preparation flags. Use Control+C in the serving terminal to stop it.

- [Dashboard](http://127.0.0.1:8130/) → Corpus → Clause Explorer. Choose an edition, enter a question and expand **Rank evidence for this edition**. Page and tag filters apply only to the ordinary list. The ranker has a separate result panel.
- In **AI Assistant → Automatic**, ask “What is my room rent limit under NIAHLIP21315V022021?” Confirm the October 2021 edition for the test. Enter “₹1,00,000”, then ask “What about ICU?” Open both highlighted previews and check the corresponding rows on page 8. Use a new chat to verify that an earlier amount does not carry over. The original PDF and local structural index must be available.
- In the same sidebar, open **Research & Experiments → RAG Experiment Lab → Saved benchmark questions** to see the lab cases and six notebook links.
- **Research & Experiments → Performance Analytics** shows recorded tests. The V6.4 section retains its historical values. Health reports which live backend is selected.
- Ollama is needed for generation. The optional graph service uses the project Bolt port 17687. For the existing Homebrew Java 21 installation use `export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home` and `bash ops/graph.sh start`.

For lower startup memory, use `python -m uvicorn app:app --host 127.0.0.1 --port 8130 --no-access-log` in place of the prepared launcher. To disable the library embedding batch use `POLICY_BATCH65=0 bash ops/v65_serve.sh`. A missing or corrupted TinyBERT model prevents the prepared launch and returns 503 on explicit TinyBERT requests to a lazy server. The original BGE model remains separate.

## Evidence and benchmark

Run from the project root. The metadata reports are regenerated in docs/v6.5. Preserve any previous experiments before refreshing them. The heavyweight commands should run one at a time.

```bash
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
python -m pip check
python -m pip install --no-deps --target .runtime/v65/tools bm25s==0.2.14
python -m retrieval.postings
python -m ingest.audit65
python -m eval.v65_stage
python -m eval.v65_baseline
python -m eval.v65_bench
PYTHONPATH=.runtime/v65/tools POLICY_BM25S65=1 python -m eval.v65_sparse
MPLCONFIGDIR="$PWD/.runtime/v65/mpl" NUMBA_CACHE_DIR="$PWD/.runtime/v65/numba" .runtime/v5/tools/bin/python -B -m eval.v65_pairs
```

Skip the pip install line if the pinned trial package is installed. The optional bm25s service is selected with `POLICY_BM25S65=1 bash ops/v65_serve.sh` on a fresh process. Keep that variable unset for regular experiments. Profiling the dense and lexical arrays uses 15 scoring repetitions per question. The median of question medians excludes query encoding and sorting.

Run the tagged replay with local Ollama and qwen2.5:3b running. It resumes private per-case checkpoints under .runtime/v65/baseline. A fresh independent run requires a separate clean output directory. The draft bundle resides under .runtime/v65/4cf379a7671f/appendix/draft/cd947eddb131a452/eval. The adjudicated command `python -m eval.v65_stage --adjudicated` is for use only after all three roles finish. Do not remove the sealed review database or run a new reviewer setup against it.

## Load measurements

Use the dedicated Locust environment in .runtime/v5/tools. Every run starts and stops its own isolated localhost service on port 8168 and prints a new private measurement directory. Record all four names in order. Keep the input seed and three simultaneous clients unchanged.

```bash
POLICY_BATCH65=0 bash ops/v65_load.sh 3
bash ops/v65_load.sh 3
POLICY_LOAD_WIDE=1 bash ops/v65_load.sh 3
POLICY_READY=1 POLICY_BATCH65=1 POLICY_TINY_READY=1 POLICY_LOAD_BGE_DEPTH=10 bash ops/v64_load.sh
```

These commands regenerate the current report from the original four local directories. Substitute the newly printed directories for a new trial.

```bash
python -m eval.v65_load .runtime/v65/load.uh3XDFQv .runtime/v65/load.FDTjnu8P --wide .runtime/v65/load.pRVobsZo --bge .runtime/v65/load.CUdxhTKs
python -m eval.v65_report
python -m eval.v65_report --check
```

## CI and human work

The [workflow](../../.github/workflows/check.yml) checks syntax, saved development reports and the generated scorecard without private files. The [validator contract](../../config/v65.json) preserves the GitHub variable POLICYLENS_VALIDATOR and status policylens/private-30. Only the confirmed maintainer should set that variable to the verifier's exact GitHub login. Confirm branch protection and the second CODEOWNER separately.

`bash ops/v62_ci.sh audit` reads the review counts. The private run requires both independent sets, the Lead, answer judgments and three complete calibration runs on an accepted revision. Follow [the private protocol](../v6.2/CI.md). The wrapper clears trial flags. The hosted workflow never receives the PDF cache, raw questions, label files, model traces or personal credentials.

Keep the aggregate and local test evidence distinct from formal sign-off. No paid API, publication or remote configuration change is needed for this local release.
