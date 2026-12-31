# V7.0 development checkpoint

The CO3 submission remains frozen. No new Git release or push has been requested. The active snapshot is `4cf379a7671f`. Read [the operator guide](README.md) for commands.

| Phase | Verified work | Evidence |
| --- | --- | --- |
| 1 | Docling Heron with TableFormer Fast. The six-edition pilot completed and the remaining library is being processed. | [Parser](../../visual/layout.py) |
| 2 | Four T13 candidate types, per-page regions, grid headers, spans, row context and OCR. | [Store](../../visual/store.py) |
| 3 | All 5,822 public pages rendered and verified against 274 manifest entries. | [Initial audit](pilot-audit.json) |
| 4 | Six complete editions with 195 ColPali page files verified. Additional editions follow the full layout pass. | [Index](../../visual/index.py) |
| 5 | Whole grids, header-linked rows, typed cells and PDF coordinates in a separate local SQLite file. Read-only lookup and checked daily/overall arithmetic. | [Assistant integration](../../agent/visual7.py) |
| 6 | Local SmolVLM verified on a real table-cell detail with a labelled fallback on longer text. | [Reader](../../visual/vision.py) |
| 7 | Highlighted rows, full pages, related exclusions and PDF links inside Automatic chat. | [Browser checks](../../tests/visual7.cjs) |
| 8 | 40 provisional cases with a separate blank worksheet. Independent verification pending. | [Draft questions](../../eval/v7/questions.csv) |
| 9 | Page Recall@5 and strict cell scores recorded for two runs. | [Report](REPORT.md) |

## Verification

- 77 tests passed across the visual, chat, V6.1, V6.5, upload, OCR, mode, portable and reporting suites. The test command follows below. PyMuPDF and Starlette emitted dependency deprecation warnings.
- The V7 launcher was tested on loopback port 8170 with chat and review databases under `.runtime/v7`. Chrome checked the visual result, source link, highlighted image, mobile width, Automatic/Manual switching, navigation, reviewer pages, historical plots, notebooks and V6.5 room/ICU behaviour. The temporary server stopped. Python's resource tracker warned about a semaphore at process shutdown.
- No CO3 reviewer keys, sealed decisions or lead judgements were created or modified. The blank visual worksheet belongs to this development tree. The pilot results are provisional.
- V6.5 measured README checks, JavaScript syntax, shell syntax, V7 dependency checks and Git whitespace checks passed.

```bash
export POLICY_DB="$PWD/.runtime/v7/test3.sqlite" POLICY_REVIEW_DIR="$PWD/.runtime/v7/mock-reviews"
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B -m pytest -q tests/test_visual7.py tests/test_room_chat65.py tests/test_v65.py tests/test_v65_report.py tests/test_v61.py tests/test_modes.py tests/test_ocr.py tests/test_uploads.py tests/test_v62_ci.py tests/test_v64_report.py tests/test_portable.py
unset POLICY_DB POLICY_REVIEW_DIR
```

## Expansion and recovery

Run `bash ops/v7_build.sh status` and inspect the latest run in `.runtime/v7/expand.log`. Check `.runtime/v7/audit-full.json` for the final audit after the job finishes. If interrupted, restart with `nice -n 12 bash ops/v7_build.sh expand >>.runtime/v7/expand.log 2>&1`. Recovery skips completed layouts and verified vectors. The Criti Protect page 19 header issue was fixed and its entire edition was successfully retried. Do not rerun the pilot or OCR concurrently with expansion.
## 30 December checkpoint and 31 December resume

The [paused audit](checkpoint-audit.json) verified 5,822 page images, Docling layouts from 27 editions (666 pages), 195 ColPali entries, 2,605 grids and 74,109 stored cells. The build stopped with the writer lock released. The next run started with edition `4c6f68b190ee84`. No pilot vectors were discarded.

A conflict in the TableFormer origins on a scanned Cancer Guard annexure left a region unresolved. The [recovery step](../../visual/recover.py) identifies long ruled lines and assigns OCR words by their centres. It rereads taller cells separately. Only a complete sequence of serial numbers across all column pairs is accepted. Two page 19 annexures yielded 30 rows by 4 columns each. OCR text remains tentative, particularly punctuation. Every recovered cell includes its PDF box. The first run was resumed after automatic GPU approval became available again.
