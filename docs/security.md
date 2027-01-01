# Private V9.1 API

The [V9.1 study profile](v9.1/README.md) adds an independent authenticated process. The research dashboard below remains unauthenticated. Never route proxy traffic to port 8130. The study service accepts an explicit edition, validates its snapshot and issuer, checks the selected role before retrieval and validates returned citations again. Unknown routes, PDF downloads, uploads, admin tools, graph queries and history are disabled. The Docker gateway contains no credentials or mounted policies. The Mac worker still runs with the local account's filesystem permissions. It is not a hardened multi-tenant sandbox.

| Appendix A.5 check | Evidence and remaining risk |
| --- | --- |
| Cross-role and cached requests | [Gateway checks](v9.1/security.json) cover both directions after real warmups. No conversation state is accepted. |
| Injection and personal information | [Tests](../tests/test_release91.py) exercise forged tool outputs, invalid role fields and canaries. Rules are heuristic. Use public wording only. |
| Availability and model failure | The proxy limits bursts and 4 KiB bodies. Per-role histories of request times live for one minute. Timers cover individual tools and the 45-second end-to-end wait. The parent stops a late worker and its children. No external fallback. |
| Logs and secrets | Access logging is disabled in the launcher. No raw request persistence in the study service. Keys are owner-only. Stop the study process before rotating them. Keep archived test spools private. |
| Monitoring | The dashboard masks live trace fields and samples quality. Two adjacent low closed UTC days trigger the tested alert. Shared traces require separate review. |

The gateway allows 12 requests per second with a 20-request burst. The API permits 360 requests per role per rolling minute. Limit or stop traffic during unexpected retries, foreign-source output, missing source locations or a changed active release. No public endpoint, independent key broker or TLS termination is configured.

# Local research boundary

Bind the app to loopback. No authentication or tenant isolation. Do not expose the API on a LAN or put customer data in questions. Only public, pre-indexed PDFs belong here. Validate files before use. A SHA-256 digest detects changes, without asserting issuer identity.

The application selects by exact PDF ID. The PDF endpoint resolves a manifest path. Graph tools use parameters and allowlisted edge types. Ollama may select an existing quote index only. Text screening is heuristic. Arbitrary queries are replaced with a redaction marker before history storage. Local SQLite logs contain evidence and timing data without automatic expiry. Do not share the database or .runtime directory. The application does not verify clinical relevance, legal applicability, OCR fidelity, complete exclusions or plan schedules. No public release or paid API usage.
