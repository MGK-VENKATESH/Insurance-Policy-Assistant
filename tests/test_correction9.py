"""V9 acceptance tests. Use public examples and disposable pairs only."""
import json
import pytest
from fastapi.testclient import TestClient
import app
from agent import graph9 as g, recovery9, verify9, observe82, monitor82
from eval.v82.probes import FLEX,LIC,ROOM
from eval.v81 import common
from eval.v9 import paired

WAIT="What waiting period and portability exception apply to pre-existing diseases?"
TERM="Quote the policy definition of hospitalisation, please."
MONTHS="After 7 months how many months remain for pre-existing disease waiting?"


def test_definition_and_calculation():
    r=g.run(TERM,FLEX)
    assert r["status"]=="answer" and r["sentence_citations"]
    assert recovery9.defines("hospitalisation",r["primary"][0]["text"])
    assert all(c["policy"]==FLEX for c in r["sentence_citations"])
    r=g.run(MONTHS,FLEX)
    assert r["status"]=="answer" and "48 − 7 = 41" in r["message"]
    assert r["correction"]["recovered"] and r["checks"][0]["searched"]
    assert not verify9.verify_calculation(dict(duration=48,elapsed=7,remaining=42,unit="months"),MONTHS,r["primary"])
    assert g.run(MONTHS.replace("7","77"),FLEX)["status"]=="abstain"
    assert g.run(MONTHS+" With an endorsement?",FLEX)["status"]=="abstain"


def test_conflict_and_rewrite():
    q="Not after 30 days of monthly payments on 11/12/2025, UIN 512N348V02?"
    assert recovery9.rewrite(q).startswith(q)
    assert recovery9.rewrite("a"*799)=="a"*799
    assert recovery9.conflict([{"text":f"Grace period of {n} days to maintain continuity"} for n in [15,30]])
    assert not recovery9.conflict([{"text":"Grace period of 15 days to maintain continuity"}])


def test_access_deadline_and_verification(monkeypatch):
    with pytest.raises(PermissionError):
        g.run(TERM,FLEX,allowed=[LIC])
    assert g.run("Will my claim be accepted?",LIC)["status"]=="refuse"
    assert g.run("Room rent limit please?",ROOM)["status"]=="clarify"
    monkeypatch.setitem(g.CONFIG,"deadline_ms",0)
    r=g.run(WAIT,FLEX)
    assert r["status"]=="abstain" and r["correction"]["stop"]=="deadline"
    monkeypatch.setitem(g.CONFIG,"deadline_ms",45000)
    monkeypatch.setattr(verify9,"valid",lambda *_:False)
    r=g.run(TERM,FLEX)
    assert r["status"]=="abstain" and r["correction"]["stop"]=="verification_failed"
    assert not r["primary"] and not r["sentence_citations"]


def test_multihop_and_single():
    answer=g.run(WAIT,FLEX)
    assert answer["status"]=="answer" and 1<answer["correction"]["hops"]<=3
    assert any(h["mode"]=="linked" and h["new_sources"] for h in answer["history"])
    assert all(c["searched"] for c in answer["checks"])
    assert g.run(TERM,FLEX,single=True)["correction"]["hops"]==1
    assert g.run(MONTHS,FLEX,single=True)["correction"]["stop"]=="budget"


def test_cyclic_and_blocked(monkeypatch):
    monkeypatch.setattr(g,"follow_up",lambda s,*args:(s["path"],s["mode"],s["query"]))
    assert g.run(TERM,FLEX)["correction"]["stop"]=="cycle"
    r=g.run("Is dental treatment covered and which exclusions apply here?",FLEX)
    assert r["status"]=="abstain" and r["correction"]["stop"]=="policy_guard"


def test_source_content_and_missing_audit():
    a=g.run(WAIT,FLEX)
    r=a["primary"][0]
    scope=g.t.Access(allowed={FLEX})
    assert verify9.valid(r,scope)
    for change in (dict(page=0),dict(policy=LIC),dict(text=r["text"]+" altered"),dict(id=LIC+":1:0")):
        assert not verify9.valid(dict(r,**change),scope)
    with pytest.raises(ValueError,match="Missing exclusion"):
        verify9.grounded(dict(scope=scope,request=None),dict(a,coverage=True,checks=[]))


