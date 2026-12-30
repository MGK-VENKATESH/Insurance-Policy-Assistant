"""Optional prepared server, with a verified CPU reranker loaded before readiness."""
from retrieval.ready64 import app, peak_mib
from retrieval.tiny65 import rerank

rerank('Initialize', [{'text': 'Local cross encoder.'}])
app.state.tiny_prepared = True
print('TinyBERT ready, peak MiB', peak_mib(), flush=True)
