# V6.2 human validation on the Mac

Use the Codex folder. Keep reviewers away from draft answer files, evaluation reports and each other's decisions until the relevant independent work is sealed. The new keys and decisions live under `data/v62`. Preserve the separate older `data/v6` directory.

## 1. Open the dashboard

Open VS Code → Terminal → New Terminal. Paste these lines together.

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v62_validate.sh status
HF_HUB_OFFLINE=1 .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8130 --no-access-log
```

Leave this terminal running. If 8130 is occupied, inspect `curl http://127.0.0.1:8130/openapi.json | .venv/bin/python -c "import json,sys; print(json.load(sys.stdin)['info']['version'])"`. If you see 6.2.0, use the existing service. Otherwise stop your old PolicyLens terminal with Control+C before restarting it. The review form uses the local PDF library. Ollama and Neo4j are needed for generation and graph exercises, respectively, and can be offline for evidence grading.

Open [Validation workspace](http://127.0.0.1:8130/review). Check the V6.2 label. Open a second VS Code terminal and run

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
D="data/v62/$(cat data/active)"
pbcopy < "$D/A.key"
```

Paste with Command+V in **Reviewer key** and click **Open workspace**. Clear the clipboard with `pbcopy < /dev/null`. Keys stay private. The project owner can copy B.key or Lead.key in person for the corresponding reviewer. Never paste a key into chat, a screenshot, Git or a data export. Access to the Mac filesystem also allows access to all three roles. Use separate supervised sessions and **Lock** between people.

## 2. Your first case as A

1. Open **Independent evidence**. In a new V6.2 queue the first item is `f0394154256de4-waiting`. Use the displayed case if work has already begun.
2. Read the exact question. Open **Open original PDF** and compare the issuer, title and identifier. Use Command+F for a short term, then inspect the entire clause, relevant definitions, possible exceptions, cross-references and any schedule.
3. Select each candidate page. Decide whether the edition supplies enough evidence for the whole question. Use **Search passages** for evidence missed by the suggestions. You may select a later case if you are unsure.
4. Grade each passage. Use 0 for unrelated, 1 for related background, 2 for useful supporting evidence and 3 for direct evidence. Mark only restrictions applicable to this question as exclusions. A Yes requires a 3. A No requires a reason and no 3. For visual tasks use page grades and record the row, column, amount, plan, units and footnotes in the notes.
5. Write your reasoning in your own words, including relevant page numbers. Omit personal information. Reread before **Seal review & continue**. The saved decision is final. Any correction must be resolved by the Lead while preserving both original records.
6. Use **Next open** to resume. Unsubmitted edits are lost on navigation. Select **Export my labels** for a private backup and **Lock** when finished. Confirm progress with `bash ops/v62_validate.sh status`.

## 3. Divide the remaining work

- Each independent reviewer completes 120 retrieval, 30 regression and 12 coverage cases. Prioritize the 30 regression cases for the PR gate. The proposed division assigns 15 cross-checks to each engineer. The assisted drafts still need the pair's own authorship and review record. The 120-query workflow asks for both reviews on all cases, beyond the handbook's 20% minimum.
- B works independently. Neither reviewer should consult system answers or a Lead reference during this stage.
- The Lead starts with **Blind page transcription**, typing all ten pages directly from the originals before looking at OCR. Include punctuation, numbers and units in reading order. Next verify the 74 flagged pages, six table grids and any figure candidates. Record missing headers and uncertain layouts. Approval does not automatically change the research index.
- The Lead resolves each paired case after both independent reviews. Grade the union of evidence. For the regression set, type the verified reference in your own words and choose **Answer with citations**, or specify refusal, abstention or referral without a reference response. Record reasons for disagreements.
- For **Answer quality**, compare the saved response and each citation with the PDF only after adjudication. Check support, completeness, numeric values and exclusions independently. An unanswered question cannot earn credit for a complete answer. The 36-answer queue is separate from later full-project judge calibration.
- The inherited graph supplement has 274 blind spans followed by 100 mention checks. It supports earlier practical work. It does not substitute for the T13 visual extension. The project workflow has 986 sealed decisions across the roles including this supplement.

## 4. Record the results

Run the first two commands whenever needed. The remaining commands depend on genuine sealed decisions. They stop when evidence is missing.

```bash
bash ops/v62_validate.sh status
bash ops/v62_validate.sh report
bash ops/v62_validate.sh gold
bash ops/v62_validate.sh benchmark
bash ops/v62_ci.sh preflight
```

The report exports private CSV and JSON summaries. Agreement is unweighted Cohen's kappa on answerability and shared candidate grades. Constant labels can make kappa undefined. The OCR report normalizes whitespace, computes character edit distance divided by reference characters, and scores numeric sequences as one minus edit distance divided by reference token count, floored at zero. Numeric precision and recall separately compare unordered token counts. If there are no reference numbers, accuracy is undefined. Review the per-page errors.

The last two ranking jobs compare five methods and repeat the run. They need local encoder and BGE files. Run the same command again after interruption to resume checkpoints. The scoring environment is `.runtime/v5/tools` with ranx 0.3.21. Results are written to the README and `docs/v6.2`. Review any changed answers and follow [CI and calibration](CI.md). Do not use the draft result to approve a release.

## 5. Coordinator tasks

Record both engineer names, their actual contributions, who adjudicated, the mentor check-in dates, permission decisions and actual costs privately. Complete [source checks](DATA-AUDIT.md), verify the baseline tag and perform a timed clean installation with a third person. Connect a local Langfuse project with your own keys and demonstrate the synthetic trace. The administrator must configure the two required GitHub checks before relying on them. Preserve the emergency backup on the Mac with the server stopped. All reviewer keys, notes, PDF files, and recordings remain private.

## 6. Keep the evidence log private

Open `data/v62/4cf379a7671f/SIGNOFF.md` in VS Code. Fill in actual contributions and meeting dates as work happens. Record the independent setup time and measured costs with their units. Keep all grades in the review workspace. Leave unobserved items open.
