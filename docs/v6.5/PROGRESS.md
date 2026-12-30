# PolicyLens V6.5 checkpoint

The working tree is based on 340293a. Keep data/active and the private review store intact. All experiments use local data and public model weights.

- The tagged baseline finished 30 cases. The replay directory under .runtime/v65/baseline/ contains resumable per-case records.
- The register check verified 274 PDF hashes and redetected the eleven disputed grids with the original lines_strict method. Unknown metadata remains open.
- The draft export is staged under .runtime/v65/4cf379a7671f/appendix/draft/. A second run confirmed identical output.
- Serial and batched Locust directories are .runtime/v65/load.uh3XDFQv and .runtime/v65/load.FDTjnu8P. All matched cache checks and uncached response digests passed.
- The room-rent pilot and Clause Explorer passed the isolated browser checks. Validation and draft results remain provisional.
- Reviewer A and B each have 30 sealed decisions. The Lead has 0. No human decisions were submitted by this release.
## Final local verification

- Ran the final development benchmark, the independent tagged comparison with ranx, the bm25s FastAPI trial and the scorecard consistency check. The release report records provisional quality and all latency misses.
- The separate distinct-edition test completed in .runtime/v65/load.pRVobsZo. The full BGE retest completed in .runtime/v65/load.CUdxhTKs. The [reproduction guide](REPRODUCE.md) lists the commands.
- The local test suite passed 135 cases with six dependency deprecation warnings. The 18 portable unittest checks, saved V5/V6 gates, shell and JavaScript syntax checks and git diff whitespace check passed. Hosted branch settings and the private 30-case release verdict remain unverified.
- The final Chrome run used a temporary, empty review store and performed no submissions. It covered all three role screens, the aggregate scorecard, mobile widths, ranking, missing input and two highlighted daily rates.
- The dashboard on port 8130 was switched from V6.4 to V6.5. Live health, schema equality, HTML routes, local hybrid and TinyBERT search, clarification, table calculations, previews and original PDF responses passed. The graph service was returned to its prior stopped state after integration testing.
- The checkpoint archive under .runtime/v65/PolicyLens-v6.5-checkpoint.zip contains the changed code, aggregate reports and roadmap relative to 340293a. It omits raw data, reviews, models, credentials, databases and runtime logs. No release or remote changes were made.
## Earlier assistant checkpoint before the dashboard was reunited

- The room and ICU lookup now runs inside Automatic chat. It checks the selected PDF, asks about ambiguous editions and amounts, and cites the source table in the conversation. The standalone page is retired. The calculation and image APIs still use the same verification code.
- This intermediate build split off the research views and hid the lab links. The single dashboard update below supersedes that layout.
- The regression suite passed 151 tests with six dependency deprecation warnings. All 18 portable checks, the recorded V5/V6 gates, scorecard checks, JavaScript syntax checks and shell checks passed. The local Chrome test used separate chat and review stores. It checked edition selection, two rates, both highlights, source links, an amount change, mobile width and a fresh conversation.
- The refreshed service on port 8130 passed read-only checks for the dashboard, starter question, API schema, preview, separate workspaces and retired routes. The optional Neo4j service was returned to its previous stopped state. No reviewer submissions or GitHub changes were made.
- The additional local archive `.runtime/v65/PolicyLens-v6.5-assistant-checkpoint.zip` includes the changed source and reports relative to 340293a. The earlier checkpoint is preserved.
## Single dashboard restored

- Restored the V6.5 overview, sidebar, architecture views, research results, lab sessions and notebook downloads at `/`. Existing `/research` bookmarks redirect there. The sidebar still links to the protected validation workflow at `/review`.
- Room rent and ICU lookup remain in the AI Assistant. The independent lookup page stays retired. The historical results and V6 notebook links now remain visible when switching lab tabs.
- Verified 20 focused tests, 18 portable tests, saved development checks and local Chrome checks. The isolated browser exercised both notebook sets, saved cases, plots, room-rent and ICU follow-ups, sources and mobile width. Live checks verified the sidebar, schema, tab switching and retired URL. No human decisions were submitted.
- Saved the combined changes in `.runtime/v65/PolicyLens-v6.5-unified-checkpoint.zip`. Both earlier checkpoints remain available.
