# PolicyLens V9.2 | Active development workspace

[Operator guide](docs/v9.2/README.md) · [Release evidence](docs/v9.2/REPORT.md) · [Paired comparison](docs/v9.2/PROTOCOL.md) · [Deployment decisions](docs/v9.2/ADR.md)

Run the existing dashboard with `bash ops/v8_serve.sh`. The optional private study API starts separately with `bash ops/v92_stage.sh serve`. Keep both on loopback. No external processing or public access is enabled.

Use **Research & Experiments → Evaluation & Quality** to compare V9.1 and V9.2. The active dashboard keeps room-rent calculations in Automatic mode. The separate CO3 submission remains frozen. No reviewer decisions were made for this release.

<!-- measured-v92 -->
## V9.2 measured results

| Open development check | Result |
| --- | --- |
| Draft regressions | 29/30 |
| Expected actions | 186/220 |
| Citation locations | 1122/1122 |
| Restriction searches on flagged retrieval turns | 128/128 |
| Operational probes | 49/60 |
| Fixed 90 text cases, last attempt / retained NDCG@10 | 0.7981 / 0.8246 |
| Warm retrieval p99 | 30.89 ms at 5.04 requests/s |
| Mixed assistant p99 | 367.38 ms at 5.04 requests/s |
| Extended trials | 3/3 within latency and rate targets, 4500 requests |
| First visual request after startup | 8097.7 ms |
| Operational probe p99 | 3294.65 ms |
| Exact cells in open visual questions | 39/44 |

These private study workloads reuse prompts and cached evidence. The first visual request and the more diverse dashboard probes exceeded two seconds. Independent claim and exclusion judgments remain pending.
<!-- end-measured-v92 -->

### Previous release

<!-- measured-v91 -->
## V9.1 measured results

| Open development check | Result |
| --- | --- |
| Draft regressions | 29/30 |
| Expected actions | 174/220 |
| Citation locations | 1079/1079 |
| Restriction searches on flagged retrieval turns | 128/128 |
| Operational probes | 43/60 |
| Fixed 90 text cases, last attempt / retained NDCG@10 | 0.7831 / 0.8239 |
| Warm retrieval p99 | 31.22 ms at 5.04 requests/s |
| Mixed assistant p99 | 2050.89 ms at 4.68 requests/s |

These are private, repeated-prompt measurements. Independent claim and exclusion judgments remain pending.
<!-- end-measured-v91 -->

## V9.0 baseline

