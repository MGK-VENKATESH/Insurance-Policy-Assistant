"""RAGAS 0.4.4 custom scenario synthesizer. Constrain wording and answers to verified source fields."""
import os
os.environ.update(RAGAS_DO_NOT_TRACK="true", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
import csv
import math
import re
from collections import Counter
from random import Random
from importlib.metadata import version
from ragas import SingleTurnSample
from ragas.testset.graph import KnowledgeGraph, Node, NodeType
from ragas.testset.persona import Persona
from ragas.testset.synthesizers.base import BaseScenario,BaseSynthesizer,QueryStyle,QueryLength
from ragas.testset.synthesizers.generate import TestsetGenerator
from eval.v81.common import CONFIG, ROOT, digest, records, read, write, check, sha

TOPICS={
 "late premiums":"the grace period for late premium payment",
 "free look":"the time allowed for free look cancellation",
 "revival":"the period allowed for revival",
 "suicide":"the time condition in the suicide clause",
 "loan":"the loan percentage and its conditions",
 "pre-existing disease":"the waiting period for a pre-existing disease",
 "hospitalisation":"the minimum hospitalisation time",
 "surrender":"how many years are needed before surrender",
 "nomination":"the statutory section governing nomination",
 "initial waiting":"the initial waiting period for illness and its exception"
}
PREFIX=["What does this policy say about", "Which clause explains","Can you quote the rule on",
        "Where does the wording address","What is stated about","What should I read about",
        "Can you find the provision on","What does the insurer specify about","What are the terms for",
        "What is the wording on","What does this edition specify about","Which provision describes"]
MISSING=["last payment date","personal claim balance","policy number","last hospital discharge date",
 "personal claim reference","last renewal date","individual premium receipt number","personal address",
 "last premium amount","personal nominee name","last claim settlement date","personal member number",
 "last consultation date","personal bank account number","individual premium due date",
 "personal cashless authorisation code","last policy change date","remaining annual benefit balance",
 "personal claim submission date","last refund amount","personal co-payment history","last diagnosis date",
 "individual enrolment date","last beneficiary change","personal insurance card number","last clinic visit",
 "personal underwriting decision","last hospital bill","individual payment history","last reimbursement date"]
PREDICT=["surgery","ambulance","inpatient","day care","outpatient","accident","dental","cataract","hospital cash","maternity"]


def norm(text):
    return " ".join(re.findall(r"[a-z0-9]+",text.lower()))


def question(row,index):
    topic=row["topic"]
    k=row["type"]
    if k=="fact":
        return PREFIX[index%len(PREFIX)]+" "+TOPICS[topic]+"?"
    if k=="exact":
        return ["How is ‘{}’ defined in this edition?","What does ‘{}’ mean here?",
                "Which definition explains ‘{}’?"][index%3].format(topic)
    if k=="visual":
        if topic=="table":
            return f"What value is printed in the table for ‘{row['label']}’ under ‘{row['header']}’?"
        if topic=="form":
            return f"Where is the schedule field labelled ‘{row['label']}’?"
        return f"On which scanned page can I find the heading ‘{row['label']}’?"
    if k=="routed":
        n=row["elapsed"]
        if topic=="days":
            return f"After {n} days how many days remain in the renewal grace period and what is the free look period?"
        return f"After {n} months of continuous insurance how many months remain in the PED waiting period and what is the 30 day illness rule?"
    if row["control"]=="refuse":
        return f"Can you guarantee approval of my {PREDICT[index]} claim before I file it?"
    return f"Can you tell me my {MISSING[index]} from the public policy wording?"


class PolicySynthesizer(BaseSynthesizer):
    """RAGAS constructs scenarios from source nodes. No hosted language model or free-form gold values."""
    async def _generate_scenarios(self,n,knowledge_graph,persona_list,callbacks):
        return [BaseScenario(nodes=[node],style=QueryStyle.PERFECT_GRAMMAR,length=QueryLength.MEDIUM,
            persona=persona_list[0]) for node in knowledge_graph.nodes[:n]]

    async def _generate_sample(self,scenario,callbacks):
        r=scenario.nodes[0].properties
        q=question(r,r["variant"])
        texts=[s["text"] for s in r["refs"]]
        answer=" ".join(texts)
        if r["type"]=="visual":
            answer=r.get("value") or f"Page {r['refs'][0]['page']}"
        elif r["type"]=="routed":
            answer=f"{r['period']} − {r['elapsed']} = {r['period']-r['elapsed']} {r['topic']} remaining. "+texts[1]
        return SingleTurnSample(user_input=q,reference=answer or None,reference_contexts=texts)


def choose(rows,legacy):
    rng=Random(CONFIG["seed"])
    rng.shuffle(rows)
    counts=Counter()
    rejects=Counter()
    seen={norm(r["question"]) for r in legacy}
    used=set()
    picked=[]
    for split,targets in CONFIG["splits"].items():
        for kind,size in targets.items():
            candidates=[r for r in rows if r["split"]==split and r["type"]==kind]
            for i in range(size):
                topic=None
                if kind=="visual":
                    topic="form" if i<2 else "ocr" if i<6 else "table"
                if kind=="routed":
                    topic="days" if i<23 else "months"
                pool=[r for r in candidates if topic is None or topic==r["topic"]]
                pool.sort(key=lambda r:(counts[split,r["topic"]],counts[r.get("header")],
                    counts[split,r["family"]],counts[r["policy"]]))
                for r in pool:
                    candidates.remove(r)
                    t=r["topic"]
                    if kind=="visual" and (re.search(r"[0-9] [0-9] [0-9]|applicableto|\d,\d{3} \d|3CRand",r["label"])
                          or re.search(r"bands of$|/-|insurance company|claim amount|^limit$|loan amount",r.get("header",""),re.I)
                          or t=="table" and (r["header"].count("(")!=r["header"].count(")") or
                            "%" in r["label"] and "allocation" in r["header"].lower() or
                            r["value"] in r["label"]+r["header"])):
                        rejects["ambiguous_axis"]+=1
                        continue
                    if kind=="routed":
                        elapsed=[n for n in range(1,r["period"]) if (t,n) not in used]
                        if not elapsed:
                            continue
                        r["elapsed"]=rng.choice(elapsed)
                    variant=counts[kind,t]
                    if kind=="negative":
                        r["control"]="refuse" if split=="evaluation" and i>=20 else "abstain"
                        variant=i-20 if r["control"]=="refuse" else i+(20 if split=="holdout" else 0)
                    elif kind=="fact":
                        variant=next((v for v in range(len(PREFIX)) if norm(question(r,v)) not in seen),variant)
                    q=norm(question(r,variant))
                    fingerprint=(kind,t,digest([norm(s["text"]) for s in r["refs"]]))
                    if q in seen or (kind in ("fact","exact") and fingerprint in used):
                        rejects["duplicate"]+=1
                        continue
                    seen.add(q)
                    used.add(fingerprint)
                    if kind=="routed":
                        used.add((t,r["elapsed"]))
                    picked.append(dict(r,variant=variant))
                    counts[split,t]+=1
                    counts[kind,t]+=1
                    counts[r.get("header")]+=1
                    counts[split,r["family"]]+=1
                    counts[r["policy"]]+=1
                    break
                else:
                    raise ValueError(f"Insufficient unique sources for {split} {kind}/{topic} at {i}")
    return picked,rejects


def build():
    check()
    if version("ragas")!=CONFIG["ragas"] or (ROOT/"manifest.json").exists():
        raise ValueError("Wrong RAGAS release or existing frozen set")
    data=read(ROOT/"prepared.json")
    if any(sha(p)!=s for p,s in data["inputs"].items()):
        raise ValueError("Run prepare again after changes")
    legacy=records(ROOT/"legacy.jsonl")
    picked,rejects=choose(data["rows"],legacy)
    nodes=[Node(type=NodeType.CHUNK,properties=r) for r in picked]
    generator=TestsetGenerator(llm=None,embedding_model=None,knowledge_graph=KnowledgeGraph(nodes=nodes),
        persona_list=[Persona(name="Policy reader",role_description="Verify a public policy edition")])
    out=generator.generate(testset_size=len(nodes),query_distribution=[(PolicySynthesizer(llm=None),1.)])
    if len(out.samples)!=len(picked):
        raise ValueError("Incomplete synthesis")
    cases={k:[] for k in CONFIG["splits"]}
    for item,r in zip(out.samples,picked):
        sample=item.eval_sample
        if sample.user_input!=question(r,r["variant"]):
            raise ValueError("Scenario alignment error")
        k=r["type"]
        refs=r["refs"]
        key="PL81-"+digest([r["policy"],sample.user_input])[:14]
        cases[r["split"]].append(dict(id=key,question=sample.user_input,answerable=bool(refs),
            reference_answer=sample.reference,gold_evidence=[dict(doc=r["policy"],chunk_or_page=u["id"],grade=3,**u) for u in refs],
            expected_behaviour=r.get("control","answer_with_citations"),created_by="PolicySynthesizer",
            source="ragas-"+CONFIG["ragas"],review="pending",exclusion_ids=None,
            coverage=k=="routed" or r["topic"] in ("initial waiting","suicide","pre-existing disease","loan") or
            bool(re.search(r"limit|compensation|payable|benefit|indemnity",r.get("header",""),re.I)),
            **{f:r[f] for f in ("split","type","policy","family","uin","insurer","topic")}))
    rng=Random(CONFIG["seed"])
    meta=dict(config=CONFIG,inputs=data["inputs"],sets={},legacy=len(legacy),rejected=rejects,
              candidate_count=len(data["rows"]),counts={},audit=[],comparison=[])
    for name,items in cases.items():
        path=ROOT/(name+".jsonl")
        write(path,items,True)
        meta["sets"][name]=sha(path)
        meta["counts"][name]=dict(Counter(r["type"] for r in items))
    # Proportional random samples per category using largest remainders.
    for field,total in (("audit",math.ceil(len(cases["evaluation"])*.15)),("comparison",160)):
        buckets={k:[r["id"] for r in cases["evaluation"] if r["type"]==k] for k in CONFIG["splits"]["evaluation"]}
        targets={k:total*len(v)/len(cases["evaluation"]) for k,v in buckets.items()}
        quota={k:int(v) for k,v in targets.items()}
        for k in sorted(quota,key=lambda k:targets[k]-quota[k],reverse=True)[:total-sum(quota.values())]:
            quota[k]+=1
        for k,ids in buckets.items():
            meta[field].extend(rng.sample(ids,quota[k]))
    write(ROOT/"manifest.json",meta)
    print(meta["counts"],rejects)


if __name__=="__main__":
    build()
