# T13 handbook traceability

Course 26AD52A1E, common §2 and T13 §§1–8. This is the CO3 addendum to the frozen report. “Verified” applies only to the stated check. Paths start at the repository root unless linked. The official handbook remains the authority for assessment.

| Requirement | Section or step | Status | Implementation | Evidence | Outstanding work |
|---|---|---|---|---|---|
| Explain policy terms with policy-level provenance | T13 §§1–3 | Implemented but validation pending | agent/dialog.py, web/chat.js | [Cases](acceptance.json) | Check suitability for policyholders and agents |
| 100 wordings and 100,000 units | T13 §4, Step 5 | Implemented and verified | ingest/, live_corpus.py | [Release reconciliation](../CO3-report.md), tests/test_release.py | Maintain clearance and edition records. Counts represent source intervals |
| 200 evaluated cases | T13 §§4–5 | Partially implemented | eval/v2/questions.jsonl | 1,860 drafts and 180 paired lab cases | Adjudicate at least 200 and confirm scenario coverage |
| Full lifecycle, deployed RAG, evaluation, agent and zero-shot control | §2.1 | Partially implemented | app.py, Dockerfile, eval/ | [Local tests](tests.txt) | Formal later stages and deployment |
| Team roles, charter, permissions, decision record and profile | §2.2, Step 1 | Partially implemented | docs/charter.md, docs/adr/, docs/profile.csv | [Data notes](../DATA.md) | Verify permissions, profile sample and actual contributions, assign owners |
| Project layout and reproducible environment | §2.3 | Implemented but validation pending | requirements.lock, config/, tests/ | [README](../../README.md) | Clean machine reproduction with local data |
| CI gate with 30 cases, NDCG@10, judged faithfulness and p99 regression policy | §2.4 | Partially implemented | .github/, eval/v4/regression.py | [Ranking replay](regression.json) | Complete judge and latency gates in CI |
| Checkpoints, submission evidence and review | §§2.5–2.7 | Partially implemented | PROGRESS.md, notebooks/ | [Preservation](preservation.txt) | Instructor review and submission |
| LlamaIndex 0.14 fixed 512, zero overlap, MiniLM and top five | Step 2 | Partially implemented | config/baseline.yaml, retrieval/index.py, agent/baseline.py | Lab_1 appendix and [ranking](baseline.json) | Certify exact in-memory reference pipeline. Live service uses cached vectors and can also search restriction facets |
| Generated answer with chunk IDs or not found via /ask | Step 2 | Implemented and verified | app.py baseline=true, agent/generation.py | tests/test_v4.py, [trials](base.log), [trace](baseline.json) | Score full baseline separately. Default legacy /ask retains compatibility |
| Langfuse 3.x baseline traces and release tag | Step 2 | Not implemented | Local NDJSON and SQLite only in V4 | [Recorded turn examples](after.jsonl) | Verify release tag and instrument consented traces |
| 30 gold questions, six per fact, exact, visual, routed and unanswerable class, graded relevance | Step 3 | Partially implemented | eval/v2/lab.jsonl, annotation sheets | [Independent protocol](../upgrade/VALIDATION.md) | Complete five-way balance and independent labels |
| Catalogue ≥10 failure modes and mitigations | Step 4, §6 | Implemented and verified | docs/failures.csv, docs/v4/FAILURES.md | [Failure analysis](FAILURES.md) | Repeat unresolved probes after changes |
| Structure-aware extraction, ten-page CER and numeric checks | Step 5 | Partially implemented | ingest/, retrieval/index.py | [Checks](../CO3-report.md) | Independently transcribe ten pages and audit tables and scans |
| Paired benchmark and chunking trade-offs | Step 6 | Implemented but validation pending | eval/benchmark.py, Lab_2 | eval/v2/reports/summary.json | Recompute with frozen adjudicated labels |
| Sparse and dense fusion, reranking and significant NDCG/MRR improvement | Step 7, §6 | Partially implemented | retrieval/index.py, retrieval/rerank.py | Labs 3–4, eval/v2/reports/paired.json | Confirm significance on independent judgments |
| Retrieval p99 under 100 ms and end-to-end p99 under 2 s at stated load | §6, Step 7 | Partially implemented | ops/load.py, agent/conversations.py | [Observed latency](metrics.json) | Single-client results miss targets. Repeat at prescribed load |
| Graph extraction and GraphRAG labs | CO3 lab scope | Implemented but validation pending | retrieval/release_graph.py | Labs 5–6, tests/test_release.py | Human relation precision, recall and F1 |
| ColPali, visual tables, significant visual gain and cost | Steps 8–9 | Future course milestone | No V4 visual retriever | [Audit](AUDIT.md) | Build and compare visual branch. GraphRAG is separate |
| LangGraph corrective RAG | Step 10 | Future course milestone | No agent graph | [Architecture](../architecture.md) | Evaluate correction independently |
| RAGAS lower 95% bounds above 0.70 context precision and 0.85 faithfulness | Step 11, §6 | Future course milestone | Local reference overlap only | [Historical scores](../CO3-report.md) | Calibrate judge and bootstrap genuine judgments |
| Observability, 50+ public traces and alerts | Step 12, §6 | Future course milestone | Local traces only | [Performance](metrics.json) | Redaction, permission, tracing and alerts |
| Self-correction, hallucination reduction and McNemar comparison | Step 13, §6 | Future course milestone | Rejection without iterative agent | [Draft checks](quality.log) | Evaluate against labelled controls |
| Deployment, zero-shot baseline and security review | Step 14 | Future course milestone | Local loopback service, Docker scaffolding | [Local safeguards](../security.md) | Deployment and paired control study |
| Retrieve exclusions alongside coverage and measure recall | T13 §§6,8 | Partially implemented | agent/dialog.py restrictions and select | [Replay](regression.json), tests/test_chat.py | Check waiting-only labels, omissions and applicability with reviewers |
| Validate source, page, interval, edition and citations | T13 §8 | Implemented but validation pending | agent/assistant.py, agent/generation.py | tests/test_chat.py, [paired checks](quality.log) | Judge sentence entailment and table interpretation independently |
| Refuse claim decisions, isolate sessions and resist instruction overrides | T13 §8 | Implemented but validation pending | agent/routing.py, agent/conversations.py | Browser scenarios 14 and 19, tests/test_v4.py | Additional human review. Plaintext local storage and no user authentication |
| Conversation gate, profile, follow-ups, filters, feedback and research navigation | V4 brief | Optional usability enhancement | agent/routing.py, web/ | [Browser suite](browser.log), [transcripts](acceptance.json) | Test with independent users |

## Manual validation sequence

1. Use the [existing independent review instructions](../upgrade/VALIDATION.md) and separate A and B files. Do not give reviewers generated answers before they have recorded expected evidence. Preserve both originals.
2. Read each cited page with the policy schedule and nearby exceptions. Record applicable exclusion IDs separately from general restrictions. Flag ambiguous headings, tables and versions. Extend the labelled sample for the handbook target.
3. After independent annotation, freeze both sheets, measure agreement and adjudicate disagreements. Complete the separate graph review on the supplied spans. A checked citation interval cannot establish relation recall.
4. For V4, label the intended route and scope independently, then compare responses against the established evidence. Record unsupported claims, omitted qualifications and appropriate refusals. Use synthetic prompts only. Preserve the existing test split. No independent labels or agreement values have been filled in.
