# PolicyLens V6.3 · Coordinator report

**For the coordinator after blind review.** The application and regression workflow are available on the research Mac. This report describes implementation and diagnostics for T13 steps 1–4. Formal milestone acceptance remains open. Reviewers should use [the independent instructions](REVIEW.md).

## Step 1 · Source and ownership record

The [source register](../DATA.md), [full profile](../v6.2/PROFILE.csv), [cost decision](../v6.2/ADR-001.md) and [charter](../charter.md) remain in use. The V6.3 check recomputed 274 PDF records and 112,605 indexed spans. The separate index check reported 5,822 pages, 2,288 grids, 2,979 images, 29 possible figure pages and two possible scan pages. The manifest for 4c020b462198ab still lists zero tables where extraction found 11. This edition is outside the 30 regression cases.

`.venv/bin/python -m ops.v63_sources` prepared three private ledgers in `data/v62/4cf379a7671f/`. Subsequent runs preserve filled forms.

- **source-checks.csv** tracks each of 274 editions and its regression usage. Verify missing UINs and dates directly. Record permissions and scope per source, including any additional notices. Do not substitute download dates for effective dates. Keep the Star provenance question open and respect the HDFC ERGO and Star restrictions recorded by the project.
- **similar-editions.csv** identifies 47 pairs, their UINs, page counts and similarity evidence. Distinct bytes alone do not establish distinct benefits. Have the pair check wording changes and record the decision before altering a release.
- **pair-work.csv** lists the proposed author and cross-check roles for all 30 cases. Record actual names and work after it happens. The drafts were assisted. A changed question requires a separate version before review. Use the existing private SIGNOFF.md for the mentor, cost and timing record.

The maintainer still needs to confirm the partner and CODEOWNERS entry, GitHub protection and required checks. No names, permissions, dates of approval or mentor results were inferred. Have a third person reproduce the cleared data procedure and time a clean baseline setup against the handbook's 30-minute objective.

## Step 2 · Baseline reproduction

GitHub's baseline tag resolved to `6d11f870ed5ce663488570369146ea3124b598d9`. The replay uses the current app's baseline mode with the frozen settings, rather than a separate checkout of that historical commit. It uses the fixed 512-token windows, zero overlap, local MiniLM and Qwen 2.5 3B. It calls FastAPI in-process and stores private traces separately from the reviewer database. It does not measure network latency.

```bash
.venv/bin/python -m eval.v63_baseline
.venv/bin/python -m eval.v63_catalogue 19dd39fae50eef65bfce3338816c3a1e2ffb911966d3e464c3a1d7e2d8c7bfae
```

The second command selects the verified run below. For a changed model or code revision use the new run folder printed by the first command. Checkpoints resume individually. Keep this material away from independent reviewers.

| Observed event | Count |
|---|---:|
| Requests | 30 |
| Stopped by routing before retrieval | 6 |
| Five results retrieved | 22 |
| All available results from shorter editions | 2 |
| Generation prompts recorded | 21 |
| Responses other than the baseline's “not found” with source evidence | 5 |

These counts describe actual behaviour. They do not establish correctness. Two short editions have one and two windows respectively. The completed trace files and diagnostic CSV reside under `data/v62/4cf379a7671f/baseline63/19dd39fae50eef65bfce3338816c3a1e2ffb911966d3e464c3a1d7e2d8c7bfae/`. Ignore partial or earlier runs for this report. The baseline is deliberately restricted to its generation trace. It differs from the later hybrid assistant captured for the answer-quality queue.

A synthetic baseline request exercised local generation. The Langfuse SDK loopback test captured 12 spans over saved synthetic examples, including retrieval, restrictions, sufficiency, generation and verification. No live Langfuse instance was present. No private corpus text or reviewer labels were published. For a real demonstration, the coordinator must configure a self-hosted project and supply project keys privately. Use [the synthetic procedure](../v6.2/REPORT.md) from the demo directory, check the resulting dashboard and retain the approved link.

## Step 3 · Review and export

The original V6.2 pack stays byte-compatible. Audit checks identified 13 source editions and 74 suggested evidence IDs. All five groups contain six cases. A and B each have 30 decisions. Lead adjudication is available only for individually paired cases. The Lead enters a verified reference or a safety action. A private draft is a separate SQLite row, excluded from metrics, other roles and sealed exports. A revision number protects against stale tabs. Sealing and clearing a draft occur in one transaction. Filesystem administrators can access the underlying data. Use separate supervised sessions.

No decision was entered in the live store. Preflight correctly stopped at the first incomplete role. Follow the [guide](REVIEW.md) for the adjudicated Appendix A.3 questions and graded qrels. Capture changes in human judgments before publishing any performance claims. Preserve question IDs, the pack, database and original labels.

## Step 4 · Failure catalogue

The new private draft CSV applies 13 checks to the baseline and links each flagged case to its JSON trace. It preserves the [earlier catalogue](../v6.2/FAILURES.md). Rows overlap. Priority is flag count × estimated severity ÷ estimated days. A zero denominator leaves the count blank. On provisional evidence the baseline missed every direct source on five of 24 positive cases, missed part or all of the direct set on seven and returned no final text on 19. Eleven of 21 generation prompts omitted at least one retrieved direct ID. Page-level evidence cannot prove cell correctness. A rejected claim may indicate effective safeguards. A diagnostic flag is not a human error judgment.

After adjudication, rerun the catalogue command with `--adjudicated`. Inspect each linked trace against the original PDF, find the first loss of evidence and record remediation, owner, verification commit or remaining risk. The exclusion check compares expected IDs against verified source citations. A human still needs to check that the response actually explains every applicable exclusion. Complete the distinct coverage and answer queues for that measure. Demonstrate the results at the mentor check-in.

## Verification

- 117 tests passed in the main suite with six dependency warnings. Two additional diagnostic tests passed separately.
- Chrome opened all 30 independent cases, successfully navigated to PDF page 10 and checked mobile width. The three-role smoke test passed. A disposable database verified draft recovery, separation and the transition to a sealed, read-only case. No test submissions reached the research store.
- The temporary Neo4j service was shut down after testing. Evidence grading needs neither Neo4j nor the local model. The dashboard remains on loopback. No external release or GitHub changes were made.
