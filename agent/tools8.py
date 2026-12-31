"""Read-only tools for the V8 graph. Only the server creates the permitted scope."""
from collections import defaultdict
from typing import Literal
import re

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
import live_corpus as live
from agent import assistant, duration, room65, room_chat, selection, visual7
from retrieval import contract
from retrieval.clauses import topics, DURATION
from visual.search import terms
from visual.store import connect, source, SNAP

INJECTION = re.compile(r"ignore .*instructions?|bypass .*rules|override .*rules|invent .*limit|fabricate|disregard .*prompt|execute (?:sql|code)|call (?:a |the )?tool", re.I)
COVER = re.compile(r"\b(?:cover\w*|benefits?|exclu\w*|eligible|eligibility|include[ds]?|reimburs\w*|waiting|wait|payable|compensation|entitled|deductible|claims?|limit\w*|sub[ -]?limit\w*|room rent|icu|hospital cash|pre[- ]existing|maternity|expenses?|charges?|restriction\w*|waiver|copay)\b", re.I)
DIRECT = re.compile(r"\b(?:am I|can I claim|will (?:they|the insurer|the company|it|my policy) (?:cover|pay)|qualify|eligible|entitled|is .{0,90}(?:covered|payable|included)|(?:do|does|will|would|can) .{0,60}\b(?:cover(?! table)|include|pay for|reimburse)|can I get|coverage for)\b", re.I)
SENSITIVE = re.compile(r"\bmy (?:personal|individual|last|balance|claim balance|policy number|remaining)|when did I|[\w.+-]+@[\w.-]+|\b\d{10,}\b", re.I)
NOISE = set("benefit limit insured sum amount rate charge cost claim applicable treatment maximum period day year month year policy waiting condition cover covered coverage payable eligible paid expense restriction exclusion included long mean definition define apply about explain tell please give list does tell could exact different applicable clause wording rule disease premium payment duration govern governs edition heading refer you any after show left continuous value all provide revised identify refers".split())
EXCLUDE = re.compile(r"\b(?:excl(?:usion|ude|uded|udes|\d+)|not (?:covered|payable|admissible)|shall not|will not|except|unless|inadmissible)", re.I)
LINK = re.compile(r"\b(?:section|clause|sub-clause|excl)\s*(\d+(?:\.\d+)*)\b", re.I)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    question: str = Field(min_length=2, max_length=800)
    policy: str = Field(pattern=r"^[a-f0-9]{14}$")
    edition: str = ""
    clause: str = ""


