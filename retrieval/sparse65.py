"""Optional comparison implementation for the existing edition-filtered RRF service."""
from retrieval.lexical import lexical_tokens


def lucene(tokens):
    import bm25s
    if bm25s.__version__ != '0.2.14':
        raise RuntimeError('Use bm25s==0.2.14 for the V6.5 experiment')
    engine = bm25s.BM25(method='lucene', k1=1.5, b=.75)
    engine.index(tokens, show_progress=False)
    return engine


def index(chunks):
    # BM25s accepts our own token lists. Its IDF differs from rank-bm25.
    return lucene([lexical_tokens(row['text']) for row in chunks])
