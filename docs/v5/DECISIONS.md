# V5 decision register

This addendum updates the [historical decisions](../adr/decisions.md) for the current snapshot. Source eligibility and review remain governed by [DATA](../DATA.md).

| Decision | Evidence and trade-off |
|---|---|
| ADR-001 · Retrieval with local generation | At five requests/s, sending all 5,822 pages per turn would process 29,110 page instances/s. Selecting five chunks first yields 25 primary chunks/s before restrictions. These are counts of different units, not a token-cost ratio. Local retrieval supports revision and provenance. Fine-tuning alone cannot establish page references. The local configuration incurs no hosted inference fee. Hardware, power and reviewer time remain unpriced. |
| ADR-002 · Local inference | MiniLM-L6-v2 supplies normalized 384-component embeddings. Qwen2.5 3B runs through local Ollama. Source-only fallbacks are labelled and generated claims are checked against their cited editions. |
| ADR-003 · Preserve original tables | The layout supplement keeps 2,288 parsed tables with proposed headers and original rows. Manual cell review and later visual comparison are required. Retain extracted data privately. |
| ADR-004 · Structure and OCR | Use 112,605 linked intervals for the primary release. Fixed 512-token and 128-overlap alternatives are experimental controls. Separate OCR candidates require review before they replace source intervals. |
| ADR-005 · Fusion and depth | Use reciprocal rank fusion k=20 and depth=20 from config/current.json. BGE reranks ten candidates by default. Hybrid alone is much faster and did not significantly improve both rank metrics on the draft sample. Do not claim the faster setting inherits BGE results. The local BM25 implementation uses rank-bm25. Contextual prefix generation would require up to 112,605 more span descriptions and has not been benchmarked. |
| ADR-006 · Local vector storage | Full 112,605 × 384 × 4 bytes is about 165 MiB for structure vectors before metadata. Exact edition filtering limits search cost. Private PDF embeddings use a separate SQLite table with a model and text signature. No upload enters shared rankings. |
| ADR-007 · Relevance and exclusions | Evidence must pass scope checks. Additional restriction text uses verified IDs. An exception can reverse an apparent exclusion. A relevant candidate is not necessarily applicable to an individual. |
| ADR-008 · Graph and visual scope | Keep the two graph lab experiments. Neither Neo4j nor OCR is the later ColPali visual milestone. |
| ADR-009 · Local service | The FastAPI app is a single-user service on 127.0.0.1. Both declared roles can read the same local library. There is no authenticated multi-user access. Only the synthetic demo may export full baseline examples. |
