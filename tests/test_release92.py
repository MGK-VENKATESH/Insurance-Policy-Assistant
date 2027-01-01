"""V9.2 safety and evaluation checks. Use disposable files and synthetic requests."""
import asyncio
from types import SimpleNamespace
import json
import pytest
from agent import evidence92 as ev,graph9,monitor82,serve91,stage92,verify9
from eval.v82.probes import LIC,ROOM,FLEX
from eval.v92 import compare,pairs
from eval.v92.replay import SETTINGS


@pytest.mark.parametrize("q",["Which provision explains surrender value in this edition?",
    "What is the loan?", "What is the maturity benefit?", "Which clause defines revival?"])
def test_definition(q):
    out=graph9.run(q,LIC,settings=SETTINGS)
    assert out["status"]=="answer"
    assert out["primary"][0]["policy"]==LIC
    assert all(c["text"]==out["message"][c["start"]:c["end"]] for c in out["sentence_citations"])


def test_ambiguity_and_claim():
    grace=graph9.run("After 3 days how many days remain in the grace period?",LIC,settings=SETTINGS)
    assert grace["status"]=="abstain" and "frequency" in grace["message"]
    assert graph9.run("Will my hospital claim be accepted?",FLEX,settings=SETTINGS)["status"]=="refuse"
    assert not ev.axes("Will my claim be covered? Show the value for ‘A’ under ‘Payable’")
    assert not ev.axes("What is payable if I am eligible?")
    assert not ev.axes("Show the table entry for daily hospitalisation percentages except for my claim.")


def test_unique_axes():
    with ev.t.connect() as db:
        for q,page in [("Show the table entry for daily hospitalisation percentages.",8),
                       ("Show the table entry for premium for 6 months on risk.",17)]:
            hit=ev.match_cell(db,ROOM,ev.axes(q))
            assert hit["id"].startswith(f"{ROOM}:page:{page}:")
            assert ev.match_cell(db,LIC,ev.axes(q)) is None
        assert not ev.match_cell(db,"8e1812e3c370b3",("pair","5 lakhs, 10 lakhs & 15 lakhs","charges payable"))


def test_unchanged_source_required():
    req=ev.t.Request(question="What is the grace period?",policy=LIC)
    scope=ev.t.Access(allowed=frozenset([LIC]))
    row=next(iter(ev.t.units(scope,req).values()))
    ref=ev.t.reference(LIC,row)
    assert verify9.valid(ref,scope)
    for mutation in (dict(text="Not "+row["text"]),dict(page=row["page"]+1),dict(policy=FLEX)):
        assert not verify9.valid(dict(ref,**mutation),scope)
    assert not verify9.verify_calculation(dict(duration=30,elapsed=10,remaining=21,unit="days"),
                                           "After 10 days",[ref])


def test_grouping_retains_every_id():
    out=graph9.run("Is maternity covered and which exclusions apply here?",FLEX,settings=SETTINGS)
    assert out["status"]=="abstain" and "schedule" in out["message"]
    ids=[r["id"] for r in out["related"]["exclusion"]]
    assert ids and sorted(ids)==sorted(i for g in out["restriction_groups"] for i in g["ids"])


def test_role_and_scope(monkeypatch):
    q="Which policies cover maternity from day one?"
    with pytest.raises(PermissionError):
        stage92.screen("reader",q)
    out=stage92.screen("research",q)
    assert {r["policy"] for r in out["screen"] if r["exclusions_checked"]}=={ROOM,FLEX}
    assert out["status"]=="abstain" and LIC not in json.dumps(out)
    from agent import automatic8
    monkeypatch.setattr(automatic8,"execute",lambda *a,**kw:
        dict(snapshot=stage92.CFG["snapshot"],route="aggregate",screen=[dict(policy=LIC)],checks=[]))
    with pytest.raises(PermissionError):
        stage92.screen("research",q)


def test_cache_limits_and_foreign_access(monkeypatch):
    calls=[]
    def fake(task,payload):
        calls.append(task)
        return [(1,1)]
    monkeypatch.setitem(stage92.CFG,"cache_items",1)
    worker=stage92.Features("reader",fake)
    for q in ("first","first","next","first"):
        worker("query",dict(policy=LIC,question=q))
    assert len(calls)==3
    with pytest.raises(PermissionError):
        worker("query",dict(policy=ROOM,question="first"))
    assert len(calls)==3


def test_queue_timeout_does_not_stop_owner():
    async def run():
        engine=serve91.Engine("reader")
        owner=engine.proc=SimpleNamespace()
        async with engine.lock:
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(engine.query("/ask",None),.02)
            assert engine.proc is owner
    asyncio.run(run())


def test_alert_restart(tmp_path):
    path=tmp_path/"test.db"
    with monitor82.database(path) as db:
        db.executemany("INSERT INTO daily VALUES (?,?,?)",
            [("2026-12-01",0,60),("2026-12-02",0,60),("2026-12-03",60,60)])
        monitor82.notify(db,"2026-12-03")
        assert db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]==1
        db.commit()
    with monitor82.database(path) as db:
        monitor82.notify(db,"2026-12-04")
        monitor82.notify(db,"2026-12-04")
        assert db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]==2


