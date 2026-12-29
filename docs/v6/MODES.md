# PolicyLens V6 · Using the three modes

## Start on the research Mac

Open the existing project in VS Code. Start Ollama and check that the selected model is installed. The existing .venv, verified documents, versioned indexes and local BGE files belong to this research machine. A source-only checkout needs separate provisioning described in the root README.

    cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
    source .venv/bin/activate
    ollama list
    export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
    bash ops/graph.sh start
    python -m uvicorn app:app --host 127.0.0.1 --port 8130 --no-access-log

If Neo4j is already running, leave it running. Bolt uses port 17687. Check [health](http://127.0.0.1:8130/health) before starting a second server. Open [Overview](http://127.0.0.1:8130) and click **AI Assistant**. Use Control-C in the serving terminal to stop your own process.

## Try the same question in each mode

Ask “How long is the grace period for LIC Jeevan Azad 512N348V02?” Open the sources and check each duration against its frequency and starting event. Ask “What about the free look period?” to test context. Omit the UIN in a fresh chat to test edition clarification. Use only public or redacted documents. Local chat history and saved attachments are separate.

1. **Automatic** selects one plan after resolving the edition. Open **Why this approach?** to see the reasons. It avoids asking ordinary readers to set retrieval parameters.
2. **Comparison** asks for BM25, Dense or Hybrid. Review the passage IDs, page numbers, component scores and timing. Choose an architecture. Advanced includes BGE. The server executes the selected approach first and the recommended one second on the same edition. Both may agree. A warm cache can favor the second run. On mobile the cards stack.
3. **Manual** opens a single configuration through **Configure**. Choose exact settings and apply. BGE is paired with Advanced. For graph experiments select a graph architecture and use its relevant controls. The fixed encoder is the one matching the release vectors. The session remembers the mode per conversation. New chats default to Automatic.
4. Under **RAG Architectures**, the page selects one architecture and locks it. The main Assistant is the place to change architectures. A model or graph failure does not switch the requested pipeline.

## Processing diagram

```mermaid
flowchart TD
  Q[Message and previous turn] --> R{Intent and scope}
  R -->|Social| L[Local streamed chat]
  R -->|Ambiguous| C[Ask for policy or edition]
  R -->|Policy or PDF| M{Assistant mode}
  M -->|Automatic| A[Profile and select]
  M -->|Manual or locked| U[Check configuration]
  M -->|Comparison| P[Search and preview]
  P --> B[Selected plan then independent plan]
  B --> E[Retrieve in each edition]
  U --> E
  A --> E
  E --> V[Check source intervals and restrictions]
  V --> G[Generate claims and verify each citation]
  G --> T[Answer or abstention with trace]
```

## Architecture and selection

BM25 scores token overlap. Dense ranks normalized local MiniLM embeddings by inner product. Hybrid sums 1 / (constant + one-based rank) across the two lists. Fixed windows count words, sentence windows retain source IDs and semantic windows merge adjacent sentences meeting the configured cosine threshold within a character cap. Structural search uses the persistent index. Windows map back to authoritative source intervals before generation.

| Architecture | Distinct operation | Limits |
| --- | --- | --- |
| Naive | Single ranking plus source checks | May miss dependencies |
| Advanced | Local BGE cross-encoder on the shortlist | Limited to 192 tokens per pair |
| Modular | Split separable questions and interleave rankings | Single-part queries can match Naive |
| GraphRAG | Traverse shared terms from seed passages and fuse ranks | Topic links are heuristic |
| Microsoft-style local equivalent | Build a weighted term projection, Louvain levels, local or global communities and bounded Ollama reports. Reduce reports by semantic ranking, then generate from cited passages | At most three groups and five passages per report. No Microsoft SDK or DRIFT |
| LightRAG-style local equivalent | Separate entity and relation embedding signals over typed mention edges | Rule vocabulary and local dual search, no upstream LightRAG runtime |
| LlamaIndex Property Graph | SimplePropertyGraphStore with typed entities, relations and bounded relation traversal | Rebuilt in memory |
| Neo4j Graph + Vector | Parameterized live Cypher on the release edition, fused with vector candidates | Dense or hybrid library mode only |

The selector uses validation NDCG@10 less min(0.1, p95 milliseconds / 20000), with engineering bonuses of 0.18 for exact sparse terms, 0.09 for a conceptual dense query and 0.05 for hybrid evidence needs. These are heuristics, never probabilities. The architecture rules examine multiple requests, topic connectivity, summary intent, conditions and reranking trade-offs. They do not recommend every available research architecture. Automatic selects sentence chunks for simple definitions, otherwise clause boundaries. The selected model, context budget and output ceiling come from Settings. See agent/comparison.py for the complete rules.

## API and measurement

POST /api/converse accepts a JSON body with interactive set to true, question and assistant_mode set to automatic, comparison or manual. Include thread to continue. Use policy and other for explicit editions, or upload for a saved PDF. Legacy clients without interactive retain their historical behavior.

Comparison first returns pick=method. Repeat with retrieval set to bm25, dense or hybrid. The preview returns pick=architecture. Repeat with the same question, scope and parameters plus architecture and confirmed=true. Only the final turn persists. Manual sends retrieval and architecture together. Available architecture IDs are naive, advanced, modular, graph, microsoft, light, property and neo. The Prompt schema in /docs lists parameter bounds. Manual controls include split, size, overlap, threshold, depth, top, fusion_k, graph_weight, traversal, graph_mode, llm, temperature, budget and output_limit.

Responses use newline-delimited JSON. Progress and social text deltas precede the final result. Comparison sends the first verified branch while the second runs. Unverified policy drafts stay out of the stream. Stop cancels the browser request. An in-flight native inference operation may finish before resources are released. GET /api/studio provides aggregate measurements. GET /api/chats/{key} returns local traces. Keep this single-user app on loopback.

Exact query and edition matches against sealed Lead grades enable relevance evaluation. Grades 2 and 3 count as hits. Precision divides by K, recall by the known positive count, AP by the smaller of K and the positive count, and discounted gain uses exponential grades. Unjudged IDs receive no gain. Missing judgments remain unavailable. Query-term overlap, topic coverage and the model's acceptance of proposed claims are estimates. The verification model is not an independent human annotator. Historical K=10 validation and the separate K=5 replay use different samples. Never compare their magnitudes as an improvement.

On 8 GB machines, use a single server worker, the configured local 3B model and small candidate sets. Avoid simultaneous notebook runs and model tests. Cached release shards and embeddings are reused. Graph extraction runs on demand in worker threads, with three cached release projections. This is not a persistent indexing daemon. Uploaded PDFs stay outside the release graph.

See [manual validation](REVIEW.md) and [experimental results](MODE-REPORT.md).
