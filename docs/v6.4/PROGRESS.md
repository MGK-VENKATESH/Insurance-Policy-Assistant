# V6.4 checkpoints

Base commit 5f9d279. Lead review is deferred. Preserve sealed A/B records, keys, drafts and the frozen question packs. Only synthetic and development workload requests are permitted in these runs. No GitHub or model publication.

## Phase 1 · Measure the existing path

The new Locust run on a dedicated loopback server lives under `.runtime/v64/load.LxQwpaVt`. It preserves the original 176-question selection and seed and saves hashes of ordered hits and restriction lists. Uncached p99 was 320.635 ms (hybrid) and 1,523.940 ms (BGE). The reranker and shared lock dominate BGE delays. The previous 8+2 batch split requires two inference passes for ten pairs. Hardware probe data is local under `.runtime/v64/probe.log`. Service port 8130 and the original workspace were left alone.

## Phase 2 · Prepare the active library

Generated 274 private lexical shards (112,605 units) in 3.427 seconds. Verified 822 exact score vectors against BM25Okapi. The shards total 34,670,268 bytes. Missing or stale shards use the previous implementation. No human decisions, vectors or releases changed.

## Phase 3 · Tune CPU scheduling

Independent runs with three clients on loopback gave the following ranking-miss p99 values. These are trials with different changes. The final report keeps all traffic classes separate.

| Trial | p99 ms | Observed req/s |
|---|---:|---:|
| Original | 320.635 | 5.023 |
| Prepared BM25 and concurrent fetch | 171.748 | 5.027 |
| One Torch thread | 186.784 | 5.025 |
| Also collect setup objects at model load | 102.859 | 5.024 |
| Limit concurrent short searches | 86.222 | 5.025 |
| Independent full replay with per-key locks | 92.152 | 5.025 |

The first 211 uncached ranking responses matched the prior run by ordered evidence and restriction digest. The second run with the new locks is checked separately in the report.

## Phase 4 · Validate the changes

The paired development replay produced the same ranks across five methods and repeated all six safety actions. The isolated scorecard is under `docs/v6.4/`. No claim of human approval follows from these results. The separate 44-question validation sweep covers 27 fusion settings and BGE depths 3, 5 and 10.

## Phase 5 · Check wider traffic

The original workload repeats question text across editions. The additional stress test uses a different UIN and query for every request. It showed a 319.548 ms on-demand p99. Warming verified units alone left occasional spikes. Including all 274 structural indexes reduced it to 63.217 ms. The prepared entry point trades memory and startup time for consistent search latency. [Report and commands](REPORT.md).

The private original trial is in `.runtime/v64/replay.fbJ5HlT4`. After adding the optional startup mode, the replay resumed from its 13-case checkpoint in `.runtime/v64/replay.UaSez56m`. Both passes finished. This final scorecard retained all 120 rankings and six expected safety actions. Run replays and the complete integration tests sequentially on the 8 GB Mac.

## Phase 6 · Test and preserve the handoff

The full Python suite passed 128 tests with six deprecation warnings. Portable checks also ran independently, including the V5 and V6 saved development gates. These are engineering checks. The private pass still needs actual adjudicated labels and answer judgments.

The human queues remain separate. Both independent reviewers sealed 30 regression decisions each. The Lead phase is deferred. Do not promote draft scores, manufacture a tie-break or reset either review. No additional reviewer action is needed to run V6.4. No GitHub publication is part of this checkpoint.

The final isolated Chrome smoke check covered the research tables, the loading mode, reviewer login views and the 390-pixel layout. A fresh launch via `bash ops/v64_serve.sh` verified the V6.4 schema, prepared all 274 editions and matched the page references, ranked hits and restrictions between a new retrieval and its repeat. Ollama was available. The temporary Neo4j process was stopped after testing. Start the graph separately if needed. The additional full run and two fresh BGE depth runs are recorded in [load-repeat.json](load-repeat.json) and [depth.json](depth.json). The live server's performance panel was checked in Chrome, with a local capture in `.runtime/v64/Performance-Analytics.png`. The local checkpoint archive is `.runtime/v64/PolicyLens-v6.4-checkpoint.zip`. It contains changed files and SHA-256 checksums, excluding private data and models.