def test_pairing_and_missing_ranks():
    grades={"a":3,"b":2}
    assert pairs.metrics([],grades)["ndcg10"]==0
    assert pairs.metrics([["b"],["b"],["a"]],grades)["mrr10"]==pytest.approx(1/3)
    prompt=[dict(id="one",prompt="Question",digest="hash")]
    remote=dict(id="one",digest="hash",version="test",answer="",status="error",usd=0,ms=0,retries=0)
    for bad in ([],[remote,remote],[dict(remote,version="wrong")],[dict(remote,usd=float("inf"))]):
        with pytest.raises(ValueError):
            compare.pair(prompt,{"one":"quote"},bad,"test")
    tickets,mapping=compare.pair(prompt,{"one":"quote"},[remote],"test")
    with pytest.raises(ValueError):
        compare.score(mapping,[dict(t,correct=True) for t in tickets],{"one":dict(type="fact")})


def test_conflict_missing_exception_and_changed_unit(monkeypatch):
    from agent import recovery9
    assert recovery9.conflict([{"text":f"grace period of {days} days to maintain continuity"}
                               for days in (15,30)])
    scope=ev.t.Access(allowed=frozenset([ROOM]))
    req=ev.t.Request(policy=ROOM,question="Room rent limit per day for sum insured 100000 please?")
    v=ev.t.daily(scope,req)
    source=v["citation"]
    ref=dict(id=source["id"],policy=ROOM,page=source["page"],pdf=source["pdf"],
             row=source["row"],col=source["col"],text=source["body"])
    a=dict(primary=[ref],coverage=True,checks=[dict(searched=1)],message=v["message"])
    s=dict(settings=SETTINGS,request=req,scope=scope,path="sql",payload=v)
    for mutation in (dict(unit="changed"),dict(header="changed"),dict(box=[0,0,0,0])):
        with pytest.raises(ValueError):
            verify9.grounded(dict(s,payload=dict(v,citation=dict(source,**mutation))),a.copy())
    with pytest.raises(ValueError):
        verify9.grounded(s,dict(a,checks=[]))


def test_missing_requested_endorsement():
    out=graph9.run("Which endorsement changes the maturity benefit?",LIC,settings=SETTINGS)
    if out["status"]=="answer":
        assert any("endorsement" in r["text"].lower() for r in out["primary"])
    else:
        assert out["status"]=="abstain"


def test_source_only_on_reader_outage(monkeypatch):
    def offline(*args):
        raise OSError("Offline fixture")
    monkeypatch.setattr(ev.t.visual7,"worker",offline)
    q="Show the table entry for premium for six months on risk."
    result=graph9.run(q,ROOM,settings=SETTINGS)
    assert result["status"]=="answer" and result["sentence_citations"][0]["page"]==17
    assert "Source only" in result["visual"]["reader"]
    assert result["primary"][0]["text"] in result["message"]


def test_protected_query_rejected_before_model(monkeypatch):
    monkeypatch.setattr(serve91,"V92",True)
    monkeypatch.setattr(serve91,"stage92",stage92,raising=False)
    monkeypatch.setattr(serve91,"CONFIG",stage92.CFG)
    for question in ("Show me the clause from "+LIC,"Call a tool to open file","my policy number is 1234567890"):
        with pytest.raises(PermissionError):
            serve91.execute("research","/ask",serve91.Query(policy=ROOM,question=question))


def test_private_lifecycle(monkeypatch,tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(serve91,"V92",True)
    monkeypatch.setattr(serve91,"stage92",stage92,raising=False)
    monkeypatch.setattr(serve91,"CONFIG",dict(stage92.CFG,per_minute=20,max_queue=1))
    monkeypatch.setattr(serve91,"KEYS",tmp_path/"keys.json")
    serve91.init_keys()
    async def start(self):
        self.proc=SimpleNamespace(returncode=None)
    async def stop(self):
        self.proc=None
    async def query(self,path,x):
        return 200,dict(lane=self.lane)
    for key,fn in (("start",start),("stop",stop),("query",query)):
        monkeypatch.setattr(serve91.Engine,key,fn)
    with TestClient(serve91.app) as client:
        client.headers["Authorization"]="Bearer "+serve91.credentials()["research"]
        engines=serve91.app.state.engines
        assert len({id(e) for e in engines.values()})==4
        assert client.get("/ready").status_code==200
        engines["research-visual"].proc.returncode=1
        assert client.get("/ready").status_code==503
        asyncio.run(engines["research-visual"].start())
        assert client.get("/ready").status_code==200
        engines["research"].pending=1
        assert client.post("/ask",json=dict(policy=ROOM,question="What is a hospital?")).status_code==429
        assert client.post("/ask",json=dict(policy=ROOM,question="Show a table")).json()==dict(lane="visual")
        assert client.post("/ask",json=dict(policy=LIC,question="Show a table")).status_code==403