Run `bash ops/v8_serve.sh` in this checkout and open [PolicyLens](http://127.0.0.1:8130/). **AI Assistant → Automatic → How I checked** shows retrieval rounds, changes in evidence and the reason the workflow stopped. **Evaluation & Quality** separates open diagnostics from pending human assessment.

[Run V9 and reproduce the checks](docs/v9/README.md) · [Results and limitations](docs/v9/REPORT.md) · [Paired protocol](docs/v9/PROTOCOL.md)

| Open check | Earlier replay | V9 |
| --- | --- | --- |
| Expected action | 140/220 | 174/220 |
| All draft sources found | 91/190 | 128/190 |
| False abstentions | 79/190 | 45/190 |
| PR regression | 29/30 | 29/30 |

These are development diagnostics. Step 13 statistical acceptance awaits independent paired labels. The CO3 submission remains frozen.

Open **Research & Experiments** and choose **Evaluation & Quality**, **Performance Analytics** or **Query History & Traces**. Select **Synthetic probes** for the development checks. Live traffic starts separately. The dashboard works with Langfuse stopped.

[V8.2 setup and monitoring](docs/v8.2/README.md) · [Measurements, failures and pending work](docs/v8.2/REPORT.md)

Use **AI Assistant → Automatic** to ask about a public policy edition. The assistant can search text, read a page or verify a table cell. Expand **How I checked** for the route, evidence grade and retry. **Research & Experiments → Evaluation & Quality** shows the V8.1 evaluation, V7.1 comparison and V8.0 development checks. Independent review is pending.

[V8.1 evaluation and reviewer guide](docs/v8.1/README.md) · [Measured results and open issues](docs/v8.1/REPORT.md)

The V8.1 dashboard reads aggregate results. The separate RAGAS environment is only needed to generate cases or run model-based metrics. Run `bash ops/v81_eval.sh report` to verify a completed local replay and refresh the report. The formal targets stay pending until independent review.

[V8 setup and walkthrough](docs/v8/README.md) · [V8 regression and remaining issues](docs/v8/REPORT.md) · [V7.1 paired visual comparison](docs/v7.1/REPORT.md)

Open **RAG Architectures → [Visual Document RAG](http://127.0.0.1:8130/#visual-rag)** or use **AI Assistant → Automatic → Visual search**. Choose an exact library edition, ask a question and open the highlighted source. All 5,822 pages from 274 public editions passed the [layout, image and ColPali index audit](docs/v7/full-audit.json). The 40 development questions cover six editions and await independent review. Use `bash ops/v7_build.sh status` for local counts.

[V7 setup, use and independent review](docs/v7/README.md) · [Parsing quality and measured results](docs/v7/REPORT.md) · [ADR-003](docs/v7/ADR-003.md) · [40 draft cases](eval/v7/questions.csv)

| Project version | Scope | Purpose |
| --- | --- | --- |
| CO3 · V6.5.0 · `co3-frozen` | CO1–CO3, snapshot `4cf379a7671f` | Faculty demonstration and preservation of the evidence at the checkpoint |
| Development · V9.0.0 · `main` | V7 visual retrieval, V7.1 paired evaluation and V8 routing and grading, V8.1 local evaluation, V8.2 monitoring and V9 corrective retrieval | Active development, evaluation and future human review |

| Local resource | CO3 | Development |
| --- | --- | --- |
| Project root | `/Users/mgkvenky/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurance Policy CO3 - Codex` | `/Users/mgkvenky/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex` |
| Dashboard | [8230](http://127.0.0.1:8230/) | [8130](http://127.0.0.1:8130/) |
| Graph on loopback | Bolt 17688 | Bolt 17687 |
| Model server on loopback | Ollama 11435, private models | Ollama 11434, existing Mac installation |
| Chats, PDF uploads and preferences | `.runtime/co3-work/chat.sqlite` | `data/workspace-4cf379a7671f.sqlite` |
| Review database in use | `.runtime/co3-work/reviews/4cf379a7671f/review.sqlite` | `data/v62/4cf379a7671f/review.sqlite` |
| Neo4j home | `.runtime/co3-work/neo4j-community-5.26.0` | `.runtime/neo4j-community-5.26.0` |

Resolve every relative path inside its own project root. Each folder owns its Git repository, Python environments, `config/`, `data/`, `.runtime/`, `eval/`, `notebooks/`, `docs/` and `web/`. The single dashboard retains the assistant, room and ICU evidence in chat, the policy tools, research views, settings and review workspace.

The local annotated tag `v1.0-co3-complete` identifies the packaged academic source on a side branch from `47564d6`. The release name is a checkpoint label. The frozen submission reports 6.5.0. The development server reports 8.1.0. Git omits private and untracked material, including raw policies, databases, keys and weights. Keep the complete folders private.

### Run the active dashboard

Open Ollama on the Mac. In a fresh Terminal window, run

```bash
cd "/Users/mgkvenky/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
unset POLICY_DB POLICY_REVIEW_DIR POLICY_PORT OLLAMA_HOST OLLAMA_MODELS HF_HOME HF_HUB_CACHE NEO4J_HOME NEO4J_CONF
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
curl -fsS http://127.0.0.1:11434/api/tags
bash ops/graph.sh status || bash ops/graph.sh start
bash ops/v8_serve.sh
```

Wait for Uvicorn and open [the development dashboard](http://127.0.0.1:8130/). In another terminal run `curl -fsS http://127.0.0.1:8130/health`. Confirm version 8.1.0, 274 indexed documents and the `library_prepared`, `tiny_prepared`, `ollama`, `neo4j` and `bge` flags. Press Control+C in the serving terminal. If you started this project's graph, then run `bash ops/graph.sh stop` there.

Keep all future changes and reviewer submissions here. Do not check out the academic tag over this working directory. The CO3 dashboard runs from its own complete folder with `bash ops/co3.sh` and its own local models.

### Dependencies on this Mac

V8 adds LangGraph 1.2.25 to the development environment. The installed environment uses Homebrew Python 3.11.11, Java 21, Neo4j Community 5.26.0, Ollama with `qwen2.5:3b`, MiniLM, local BGE and TinyBERT files, PyMuPDF and English OCR data. The Ollama model collection also contains `nomic-embed-text`. The local dashboard uses ECharts. Browser checks use Node.js, Playwright and installed Chrome. See [Python pins](requirements.lock), [evaluation tools](requirements-v5.txt) and [JavaScript pins](package-lock.json). The existing `.venv`, `.runtime/v5/tools` and `node_modules` are included locally. No installation is required for the tested native startup.

Keep the installed Homebrew Python and the two folder names in place. Virtual environments have absolute launchers. Use one prepared server at a time on this 8 GB Mac to limit memory pressure. Both copies are on one disk. Store an additional encrypted copy on a separate device for disk failure protection.

### V6.5 checkpoint verification on 30 December 2026

| Check | Development | CO3 |
| --- | --- | --- |
| Full Python suite in isolated working copies | 151 passed, 6 warnings | 151 passed, 6 warnings |
| Dependencies, both Python environments | No broken requirements | No broken requirements |
| Prepared server and primary dashboard, review, metrics, studio and overview routes | HTTP 200 | HTTP 200 |
| Chrome smoke test and navigation | 20 views, no page errors | 20 views, no page errors |
| Manual hybrid queries through all eight architectures | 8 returned answers | 8 returned answers |
| Live Neo4j counts | 28,376 nodes, 29,704 relationships | 28,376 nodes, 29,704 relationships |
| PDF checksums and indexed units | 274 matched, 112,605 units | 274 matched, 112,605 units |
| Regression queue and real sealed decisions | 30 A, 30 B, 0 Lead | 30 A, 30 B, 0 Lead |

Before packaging, all 84,926 regular files matched byte for byte. Symlink and file-identity checks found no shared regular files across the two projects. Private write probes stayed inside the correct project. After testing, all 12 notebook files, 53 evaluation artifacts and 6,189 selected data files still matched across both folders. The original review database SHA-256 remained `ff61562ca28bab86e1642bb3b211d5b2430d58ee8e127e0986395d5d622a8274`. Both copies retain all 120 benchmark questions and 36 saved answer captures. The A and B entries each cover T13-01 through T13-30. Lead adjudication and remaining human validation are pending.

The browser checks exercised the unified dashboard, chat follow-ups, room and ICU page highlights, ranking, saved experiments, six notebook links and the validation UI. Draft and seal operations used synthetic stores. The architecture check used a single premium-payment question on edition `189d691d73a98d` with Naive, Advanced, Modular, GraphRAG, Microsoft-style, LightRAG-style, property graph and Neo4j-vector retrieval. This checks operation. It does not establish answer accuracy or replace human grading.

During setup, the initial offline CO3 run exposed a missing linked encoder blob. Its private copy now matches the expected SHA-256 digest. The older review browser check now reads the configured version and verifies the role and snapshot. The final tests reported SWIG and Starlette deprecations. The Mac also reported one semaphore for Python to clean up on server shutdown. The launchers stopped and released the tested ports. Native macOS was tested. Docker, a clean installation on another machine and another extended load benchmark were outside this verification.

Local verification files are in `.runtime/co3-verification/`. For read-only checks from the project root, use

```bash
.venv/bin/python -B -m pip check
.runtime/v5/tools/bin/python -B -m pip check
.venv/bin/python -B -m eval.v65_report --check
git show -s --oneline 'v1.0-co3-complete^{commit}'
```

Keep fresh test runs in disposable workspaces. Some integration tests perform database writes or idempotent graph imports.

---

## V6.5 features and historical project notes

Use the launch instructions above for this installation. Older setup and evaluation instructions below document earlier releases.

The `POST /api/v6/retrieve` endpoint keeps hybrid search as its default. To limit optional BGE work, send `"rerank": true` and `"rerank_depth": 3` in the same request as the edition ID and query. Valid depths range from 2 to 10. Omitting the depth preserves ten candidates per clause. See the [API schema](docs/openapi.json).

In **Clause Explorer**, select one edition, enter a question and open **Rank evidence for this edition**. TinyBERT is opt-in. The API equivalent uses `"rerank": true, "reranker": "tiny", "rerank_depth": 3`. The V6.5 launcher checks the pinned model hashes and fetches the model on first use. Set `POLICY_BATCH65=0` to disable query batching.

### Ask about room rent in AI Assistant

1. Choose **AI Assistant → Automatic** and ask “What is my daily room rent limit?”
2. Check the effective date and UIN on your schedule. For a demonstration, select the New India Senior Citizen Mediclaim document effective **1 October 2021**. The April edition shares UIN \`NIAHLIP21315V022021\` and has a different PDF.
3. Enter a whole-rupee sum insured, for example “₹1,00,000”. Then ask “What about ICU?” in the same conversation.
4. Open **View highlighted table and conditions** in the reply. Compare the highlighted daily rate with the overall row limit and follow the original PDF links.

Only this October document has a verified calculator. Other editions and uploads use their own wording search. The calculation cannot decide a claim. Local chat history can include entered amounts when **Save new conversations locally** is enabled. Use example amounts for demonstrations.

<!-- measured-v65 -->
## V6.5 measured results

Snapshot 4cf379a7671f · 274 PDF hashes verified · provisional labels

| Method | Validation NDCG@10 | Validation MRR@10 | Draft NDCG@10 | Draft MRR@10 |
|---|---:|---:|---:|---:|
| Tagged baseline (up to 5) | — | — | 0.4772 | 0.5535 |
| Hybrid | 0.7645 | 0.7930 | 0.8077 | 0.8530 |
| TinyBERT top 3 | 0.8130 | 0.8801 | 0.8246 | 0.8738 |
| BGE top 10 | 0.8055 | 0.8848 | 0.8579 | 0.9236 |

Validation covers 44 questions. Draft results cover 24 answerable cases. The current router matched 6 of 6 expected safety actions.

| Prepared retrieval | Requests | req/s | p50 ms | p95 ms | p99 ms | Failures |
|---|---:|---:|---:|---:|---:|---:|
| TinyBERT new | 175 | 5.011 | 36.924 | 76.662 | 88.767 | 0 |
| TinyBERT repeat | 300 | 5.048 | 8.341 | 10.264 | 14.524 | 0 |
| Hybrid new | 175 | 5.025 | 21.637 | 36.474 | 40.846 | 0 |
| Hybrid repeat | 300 | 5.049 | 8.84 | 10.709 | 12.187 | 0 |
| TinyBERT distinct editions | 238 | 5.016 | 41.391 | 55.167 | 67.114 | 0 |
| BGE top 10 new | 36 | 3.981 | 616.936 | 1489.921 | 1720.184 | 0 |

First TinyBERT request took 154.667 ms. Three concurrent clients targeted five requests per second. Hybrid ran second and could reuse embeddings. Timings exclude generation. Independent judgments, cold-start and full BGE acceptance remain open.

[Load report](docs/v6.5/load.json) · [Quality trials](docs/v6.5/quality.json) · [Tagged baseline](docs/v6.5/baseline.json) · [Paired analysis](docs/v6.5/paired.json) · [Failure catalogue](docs/v6.5/FAILURES-draft.csv)
<!-- end-measured-v65 -->

## Independent regression review

From the research Mac, use `bash ops/v63_review.sh A` as Reviewer A. The helper replaces the clipboard with the assigned private key. Use the [30-case guide](docs/v6.3/REVIEW.md) before reading development outputs. Drafts are editable and private to the role in the app. Only sealed decisions enter evaluation. V6.3 retains the frozen V6.2 question set. [Checkpoint](docs/v6.3/PROGRESS.md) · [Coordinator report](docs/v6.3/REPORT.md)

The retrieval engineer owns corpus provenance, indexing, six facts, six exact lookups and three safety cases. The agentic engineer owns routing, generation, six table questions, six calculations and three safety cases. Both check each other's work and record contributions privately. The second contributor and the independent reviewer assignments still need confirmation.

## Assistant

Ask about an insurance policy, check cited pages and inspect possible exclusions. This single-user application runs on loopback. It cannot decide claims.

## V6.2 · CO1–CO3

[Current results and limitations](docs/v6.2/REPORT.md) · [Checkpoint](docs/v6.2/PROGRESS.md) · [Independent review guide](docs/v6.2/REVIEW.md) · [Corpus profile](docs/v6.2/DATA-AUDIT.md) · [Decisions](docs/v6.2/DECISIONS.md) · [Latency](docs/v6.2/PERFORMANCE.md) · [PR checks](docs/v6.2/CI.md)

On the research Mac, run `bash ops/v62_validate.sh status` for counts and service checks. The versioned human review workspace uses `data/v62/<snapshot>`. The older V6 labels and keys are separate. Read the reviewer guide before studying development results. Full research data and credentials stay on the research machine.

## Three assistant modes

Open [Overview](http://127.0.0.1:8130) and select **AI Assistant**. Automatic chooses one approach. Comparison pauses for search and evidence inspection, then runs your choice followed by the independent recommendation. Manual exposes one configurable pipeline. Selecting a page under **RAG Architectures** locks that choice.

[Architecture, API and runbook](docs/v6/MODES.md) · [Measurements and gaps](docs/v6/MODE-REPORT.md) · [Executed supplements](notebooks/v6) · [Change history](docs/v6/MODE-CHANGELOG.md)

## Research workspace

[CO1–CO3 status](docs/v6/REPORT.md) · [Human validation guide](docs/v6/REVIEW.md) · [Open local dashboard](http://127.0.0.1:8130/review)

Use Start.command on the research Mac. Independent review and latency acceptance remain open. The V5 results below remain historical.

## Start from GitHub

The source release includes a fictional demo. Original insurer PDFs, local embeddings, chat history and experimental traces stay on the research machine. Use Python 3.11, Node with npm, and Ollama with qwen2.5:3b. The first setup downloads dependencies, English OCR data and MiniLM. Start Ollama before asking for generated explanations.

    python3.11 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    npm ci
    bash ops/ocr.sh
    ollama pull qwen2.5:3b
    .venv/bin/python ops/demo.py --download

Open [the synthetic demo](http://127.0.0.1:8135). Choose Example Plan 1 in Filters, ask “What is the dental waiting period?” and inspect page 2. Reuse the cache with `.venv/bin/python ops/demo.py`. The demo runs in .runtime/demo. Its ten fictional editions support local chat and PDF uploads. The full graph, BGE weights and saved research dashboards require the private workspace. [Six notebook sources](examples/notebooks) omit outputs and require the research data.

## CO1–CO3 evidence

<!-- v62-draft -->
### Regression development results · draft labels

24 answerable cases. NDCG uses graded relevance. MRR and context recall use direct evidence. Safety decisions are scored separately.

| Method | NDCG@10 | MRR@10 | Recall@5 | Recall@10 | NDCG wins / losses |
|---|---:|---:|---:|---:|---:|
| fixed | 0.5724 | 0.6129 | 0.8125 | 0.8750 | — |
| overlap | 0.5451 | 0.5866 | 0.7083 | 0.8750 | 9 / 10 |
| structure | 0.5137 | 0.4792 | 0.7292 | 0.8542 | 11 / 8 |
| hybrid | 0.8077 | 0.8530 | 0.9167 | 1.0000 | 16 / 4 |
| bge | 0.8579 | 0.9236 | 0.9583 | 1.0000 | 17 / 1 |

[Paired comparisons and uncertainty](docs/v6.2/draft-scores.json). The Week 1 fixed retriever uses five hits for generation. Rankings are extended to ten for a common evaluation depth.
<!-- end v62-draft -->


[Implementation and open requirements](docs/v5/REPORT.md) · [Review protocol](docs/upgrade/VALIDATION.md) · [Retrieval API](docs/openapi.json) · [Decisions](docs/v5/DECISIONS.md)

### Historical V5 measurements

<!-- metrics -->
| Method | NDCG@10 | MRR@10 | NDCG wins / losses vs fixed |
|---|---:|---:|---:|
| fixed | 0.5131 | 0.5388 | — |
| hybrid | 0.5313 | 0.5021 | 58 / 62 |
| bge | 0.6037 | 0.6427 | 69 / 46 |

ranx replay of 132 answerable test cases on draft labels. Query-level intervals can understate uncertainty from repeated templates. [Paired results](docs/v5/paired.json).

Locust measured 192 warm hybrid requests with 0 failures. Median 33 ms, p95 61 ms and p99 73 ms. Excludes reranking and generation.
<!-- end metrics -->

The retrieval engineer owns parsing, hybrid ranking, the graph and performance. The agentic engineer owns routing, generation, citations and evaluation. Both independently review labels and approve releases. Confirm individual assignments with the course pair. CODEOWNERS lists the repository maintainer.

## Full local research installation

Open [PolicyLens locally](http://127.0.0.1:8130) or double-click Start.command. Choose AI Assistant from Overview. Try “hi”, “what does this ai chat bot for?” and “Which insurers do you support?” without selecting a policy. Ask a question directly, then try “What about exclusions?” Filters are optional. Start a new chat to clear context. The Policy Library, Clause Explorer and Policy Comparison pages can also open a scoped conversation.

### Ask about your own PDF

Choose **Attach PDF**, pick an unlocked PDF (up to 20 MB and 400 pages), then ask a question. While the filename is visible, policy searches stay within that PDF. Expand the page references to read the supporting text. Use **Detach** to return to the verified library, or **My PDFs** to reopen or remove a file. English scans are read automatically on this device. OCR markers identify scanned passages. On a new installation, run `bash ops/ocr.sh` once to fetch and verify the English data. [OCR validation and T13 review](docs/ocr/CO1-CO3.md). Check the original for tables, missing pages and exceptions.

Uploads are stored immediately in the local SQLite database, including in temporary chat mode. Use redacted copies. Removing a PDF deletes the saved file and its index from the collection. Saved chat excerpts remain until the corresponding chats are deleted. [Implementation and validation](docs/pdf-chat/README.md).

Chat messages, titles, retrieved evidence and feedback persist in local SQLite. Avoid personal and medical information. Use History to rename, continue or delete a chat. Deletion removes the active conversation and its feedback. This local research app has no multi-user authentication. Keep the service bound to loopback.

In **Research & Experiments → RAG Experiment Lab**, select **Interactive query** to try retrieval methods or **Saved benchmark questions** to inspect traces, charts and the six executed lab notebooks. The V6 notebooks are linked in the historical results panel.

[V4 evaluation and CO3 addendum](docs/v4/REPORT.md) · [Handbook traceability](docs/v4/TRACEABILITY.md) · [Pipeline](docs/architecture.md) · [Previous CO3 experiments](docs/CO3-report.md)

The active release 4cf379a7671f contains 248 wording editions and 26 riders from four providers, 5,822 pages, 112,605 intervals and 1,860 automatic draft cases. All six notebooks share a 19-edition sample. The live graph spans the release. Keep PDFs and quoted evaluation artifacts private.

[CO3 findings](docs/CO3-report.md) · [Corpus and source review](docs/DATA.md) · [Architecture](docs/architecture.md) · [Independent review](docs/upgrade/VALIDATION.md) · [V5 checks](docs/v5/REPORT.md)

## Open the installed application

From this folder in Terminal, run the command below if the app is stopped. You can also double-click Start.command.

    .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8130 --no-access-log

Open http://127.0.0.1:8130 and http://127.0.0.1:8130/docs for the API. The server reads existing indexes. Select a specific edition in AI Assistant and try “What are the ambulance charges?” Expand restrictions and click a page reference. Use the library for the issuer URL. History omits arbitrary query text. Avoid entering personal data.

Open Settings to check Ollama and choose the local model. Social replies use the local chat model. The library profile and glossary use deterministic routing. Policy chat runs local generation and checks each proposed sentence against its cited passage. Interactive modes abstain on unverified answers. Separate historical experiments may show labelled source-only results. Open the sources and review the full schedule. For the live Lab 1 example, send POST /ask with baseline set to true, a policy ID and question. Qwen passage selection remains available for the legacy comparison and ask endpoints. Ollama must serve qwen2.5:3b on loopback port 11434 for Qwen. Neo4j is required for the live graph lab. Run bash ops/graph.sh if it is stopped. Use bash ops/graph.sh stop when finished. Saved results and the graph export work offline.



## Repository guide

| Folder | Contents |
|---|---|
| data | Local original PDFs, manifest, processed pages, indexes, graph caches and SQLite |
| ingest, retrieval, agent | Collection, extraction, version selection, search and verified quotes |
| config | Baseline, validation selection, model checksums and source lists |
| notebooks | Six executed labs with inline results |
| eval | Review cases, grades, triples, regression and benchmark modules |
| eval/v2/reports | CSV, JSON and query traces. Each JSONL line is a case. |
| web, app.py | Browser application, ECharts and FastAPI |
| tests, ops | Pytest, Playwright, local services, models and load generation |
| docs | Charter, DATA, profiling, decisions, failure catalogue, OpenAPI, test evidence and CO3 report |

## Original lab scorecard

Test set of seven policies. Automatic evidence labels await human review. Complete and exclusion recall refer to source ID inclusion. Timings are from paired experiments, separate from the API load test.

| Method | NDCG@10 | MRR@10 | Context recall | Complete | Exclusion recall | Median ms |
|---|---:|---:|---:|---:|---:|---:|
| fixed | 0.512 | 0.512 | 0.774 | 0.381 | 0.314 | 40.674 |
| overlap | 0.525 | 0.532 | 0.756 | 0.488 | 0.371 | 31.840 |
| dense | 0.543 | 0.584 | 0.720 | 0.607 | 0.600 | 4.327 |
| bm25 | 0.496 | 0.455 | 0.619 | 0.512 | 0.600 | 2.234 |
| hybrid | 0.582 | 0.628 | 0.750 | 0.548 | 0.600 | 26.571 |
| bge5 | 0.626 | 0.722 | 0.750 | 0.667 | 0.600 | 620.338 |
| bge3 | 0.635 | 0.714 | 0.744 | 0.667 | 0.600 | 620.311 |
| bge | 0.635 | 0.714 | 0.821 | 0.667 | 0.600 | 620.335 |
| graph | 0.625 | 0.679 | 0.833 | 0.655 | 0.600 | 622.436 |

## Environment setup

Use macOS arm64 with Python 3.11, Node and npm, Java 21, Ollama, curl and Chrome. Dependency lock files reflect the tested Mac. Docker configuration is supplied for the core app with local mounts and has not been tested. The git repository excludes local data, service binaries, model files, supplied briefs and environments. Keep this folder to retain all offline material.

    python3.11 -m venv .venv
    source .venv/bin/activate
    python -m pip install -U pip
    python -m pip install -r requirements.lock
    npm ci --ignore-scripts
    python -m ipykernel install --prefix="$PWD/.venv" --name python3
    mkdir -p .runtime
    bash ops/models.sh
    bash ops/graph.sh
    ollama pull qwen2.5:3b

Start Ollama separately if needed. Check the model identifier with ollama list. The original tag resolved to 357c53fb659c. MiniLM uses revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. BGE files are checked against config/bge.sha256. The LlamaIndex tokenizer may need network access on its first run.

## Reproduce on this machine

The original data, local source sidecars, cached models and history under data/ are required. The source tree by itself cannot reproduce the licensed corpus. Start Neo4j before graph extraction. Use a maintenance window and keep a separate copy of evaluation outputs and annotations before refreshing. A running service pins its startup snapshot. Restart it after rebuilding. Do not run historical corpus commands against the live directory.

    source .venv/bin/activate
    python -m ingest.audit
    python -m ingest.upgrade
    python -m retrieval.release_graph
    python -m eval.prepare
    python -m eval.benchmark
    python -m eval.diagnostics
    MPLBACKEND=Agg python -m eval.notebooks 1 2 3 4 5 6

To rerun service checks, start the server on port 8130 in another terminal with Hybrid and quotations selected.

    python -m eval.live_check
    python -m ops.load
    python -m eval.release_report
    python -m pytest -q
    
For browser checks start an isolated server in a second terminal. Never use your personal conversation database for these checks.

    POLICY_DB=v3-browser.sqlite .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8131 --no-access-log

Run the browser scripts in sequence from the project folder.

    node tests/chat.cjs
    node tests/browser.cjs
    node tests/filters.cjs

The optional network collector is ingest.official. Recheck the terms, registry, crawler status and config/official.json before any new collection. It reuses existing sidecars. Unclassified files stay inactive. For any new release, create fresh blank reviewer packs after preserving previous work. Use data/history/original and the frozen eval/reports for earlier results. Snapshot-specific intermediate caches may be reused only for identical source text. The source release excludes the local corpus, private traces, model weights and human review sheets.