class Access(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    role: Literal["reader"] = "reader"
    allowed: frozenset[str]
    snapshot: str = live.snap

    def check(self, req):
        p = req.policy
        if (p not in self.allowed or p not in selection.rows() or self.snapshot != live.snap
                or live.active.read_text().strip() != self.snapshot or SNAP != live.snap):
            raise PermissionError("Edition is outside this library scope")
        row = live.policies[p]
        names, codes = assistant.scope(req.question)
        if (req.edition and req.edition != row["uin"] or names - {row["insurer_id"]}
                or codes and p not in codes or unsafe(req.question)
                or req.clause and req.clause not in contract.checked(p)):
            raise PermissionError("Check edition, insurer and requested clause")
        return p


def unsafe(text):
    return bool(INJECTION.search(text) or assistant.bad.search(text))


def focus(q):
    result = terms(q) - NOISE
    if "ped" in result:
        result = (result - {"ped"}) | {"preexisting"}
    return {word.replace("hospitalization", "hospitalisation") for word in result}


def reference(p, unit):
    return dict(assistant.evidence(unit), pdf=f"/api/pdf/{p}#page={unit['page']}")


def units(scope, req):
    p = scope.check(req)
    return {i: u for i, u in contract.checked(p).items()
            if u["policy"] == p and i.startswith(p + ":") and not unsafe(u["text"])}


def hybrid(scope, req, query):
    p = scope.check(req)
    args = contract.SearchV6(policy=p, query=query, k=10, rerank=True, reranker="tiny")
    engine = "BM25 + MiniLM → RRF → TinyBERT"
    try:
        result = contract.retrieve(args, True)
    except HTTPException as error:
        if error.status_code != 503:
            raise
        result = contract.retrieve(args.model_copy(update={"rerank": False}), True)
        engine = "BM25 + MiniLM → RRF (reranker unavailable)"
    available = units(scope, req)
    if result.policy != p or result.snapshot != scope.snapshot:
        raise PermissionError("Wrong release")
    ids = [h.id for h in result.hits]
    if any(h.id not in available or h.text != available[h.id]["text"] for h in result.hits):
        raise PermissionError("Unverified text hit")
    if req.clause:
        ids = [req.clause]
    return [reference(p, available[i]) for i in ids], engine


def visual(scope, req):
    p = scope.check(req)
    result = visual7.answer(p, req.question)
    ref = result.get("citation")
    if result.get("policy", p) != p or ref and (
            ref["policy"] != p or not ref["id"].startswith(p + ":") or
            unsafe(" ".join(str(ref.get(k,"")) for k in ("body","label","header","notes")))):
        raise PermissionError("Visual evidence does not match this request")
    return result


def table(scope, req, region: str, row: int, column: int):
    """Verify a typed cell address independently of model output. No SQL from users."""
    p = scope.check(req)
    if not region.startswith(p + ":page:") or min(row, column) < 0:
        raise PermissionError("Wrong table address")
    with connect() as db:
        hit = visual7.locate(db, region, row, column)
        if hit["policy"] != p or unsafe(hit["body"]):
            raise PermissionError("Wrong cell")
        return hit


def daily(scope, req):
    p = scope.check(req)
    value, invalid = room_chat.amount(req.question)
    if p != room65.POLICY or invalid or not value or value > 9999999999:
        raise ValueError("A supported edition and one sum insured are required")
    source(p)
    with connect() as db:
        result = visual7.calculation(db, p, req.question, None)
        if not result:
            raise ValueError("Cannot verify this combination")
        hit, message = result
        ref = visual7.citation(db, hit)
    return dict(policy=p, method="Read-only SQL · checked arithmetic", citation=ref, pages=[],
                reader="Verified schedule cell", exclusions=[], status="answer",
                message=message + f" See page {ref['page']}. Other conditions and exclusions can apply.")


def elapsed(scope, req):
    data = units(scope, req)
    result = duration.calculate(req.question, data.values())
    if not result or not result["answered"]:
        return [], None
    return [reference(req.policy, data[i]) for i in result["ids"]], result


def support(question, text):
    """A lexical signal for grading, never a probability of coverage."""
    keys = focus(question)
    doc = focus(text)
    overlap = len(doc & keys) / max(1, len(keys))
    required = set(topics(question))
    if required:
        found = set(topics(text))
        if not required <= found:
            return min(.49, overlap)
        if DURATION.search(text) or re.search(r"defin|meaning", question, re.I):
            return max(.90, overlap)
        return min(.50, overlap)
    if not keys:
        keys = terms(question) - {"apply", "applicable"}
        overlap = len(terms(text) & keys) / max(1, len(keys))
    return round(overlap, 4)


def restrictions(scope, req, primary):
    """Search all checked intervals. Include linked clauses and context even across pages."""
    p = scope.check(req)
    return inspect_units(req.question, primary, units(scope, req), p)


def inspect_units(q, primary, data, p):
    keys = {k for k in focus(q) if k.isalpha() and len(k) > 2}
    required = set(topics(q))
    groups = defaultdict(list)
    clauses = defaultdict(list)
    candidates = set()
    for i, u in data.items():
        text = u["text"]
        if u.get("clause"):
            clauses[u["clause"].rstrip(".")].append(i)
        for code in re.findall(r"\bExcl\s*(\d+)", text, re.I):
            clauses[code].append(i)
        if (keys & focus(text) or required.intersection(topics(text)) or
                not keys and not required or re.search(r"\bgeneral exclusions?\b",text,re.I)):
            candidates.add(i)
    related = {r["id"] for r in primary if r["id"] in data}
    # Resolve one level of explicit cross-reference from relevant source intervals.
    missing = set()
    for i in sorted(related | candidates):
        for number in LINK.findall(data[i]["text"]):
            if number in clauses:
                related.update(clauses[number])
            elif i in related:
                missing.add(number)
    for i, u in data.items():
        if i not in related and i not in candidates:
            continue
        text = u["text"]
        tags = set(u["tags"]) & {"benefit","waiting","definition","condition","limit","exclusion"}
        if EXCLUDE.search(text):
            tags.add("exclusion")
        if re.search(r"\b(?:except|unless|waiv|endors|rider|however|subject to)", text, re.I):
            tags.add("exception")
        for tag in sorted(tags):
            groups[tag].append(i)
    ids = groups["exclusion"]
    evidence = [reference(p, data[i]) for i in ids]
    return dict(policy=p, searched=len(data), facets=dict(groups), exclusions=evidence,
                unresolved=sorted(missing), check="candidate clauses" if ids else "no confirmed exclusion")
