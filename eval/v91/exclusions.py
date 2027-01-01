"""Only adjudicated evidence can establish the complete-mention metric."""
from collections import Counter


def measure(cases,predictions,adjudicated):
    result=Counter()
    for case in cases:
        uid=case["id"]
        r=predictions[uid]
        if not case["coverage"] and not r["coverage"]:
            continue
        result["coverage"]+=1
        if r["status"]!="answer":
            result[r["status"]]+=1
            if case["answerable"] and r["status"]=="abstain":
                result["draft_false_abstention"]+=1
            continue
        label=adjudicated.get(uid)
        if not label or label.get("approved") is not True:
            result["pending"]+=1
            continue
        ids=label["applicable"]
        if type(ids) is not list or any(not i.startswith(case["policy"]+":") for i in ids):
            raise ValueError("Wrong evidence scope")
        if not ids:
            result["empty"]+=1
            continue
        # A link alone does not establish that an exception was actually mentioned.
        cited={c["id"] for c in r["sentence_citations"] if
               c["text"]==r["message"][c["start"]:c["end"]]}
        result["evaluated"]+=1
        result["complete"]+=set(ids)<=cited.intersection(label["verified_mentions"])
    return dict(counts=dict(result),recall=result["complete"]/result["evaluated"]
                if result["evaluated"] and not result["pending"] else None)
