# Visual document RAG · Local operator guide

Use the development folder only. The CO3 copy has its own resources and stays frozen. The scripts resolve paths from this repository and use the active public snapshot. Model files, the SQL catalog, page images, vectors and worksheets stay under the ignored `.runtime/v7/` directory. Never send reviewer keys, uploaded policies or personal questions to model services.

## Verified build

The [31 December audit](full-audit.json) covered 274 public editions and 5,822 pages in snapshot `4cf379a7671f`. All files are present on the development Mac. On this installation, skip setup and indexing and go directly to step 3 below. The quick `status` command always reports `verified: false` because it only counts files. Run `bash ops/v7_build.sh audit` to repeat the integrity check. See the [report](REPORT.md) for the six-edition evaluation and remaining manual checks.

## Run the existing installation on the Mac

1. Open the development project in VS Code, then choose **Terminal → New Terminal**. Check the ongoing build before starting other large models.

```bash
cd "$HOME/Documents/VS Code/MTech/Trimester 2/RAG/Rag Insurence Policy - Codex"
bash ops/v7_build.sh status
tail -n 8 .runtime/v7/expand.log
```

2. On an 8 GB machine pause a running batch before a dashboard demo. Wait for the current PDF or page to finish. This avoids keeping two sets of model weights resident.

```bash
bash ops/v7_build.sh pause
tail -f .runtime/v7/expand.log
```

When the pause is logged press Control+C to exit `tail`. If no build is running, skip this step.

