"""T13 local-library retrieval. The contract never indexes personal uploads."""
import os
import secrets
import re
import threading
import weakref
import time
from collections import OrderedDict
from contextlib import nullcontext
from functools import lru_cache
from typing import Literal

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from agent import dialog as d
from agent.ocr import pdf_lock
from retrieval.clauses import rank
from retrieval.index import batch_enabled

research_header = APIKeyHeader(name="X-Research-Token", auto_error=False)


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    policy: str
    query: str = Field(min_length=2, max_length=800)
    k: int = Field(5, ge=1, le=50, description="Readers can request up to 20 hits.")
    role: Literal["reader", "researcher"] = "reader"
    version: str = ""
    language: str = ""
    effective_date: str = ""
    insurer_id: str = ""
    rerank: bool = False
    regions: bool = False


class SearchV6(Search):
    reranker: Literal["bge", "tiny"] = Field("bge", description="Only used with rerank=true. TinyBERT requires ops/v65_model.sh.")
    rerank_depth: int = Field(10, ge=2, le=10, description="Leading candidates per clause scored when rerank is enabled. Later candidates keep their order.")


class Hit(BaseModel):
    id: str
    text: str
    score: float
    page: int
    bbox: list[float] | None = Field(description="PDF points, unrotated top-left origin. Null when not requested or alignment failed.")
    acl: Literal["local-library"] = "local-library"
    tags: list[str]
    section: str
    section_path: list[str]
    clause: str


class Result(BaseModel):
    snapshot: str
    policy: str
    version: str | None
    language: str | None
    effective_date: str | None
    hits: list[Hit]
    restrictions: dict[str, list[str]]
    ms: float
    ranking_cache_hit: bool
    stages_ms: dict[str, float]


@lru_cache(maxsize=320 if os.getenv('POLICY_READY') == '1' else 32)
def checked(p):
    doc = d.live.load(p)
    return {u["id"]: u for u in doc["units"] if d.verify(p, u, doc["pages"])}


@lru_cache(maxsize=64)
def page_words(p, number):
    import pymupdf as m
    with pdf_lock, m.open(d.P[p]["file"]) as pdf:
        page = pdf[number - 1]
        return page.get_text(), page.get_text("words")


@lru_cache(maxsize=512)
def bbox(p, i):
    # Align the original character offsets to a single occurrence. A search for
    # identical wording elsewhere on the page could highlight the wrong clause.
    unit = checked(p)[i]
    raw, words = page_words(p, unit["page"])
    start, end = unit["offset"], unit["end"]
    if " ".join(raw[start:end].split()) != unit["text"]:
        return None
    # Some issuer PDFs use a BEL control character for list indentation.
    # PyMuPDF's word extractor drops it. Preserve the displayed source text.
    def visible(text):
        return "".join(text.replace("\x07", "").split())

    compact = visible(raw)
    if compact != "".join(w[4] for w in words):
        return None
    left = len(visible(raw[:start]))
    right = left + len(visible(unit["text"]))
    offset, spans = 0, []
    for word in words:
        next_offset = offset + len(word[4])
        if left <= offset and next_offset <= right:
            spans.append(word)
        offset = next_offset
        if offset >= right:
            break
    if not spans or "".join(w[4] for w in spans) != compact[left:right]:
        return None
    return [min(w[0] for w in spans), min(w[1] for w in spans),
            max(w[2] for w in spans), max(w[3] for w in spans)]


# A RAM-only cache holds verified candidate IDs and restriction IDs. Scope and
# access checks run on every call. A warm read need not queue behind a BGE miss.
_cache = OrderedDict()
_cache_lock = threading.Lock()
# Keep short CPU searches out of the shared generation/GPU queue. Serializing
# this small section avoids Python thread contention on concurrent short queries.
BATCH_ENABLED = os.getenv('POLICY_BATCH65') == '1'
_search_slots = threading.BoundedSemaphore(3 if BATCH_ENABLED else max(1, int(os.getenv('POLICY_SEARCH_SLOTS', '1'))))
# A lock lives only while at least one caller holds a reference. No hash
# collisions can make unrelated readers wait for a slow reranking pass.
_inflight = weakref.WeakValueDictionary()


def request_lock(key):
    with _cache_lock:
        return _inflight.setdefault(key, threading.Lock())


def cached(key):
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]


@lru_cache(maxsize=320 if os.getenv('POLICY_READY') == '1' else 32)
def restriction_index(policy):
    # Stable sorting used to re-tokenize every exclusion on every question.
    # Store only immutable, verified source IDs and document term sets.
    groups = {k: [] for k in ('exclusion','waiting','condition','limit')}
    for unit in checked(policy).values():
        selected = [k for k in groups if k in unit['tags']]
        if selected:
            text = unit['text']
            entry = (unit['id'], frozenset(d.tokens(text)),
                     not bool(re.search('excluded|not payable|months|shall',text,re.I)))
            for k in selected:
                groups[k].append(entry)
    return groups


def ordered_restrictions(policy, words):
    def order(row):
        return -len(words & row[1]), row[2]
    return {tag: [item[0] for item in sorted(rows,key=order)]
            for tag, rows in restriction_index(policy).items()}


