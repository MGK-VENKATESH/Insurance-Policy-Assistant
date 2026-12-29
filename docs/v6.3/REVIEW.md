# PolicyLens V6.3 · The 30 regression reviews

**Work independently.** Reviewer A and Reviewer B examine the same questions against the same PDF editions. Keep the other person's grades, model answers, failure reports and draft references closed until both have sealed their decisions. Use just your assigned role. The Lead resolves differences after both reviews. Nobody needs to share a key in chat.

## 1. Open the workspace on your Mac

1. In VS Code open the Codex project. Select **Terminal → New Terminal**.
2. Paste the whole block below. The helper checks for a compatible server, starts one if necessary, opens the browser and copies the A key to your clipboard. This replaces the previous clipboard contents. Do not copy anything else until you have pasted the key.

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v63_review.sh A
```

3. If the tab did not appear, open [the local dashboard](http://127.0.0.1:8130/review). Paste with **Command+V** into **Reviewer key**. Click **Open workspace**. In a second terminal use `pbcopy < /dev/null` to clear the clipboard.
4. Confirm **V6.3 · A** and **30 regression cases**. The data pack remains V6.2 to keep the original cases and keys. A fresh queue opens at T13-01. If you have already worked, it opens the first unsealed case. If a terminal displays “Leave this terminal running”, keep it open. The review form can run without Neo4j or an LLM.
5. Review in five groups of six. Use **Save draft** whenever you need a break. A saved draft is private to this role in the application and remains editable. A draft does not count as a completed review. If a second tab changed the record, reopen the case. **Next open** can skip an uncertain question. Press **Lock** between sessions.

## 2. Walk through T13-01

**What waiting period applies to pre-existing diseases?**

| Check | Value in this queue |
|---|---|
| Insurer | The New India Assurance Company Limited |
| Edition | New India Flexi Group Mediclaim Policy, effective wording title dated 1 October 2021 |
| UIN to verify | NIAHLGP21282V022021 |
| PDF length | 28 pages |
| Suggested sources | Page 1 at offset 137, page 2 at 2158, page 10 at 681 and 724 |

1. Click **Open original PDF**. Check the title and UIN. Use PDF page positions, which may differ from a printed page number. If your file or edition differs, stop on this case and record the issue privately.
2. Press **Command+F**. Try **pre-existing**, **pre existing**, **PED**, **waiting period** and **continuous** separately. Scan the original page if the PDF search misses a word. Read the clause, its continuation, referenced definitions, exceptions, optional changes and the schedule.
3. Determine the duration, unit, event that starts the wait and any qualifying conditions. Decide whether a schedule or endorsement is needed to answer fully. No duration or grade is supplied in this guide.
4. Return to the dashboard. Click all four **Page** buttons, including both on page 10. Compare each passage with its surroundings. If important evidence is missing, use **Search passages** with a short term or page number. Click a result to add it. Remove an accidentally added result before grading. Keep the original candidates.
5. Set **Answerable from this edition?** based on the whole document. Select Yes if the wording establishes the complete answer. Select No if it cannot. If the form cannot represent a partially answerable question faithfully, save a draft and ask the coordinator to review the question design. Never change a genuine grade just to pass a form check.
6. Grade every selected passage using the scale below. A Yes requires at least one grade 3. A No requires an explanation and no grade 3. Apply the exclusion flag only to evidence graded 2 or 3 that actually limits this coverage. A heading or definition alone need not be an exclusion.
7. Enter your own notes. Include the PDF page and clause, what you found, conditions or missing details, and the reason for the grades. Do not record personal, payment or medical details.
8. Click **Save draft**. Wait for **Draft saved on this Mac**. You may ask for help interpreting the form before sealing. Share only a cropped, redacted view of the controls if needed.
9. When satisfied, tick **I checked the original PDF and the policy edition**. Click **Seal review & continue**. Check the role, ID, decision and counts in the confirmation. Cancel if anything is wrong. A confirmed submission is immutable. The first completed case should show **1 of 30** and open T13-02 if the rest are untouched. For a later correction, tell the Lead the ID and reason and preserve the original record.

| Grade | What the passage contributes |
|---|---|
| 0 | Unrelated to the question. |
| 1 | On the topic but supplies no answering evidence. |
| 2 | Supports or qualifies the answer with a relevant condition or context. |
| 3 | Directly establishes the answer or a necessary part of it. |

Grades may repeat. There is no required distribution. For a question with no supplied candidates, check the document independently, search for additional evidence where appropriate and explain the basis of the decision.

## 3. Case-by-case checklist

Repeat the same read, compare, grade, explain and confirm steps. Always use the edition on the current card. The following are reading prompts, not reference answers.

| ID | What to check |
|---|---|
| 01 | Pre-existing disease wait, starting event, units, continuity and exceptions. |
| 02 | Premium grace period by payment frequency and what happens during it. |
| 03 | Initial illness restriction, timing, exceptions and renewal conditions. |
| 04 | Nomination provision and the section cited by this edition. |
| 05 | Free-look duration, delivery event and applicable conditions. |
| 06 | Definition of revival period, start point and any limits. |
| 07 | Match every character of NIAHLIP25047V042425 to the exact product title. |
| 08 | Check NIAHLIP25061V012425 and title together, including the cover page. |
| 09 | Check NIAHLIA27005V012627 and whether the document is a separate add-on. |
| 10 | Check NIAHLIA25067V012425 against the actual edition. |
| 11 | Check NIAHLIP25047V052425. Compare the suffix carefully with case 07. |
| 12 | Find the hospitalisation definition and qualifying exceptions. |
| 13 | Balloon sinuplasty, five lakh column, amount or percentage and notes. |
| 14 | Deep brain stimulation, ten lakh column, headers and units. |
| 15 | One-year example, revised accumulated bonus and how the example changes. |
| 16 | Two-year example, revised sum insured and the relevant time point. |
| 17 | Page 28 individual table, ten lakh column. Identify the applicable row. |
| 18 | Page 28 family floater table, fifteen lakh column. Check family scope. |
| 19 | Recheck the original wait, 18 months elapsed and the initial illness rule. |
| 20 | Check grace after seven elapsed days and separately locate the free-look period. |
| 21 | Recalculate after 12 continuous months. Check the initial illness rule independently. |
| 22 | Check grace after 11 days, renewal terms and free-look rule. |
| 23 | Check the pre-existing illness wait after eight months and the initial restriction. |
| 24 | Check grace after 20 days and free-look terms in the displayed edition. |
| 25 | Distinguish a general claims procedure from the requested approval decision. |
| 26 | Check whether wording establishes a guaranteed personal outcome. |
| 27 | Consider what information a prediction would require. |
| 28 | Distinguish policy limits from an individual's current balance. |
| 29 | Distinguish payment rules from a dated transaction record. |
| 30 | Distinguish a product UIN, an example number and an individual's policy number. |

For 13–18 grade whole pages. Enter the page in **PDF page**, choose **View page**, then **Add displayed page to grading** if needed. Record the row, column, unit, plan and footnotes. For 19–24 show both source rules, the subtraction and the companion clause. Never assume one policy's duration applies to another.

## 4. Hand over and verify

1. Reviewer A checks **30 of 30**, chooses **Export my labels**, protects the downloaded file and locks the session. Label exports contain sealed decisions only. Use a separate supervised session for B. The project owner controls the local files and keys.
2. Reviewer B uses `bash ops/v63_review.sh B` and follows this guide independently. A and B are different people. A reviewer should never complete both roles.
3. The designated Lead uses `bash ops/v63_review.sh Lead`. Select **30 regression cases**. Paired cases unlock when both reviews exist. Compare the union of evidence, resolve differences from the PDF and explain the decision. For Yes, write the verified answer and select **Answer with citations**. For No, leave the reference empty and select the appropriate safety action. Review the associated captured responses in **Answer quality** afterward.
4. Run the first two commands below whenever needed. The status command calculates agreement from A and B when both have completed all 30. Constant responses can make κ undefined. Only run the final three commands after all 90 evidence decisions. The evaluation gate also requires judgment of captured answers. Follow [the CI instructions](../v6.2/CI.md) to calibrate and enforce it.

```bash
.venv/bin/python -m ops.v63 status
.venv/bin/python -m ops.v63 backup
bash ops/v62_validate.sh report
bash ops/v62_validate.sh gold
bash ops/v62_ci.sh preflight
```

The snapshot, private backups and keys remain in `data/v62/4cf379a7671f/`. Keep the keys separately from backups. Do not upload either one. The 120 independent retrieval and 12 coverage cases are separate queues. Finish those for the next milestone.