3. Start the existing dashboard. The visual worker runs local files without an API key. For the complete text and graph features also open Ollama and start the development graph as described in the [project README](../../README.md#run-the-active-dashboard).

```bash
bash ops/v7_serve.sh
```

4. Wait for Uvicorn, then visit [PolicyLens](http://127.0.0.1:8130/). Open **RAG Architectures → [Visual Document RAG](http://127.0.0.1:8130/#visual-rag)** and choose **New India Assurance · Senior Citizen Mediclaim Policy (wef 1st October 2021)**, ID beginning `46915f`, in **Policy edition**. The same search remains available in **AI Assistant → Automatic → Visual search** with **Use this edition**. Enter “What are the maximum charges for septoplasty?” Inspect the highlighted row. Open **View highlighted page**, then the PDF page link. The link opens the unmodified issuer PDF.
5. Check the method label. A full ColPali edition shows its ranked pages. An incomplete edition uses text and SQL. If SmolVLM cannot reproduce the text, the assistant labels the extract **Source only**. Check the related exclusions and nearby wording before using a value. A photograph match locates a candidate region. It does not verify a description or establish coverage.
6. For a general question, return to **AI Assistant**. If you entered from the assistant, turn off **Visual search** there. Explicit requests for tables and page layouts can still route to visual retrieval in Automatic mode. The existing room-rent workflow remains in chat. Attach PDF uses the private upload and OCR workflow. It never adds private pages to this index. Manual, comparison and research views keep their previous pipelines.
7. Inspect [visual status](http://127.0.0.1:8130/api/v7/visual/status) and [health](http://127.0.0.1:8130/health). The API counts indexed pages only for complete editions. The CLI also counts individual finished vectors. Press Control+C in the server terminal to stop the dashboard. If you started the graph, stop it with `bash ops/graph.sh stop`. Resume the batch below if needed.

## Build and resume

| Command | Effect |
| --- | --- |
| `bash ops/v7_build.sh setup` | Create the isolated Python 3.11 environment, install V7 requirements, download four pinned model repositories and prepare local MLX weights. Internet is required for this setup. |
| `bash ops/v7_build.sh pilot` | Render and verify the active release, OCR low-text pages, then process and evaluate the six complete pilot editions. |
| `bash ops/v7_build.sh expand` | Resume missing Docling editions and then missing ColPali pages. Requires an existing visual catalog and page images. The final integrity report goes to `.runtime/v7/audit-full.json`. |
| `caffeinate -i bash ops/v7_build.sh vectors` | On macOS, resume just the page index after every edition has a Docling layout. Prevent idle sleep only until this job and its audit exit. No display or permanent power setting changes. |
| `bash ops/v7_build.sh all` | Run the release and OCR stages, full parsing/indexing, audit and 40-case evaluation sequentially. |
| `bash ops/v7_build.sh pause` | Ask the parser to exit at an edition boundary or the encoder to exit at a page boundary. A new build clears the flag. |
| `bash ops/v7_build.sh status` | Count coverage without running models. |
| `bash ops/v7_build.sh audit` | Check original PDF and JPEG hashes, existing vector shapes and image ties, SQL integrity, boxes and cell strings. Review missing and unresolved items separately. |
| `bash ops/v7_build.sh evaluate` | Recompute the edition-scoped draft metrics after the pilot is available. The default Metal run replaces `docs/v7/results.json`. The first run is retained separately. |

To resume after a pause, interruption or reboot, use the same checkout and command. Keep the Mac on power with the lid open during a rebuild. Closing the lid can suspend processing even with `caffeinate -i`. The display may sleep.

```bash
caffeinate -i bash ops/v7_build.sh vectors >>.runtime/v7/expand.log 2>&1
```

A file lock prevents a second builder. A committed Docling edition is skipped on resume. A verified existing vector is reused. A crash during a page write leaves a temporary file outside the active index. Check the latest run in the log for failures. Earlier failures remain recorded after retries. On a hash mismatch, check the active snapshot and restore the matching public artifact before continuing. Keep previous images, indexes and human labels intact.

## Environment and storage

- V6.5 `.venv` runs the web service, native parser, English Tesseract and verification. It needs the existing manifest, local PDFs, `data/v62/<snapshot>/elements.sqlite`, local OCR data, prepared retrieval dependencies and dashboard assets.
- `.runtime/v7/venv` uses [separate pins](../../requirements-v7.txt) for Docling 2.41, colpali-engine 0.3.10, PyTorch 2.6, Transformers 4.51.3 and SmolVLM. Pillow versions differ between environments. Keep these dependencies isolated. The local Apple Silicon run uses MLX 0.31.2. The optional `POLICY_VISUAL_BACKEND=torch` path needs substantially more memory, builds a separate index and remains untested on this Mac.
- `.runtime/v7/<snapshot>/visual.sqlite` contains pages, regions, grids, row chunks and typed cells. Region coordinates use PDF points. PDF page numbers start at one. Stored row and column numbers start at zero, and the dashboard displays them starting at one.
- Models and MLX weights occupied about 8.6 GiB locally. The V7 directory occupied about 12 GiB at pilot time, including runtime and downloads. The large jobs run sequentially. Public model revisions are in [ops/v7_models.py](../../ops/v7_models.py). All inference runs offline.

## When a layout needs review

The automatic layout pass covers 5,822 pages. A page may still contain a table whose columns overlap or cannot be confirmed. For these tables the assistant can show the affected regions and direct the reader to the original document. The [local inventory](../../.runtime/v7/4cf379a7671f/flagged-tables.csv) contains the edition, original page and preview URL for each flag. Run `.venv/bin/python -B -m visual.review` to refresh that inventory. Open the dashboard first so the links work. Save your notes separately because the inventory regenerates. Compare each original row label, heading, value, qualification and unit before using it. No reviewer decisions are written by the inventory export.

## Independent visual validation

The 40 cases are separate from the sealed 30-case CO3 regression review. No lead or reviewer decision has been made for them by this software.

1. Start the dashboard. From a second terminal in the project root run `.venv/bin/python -B -m visual.review`. This prints the location of an existing or newly created worksheet. It never overwrites earlier work.
2. Open `.runtime/v7/4cf379a7671f/visual-review.csv`. Use separate private copies for different reviewers. Begin with V7-01. Open the row’s PDF link and check the exact edition. Work from the original PDF before reading the generated answer or draft labels.
3. Record the PDF viewer page, complete row and column headings, printed value and unit, exceptions, footnotes and any uncertainty. Use the notes for ambiguous or unsupported references. Save as UTF-8 CSV.
4. Review all 40 cases independently. Resolve disagreements using the original PDFs. Keep the blind sheets and reconciled version separate from the draft. The worksheet is for independent reading. It is not an input to the scorer.
5. After reconciliation, make a private copy of `eval/v7/questions.csv` using the same columns and IDs. Map the agreed evidence to the correct region, zero-based row and column. Preserve differences from the parser, including wrong values. Record unmappable evidence separately and resolve the representation before claiming a final score. Run `bash ops/v7_build.sh evaluate --questions .runtime/v7/adjudicated.csv`. A separate result file is written under the active runtime snapshot. The scorer cannot certify human approval.

[Parsing and test report](REPORT.md) · [Decision record](ADR-003.md) · [Progress and restart notes](PROGRESS.md)
