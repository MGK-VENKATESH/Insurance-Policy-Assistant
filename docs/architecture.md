# PolicyLens V9.1

The trusted local dashboard and the restricted study API use the same corrective graph. The dashboard retains review and experiment routes. The gateway can reach only the separate study process. See the [access matrix](v9.1/README.md) and [decisions](v9.1/ADR.md).

```mermaid
flowchart TD
    UI[Local dashboard] --> Smart[Automatic assistant]
    Study[Local test client] --> Proxy[Loopback container gateway]
    Proxy --> ACL[Bearer role and edition gate]
    ACL --> Process[Dedicated role process]
    Process --> Query[Hybrid retrieval only]
    Process --> Smart
    Smart --> Graph[Bounded corrective graph]
    Graph --> Text[Hybrid search]
    Graph --> Metal[Mac Metal visual search]
    Graph --> SQL[Read-only table calculation]
    Text --> Check[Coverage and restriction check]
    Metal --> Check
    SQL --> Check
    Check --> Grade[Grade and verify citations]
    Grade --> Final[Answer or abstain]
    Final --> Filter[Role response filter]
    Final --> UI
    Query --> Filter
    Filter --> Study
```

# V5 additions

The V5 retrieval contract accepts an explicit edition, language, effective date, version, role and top-k. It returns verified intervals, score, page, optional PDF coordinates, local ACL label and separately identified restriction candidates. PDF coordinates may be null where no exact match is found. The reader and researcher roles share the same single-user local library. User PDF IDs are outside this endpoint.

Uploads use versioned local OCR and topic checks. A content fingerprint controls reuse of private MiniLM vectors in SQLite. RRF combines eligible lexical and dense ranks before optional BGE. Removing an upload removes its vector row. Claim checks remain mandatory. See [decisions](v5/DECISIONS.md).

# PolicyLens V4 request flow

```mermaid
flowchart TD
  Web[Chat or research query] --> Input[Validate request and local thread ID]
  Input --> Route[Classify message and inspect confirmed scope]
  Route -->|Social or profile| Skip[Reply locally without document retrieval]
  Route -->|Concept| Glossary[Qualified explanation]
  Route -->|Unsafe or out of scope| Refuse[Redirect or refuse]
  Route -->|Missing edition| Ask[Save pending question and candidates]
  Ask -->|Next turn| Input
  Route -->|Policy or comparison| Resolve[Resolve metadata and rewrite query]
  Resolve --> Scope[Isolate each edition]
  Scope --> Rank[BM25 and MiniLM with RRF or research method]
  Scope --> Facets[Check exclusion and condition intervals]
  Rank --> Select[Select verified evidence]
  Facets --> Select
  Select -->|Missing| Stop[Abstain]
  Select -->|Supported| Qwen[Ollama JSON claims with evidence IDs]
  Qwen --> Gate[Verify source, quantities, polarity and entailment]
  Gate -->|Fail or offline| Quote[Labelled fallback]
  Gate -->|Pass| Answer[Render claims with numbered citations]
```

Agent modules split responsibilities across routing.py, dialog.py, generation.py and conversations.py. Each NDJSON request streams stages and one final turn. The model sees only the current question and selected evidence for one edition per call. A follow-up relies on the resolved retrieval scope. Only confirmed editions can bind pronouns. A new explicit issuer supersedes prior scope. Suggestions alone are candidates. The thread records both prior and updated context. Research requests skip saved chat history. SQLite stores plaintext on this Mac when persistence is enabled. Local session identifiers do not provide authentication.

See [V4 evaluation](v4/REPORT.md) and [verification limits](v4/TRACEABILITY.md).

# V3 conversational architecture

