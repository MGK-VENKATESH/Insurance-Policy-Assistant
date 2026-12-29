# PolicyLens V6 · T13 through CO3

**Ready for independent review. Academic acceptance remains open.** This report covers the research Mac, snapshot 4cf379a7671f. See the [previous audit](../v5/CO1-CO3-AUDIT.md) and [review instructions](REVIEW.md). No reviewer labels were supplied by automation.

## Phase 1 · CO1 baseline and reproducibility

Retained 248 wordings and 26 riders across four insurers with 112,605 indexed units. See [prior file verification](../v5/CO1-CO3-AUDIT.md). V6 keeps the baseline and V5 retrieval endpoint. The local trace receiver captured 35 spans across seven names including retrieval, generation and verification via `.runtime/v5/tools/bin/python ops/traces.py --check`. It tested export using saved telemetry. A running Langfuse project still needs an actual trace demonstration.

Planning estimates only, in INR. Assume a 100,000 machine over 3,000 active hours and 60 W at 10/kWh. A local hour costs 33.33 depreciation plus 0.60 power, or 339.33 over ten hours. The V6 workflow has 986 decisions including paired reviews, lead adjudication and specialist queues. At two minutes each and 300/hour, review costs 9,860. At five minutes each it costs 24,650. Total including ten machine hours is approximately 10,199 or 24,989 respectively. Replace estimates with actual time and rates. At 50 extra tokens per indexed unit, contextual descriptions would add 5,630,250 generated tokens before prompt costs. No paid inference was used.

## Phase 2 · CO2 ingestion and review

[Dashboard](http://127.0.0.1:8130/review) and [protocol](REVIEW.md) cover both 120-case sheets, 30 regression questions, 12 coverage prompts, OCR, tables, graph and answer checks. Sealed SQLite submissions remain separate from original labels. Lead adjudication requires both decisions. Snapshot-local exports include answerability and unweighted grade agreement over shared candidates. User-added passages are included in adjudication. Approved OCR is kept separate pending a curated reindex. Ten pages selected by available OCR length are a convenience sample. Compare whitespace-normalized Levenshtein character error and numeric multiset recall and precision. Figures and exact geometry still require inspection.

## Phase 3 · CO3 retrieval

POST /api/v6/retrieve uses edition filters, verified text, per-clause retrieval, operative duration rules and interleaving. Its score is reciprocal final rank. BGE reranks ten candidates per part before rule insertion. The local ranking cache holds up to 256 library requests in memory. Restart after changing indexes. Exact search is reasonable here because the largest edition has 1,169 intervals, about 1.71 MiB at 384 float32 dimensions. This avoids approximate search loss. BM25 uses English alphanumerics and decimal numbers. Hyphenated codes split into components and issuer/UIN scope is checked separately. Indic lexical support is unverified and needs a multilingual tokenizer and reindex before claiming parity.

[Weight sweep](weights.json) on 44 draft validation queries, depth and RRF constant 20, gave mean NDCG@10 of 0.5367, 0.6081, 0.6182, 0.6025 and 0.5676 at dense weights 0, 0.25, 0.5, 0.75 and 1. Retain equal weights. This sweep excludes clause boosts.

[Development replay](replay.json) used the same supplied edition and 24 positive questions per method. Six safety decisions were scored separately and all six passed. Each new source ID earns credit once. Visual questions use page IDs.

| Method | Mean NDCG@10 | Context recall@10 | All required IDs |
|---|---:|---:|---:|
| Fixed dense | 0.5916 | 0.9167 | 22/24 |
| Overlap dense | 0.5535 | 0.9583 | 23/24 |
| Structure dense | 0.4525 | 0.7917 | 17/24 |
| V6 hybrid + rules | 0.7957 | 1.0000 | 24/24 |
| V6 with BGE | 0.8450 | 1.0000 | 24/24 |

V5 recorded 18/24 including 1/6 two-part cases. V6 recovered all six two-part cases. The cases informed tuning and cannot establish generalization. Answer capture produced 18 answers and six table abstentions on regression questions plus four answers and eight abstentions on coverage questions. All six table page suggestions matched draft pages 11, 14 and 28. Exact row and amount computation is unresolved. Longest recorded local capture was 11.36 s. These timings include model startup and are not HTTP load results.

## Phase 4 · Release checks

55 tests passed in the main run. After final table and review adjustments, the three V6 tests passed again and Chrome opened all three roles without writing live labels. The public workflow checks frozen development results and script syntax. The [private check](../../ops/v6_release.sh) correctly stopped for missing reviews. The [adjudicated runner](../../eval/v6_adjudicated.py) compares five methods on answerable benchmark rows, with paired bootstrap intervals and Wilcoxon tests against fixed dense. Repeated templates limit inference. Verify the code and capture version together before accepting a release. A private gate is not automatically enforced by GitHub.

Locust ran three users targeting five requests/s on a rotating workload. All runs had zero HTTP/scope failures. Initial [hybrid](load0.csv) p99 was 280 ms and [BGE](load1.csv) 3,866 ms. Contended runs [without](cache0.csv) and [with](cache1.csv) BGE included startup and concurrent tests. In the 30-second repeat [hybrid](warm0.csv) reached 5.09/s with p95 67 ms and p99 250 ms. [BGE](warm1.csv) reached 1.32/s with p99 13,000 ms on only 40 requests. Cache hits, model startup and overlapping capture work confound comparisons. Neither met p99 below 100 ms. Keep BGE optional. Profile cold and warm requests separately, isolate the reranker from the serialized retrieval path and repeat on an idle host before claiming the target.

## Outstanding acceptance

- CO1 needs named contributors, independent timed setup, branch protection evidence, source permission and provenance checks including near duplicates, actual costs, Langfuse demonstration and mentor approval. Reconcile original question IDs and add separately reviewed aggregation or tool cases.
- CO2 needs blind OCR, table, figure and relation checks, review of unknown editions and source geometry. The older [12 failures](../failures.csv) retain their trace IDs. Multi-hop and missing context have development evidence of recovery. Partial spans, code matching, semantic, definition, limit, waiting, coverage and factual omissions, lost context and missing exceptions still need individual trace verification.
- CO3 needs real independent labels, adjudication, rerun, coverage and exclusion inspection, latency work and a designated private pre-merge check. Current counts are zero in every human queue. The strict check measures faithfulness on answered regression cases only. Inspect answer rate and complete supported share alongside it. No agreement, graph F1, CER or human faithfulness score can yet be reported. The later visual RAG extension is outside this milestone.
