"""Optional per-edition BM25 index derived from immutable structural chunks.

Only local library editions are prepared. No queries, predictions or labels are
stored. The legacy BM25 implementation remains the reference and fallback.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np
from rank_bm25 import BM25Okapi
from retrieval import lexical

ROOT = Path('.runtime/v64/postings')
# Changing the tokenizer, scoring implementation or storage format invalidates shards.
SCHEMA = hashlib.sha256(Path(lexical.__file__).read_bytes() + Path(__file__).read_bytes()).digest()


class Postings:
    def __init__(self, count, vocabulary, offsets, rows, weights):
        self.count = count
        self.terms = {word: i for i, word in enumerate(vocabulary)}
        self.offsets = offsets
        self.rows = rows
        self.weights = weights

    def get_scores(self, query):
        # Preserve duplicates and addition order including repeated numeric tokens.
        scores = np.zeros(self.count)
        for word in query:
            slot = self.terms.get(word)
            if slot is None:
                continue
            start, stop = self.offsets[slot:slot+2]
            scores[self.rows[start:stop]] += self.weights[start:stop]
        return scores


def compile_index(reference):
    # BM25Okapi already computed IDFs including its negative-IDF adjustment.
    # Compute each nonzero contribution once, in the same float64 order.
    inverted = {}
    for row, counts in enumerate(reference.doc_freqs):
        for word, count in counts.items():
            inverted.setdefault(word, []).append((row, count))
    offsets = np.cumsum([0] + [len(items) for items in inverted.values()])
    pairs = [pair for entries in inverted.values() for pair in entries]
    rows, freq = np.array(pairs, dtype=np.int32).T
    lengths = np.asarray(reference.doc_len)[rows]
    idfs = np.repeat([reference.idf[word] for word in inverted], np.diff(offsets))
    k, b = reference.k1, reference.b
    weights = idfs * (freq * (k + 1) / (freq + k * (1 - b + b * lengths / reference.avgdl)))
    return Postings(reference.corpus_size, list(inverted), offsets, rows, weights)


def signature(raw):
    return hashlib.sha256(SCHEMA + raw).digest()


def save(path, raw, table):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    stream = io.BytesIO()
    np.savez(stream, vocabulary=json.dumps(list(table.terms),ensure_ascii=False).encode(),
             offsets=table.offsets, rows=table.rows, weights=table.weights)
    data = stream.getvalue()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(signature(raw) + hashlib.sha256(data).digest() + data)
    os.replace(out.name, path)


def load(path, raw, count):
    try:
        archive = path.read_bytes()
        if archive[:32] != signature(raw):
            return None
        data = archive[64:]
        if archive[32:64] != hashlib.sha256(data).digest():
            return None
        with np.load(io.BytesIO(data),allow_pickle=False) as table:
            words = json.loads(table['vocabulary'].item())
            offsets, rows, weights = table['offsets'], table['rows'], table['weights']
        if (len(offsets)!=len(words)+1 or offsets[0]!=0 or offsets[-1]!=len(rows)
                or len(rows)!=len(weights) or rows.min()<0 or rows.max()>=count
                or not np.isfinite(weights).all()):
            return None
        return Postings(count, words, offsets, rows, weights)
    except (OSError, EOFError, KeyError, TypeError, IndexError, ValueError, zipfile.BadZipFile):
        return None


def reference(chunks):
    return BM25Okapi([lexical.lexical_tokens(row['text']) for row in chunks])


def prepare():
    import live_corpus as live
    from time import perf_counter
    start = perf_counter()
    total = size = probes = 0
    for policy in live.policies:
        path = ROOT / live.snap / (policy+'.bm25')
        raw = (live.root / (policy+'-structure.jsonl')).read_bytes()
        chunks = [json.loads(line) for line in raw.decode().split('\n') if line]
        if not chunks or any(c.get('snapshot')!=live.snap or c['ids'][0].split(':')[0]!=policy for c in chunks):
            raise ValueError('Edition mismatch '+policy)
        original = reference(chunks)
        table = load(path, raw, len(chunks))
        if table is None:
            save(path, raw, compile_index(original))
            table = load(path, raw, len(chunks))
        # Check the persisted scorer against the reference without any human labels.
        for row in (chunks[0],chunks[len(chunks)//2],chunks[-1]):
            terms = lexical.lexical_tokens(row['text'])[:32]
            if not np.array_equal(table.get_scores(terms),original.get_scores(terms)):
                raise ValueError('BM25 mismatch '+policy)
            probes += 1
        total += len(chunks)
        size += path.stat().st_size
    print(dict(snapshot=live.snap,editions=len(live.policies),chunks=total,
               exact_score_checks=probes,bytes=size,seconds=round(perf_counter()-start,3)))


if __name__ == '__main__':
    os.umask(0o077)
    prepare()
