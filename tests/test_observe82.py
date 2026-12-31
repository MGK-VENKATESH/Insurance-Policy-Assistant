"""Trace contract, queue isolation and operational checks. No external services needed."""
import asyncio
import json
import time
from uuid import uuid4
import pytest
from agent import monitor82 as m,observe82 as obs
from eval.v82.alerts import exercise
from eval.v82.probes import cases
from ops.v82 import export


@pytest.fixture
def local(tmp_path,monkeypatch):
    db=tmp_path/"test.sqlite"
    monkeypatch.setattr(m,"path",lambda:db)
    return db


def test_alerts():
    assert exercise()["timeline"][5]["notifications"]==["firing"]
    assert list(m.transition([("2025-01-01",0,10),("2025-01-03",0,10)]))==[]


def test_zero_and_sampling(local,monkeypatch):
    assert m.overview("live")["metrics"]["p99"] is None
    row=obs.Trace("/ask").complete()
    row.update(trace_id="00000000"+row["trace_id"][8:],action="refuse")
    with m.database() as db:
        m.store(db,row)
        m.store(db,row)
    data=m.overview("live")
    assert data["metrics"]["n"]==1 and data["metrics"]["attempts"]==0
    assert data["metrics"]["samples"]=={"ineligible":1}
    monkeypatch.setitem(obs.CFG,"sample_by_route",{"other":0})
    row["trace_id"]=uuid4().hex
    with m.database() as db:
        m.store(db,row)
    assert row["sample"]=="skipped"


def test_distinct_daily(local):
    case=cases()[0]
    token=obs.PROBE.set(case)
    try:
        with m.database() as db:
            for status in ("answer","abstain"):
                r=obs.Trace("/ask").complete()
                r.update(action=status,turns=[dict(required=True,checked=True,verification="linked")])
                m.store(db,r)
            assert db.execute("SELECT good,n FROM daily").fetchone()==(0,1)
    finally:
        obs.PROBE.reset(token)
    assert m.overview("live")["metrics"]["n"]==0


@pytest.mark.parametrize("action",["answer","abstain","refuse","insufficient"])
def test_schema_and_redaction(action):
    secret=uuid4().hex
    trace=obs.Trace("/api/converse")
    token=obs.CURRENT.set(trace)
    try:
        obs.ranking("dense",[secret],[.5],time.perf_counter())
        trace.capture("retry_query",trace.start,dict(question=secret))
        trace.capture("finish",trace.start,dict(answer=dict(status=action,coverage=True,primary=[
            dict(id=secret+":1",policy=secret,page=1,text=secret,pdf=f"/api/pdf/{secret}#page=1")],
            checks=[],history=[{},{}],message=secret)))
        row=trace.complete()
    finally:
        obs.CURRENT.reset(token)
    assert row["schema"]==1 and row["turns"][0]["retries"]==1
    assert row["action"]==action and m.quality(row)=="failed"  # Missing exclusion search.
    assert set("trace_id user_role query rewritten_query route retriever_config_version candidates reranked grader_score action prompt_version model_id input_tokens output_tokens cost latency_ms_per_span answer citations verification_status".split())<=row.keys()
    row["sample"]="failed"
    batch=export.events(row)
    assert batch==export.events(row) and len(batch)==4
    assert secret not in json.dumps([row,batch])
    assert batch[0]["body"]["public"] is False


def test_export_retry_and_partial_ack(local):
    import requests
    row=obs.Trace("/ask").complete()
    with m.database() as db:
        m.store(db,row)
    class Client:
        mode="offline"
        def post(self,url,json,**kwargs):
            assert url.startswith("http://127.0.0.1:3082/") and not kwargs["allow_redirects"]
            if self.mode=="offline":
                raise requests.ConnectionError()
            accepted=[dict(id=r["id"]) for r in json["batch"]] if self.mode=="ok" else []
            class Response:
                status_code=207
                def json(self):
                    return dict(successes=accepted,errors=[])
            return Response()
    c=Client()
    for mode in ("offline","partial","ok"):
        c.mode=mode
        with m.database() as db:
            db.execute("UPDATE events SET retry_after=0")
        assert export.flush(c)==(int(mode=="ok"),1)
    assert export.flush(c)==(0,0)


@pytest.mark.parametrize("mode",["cancelled","error","refuse","disabled"])
def test_asgi(local,mode,monkeypatch):
    monkeypatch.setenv("POLICY_OBSERVE","0" if mode=="disabled" else "1")
    async def send(msg):
        pass
    async def handler(scope,receive,relay):
        if mode=="error":
            raise RuntimeError("private message")
        await relay(dict(type="http.response.start",status=200,headers=[]))
        obs.chat_result("refuse","refuse")
        await relay(dict(type="http.response.body",body=b"private answer",more_body=mode=="cancelled"))
    async def request():
        await obs.Observe(handler)(dict(type="http",method="POST",path="/api/converse"),None,send)
    if mode=="error":
        with pytest.raises(RuntimeError):
            asyncio.run(request())
    else:
        asyncio.run(request())
    m.work.join()
    data=m.overview("live")
    assert data["metrics"]["n"]==int(mode!="disabled")
    if mode!="disabled":
        assert data["recent"][0]["action"]==mode
        assert b"private" not in local.read_bytes()
    assert obs.CURRENT.get() is None


def test_scope(monkeypatch,tmp_path):
    monkeypatch.setenv("POLICY_OBS_DB",str(tmp_path/"outside.sqlite"))
    with pytest.raises(ValueError):
        m.path()

@pytest.mark.parametrize("question,route",[
    ("Across plans, which offer maternity without a waiting period?","aggregate"),
    ("Room rent per day?","clarify"),
])
def test_other_routes(question,route):
    from agent import graph8
    from eval.v82.probes import ROOM
    trace=obs.Trace("/ask")
    token=obs.CURRENT.set(trace)
    try:
        result=graph8.run(question,ROOM)
        row=trace.complete()
    finally:
        obs.CURRENT.reset(token)
    assert result["route"]==row["route"]==route and row["action"]==result["status"]
    assert len(row["turns"])==1 and not row["incomplete"]
    assert question not in json.dumps(row)
    if route=="aggregate":
        assert row["turns"][0]["checked"]


def test_generation_counters():
    trace=obs.Trace("/ask")
    token=obs.CURRENT.set(trace)
    try:
        for verifier in (False,True):
            obs.generation(time.perf_counter(),"qwen2.5:3b",dict(prompt_eval_count=5,eval_count=2),verifier)
        row=trace.complete()
    finally:
        obs.CURRENT.reset(token)
    assert [s["name"] for s in row["spans"]]==["generation","verification"]
    assert (row["input_tokens"],row["output_tokens"],row["image_tokens"])==(10,4,None)
