"""Small isolated cases. No live model, gold submissions or writable review DB."""
import json
from pathlib import Path
import pytest
from eval.v81 import common, gates, review, report
from agent import studio


def test_holdout_is_closed():
    with pytest.raises(ValueError,match="sealed"):
        common.split("holdout")


def test_grades_duplicate_and_missing():
    assert report.ranking([],{"a":3})=={}
    m=report.ranking(["x","a","a"],{"a":3,"b":2})
    assert m["mrr10"]==m["recall3"]==m["recall10"]==.5
    assert 0<m["ndcg10"]<.5
    assert report.ranking(["a","b"],{"a":3,"b":2})["ndcg10"]==1


def test_abstention_no_answer_credit():
    row=report.diagnostic(dict(id="i",family="f",type="fact",topic="loan",coverage=False,
        answerable=True,gold_evidence=[dict(id="x",page=2,grade=3)]),
        dict(status="abstain",contexts=[dict(id="x",page=2)],ms=2),None,{},{"approved":False})
    assert row["values"]["false_abstention"]==1 and not row["values"]["all_sources"]
    assert "faithfulness" not in row["values"]


def test_confusion():
    x=gates.agreement([(True,True),(True,False),(False,False),(False,True)])
    assert x["kappa"]==0 and x["false_pass"]==.5 and x["human_failures"]==2
    assert gates.agreement([])["false_pass"] is None
    assert gates.agreement([(True,True)])["kappa"] is None
    with pytest.raises(ValueError):
        gates.agreement([("false",True)])


def test_intervals_and_strict_bound():
    data=[0,1,1,0]
    groups=["x","x","y","y"]
    m=report.interval(data,groups)
    assert m==report.interval(data,groups) and m["family_ci"]==[.5,.5]
    assert report.interval([],[]) is None
    assert report.decision(dict(ci=[.85,.9]),.85,True)=="fail"
    assert report.decision(dict(ci=[.851,.9]),.85,True)=="pass"
    assert report.decision(dict(ci=[.9,.9]),.85,False)=="pending"


def test_exclusion_sets():
    def examine(a,b,status="answer"):
        return report.exclusion(dict(policy="p"),dict(applicable=a,mentioned=b),status)
    assert examine(["p:a"],["p:a","p:z"])["extra"]==["p:z"]
    assert examine(["p:a","p:b"],["p:a"])["missing"]==["p:b"]
    assert not examine(["p:b"],["p:a"])["complete"]
    assert examine([],[])["review"]=="empty"
    assert not examine(["p:a"],["p:a"],"abstain")["complete"]
    assert report.exclusion({},None,"answer")==dict(review="missing")
    with pytest.raises(ValueError):
        examine(["other:1"],[])


def test_review_identity(tmp_path,monkeypatch):
    monkeypatch.setattr(review,"ROOT",tmp_path)
    rows=[dict(id="a",question="same",faithful=None,notes="")]
    review.form("judge",rows)
    review.form("judge",rows)
    path=tmp_path/"review"/"judge-reviewed.jsonl"
    common.write(path,rows,True)
    assert not review.labels("judge",["faithful"])
    common.write(path,[dict(rows[0],faithful=False)],True)
    assert not review.labels("judge",["faithful"])["a"]["faithful"]
    common.write(path,[dict(rows[0],question="different")],True)
    with pytest.raises(ValueError):
        review.labels("judge",["faithful"])


def test_cache_and_snapshot_guard(monkeypatch,tmp_path):
    monkeypatch.setattr(review,"ROOT",tmp_path)
    monkeypatch.setattr(review,"runtime_id",lambda:"run")
    common.write(tmp_path/"runs/run/evaluation/test.json",dict(run="old",case_hash="x",id="test"))
    with pytest.raises(ValueError,match="Mismatched"):
        review.prediction(dict(id="test",split="evaluation"))
    monkeypatch.setattr(studio,"artifact",lambda *_:dict(snapshot="old"))
    assert studio.report81()=={}


def test_gate_binds_approval_to_labels_and_model(monkeypatch,tmp_path):
    monkeypatch.setattr(gates,"ROOT",tmp_path)
    common.write(tmp_path/"judge-runtime.json",{})
    monkeypatch.setattr(gates,"fingerprint",lambda _: "one")
    monkeypatch.setattr(gates,"manifest",lambda:dict(audit=["audit1"]))
    monkeypatch.setattr(gates,"verify_forms",lambda:None)
    monkeypatch.setattr(gates,"calibration",lambda:[dict(id=str(i)) for i in range(50)])
    monkeypatch.setattr(gates,"get_score",lambda fp,mode,row:dict(faithfulness=int(row["id"])%2))
    labels={"judge":{str(i):dict(faithful=bool(i%2)) for i in range(40)},
            "audit":{"audit1":dict(approved=True)}}
    monkeypatch.setattr(gates,"labels",lambda name,_:labels[name])
    state=gates.gate()
    assert state["ready"] and not state["approved"]
    common.write(tmp_path/"review"/"approval.json",dict(approved=True,decision=state["decision"],rationale="fixture"))
    assert gates.gate()["approved"]
    labels["judge"]["0"]["faithful"]=True
    assert not gates.gate()["approved"]
    labels["judge"].pop("0")
    assert not gates.gate()["ready"]


def test_report_public_inputs():
    path=Path("docs/v8.1/summary.json")
    if not path.exists():
        pytest.skip("Private runs aren't required to use the app")
    data=json.loads(path.read_text())
    assert sum(v["n"] for v in data["groups"].values())==data["overall"]["n"]==220
    assert not any(key in path.read_text() for key in ('"question":','"response":','"notes":','PL81-'))
    if not data["judge"]["approved"]:
        assert set(data["targets"].values())=={"pending"}
        assert data["overall"]["metrics"]["faithfulness"] is None
