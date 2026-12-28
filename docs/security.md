# Local research boundary

Bind the app to loopback. No authentication or tenant isolation. Do not expose the API on a LAN or put customer data in questions. Only public, pre-indexed PDFs belong here. Validate files before use. A SHA-256 digest detects changes, without asserting issuer identity.

The application selects by exact PDF ID. The PDF endpoint resolves a manifest path. Graph tools use parameters and allowlisted edge types. Ollama may select an existing quote index only. Text screening is heuristic. Arbitrary queries are replaced with a redaction marker before history storage. Local SQLite logs contain evidence and timing data without automatic expiry. Do not share the database or .runtime directory. The application does not verify clinical relevance, legal applicability, OCR fidelity, complete exclusions or plan schedules. No public release or paid API usage.
