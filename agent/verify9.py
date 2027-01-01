"""Build citation records from verified evidence, never from model-generated links."""
import re
from agent import tools8 as t,generation


def valid(ref,scope):
    p=ref["policy"]
    uid=ref["id"]
    if (p not in scope.allowed or not uid.startswith(p+":") or t.unsafe(ref["text"]) or
        ref.get("pdf")!=f"/api/pdf/{p}#page={ref['page']}"):
        return False
    if ":page:" in uid:
        with t.connect() as db:
            r=t.visual7.locate(db,uid,ref.get("row") if ref.get("row") is not None else -1,
                               ref.get("col") if ref.get("col") is not None else -1)
        return r["policy"]==p and r["page"]==ref["page"] and r["body"]==ref["text"]
    r=t.contract.checked(p).get(uid)
    return bool(r and r["policy"]==p and r["page"]==ref["page"] and r["text"]==ref["text"])


def citation(ref,kind):
    return dict(kind=kind,**{k:ref[k] for k in ("id","policy","page","pdf","row","col") if k in ref})


def verify_calculation(calc,q,refs):
    total,elapsed,unit=calc["duration"],calc["elapsed"],calc["unit"]
    return (0<=elapsed<=total and total-elapsed==calc["remaining"] and
            t.duration.ELAPSED.findall(q.lower())==[(str(elapsed),unit)] and
            any(int(x)==total for x in re.findall(t.duration.RULES[unit][0],refs[0]["text"],re.I)))


def generated(answer,s):
    """The existing local model must pass its independent entailment and source checks."""
    refs=answer["primary"]
    trace={}
    try:
        text=generation.compose(s["q"],s["request"].policy,refs,s["settings"],trace)
        facts=trace.get("verified",[])
        ids=[r["id"] for r in refs]
        if (not text or not facts or trace.get("evidence")!=ids or
                set(ids)!={f["source"] for f in facts}):
            return False
        lines=[]
        for fact in facts:
            ref=refs[ids.index(fact["source"])]
            sentence=fact["sentence"].strip()
            if generation.check(generation.Fact(**fact),{ref["id"]:ref})!="candidate" or t.unsafe(sentence) or re.search(r"[\[\]]|https?://",sentence):
                return False
            lines.append(f"{sentence} [page {ref['page']}, {ids.index(ref['id'])+1}]")
        answer.update(generator="qwen",message=" ".join(lines))
        return [f["source"] for f in facts]
    except Exception:
        return False


