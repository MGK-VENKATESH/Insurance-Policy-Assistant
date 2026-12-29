# Retrieval decisions · V6.2

[ADR-001](ADR-001.md) · [Development scorecard](draft-scores.json) · [Timing report](PERFORMANCE.md) · [Source inventory](DATA-AUDIT.md)

## ADR-004 · Chunking and embeddings

Retain 512-token fixed windows with zero overlap and the frozen MiniLM model as the Week 1 baseline. The generation cutoff is five. The scorecard extends retrieval to ten to compare NDCG and reciprocal rank at a common cutoff. Overlap uses 128 tokens. The third strategy uses structural units with page offsets. Normalized MiniLM vectors have 384 components. Each query specifies an edition. On the same 24 provisional positives, fixed and overlapping windows reached 0.8750 direct-ID recall at ten and structural dense retrieval reached 0.8542. Fixed was strongest of the three on NDCG. Structure with lexical and dense fusion plus clause routing reached 1.0000 direct-ID recall at ten. Preserve structure for precise citations and the fixed baseline for comparison. This result includes development tuning. Rerun on the adjudicated set before drawing a general conclusion.

A window earns the maximum newly observed relevance grade at each rank. The numerator of context recall counts each distinct grade-3 source ID reached, including all such IDs in a window. Window boundaries can contain only part of a referenced interval. This is an ID coverage metric. A visual case maps sources to one-based page IDs and cannot verify a cell. Negative cases use expected routing actions separately. The evaluation uses ranx 0.3.21, exponential DCG gain, direct-evidence MRR@10, 4,000 family-resampled bootstrap replicates and two-sided paired Wilcoxon tests of family means. Investigation of unlabelled alternative sources and human reading remains necessary.

## ADR-005 · Hybrid and reranking

Keep validation-selected equal weights, RRF constant 20 and depth 20 from [current configuration](../../config/current.json) and [the separate weight study](../v6/weights.json). The service merges per-clause candidates and offers BGE reranking on the first ten per part, keeping operative duration rules separate. A UIN may also appear in a repeated footer. The title supplement requires a verified first-page passage sharing the distinctive name terms. The selection was informed by a development miss.

The local rank-bm25 implementation is retained as a stack substitution. It permits exact edition isolation and requires no additional search service. The active lexical tokenizer handles numeric clause identifiers, compact and hyphenated UINs and Indic combining characters. It rebuilds lexical terms in memory and preserves historical sidecars. The release contains no detected Indic text to assess multilingual effectiveness. Timings include the cost of building missing indexes. BGE remains opt-in for the retrieval API because its uncached scoring currently exceeds the target. Further changes require the paired rerun and a new load profile.

## ADR-006 · Exact local vector search

Per-edition dot products over normalized vectors preserve exact candidate recall. The largest edition has 1,169 vectors, about 1.71 MiB of raw float32 values. There is no approximate nearest-neighbour index to tune. Reconsider ANN if measured vector search dominates latency or the project needs joint search across all editions.

## Study boundaries

The 30 development cases use the historical IDs with a separate pack version and retained source question. Both reviewers cross-check all 30, including a proposed 15-case assignment per engineer. The 120 distinct question strings derive from template variants across 94 held-out product families. They exclude the development pack's families and prior laboratory families. Similar topics and automated evidence proposals remain a source of bias. The separate draft grades must never be used as final judgments. Development and sealed results occupy different files.