def candidates(x, lock, stages):
    p, q = x.policy, x.query
    depth = max(x.k, 20)
    budget = getattr(x, 'rerank_depth', 10) if x.rerank else 0
    engine = getattr(x, 'reranker', 'bge') if budget else None
    key = (d.live.snap, p, q, budget, depth, engine)
    result = cached(key)
    if result is not None:
        return result, True
    before = time.perf_counter()
    # A library lookup uses frozen CPU vectors. It must not queue behind
    # generation, PDF uploads or GPU jobs. Only the BGE pass shares that lock.
    with request_lock(key):
        stages["queue"] = d.elapsed(before)
        result = cached(key)
        if result is not None:
            return result, True

        def fetch(part):
            start = time.perf_counter()
            with _search_slots:
                stages['queue'] += d.elapsed(start)
                start = time.perf_counter()
                token = batch_enabled.set(BATCH_ENABLED)
                try:
                    hits = d.retrieve(p, part, "hybrid", "structure", depth)
                finally:
                    batch_enabled.reset(token)
                stages["hybrid"] += d.elapsed(start)
            return hits

        def rerank(part, hits):
            start = time.perf_counter()
            with lock if lock is not None else nullcontext():
                stages["queue"] += d.elapsed(start)
                start = time.perf_counter()
                if engine == 'tiny':
                    from retrieval.tiny65 import rerank as rescore
                    try:
                        ordered = rescore(part, hits[:budget]) + hits[budget:]
                    except (OSError, ValueError, ImportError, RuntimeError) as exc:
                        raise HTTPException(503, 'TinyBERT unavailable. Check bash ops/v65_model.sh.') from exc
                else:
                    ordered = d.rerank(part, hits[:budget]) + hits[budget:]
                stages["rerank"] += d.elapsed(start)
            return ordered

        ranked = rank(p, q, fetch, rerank if x.rerank else None)
        start = time.perf_counter()
        facets = ordered_restrictions(p, d.keywords(q))
        stages["restrictions"] = d.elapsed(start)
        result = tuple(h["ids"][0] for h in ranked), facets
        with _cache_lock:
            _cache[key] = result
            if len(_cache) > 256:
                _cache.popitem(last=False)
        return result, False


def authorize(x, token):
    if x.role == "researcher":
        expected = os.getenv("POLICY_RESEARCH_TOKEN")
        if not token or not expected or not secrets.compare_digest(token.encode(), expected.encode()):
            raise HTTPException(403, "Research access requires a configured research token.")
    elif x.k > 20:
        raise HTTPException(403, "Reader access is limited to 20 hits.")


def retrieve(x, v6=False, *, token=None, lock=None):
    start = time.perf_counter()
    authorize(x, token)
    p = x.policy
    r = d.P.get(p)
    filters = ("insurer_id", "version", "language", "effective_date")
    if not r or any(getattr(x, k) and getattr(x, k) != r.get(k) for k in filters):
        raise HTTPException(404, "No library edition matched all filters.")
    names, codes = d.scope(x.query)
    if names - {r["insurer_id"]} or (codes and p not in codes) or d.bad.search(x.query):
        raise HTTPException(422, "Check the question and selected edition.")
    stages = dict(queue=0., hybrid=0., rerank=0., restrictions=0.)
    if v6:
        (ids, facets), hit = candidates(x, lock, stages)
    else:
        hit = False
        before = time.perf_counter()
        with lock if lock is not None else nullcontext():
            stages["queue"] = d.elapsed(before)
            before = time.perf_counter()
            ranked = d.retrieve(p, x.query, "hybrid", "structure", x.k)
            stages["hybrid"] = d.elapsed(before)
            if x.rerank:
                before = time.perf_counter()
                ranked = d.rerank(x.query, ranked[:max(x.k, 10)])
                stages["rerank"] = d.elapsed(before)
        ids = [h["ids"][0] for h in ranked]
        before = time.perf_counter()
        facets = d.restrictions(checked(p), d.keywords(x.query))
        stages["restrictions"] = d.elapsed(before)
    units = checked(p)
    hits = []
    for j, i in enumerate(ids[:x.k]):
        if i not in units:
            continue
        u = units[i]
        section = u.get("section") or ""
        clause = u.get("clause") or ""
        path = [p, f"Page {u['page']}"]
        if section:
            path.append(section)
        if clause:
            path.append(f"Clause {clause}")
        score = 1 / (1 + len(hits)) if v6 else ranked[j].get("rerank", ranked[j]["score"])
        hits.append(Hit(id=i, text=u["text"], score=score, page=u["page"], tags=u["tags"],
                        bbox=bbox(p, i) if x.regions else None, section=section,
                        section_path=path, clause=clause))
    return Result(snapshot=d.live.snap, policy=p, version=r.get("version"),
                  language=r.get("language"), effective_date=r.get("effective_date"),
                  hits=hits, restrictions=facets, ms=d.elapsed(start),
                  ranking_cache_hit=hit, stages_ms=stages)


def attach(app, lock):
    metadata = dict(
        response_model=Result,
        openapi_extra={"security": [{}]},
        responses={
            403: {"description": "Research token required for privileged depth or role."},
            404: {"description": "No local library edition matches all supplied filters."},
        },
    )

    @app.post("/api/v5/retrieve", **metadata)
    def search(x: Search, token: str | None = Security(research_header)):
        """Local read access. The researcher role requires X-Research-Token."""
        return retrieve(x, token=token, lock=lock)

    @app.post("/api/v6/retrieve", **metadata)
    def search_v6(x: SearchV6, token: str | None = Security(research_header)):
        """Reciprocal final rank. Only the researcher role requires X-Research-Token."""
        return retrieve(x, True, token=token, lock=lock)