def grounded(s,a):
    refs=a["primary"]
    if not refs or not all(valid(r,s["scope"]) for r in refs):
        raise ValueError("Unverified reference")
    if s["request"] and any(r["policy"]!=s["request"].policy for r in refs):
        raise ValueError("Mismatched edition")
    if a["coverage"] and (not a["checks"] or any(not c["searched"] for c in a["checks"])):
        raise ValueError("Missing exclusion check")
    release=s["settings"].get("_v91")
    records=[]
    if s["path"] in ("sql","visual"):
        r=refs[0]
        source=s["payload"]["citation"]
        if any(source.get(k)!=r.get(k) for k in ("id","page","row","col","policy")):
            raise ValueError("Changed visual coordinate")
        if s["settings"].get("_v92"):
            with t.connect() as db:
                hit=t.visual7.locate(db,r["id"],r.get("row") if r.get("row") is not None else -1,
                                    r.get("col") if r.get("col") is not None else -1)
                if any(hit.get(k)!=source.get(k) for k in ("box","body","header","unit","policy","page")):
                    raise ValueError("Changed region, header or unit")
                t.visual7.check_image(db,r["policy"],r["page"])
            if s["path"]=="visual" and not s["payload"].get("location_only"):
                message=s["payload"]["message"]
                if "“"+r["text"]+"”" not in message:
                    verified=t.daily(s["scope"],s["request"])
                    if verified["message"].partition(" See page")[0]!=message.partition(" See page")[0]:
                        raise ValueError("Unverified transcription")
        if s["path"]=="sql":
            # Recompute from the typed, read-only cell operation before display.
            verified=t.daily(s["scope"],s["request"])
            if (verified["message"]!=s["payload"]["message"] or any(
                    verified["citation"].get(k)!=source.get(k) for k in ("id","page","row","col","policy"))):
                raise ValueError("Unverified calculation")
        records.append(citation(r,s["path"]))
        a["message"]+=f" [page {r['page']}, 1]"
    else:
        if s["path"]=="duration":
            if not verify_calculation(s["payload"]["calculation"],s["q"],refs):
                raise ValueError("Calculation mismatch")
            calc=s["payload"]["calculation"]
            used,total,unit=calc["elapsed"],calc["duration"],calc["unit"]
            assumption=(f"{used} continuous months without a waiver or change" if s["mode"]=="duration_rule"
                        else f"{used} whole {unit} have elapsed without interruption")
            rule="this clause" if s["mode"]=="duration_rule" else "the quoted rule"
            a["message"]=(f"Assuming {assumption}, {total} − {used} = {total-used} {unit} "
                          f"remaining under {rule}. [page {refs[0]['page']}, 1]\n\n")
            records.append(citation(refs[0],"calculation"))
        else:
            a["message"]=""
        lines=[]
        for i,r in enumerate(refs,1):
            for sentence in re.split(r"(?<=[A-Za-z]{2}[.!?])\s+(?=[A-Z])",r["text"].strip()):
                if sentence:
                    lines.append(f'“{sentence}” [page {r["page"]}, {i}]')
                    records.append(citation(r,"quotation"))
        a["message"]+="\n\n".join(lines)
        if s["settings"].get("generator")=="qwen" and not a["coverage"] and s["path"]=="hybrid":
            accepted=generated(a,s)
            if accepted:
                records=[citation(next(r for r in refs if r["id"]==uid),"generated") for uid in accepted]
            else:
                a["generator"]="quotes"
                # A verified quotation is useful, but the requested explanation failed.
                a["status"]="insufficient"
                a["source_fallback"]=True
                a["message"]="I could verify only the original wording.\n\n"+a["message"]
    if a["coverage"]:
        ids={r["id"] for r in refs}
        # Only show topical restrictions as candidates. The full search remains in checks.
        related=[]
        keys=t.focus(s["q"])
        for r in a["related"]["exclusion"]:
            if r["id"] in ids or not keys.intersection(t.focus(r["text"])):
                continue
            if r["policy"]!=refs[0]["policy"] or not valid(r,s["scope"]):
                raise ValueError("Unverified exclusion")
            related.append(r)
            if release:
                ids.add(r["id"])
        if s["settings"].get("_v92"):
            # Keep exceptions alongside conditions without removing any candidate.
            from agent.evidence92 import EXCEPTION
            related.sort(key=lambda r:(not bool(EXCEPTION.search(r["text"])),r["page"]))
        if related:
            a["message"]+="\n\nRelated restrictions to check (applicability depends on the schedule)"
            for r in (related if release else related[:3]):
                a["message"]+=f'\n“{r["text"]}” [page {r["page"]}, {r["id"]}]'
                records.append(citation(r,"restriction"))
            if not release and len(related)>3:
                a["message"]+=f"\nReview {len(related)-3} more candidates under the exclusion check."
        if any(c.get("unresolved") for c in a["checks"]):
            a["message"]+="\nSome clause references remain unresolved."
        a["message"]+="\nCheck the schedule and exclusions. This wording cannot establish individual coverage."
    if release:
        # Offsets address the rendered answer, not PDF byte positions.
        sources={r["id"]:r for r in refs+a["related"]["exclusion"]}
        markers=list(re.finditer(r" \[page (\d+), ([^\]\n]+)\]",a["message"]))
        cursor=0
        for record,marker in zip(records,markers,strict=True):
            ref=sources[record["id"]]
            label=marker[2]
            if int(marker[1])!=ref["page"] or (label!=ref["id"] if record["kind"]=="restriction"
                    else not label.isdecimal() or not 1<=int(label)<=len(refs)
                    or refs[int(label)-1]["id"]!=ref["id"]):
                raise ValueError("Mismatched citation marker")
            fragment=a["message"][cursor:marker.start()]
            start=cursor+len(fragment)-len(fragment.lstrip())
            if record["kind"] in ("quotation","restriction"):
                start=a["message"].find("“",start,marker.start())
                if start<0 or a["message"][start+1:marker.start()-1] not in ref["text"]:
                    raise ValueError("Unmatched quotation")
            record.update(start=start,end=marker.start(),text=a["message"][start:marker.start()])
            cursor=marker.end()
    if a.get("visual"):
        a["visual"]["message"]=a["message"]
    return records
