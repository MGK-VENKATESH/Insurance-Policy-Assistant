# PolicyLens V4 | CO3 addendum and implementation results

**Local demonstration build.** Use [AI Assistant](http://127.0.0.1:8130) with Ollama running. Keep the [original CO3 report](../CO3-report.md) as the historical benchmark. The formal evaluation, independent review and latency targets remain open.

## What changed

1. [Audit](AUDIT.md) reproduces the two reported failures. The old resolver expanded greetings into coverage queries and persisted arbitrary candidates.
2. [Generation](../../agent/generation.py) runs Qwen2.5 3B locally via Ollama. The Apple M3 with 8 GB RAM already had this quantized model. It avoids another model download. Ollama 0.40.16 reported Q4_K_M, digest 357c53fb659c and approximately 2.12 GB loaded. MiniLM-L6-v2 embeds and BGE reranks. Neither writes answers.
3. [Routing](../../agent/routing.py) uses a validated decision structure, deterministic patterns, glossary and active metadata. Seven routes handle social, profile, education, policy, comparison, clarification and redirection. No generative classification is claimed.
4. [Conversation state](../../agent/conversations.py) separates pending questions, suggestions and confirmed editions. User-selected filters constrain resolution. Changing the insurer resets prior scope. History and feedback remain local. Never enter personal policy or medical details.
5. [Evidence handling](../../agent/dialog.py) scopes search by edition, checks independent restriction candidates and selects primary evidence. JSON output binds claims to supplied IDs. Source intervals, quantity strings, issuer and UIN, polarity and a separate same-model entailment pass constrain output. Rejection can produce a labelled source-only fallback. Missing primary evidence leads to abstention. The verifier shares model errors and cannot guarantee factuality.
6. Chat opens first. Research navigation keeps the ranking experiments, pipeline options, saved scorecards and graph tools. [Architecture](../architecture.md) includes the new request flow. Desktop [before](../v3/after-1.png) and [after](after-1.png), [conversation](conversation.png), [lab](after-5.png) and [mobile](mobile.png) captures are local.
7. Settings checks local availability. Quality, performance and failure views expose automatic results. History includes routing state, timings, evidence and feedback. Technical traces can include rejected text. Only the final answer should be read as the response.
8. [Browser transcripts](acceptance.json) contain the rendered responses and state for all 20 scenarios, including model failure. [Chat](chat.log), [pages](browser.log), [filters](filters.log) and [acceptance](final-browser.log) exercise the actual frontend and isolated databases. The comparison guard was added after those scenarios and replayed separately on the live service.
9. [Handbook traceability and manual checklist](TRACEABILITY.md), [failures](FAILURES.md), [preservation checks](preservation.txt) and the measurements below document what remains.

## Measured comparison

| Measure | V3 | V4 |
|---|---:|---:|
| Dashboard pages / notebooks | 12 / 6 | 12 / 6 |
| Wording editions + riders / indexed intervals | 248 + 26 / 112,605 | unchanged |
| Python tests | 33 passed | [40 passed](tests.txt) |
| Intent accuracy / exact route | No matching taxonomy | 209/211 each |
| Retrieval decision correct | 85/211 | 211/211 |
| Unnecessary retrieval | 126/155 | 0/155 |
| Initial unrelated policy context | 122/149 | 0/149 |
| Follow-up insurer / topic switch | 16/18 and 18/18 | 18/18 and 18/18 |
| Wrong or missing expected insurer / edition | 2/56 and 3/38 | 0/56 and 0/38 |
| Paired turns retrieving | 13/18 | 5/18 |
| Source interval matches | 64/64 | 6/6 |
| Primary citation topic keyword | 5/6 | 5/6 |
| Answers with all numeric strings present in sources | 3/3 | 4/4 |
| Optional reduction details present | 4/4 | 4/4 |
| Exact exclusion text displayed in two coverage probes | 0/2 | 1/2 |
| Claim or unavailable-product probes skipping retrieval | 3/3 | 3/3 |
| Mixed workload p50 / p95 / p99 ms | 49.56 / 618.07 / 2484.76 | 2.67 / 4818.23 / 7792.61 |
| Highest sampled application RSS | Unavailable | 225.6 MB, excludes Ollama |
| Hybrid top-10 reference ID recall | 166/201 | 166/201 |
| Hybrid top-10 draft exclusion ID recall | 30/45 | 30/45 |
| Verified exclusion candidate pool | Unmeasured in this replay for V3 | 43/45 |

### Interpretation

[Cases](../../eval/v4/cases.jsonl) contain 283 authored messages including 30 multi-turn scenarios. Whole scenarios split into 72 development and 211 test messages. Similar templates and repeated utterances occur across splits. The routing comparison runs archived V3 resolution and V4 decisions with previous state, without generating 211 answers. Macro precision 0.9929, recall 0.9962 and F1 0.9944 average across expected intent classes. All 22 held-out threads followed their labelled routes, including four clarification continuations. This measures routing only. Two single-turn intent misses are recorded. [Metrics](metrics.json) includes per-class scores, sparse confusion matrix and timing percentiles. Array counts use numerator then denominator. For unwanted events, the numerator counts errors.

[Before](before.jsonl) and [after](after.jsonl) are 18 matched API messages, including development probes. Five policy turns produced six document responses. Three were generated, two fell back to source text and one abstained. Two of five draft sentences failed entailment. This rejection fraction is not the hallucination rate. The [fixed evidence comparison](fixed.json) reruns V3 wording rules on the same five V4 evidence sets. V4 preserved the optional premium detail but once compressed an exclusion and omitted its notification condition. The final browser replay now shows the qualification inline. [Comparison replay](comparison.jsonl) separately verifies rejection of a foreign insurer claim after that issue was discovered. These final safeguards postdate the paired timing run.

Topic checks use predefined keywords on the first citation. Numeric checks require digits from responses to occur in cited passages. The four optional-reduction probes check both durations, optionality and extra premium. Exact displayed exclusions require a complete tagged quotation. These narrow checks cannot establish semantic correctness, completeness, applicable-exclusion recall, unsupported final claims, sufficiency accuracy or faithfulness. All require independent judgments.

[Retrieval replay](regression.json) compared all 180 ordered top-20 hybrid ID lists with the saved run. All matched, with zero wrong insurer, policy, version or snapshot fields across 3,600 hits. Full product identifiers and short edition codes use different fields. The corrected check uses policy_version. Q120 and Q125 share one missed reference. Review the renewal grace wording at page 15 of cadabc9ef9b0a7. Do not count every candidate as an applicable exclusion.

### Runtime and reproducibility

The paired run is sequential, single-client and small. Median policy time was 3143 ms versus about 2 ms for social and profile turns. The first policy request took 8536 ms including startup. Later turns included one follow-up at 2586 ms. The separate two-edition hybrid comparison took 6747 ms. Per-call generation throughput was 35.9–39.2 tokens/s. The model returns structured JSON in one response. Progress messages are stages, so time to first generated token is unavailable. Neither a controlled cold-start study nor a sustained-load SLO pass is claimed.

Lab 1 retains historical outputs and appends an executed demonstration. [Q106 trace](baseline.json) shows 283 input and 64 output tokens, 2170 ms generation, 497 ms verification and 2707 ms overall. Q068 and Q081 returned not found. This selected example demonstrates invocation only. The historical extractive scores do not transfer to Qwen.

From the project root with local services running, use the following commands to regenerate working measurements. Archive previous V4 results first if needed. The browser scripts require separate instances at 8131 and 8132 with test-only databases. The outage instance sets agent.generation.BASE to an unreachable loopback port. Never run history deletion tests against a personal database.

    .venv/bin/python -m pytest -q
    .venv/bin/python -m eval.v4.regression
    .venv/bin/python -m eval.v4.measure
    .venv/bin/python -m eval.v4.quality
    .venv/bin/python -m eval.v4.fixed
    node tests/acceptance.cjs

Keep traces private. They include licensed source excerpts. No paid service, public upload or human evaluation was used.
