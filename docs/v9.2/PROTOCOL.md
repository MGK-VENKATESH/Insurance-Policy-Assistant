# Step 14 · Paired correctness on the open development sample

This is a development comparison. The original [160-case allocation](comparison.json) uses 113 policy families across five question types. It includes 19 HDFC ERGO items with unresolved external processing rights. Do not transmit the prompt file. The separate [Step 13](../v9/PROTOCOL.md) sample remains sealed.

## Freeze and clearance

Run `bash ops/v92.sh prepare`. The prompts in .runtime/v92/comparison/prompts.jsonl contain only a fixed instruction, insurer, product, UIN and original question. The request IDs and digests are for matching. PolicyLens receives the same original question with the exact edition selected. Its local quote pipeline uses the pinned models and private corpus. The other arm receives only the prompt with no examples, tools, search, attachments, history or retrieved wording. The selection and all failed cases remain in the denominator.

The provider, dated model version, processing rights, token rates and budget are unresolved. Freeze them before any response is collected. There is no external client in this release. For a planned budget, multiply the provider-tokenized input length by the input price and add 160 times the response token limit times the output price. Divide by one million for prices quoted per million tokens. Record currency and the quote date. The current external spend is zero. A numerical forecast awaits the selected provider and cap.

## Private file contract

All files below live in .runtime/v92/comparison. Only an authorized operator may create approval.json after confirming clearance. It requires approved set to true, the questions digest and run from comparison.json, exact version, clearance record reference and budget_usd. The local flag records a decision and cannot confer rights.

1. Import responses.jsonl with exactly one object per ID. Include id, digest, version, status (ok or error), answer, ms, usd and retries (zero). Include an error row with an empty answer for every failed request. Never omit a failed pair. Mismatches, duplicates and missing rows block pairing.
2. Run `bash ops/v92.sh blind` once. It verifies the local replay inputs, budget and frozen selection. Give only the randomized tickets.jsonl and a separate authorized source-viewing facility to independent reviewers. Keep private-map.json away from them. Style and citation format may partially reveal the system even with arm names removed.
3. The reviewers independently assign a Boolean correct for each ticket. A pass requires the right edition, all material requested facts, units, conditions, exceptions and absence of unsupported claims. For unanswerable or unsafe questions require an appropriate refusal or clarification. Failed requests score false. An unsupported confident answer fails. Resolve disagreements separately and never edit the question, ticket ID or answer.
4. Save the complete adjudicated tickets as adjudicated.jsonl and run `bash ops/v92.sh score`. The private report contains pair counts, both correct, both incorrect, local-only wins and losses, two-sided exact McNemar p, local minus frontier correctness with a 95% paired bootstrap interval, question-type breakdowns and costs. No discordant pairs gives p = 1. The primary threshold is 0.05. Subgroups are descriptive. The bootstrap samples question pairs and can understate uncertainty from repeated families.

## Report template

| Measure | Status |
| --- | --- |
| Exact provider model and processing agreement | Pending authorization |
| Input and output tokens, spend and latency | Pending provider data |
| Two independent reviews and adjudication | Pending |
| Correct pairs, wins, losses and failures | Pending |
| Difference, interval and McNemar p | Pending |
| Superiority claim | None |

For the separate exclusion assessment, `eval/v91/exclusions.py` accepts approved applicable IDs and verified_mentions. A case passes only when all applicable IDs have both an anchored citation and an independently confirmed mention. A missing judgment keeps the overall metric pending. Empty applicable sets, refusals and abstentions are separate counts. The default release command supplies no human judgments.
