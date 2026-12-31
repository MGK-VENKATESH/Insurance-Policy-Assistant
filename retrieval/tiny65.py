"""Small, explicitly selected local cross-encoder for the V6 search endpoint."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock

ROOT = Path('.runtime/v65/tiny')
_lock = Lock()


@lru_cache(maxsize=1)
def model():
    # Load only the exact model used in the benchmark. Never fetch at query time.
    for entry in Path('config/tiny65.sha256').read_text().splitlines():
        expected, name = entry.split()
        if sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError('TinyBERT checksum mismatch')
    from sentence_transformers import CrossEncoder
    return CrossEncoder(str(ROOT), max_length=192, device='cpu', local_files_only=True)


def rerank(query, hits):
    if not hits:
        return []
    import time
    from agent.observe82 import CURRENT,ranking
    start=time.perf_counter()
    pairs = [(query, h['text']) for h in hits]
    with _lock:
        values = model().predict(pairs, batch_size=10, show_progress_bar=False)
    # Preserve upstream order for equal scores. Never mutate cached candidates.
    result = sorted([dict(h, rerank=float(v)) for h, v in zip(hits, values, strict=True)],
                  key=lambda h: -h['rerank'])
    if CURRENT.get() is not None:
        ranking("tinybert",[h["ids"][0] for h in result],[h["rerank"] for h in result],start)
    return result
