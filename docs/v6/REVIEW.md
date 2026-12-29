# PolicyLens V6 human review

## 1. Prepare the Mac

Use the research Mac and its original data. Double-click [Start.command](../../Start.command) if needed. Open [the review dashboard](http://127.0.0.1:8130/review). Keep the service on loopback. Choose two independent reviewers and a lead to resolve disagreements. Record assigned names and dates privately. Use separate sessions. Never let one person supply both independent reviews.

In Terminal, run these lines to copy A’s key without displaying it.

    cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
    D="data/v6/$(cat data/active)"
    pbcopy < "$D/A.key"

Paste with Command-V into Reviewer key and click **Open workspace**. Clear the clipboard afterwards with `pbcopy < /dev/null`. The coordinator should open each session personally. Use **Lock** after each session. In the same Terminal use `pbcopy < "$D/B.key"` for B or `pbcopy < "$D/Lead.key"` for Lead. These are shared-machine role keys. Anyone with the same filesystem access can read all three. Do not share Terminal access, keys, exports, customer information or private PDFs. On a restored installation with no keys, run `.venv/bin/python -m agent.review` once.

## 2. A and B work separately

1. Open **Independent evidence**. Read the question, select **Open original PDF**, verify the edition and inspect definitions, exclusions, exceptions and schedules. Check both parts when applicable. Never consult assistant answers or the other reviewer.
2. Choose Yes only when the edition supports the full answer. Grade every listed passage. Use 0 for irrelevant, 1 for related background, 2 for supporting context and 3 for direct evidence. A Yes needs at least one 3. A No needs a reason and no 3. If unsure, select another case and return later. Unsealed edits are lost on navigation.
3. Click the page buttons to inspect the PDF. Search by a short term or page number and click matching passages to add missing evidence. Tick **Applicable exclusion** for each relevant restriction graded 2 or 3. If no candidates appear, search independently. For tables record the row, column, plan, amount, unit and any footnote in the notes. For unsafe questions document the appropriate refusal.
4. Check everything before **Seal review & continue**. Each submission is final. Resume using **Next open**. If a mistake is sealed, record the case privately for adjudication. Keep the original decision.
5. Each reviewer completes 120 independent evidence cases, 30 regression cases and 12 coverage questions. Use **Export my labels** for a private backup, then **Lock**. Repeat for the other reviewer.

## 3. Lead review

- Begin **Blind page transcription** before reading OCR. Type each of ten full pages in reading order including punctuation and numbers. Then check 74 OCR candidates against the PDF. A Yes does not update the research index.
- In **Blind relationships**, mark all supported relations or explicitly select none on each of 274 spans. Read [the relation definitions](../../retrieval/release_graph.py) without inspecting prediction files. Only then inspect the separate 100 mentions. Review six benefit table cases against original headers, merged cells, footnotes and values.
- Once A and B have sealed a case, independently decide the final answerability and grades from the PDF. Review the union of passages and explain disagreements. Seal all 162 cases even where A and B agree.
- Open **Answer quality** for the 24 regression and 12 coverage outputs after adjudication. Check every claim against its cited passage and edition. Check numerical values and exceptions. Rate unsupported claims, incorrect citations, incomplete answers and omitted exclusions separately. Mark an abstention incomplete when a requested fact is absent. Document why. Do not infer coverage from a related clause.
- Expand **Review progress and measured scores**. Undefined agreement can occur with constant labels. Never change genuine labels to obtain a score.

## 4. Recompute in the project folder

    .venv/bin/python -m eval.v6_review
    .venv/bin/python -m eval.v6_adjudicated
    bash ops/v6_release.sh

The first command exports progress, CSV sheets and a report under the private snapshot directory. The second requires all 120 benchmark adjudications. The final command checks review completion, faithfulness above 0.85 and a measurable exclusion sample before replaying retrieval and running local load checks. Keep the server up. It uses the installed Locust environment in .runtime/v5/tools. A failed check needs investigation. Do not edit scores. Manually inspect exclusion recall, graph errors, abstentions and coverage completeness before signing off. Back up the private directory after stopping the server. Keep the original V2 sheets and V5 records intact.