def test_unsupported_generated_content(monkeypatch):
    def fake(q,p,refs,settings,trace):
        trace.update(evidence=[r["id"] for r in refs],verified=[
            dict(sentence="Pay 992311 rupees.",source=r["id"]) for r in refs])
        return "Pay 992311 rupees."
    monkeypatch.setattr(verify9.generation,"compose",fake)
    a=g.run("Which provision explains nomination in this edition?",LIC,settings={"generator":"qwen"})
    assert a["status"]=="insufficient" and a.get("source_fallback") and "992311" not in a["message"]


def test_observability_redaction_and_isolation(monkeypatch):
    monkeypatch.setenv("POLICY_OBS_DB","../outside.sqlite")
    with pytest.raises(ValueError):
        monitor82.path()
    trace=observe82.Trace("/ask")
    token=observe82.CURRENT.set(trace)
    try:
        trace.capture("grade",trace.start,dict(history=[dict(mode="private-marker",action="retry",
                      score=.3,grade="private-marker",reason="private-marker")]))
        trace.capture("finish",trace.start,dict(answer=g.run(MONTHS,FLEX)))
        row=trace.complete()
    finally:
        observe82.CURRENT.reset(token)
    assert "private-marker" not in json.dumps(row) and MONTHS not in json.dumps(row)
    assert row["turns"][-1]["recovered"] and row["turns"][-1]["verified_claims"]


def test_api_and_stream(tmp_path,monkeypatch):
    monkeypatch.setenv("POLICY_DB",str(tmp_path/"chat.sqlite"))
    monkeypatch.setenv("POLICY_CORRECTIVE","1")
    for schema in ("log(kind TEXT,payload TEXT)", "dialogue(id TEXT PRIMARY KEY,title TEXT,updated TEXT,body TEXT)",
                   "reactions(turn TEXT PRIMARY KEY,thread TEXT,reason TEXT,note TEXT)"):
        app.sql("CREATE TABLE "+schema)
    with TestClient(app.app) as client:
        body=dict(question=WAIT,policy=FLEX)
        result=client.post("/ask",json=body).json()
        chat=client.post("/api/converse",json=dict(**body,interactive=True))
        turn=json.loads(chat.text.splitlines()[-1])["result"]
        history=turn["context"]["agent"][0]["history"]
        assert history[-1]["stop"]==result["correction"]["stop"]=="sufficient"
        assert history[-1]["verified_claims"]==len(result["sentence_citations"])
        assert turn["runs"][0]["documents"][0]["response"]==result["message"]
        assert client.get("/api/correction").json()["available"]
        monkeypatch.setenv("POLICY_CORRECTIVE","0")
        assert "correction" not in client.post("/api/ask",json=body).json()


def test_seal():
    with pytest.raises(ValueError,match="sealed"):
        common.split("holdout")
    with pytest.raises(PermissionError):
        paired.prepare([],{})


def test_protocol():
    assert paired.mcnemar(0,0)==1 and paired.mcnemar(6,0)==.03125
    cases=[dict(id=str(i),question="Fixture",policy="fixture",type="fact",answerable=True,
                expected_behaviour="answer_with_citations") for i in range(6)]
    queue,key=paired.blind(cases,lambda c,a:dict(action="answer",message="Fixture"))
    assert len(queue)==18 and all("arm" not in item for item in queue)
    labels=[dict(ticket=k["ticket"],unsupported=k["arm"]=="single") for k in key]
    result=paired.score(key,labels[::-1])
    assert result["primary"]["significant_reduction"] and result["primary"]["fixed"]==6
    assert result["secondary"]["p_exact"]==1
    for invalid in (labels[:-1],labels+[labels[0]],labels[1:]+[dict(ticket="bad",unsupported=False)]):
        with pytest.raises(ValueError):
            paired.score(key,invalid)
    for change in (dict(id="unmatched"),dict(action="error")):
        with pytest.raises(ValueError):
            paired.score([dict(key[0],**change),*key[1:]],labels)
    with pytest.raises(ValueError):
        paired.blind(cases,lambda c,a:dict(action="abstain",message=""))