```mermaid
flowchart TD
 UI[Conversation or interactive lab] --> API[POST /api/converse]
 API --> Context[Previous metadata and current question]
 Context --> Scope[Match issuer, product, UIN and intent]
 Scope -->|Ambiguous or unavailable| Ask[Clarify or abstain]
 Scope -->|Active editions| Rank[Per-edition candidate ranking]
 Rank --> Rerank[Optional BGE or lab graph traversal]
 Rerank --> Check[Independent restriction search]
 Check --> Text[Grounded rendering and citation checks]
 Text --> Output[Structured result and measured stages]
 Ask --> Output
 Output -->|Chat only| Store[(SQLite dialogue)]
 Store --> Context
 Store --> Trace[History and live analytics]
 Feedback[(Reactions)] --> Trace
 Saved[Frozen benchmark files] --> Research[Saved cases and academic reports]
```

The release pointer, immutable V2 shards and experimental results remain separate from conversation state. agent/dialog.py normalizes common terms, resolves issuer aliases against the registry, consults edition metadata and uses existing BM25 vocabulary for a bounded shortlist. It retrieves fresh wording for each arm. Ambiguous searches can show separate examples. They are not a complete market comparison. Filtering by an exact edition is the most reliable way to settle ambiguity.

agent/conversations.py adds SQLite dialogue and reactions tables through the existing database helper. Each turn stores original input, previous structured context, resolved terms, policy IDs, citations, rankings, timings and status. Prior generated prose is never indexed as evidence. Explicit filters take precedence, with conflicting named entities prompting clarification. Each chat is a single local record. Large histories can take longer to read. User feedback stays outside academic scoring.

Real stage events and the verified final payload travel as newline-delimited JSON. Stop cancels the browser request. A local model operation already running may finish in the background. The renderer returns complete verified output rather than incremental model tokens. Custom runs are transient. Historical V2 query and experiment endpoints remain available.

## Underlying V2 experiments

# CO1–CO3 architecture and release boundaries

```mermaid
flowchart LR
 A[Issuer sources] --> B[Access and integrity review]
 B --> C[Raw PDF and source sidecar]
 C --> D[Page and table extraction]
 D --> E[Active manifest and stable intervals]
 B --> Q[Inactive manifest]
 E --> F[Per-edition BM25 and MiniLM]
 E --> G[Versioned Neo4j topic graph]
 E --> H[Seeded laboratory sample]
 H --> I[Six notebooks and paired metrics]
 G --> I
 F --> I
 F --> J[Hybrid and optional BGE]
 J --> K[Separate restriction retrieval]
 K --> L[Verify source intervals or abstain]
 L --> M[Local FastAPI and twelve views]
 I --> M
```

```mermaid
flowchart TD
 A[Insurer] -->|OFFERS| P[Product or rider]
 A -->|IN_SECTOR| S[Sector]
 P -->|HAS_VERSION| V[Edition]
 V -->|BELONGS_TO| C[Category]
 V -->|HAS_CLAUSE| U[Source interval]
 U -->|Typed mention| T[Edition-scoped topic]
```

The service, evaluation and notebooks use live_corpus. The legacy corpus module supports original regression tests. Each graph key starts with a snapshot ID. Nodes use ReleaseItem and a kind property. Relationship source fields resolve to an edition or interval. Topic matching is bounded to three results for GraphRAG. Older data remains separately scoped. The dashboard draws one edition at a time from exported records.

Dense vectors are normalized. RRF combines BM25 and dense ranks. The assistant partitions two questions, rebuilds each restriction facet from the selected edition and verifies text plus policy and offsets before displaying quotations. Qwen can select an existing passage. Users must confirm applicability. SQLite stores redacted traces locally. Previous logs remain identified by their snapshot. The explicit edition selector is the safest route for aliases and ambiguous versions.

[Trade-offs and measurements](CO3-report.md) · [Rebuild procedure](../README.md)

## Private PDF ingestion and OCR

The upload service stores the original bytes unchanged. PyMuPDF checks each page for text, replacement characters and image area. English Tesseract reads image-only pages and scans with sparse headers at up to 250 dpi. The generated text is normalized and kept with page number, extraction method and page-relative offsets. SQLite stores versioned units and token lists. Existing uploads are upgraded on reuse or reattachment. The browser links each citation to the original one-based PDF page. Local BM25 and source checking remain scoped to one file. This path does not update the verified corpus or support visual table reasoning.
