> Historical record. [V6.5 decisions](../v6.5/REPORT.md#decisions) supersede ADR-005 and ADR-006 for snapshot 4cf379a7671f. See the [release profile](../v6.2/DATA-AUDIT.md).

[V9.1 review of ADR-001 through ADR-009](../v9.1/ADR.md) covers the isolated study profile, monitoring and retrieval recovery.

# Decision register · CO3

| ID | Decision | Evidence and consequence |
|---|---|---|
| ADR-001 | Retrieve original wording | At five queries per second, sending 2,026 pages each time would require 10,130 input pages per second. Scoped retrieval returns five primary chunks before restriction review. Fine-tuning alone cannot provide a stable page reference. |
| ADR-002 | MiniLM with optional local Qwen | A cached 384-dimensional encoder fits this Mac. A constrained Qwen index selector cannot author new facts. Default quotes avoid generation delays. |
| ADR-003 | [Visual retrieval in V7](../v7/ADR-003.md) | The historical CO3 reserve used 962 ruled table detections and 57 scan flags. V7 tracks parsing, page and cell evidence separately. |
| ADR-004 | Page-linked spans | Validation NDCG .556 versus .474 fixed. Smaller spans lose context. Keep source offsets, page and separate restrictions. |
| ADR-005 | RRF with depth 30 and k 60 | Validation selected .62044 versus .61902 at depth 20. Constant 100 tied. First maximum breaks ties. |
| ADR-006 | Persistent NumPy matrices | 22,121 × 384 float32 entries need about 34 MB before metadata. Policy filtering narrows exact search. Re-evaluate ANN as scale increases. |
| ADR-007 | Optional BGE | Quality improved. Contended batch latency was high. Keep hybrid as the interactive default. |
| ADR-008 | Graph restricted to CO3 | Validation multi-hop completeness stayed zero. Require labeled extractions before allowing graph facts to drive coverage. |
| ADR-009 | FastAPI, SQLite and native JavaScript | Single-user loopback operation and local ECharts avoid a frontend build server. No multi-tenant deployment claim. |
