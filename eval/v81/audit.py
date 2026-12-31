"""Validate public references and flag possible reuse without unsealing Step 13."""
import re
from collections import Counter
from eval.v81.common import ROOT, DOC, split, manifest, write, records, sha, CONFIG
from eval.v81.prepare import earlier
from visual.store import connect, POLICIES
from retrieval.contract import checked


def words(text):
    return re.findall(r"[a-z0-9]+",text.lower())


def overlap(cases,other):
    # Triage lexical near-duplicates. Different editions and numbers may legitimately
    # share phrasing, so preserve both IDs for audit instead of relabelling results.
    index=[(c,set(words(c["question"]))) for c in other]
    for c in cases:
        question=set(words(c["question"]))
        for candidate,tokens in index:
            similarity=len(question & tokens)/len(question | tokens)
            if similarity>=.8:
                yield dict(id=c["id"],other=candidate["id"],dataset=candidate.get("dataset","judge"),
                           similarity=similarity,same_policy=c["policy"]==candidate.get("policy"))


def reference(db,c,g):
    p=c["policy"]
    if g["doc"]!=p or g["grade"]!=3 or g["chunk_or_page"]!=g["id"]:
        return False
    if ":page:" not in g["id"]:
        u=checked(p).get(g["id"])
        return bool(u and u["text"]==g["text"] and u["page"]==g["page"])
    source=db.execute("SELECT body FROM regions WHERE id=? AND page=? AND policy=?",
                      (g["id"],g["page"],p)).fetchone()
    if not source:
        return False
    if "row" not in g:
        return source[0].strip()==g["text"]
    cell=db.execute("SELECT row_name,header,value FROM cells WHERE grid=? AND r=? AND c=?",
                    (g["id"],g["row"],g["col"])).fetchone()
    return bool(cell and cell["value"].strip()==c["reference_answer"]
                and " | ".join(s.strip() for s in cell)==g["text"])


def main():
    m=manifest()
    if sha(ROOT/"holdout.jsonl")!=m["sets"]["holdout"]:
        raise ValueError("Holdout checksum changed")
    legacy=records(ROOT/"legacy.jsonl")
    if legacy!=earlier():
        raise ValueError("Earlier question inventory changed")
    evaluation,judge=split("evaluation"),split("judge")
    pool=evaluation+judge
    ids={c["id"] for c in evaluation}
    families={c["family"] for c in evaluation}
    if (len(evaluation)<200 or len(judge)!=50 or len({c["id"] for c in pool})!=len(pool)
        or families & {c["family"] for c in judge}
        or sum(c["expected_behaviour"]=="abstain" for c in evaluation)<20
        or len(set(m["audit"]))!=33 or len(set(m["comparison"]))!=160
        or not set(m["audit"]+m["comparison"])<=ids):
        raise ValueError("Split or sampling rules violated")
    questions={tuple(words(c["question"])) for c in legacy}
    with connect() as db:
        for c in pool:
            key=tuple(words(c["question"]))
            if not key or key in questions or POLICIES[c["policy"]]["uin"]!=c["uin"]:
                raise ValueError("Duplicate or inconsistent edition "+c["id"])
            questions.add(key)
            if (c["answerable"]!=bool(c["gold_evidence"]) or
                c["answerable"]!=bool(c["reference_answer"]) or
                not all(reference(db,c,g) for g in c["gold_evidence"])):
                raise ValueError("Invalid evidence "+c["id"])
    flags=list(overlap(evaluation,judge))+list(overlap(pool,legacy))
    write(ROOT/"overlap.jsonl",flags,True)
    used={c.get("policy") for c in legacy}
    stats=dict(snapshot=CONFIG["snapshot"],sources=dict(Counter(c["dataset"] for c in legacy)),
        verified_references=sum(len(c["gold_evidence"]) for c in pool),
        prior_editions=len(used & {c["policy"] for c in evaluation}),
        near_pairs=len(flags),same_edition_pairs=sum(x["same_policy"] for x in flags),
        audit_by_type=dict(Counter(c["type"] for c in evaluation if c["id"] in m["audit"])),
        holdout_checksum=True,normalized_duplicates=0)
    write(DOC/"audit.json",stats)
    print(stats)


if __name__=="__main__":
    main()
