# PolicyLens V8.1 · Evaluation and validation

[Measured results](REPORT.md) · [Original plan](IMPLEMENTATION-PLAN.md) · [Dashboard startup](../../README.md) · [Frozen settings](../../config/v81.json)

Step 11 adds an offline evaluation suite to the existing Automatic workflow. Use **Research & Experiments → Evaluation & Quality**. The first panel shows counts for each action, text and visual reference matches, scope controls, intervals and pending checks. Expand either section for details. The previous V7.1 and V8 reports stay below it. No private cases, reviewer notes or model prompts are served.

## Reproduce the measurements

Work from the development checkout in Terminal.

```bash
cd "/Users/mgkvenky/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v81_eval.sh report
```

Use the existing Python 3.11 application environment, complete public corpus, V7 visual store and local models. The command verifies the saved inputs and regenerates the aggregate report from the private replay. The set is already frozen on this machine. Keep the entire ignored directory `.runtime/v81/4cf379a7671f/release1/` private and backed up. It contains the case registry, source inventory, results, validation worksheets and holdout. A Git checkout alone lacks the original PDFs, legacy artifacts, private databases and model caches.

| Command after `bash ops/v81_eval.sh` | Use |
| --- | --- |
| `setup` | Only on first installation. Creates a separate evaluation environment under `.runtime/v81/venv`. Requires package downloads or a local wheel cache. Dependencies are pinned in `requirements-v81.lock`. |
| `generate` | Only in a fresh release with all original inputs available. Extract candidates and build the RAGAS test sets. An existing manifest blocks regeneration. |
| `audit` | Verify references, overlap, edition checks, sample membership and holdout checksum. |
| `replay` | Resume both open splits using the selected edition and question. Retry failed captures. Generate immutable blank worksheets. Uses V7 visual weights on the local machine. |
| `regression` | Rerun the 30 draft source and action checks in V8.1 storage with the V8 scorer. Keep the earlier sealed review gate separate. |
| `review` | Verify or recreate blank forms. No reviewer submissions are performed. |
| `serve-judge` | Run a dedicated loopback Ollama process on 11439. Keep it open in a second terminal for model commands. Stop with Control+C. |
| `smoke` | Check the five RAGAS adapters on a separate folder-colour example. |
| `calibrate` | Generate the 50 blind-set machine predictions, resuming by item hash. Do this independently from human labeling. |
| `score` | Check the approved judge, then calculate five metrics on answered, answerable cases only. A missing approval stops scoring. |
| `report` | Refresh the validation status, diagnostics and public aggregate summary. Rerun after any private review changes or score generation. Refresh the browser to see the result. |

The local model commands require Ollama with `qwen2.5:3b` and `nomic-embed-text:latest` already downloaded. They ignore HTTP proxies, use a fixed loopback endpoint, disable tracing and RAGAS telemetry, and reject redirects and truncated judge output. The judge runs at temperature 0 with seed 13081, a 6,144-token context and up to 768 generated tokens. JSON schemas come from the pinned RAGAS 0.4.4 collection prompts. We bind the score cache to the source hashes, dependency lock, model digests, Ollama version and exact question, evidence and response. No external inference key is required.

## Independent review when ready

Use a local copy of each blank JSONL file in `.runtime/v81/4cf379a7671f/release1/review/`. Replace `-blank.jsonl` with `-reviewed.jsonl` in the **copy**. A JSONL file has one object per line. Preserve IDs and source fields. Leave missing judgments as JSON `null`. Type boolean values without quotes. Notes must exclude identifying details. Keep these files out of Git. Earlier A, B and Lead decisions belong to separate studies.

1. **Agree on the rubric before looking at judge predictions.** Record the planned agreement and false-pass criteria separately. The handbook requires reporting these measures. It gives no numeric approval cutoff for this step.
2. **Audit the 33 cases in `audit-blank.jsonl`.** Open the selected edition and check the exact question, reference, page, table axes, units, scope, applicable exceptions and expected action. Check the private overlap flag as well. Set `approved` to `true` or `false` and explain defects. Any rejection blocks approval. Resolve defective references in a new release, regenerate the sample and repeat the affected work. Never edit frozen rows or replace a difficult example just to raise a score.
3. **Independently assess `judge-blank.jsonl`.** Read only the supplied evidence for each response. Mark `faithful` true only if every factual claim follows from that evidence, including amounts, dates, conditions and scope. A contradiction, missing condition that changes the meaning or unsupported inference is false. Relevance is separate. Leave uncertain cases pending for resolution. Keep the reviewers blind to machine predictions and construction type. Aim for all 50. The gate requires at least 40 independent labels with both classes and predictions for all 50.
4. **Verify exclusions in `exclusions-blank.jsonl`.** Read the full edition, linked definitions, exceptions and endorsements. Record unique source IDs in `applicable` for all exclusions remaining in force. In `mentioned`, record only exclusions explicitly conveyed to the user and traceable to the wording. Include incorrect extra exclusions for diagnosis. The displayed candidates are search aids. A search hit or generic warning alone earns no credit. Use `[]` for a verified empty set. Fill both arrays together.
5. **Review the judge report.** Run `bash ops/v81_eval.sh report` and read the private `validation.json` at the release root. Compare the confusion matrix, Cohen’s κ and false-pass rate with the predeclared criteria. For a machine pass, RAGAS must find all extracted claims supported. False-pass rate is FP divided by FP + TN. Undefined quantities remain null. The controlled cases limit generalization. If performance is insufficient, keep approval pending and validate a revised judge on new independent examples.
6. **Only after approval**, an authorized human can create `review/approval.json` with the current `decision` string from `validation.json`, boolean `approved` set to true and a nonempty `rationale` describing the criteria and decision. This local record is an explicit human attestation. Any change to labels, reviewed notes, predictions or judge identity invalidates it. Run `score` then `report`. Never use the Step 13 holdout for tuning.

## Integrity and limits

The application uses the existing V8 routing thresholds and V7 visual assets. Preserve their environment and source files with each run. The manifest binds the generation inputs and registry, and the replay key binds core workflow code and configuration. It does not hash every external weight or every file on disk. Archive the release and choose a new storage namespace in `eval/v81/common.py` when changing the corpus, model assets, protocol or case selection. Never carry over earlier approvals automatically.

The dashboard displays the last exported snapshot. Refresh the report after changes. The Step 13 seal prevents selection by the replay CLI. Local files are still accessible to the workstation owner. Keep them private.
