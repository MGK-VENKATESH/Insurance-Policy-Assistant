# Decision · Keep correction bounded and fail closed

## Context

The V8.2 probes accepted only one of ten definition queries. Definition headings often use a spelling variant or a different phrase. A correct topic alone can also be misleading for a duration, a benefit limit or a claim decision. Additional search is expensive on a laptop, especially for visual retrieval.

## Decision

Preserve the V8 workflow and V8.1 evaluation inputs. Activate a versioned graph through the Automatic adapter for both transports. Keep the original question and edition constraints when appending terms. Match definitions against headings, follow nearby conditions and explicit numbered references, and verify duration operands. Only an eligible question can switch tools. A text alternative cannot certify a table cell. Preserve the independent exclusion search in each coverage round.

Limit each edition to three retrieval rounds, including the initial lookup. Check a 45-second elapsed budget before tool calls and before returning verified answers. This is a soft boundary. A worker already running may finish later. Repeated states, unverified evidence and conflicting explicit durations stop the workflow. The numeric conflict rule covers known duration patterns. Arbitrary contradictions in legal prose still require review. The link expansion reads at most six additional passages and may miss distant or unnumbered exceptions.

Use quoted source sentences with page references for coverage. Related restrictions are candidates, with up to three quoted in the reply. A generated noncoverage explanation must pass the existing local verifier and deterministic checks. If it fails, retain original quotations and mark the generation insufficient. Re-read the SQL answer and compare the cell and calculation before display. For visual answers verify the source region and coordinates. A located region alone cannot prove semantic correctness.

## Consequences and reconsideration criteria

The [single-pass comparison](comparison.json) shows six additional expected actions and 43 additional rounds over 170 open nonvisual questions. The single-pass control had 90 ranked exact/fact cases. V9 had 85 because five visual fallbacks returned no text ranking. With empty lists scored as zero, mean NDCG@10 over the same 90 falls from 0.8026 to 0.7831. Preserve the first ranking for diagnostics in the next version and investigate the five switches before changing the fallback. Do not infer a ranking gain from the smaller denominator.

Separate runs showed p99 increasing from 91.69 ms to 325.51 ms on this nonvisual control. The synthetic SQL route median also rose from 110.01 to 207.32 ms alongside the repeated cell verification. Cache validated immutable inputs within an edition and request before weakening checks. Keep visual workers warm only after measuring resource contention and stale-index rejection. Roll back the engine if access, edition or exclusion checks fail. The 100 ms retrieval and 2 s end-to-end p99 targets remain open. Do not tune against the protected split.
