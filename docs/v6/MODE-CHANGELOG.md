# V6 multi-mode changes

- Updated app.py, agent/conversations.py and requirements.txt. Preserved the original batch contract and added interactive mode validation, streaming and linked traces.
- Added agent/interactive.py, agent/comparison.py, agent/studio.py and retrieval/architectures.py for search, selection, measurement, reporting and graph traversal.
- Updated web/index.html, web/app.js and web/chat.js. Added web/modes.js, web/studio.js and web/studio.css. Replaced the mandatory dual workflow with three modes. Fixed stale navigation responses and kept archived results.
- Added tests/test_modes.py, tests/studio.cjs, eval/mode_smoke.py, eval/studio_replay.py and eval/mode_labs.py. The browser test requires an isolated server at port 8133. The smoke test creates a temporary SQLite workspace.
- Added notebooks/v6 and reports, measurements and screenshots in docs/v6. Updated README. No original lab, review decision, corpus document or historical measurement was overwritten.

## Reproduction

From the activated project environment run these one at a time. The replay regenerates the versioned result. The notebook runner skips existing editions unless --refresh is supplied. Lab 5 writes only LabV6Source and LabV6Topic nodes with LAB_V6_MENTION edges.

    python -m pytest -q
    python -m eval.studio_replay
    python -m eval.mode_smoke
    python -m eval.mode_labs
    POLICY_DB=multi-ui-test.sqlite python -m uvicorn app:app --host 127.0.0.1 --port 8133 --no-access-log

In another project terminal run node tests/studio.cjs. Stop the test server after the run. Keep the main workspace on 8130.
