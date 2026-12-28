# Chat with local insurance PDFs

An insurer can appear in the registry without a verified edition. The original matcher required “Aditya Birla Health”. A broader name and a misspelled group insurance query fell into an unrelated clarification. The updated router handles the broader name, explains the gap and remembers the unavailable insurer for follow-up questions. It never treats an employer's name as proof of a particular plan.

## Chat workflow

1. Open AI Assistant and choose **Attach PDF**. The file is saved and indexed immediately. Select only an unlocked, redacted file. Attach one PDF at a time.
2. Check the filename above the composer. Try “What are the waiting periods?” or ask about a specific benefit. Open a numbered page reference to see the original excerpt and PDF.
3. Use **Detach** to return to library search. Choose **My PDFs** to search a saved document in a different conversation. The verified research count stays unchanged.
4. **Remove** deletes the stored file and search index from the collection. Remove any saved chats separately if you want to delete past answers and quoted passages. Temporary chat mode still saves attached files.

## Implementation

POST /api/uploads accepts PDF bytes with a filename query parameter. SQLite stores original bytes, normalized pages, offsets, restriction tags and token lists in user_pdf. Identical bytes share a SHA-256 key. GET /api/uploads lists local documents and GET /api/uploads/{id} opens the original. DELETE requires explicit confirmation. The upload ID on POST /api/converse limits search to one PDF and excludes verified-library filters. Saved chats reopen the selected file if available.

PyMuPDF extracts page text. BM25 and keyword checks rank page intervals, with restriction checks for coverage questions. Local Ollama receives selected text only. The answer service checks source intervals and proposed claims, and can fall back to a labelled quotation or report insufficient evidence. No uploaded document becomes a verified insurer record. User files do not enter the frozen benchmarks, graph or insurer registry.

## Limits and evidence

Up to 20 MB, 400 pages and 2.5 million extracted characters. Local Tesseract OCR reads English image-only pages and scans with sparse text headers. Review the OCR page references, blank-page warnings and original PDF. Previously saved files are reindexed when reused. See the [OCR audit](../ocr/CO1-CO3.md). Flattened tables, unusual wording, non-English text, and clauses split across pages can reduce accuracy. Summaries use a limited selection of passages. Check the schedule and the full original wording.

This is a single-user, loopback application. The local database is unencrypted. Only use documents you have permission to store. The tests used a fictional three-page PDF in an isolated database. No personal PDF is bundled.

- [Browser run](browser.txt) verifies the original typo, repeated question, mobile upload, follow-up, expanded page source, reload, missing benefit and reuse in another chat.
- [API checks](targeted.txt) cover storage, duplicate bytes, deletion, invalid documents, foreign issuer, refusal and missing evidence.
- [Python suite](final.txt) covers the research and conversation regression tests.
