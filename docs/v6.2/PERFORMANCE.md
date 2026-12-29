# PolicyLens V6.2 retrieval measurements

## Decision

The observed cache hits cleared the 100 ms goal. Cold hybrid and BGE rankings exceeded it during bursts. Do not use a repeated-request percentile as evidence that new questions satisfy the latency objective. End-to-end answer generation has a separate target.

## Test design

The client used Locust 2.48.0 on the same Mac as the server, over HTTP loopback. Three clients targeted five requests per second to `POST /api/v6/retrieve`, with one supplied edition, reader access, top five, and PDF coordinates disabled. No generation, live chats, uploaded PDFs or human labels participated. Each request checked status, active snapshot, edition scope, nonempty hits and the expected ranking cache state.

The original `eval/v2/lab.jsonl` supplies 176 positive policy-question combinations. Shuffle seed 62 selects one startup request, 175 unique hybrid pairs from 19 editions and a smaller 36-pair BGE sample from 15 editions. Many questions repeat across policies. The hybrid misses have 33 unique question strings, BGE misses have 16. A ranking miss can still use cached embeddings and edition indexes. BGE runs after hybrid, so its initial call measures the additional cross-encoder startup. Its misses include reranking the top ten candidates per question part.

The default schedule starts three users together. Each user targets one call per 600 ms. This allows short bursts and slows down under saturation. The achieved rate uses completed requests divided by wall time, including user startup and response time. A short finite run can finish slightly above its target because it ends on the last response. Percentiles use nearest rank on individual client request times in milliseconds. With 36 BGE misses, p99 equals the slowest observed call.

## Results

Snapshot `4cf379a7671f`. No failed requests in the following measurements. The first hybrid request took 3995.635 ms, and the first additional BGE request took 2593.197 ms. These appear separately from the load samples.

| Path | Requests | Achieved req/s | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|
| Hybrid, ranking misses | 175 | 5.023 | 37.905 | 145.993 | 215.221 |
| Hybrid, ranking hits | 300 | 5.048 | 7.133 | 12.741 | 24.100 |
| Hybrid + BGE, ranking misses | 36 | 3.730 | 743.709 | 1220.610 | 1376.529 |
| Hybrid + BGE, ranking hits | 300 | 5.048 | 2.483 | 12.760 | 14.677 |
| Hybrid, prepared editions, ranking misses | 175 | 5.024 | 35.738 | 94.458 | 145.010 |

The optional `retrieval.warm62:app` entry point spent 3.085 s preparing 19 selected editions, including encoder initialization. Its first HTTP request took 98.345 ms. It reads no questions, predictions or answer keys. Select up to 24 known edition IDs to bound memory, and leave the standard startup unchanged for other workloads. Warming these indexes cannot guarantee equivalent results for other editions or under mixed workloads.

BGE misses spent a mean of 259.873 ms in cross-encoder scoring and 460.967 ms waiting for the shared inference lock. Hybrid misses spent a mean of 12.561 ms in hybrid retrieval and 14.564 ms waiting for that lock. These times omit other work such as clause interleaving, serialization and HTTP transport, so they need not add up to the client measurement. The RAM cache stores up to 256 query-specific rankings and restriction IDs. Access checks and filters still run on a hit. The cache uses the snapshot, policy, query, candidate depth and reranking flag as its key. Repeated BGE requests skip scoring entirely, and the BGE repeat sample covers fewer pairs than the hybrid one. Keep the service local. Restart on a corpus or model change.

## How to reproduce

From the project root, use a fresh process on a dedicated port. No personal database is required. In the first terminal run

```bash
HF_HUB_OFFLINE=1 POLICY_DB=v62-load.sqlite .venv/bin/python -B -m uvicorn app:app --host 127.0.0.1 --port 8162 --no-access-log
```

Then in a second terminal run

```bash
.runtime/v5/tools/bin/python -B ops/v62_load.py
```

This produces `.runtime/v62/locust.json`. Each phase saves its measurements independently. The samples record case IDs and timings. Use a separate output path for each run you need to retain. `POLICY_LOAD_PORT` overrides the port for the client. Start a fresh server before running another pass.

To test prepared editions, stop that server with Control+C. In the first terminal run

```bash
export POLICY_WARM_EDITIONS="$(.venv/bin/python -B -c "from corpus import read; print(','.join(sorted({r['policy'] for r in read('eval/v2/lab.jsonl') if r['gold']})))")"
HF_HUB_OFFLINE=1 POLICY_DB=v62-load.sqlite .venv/bin/python -B -m uvicorn retrieval.warm62:app --host 127.0.0.1 --port 8162 --no-access-log
```

In the second terminal run

```bash
POLICY_LOAD_MISS_ONLY=1 POLICY_LOAD_OUTPUT=.runtime/v62/warm-editions.json .runtime/v5/tools/bin/python -B ops/v62_load.py
```

## Evenly spaced traffic

With the prepared edition list, setting both `POLICY_LOAD_STAGGER=1` and `POLICY_LOAD_MISS_ONLY=1` on a fresh server spread the three clients across their 600 ms cycle. The median interarrival time was 199.968 ms. The 175 unique requests reached 5.026 requests/s, with p50 11.093 ms, p95 61.896 ms and p99 177.290 ms, including zero HTTP or scope failures. The first request was measured separately at 110.934 ms. The tail still exceeded the target. Keep new queries and cached queries as separate release criteria.

## Optional inference initialization

The separate script `bash ops/v62_warm_load.sh` starts and stops a test process with the 19 edition IDs, exercises the encoder with a neutral startup sentence, collects unreachable objects and freezes existing tracked objects. It does not preload a workload question. The startup HTTP request took 16.710 ms after initialization. This run completed 175 uncached rankings at 5.026 requests/s with zero failures, p50 38.689 ms, p95 154.658 ms and p99 257.591 ms. It did not improve the tail in this trial. Leave this experiment disabled on the normal server. The prepared and staggered experiments are distinct trials on the same laptop, without isolation from all background processes.

## Retrieval contract

[OpenAPI](../openapi.json) describes both retrieval routes. The default reader can request up to 20 local-library hits. A researcher may request up to 50. Set `POLICY_RESEARCH_TOKEN` securely on the API process for research access and supply the matching `X-Research-Token` header with `role=researcher`. Missing or invalid credentials return HTTP 403 before ranking or cache reads. Both roles remain confined to the same approved library. This control applies to retrieval depth. It does not authenticate the entire local application or replace reviewer keys.

Filters match edition metadata exactly. An unknown effective date remains null, so a specified date cannot match that edition. Each hit includes a page, stable ID, ACL, clause and section path with available headings. These are parser hints. A missing heading leaves the edition and page in the path. With `regions=true`, the service verifies original character offsets, maps them to PDF words and returns a rectangle in unrotated points from the top-left. An alignment failure returns null. A single rectangle can span columns or adjacent text. Verify the original page before relying on a limit or exclusion.
