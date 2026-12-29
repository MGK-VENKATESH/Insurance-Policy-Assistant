"""Isolated API checks. Only the region integration check reads an original PDF."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from threading import Lock
from retrieval import contract as c


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    c.attach(app, Lock())
    fake = {"insurer_id": "lic", "version": "V02", "language": "English detected",
            "effective_date": None, "uin": None}
    monkeypatch.setitem(c.d.P, "testedition", fake)
    units = {}
    for j in range(50):
        uid = f"testedition:1:{j}"
        units[uid] = {"id": uid, "text": f"passage {j}", "page": 1, "tags": ["condition"],
                      "section": "Benefits", "clause": "3.2"}
    monkeypatch.setattr(c, "checked", lambda p: units)
    calls = []

    def fetch(p, q, method, mode, depth):
        calls.append(depth)
        return [{"ids": [uid], "text": u["text"], "score": 1.0} for uid, u in list(units.items())[:depth]]

    monkeypatch.setattr(c.d, "retrieve", fetch)
    monkeypatch.setattr(c, "_cache", c.OrderedDict())
    return TestClient(app), calls


@pytest.mark.parametrize("version", ["v5", "v6"])
def test_research_credentials_and_depth(api, monkeypatch, version):
    client, calls = api
    url = f"/api/{version}/retrieve"
    params = dict(policy="testedition", query="How do benefits work?", k=40)
    assert client.post(url, json=params).status_code == 403
    params["role"] = "researcher"
    monkeypatch.delenv("POLICY_RESEARCH_TOKEN", raising=False)
    assert client.post(url, json=params, headers={"X-Research-Token": "example"}).status_code == 403
    monkeypatch.setenv("POLICY_RESEARCH_TOKEN", "per-test-key")
    assert client.post(url, json=params).status_code == 403
    assert client.post(url, json=params, headers={"X-Research-Token": "incorrect"}).status_code == 403
    assert not calls
    result = client.post(url, json=params, headers={"X-Research-Token": "per-test-key"})
    assert len(result.json()["hits"]) == 40
    assert "per-test-key" not in result.text
    assert client.post(url, json=params).status_code == 403


def test_cached_results_recheck_scope_and_filters(api):
    client, calls = api
    url = "/api/v6/retrieve"
    params = dict(policy="testedition", query="How do benefits work?", k=3)
    data = client.post(url, json=params).json()
    assert data["hits"][0]["section_path"] == ["testedition", "Page 1", "Benefits", "Clause 3.2"]
    assert data["effective_date"] is None
    assert not data["ranking_cache_hit"]
    assert client.post(url, json={**params, "k": 10}).json()["ranking_cache_hit"]
    assert calls == [20]
    for mismatch in ({"language": "French"}, {"version": "V01"}, {"insurer_id": "star"},
                     {"effective_date": "2026-01-01"}, {"policy": "pdf-private"}):
        assert client.post(url, json={**params, **mismatch}).status_code == 404
    assert client.post(url, json={**params, "role": "researcher"}).status_code == 403
    assert calls == [20]


def test_repeated_words_use_actual_occurrence(monkeypatch):
    uid = "synthetic:1:6"
    unit = {"offset": 6, "end": 11, "text": "Limit", "page": 1}
    monkeypatch.setattr(c, "checked", lambda p: {uid: unit})
    words = [(1, 5, 8, 9, "Limit"), (2, 25, 9, 29, "Limit")]
    monkeypatch.setattr(c, "page_words", lambda p, n: ("Limit\nLimit", words))
    assert c.bbox("synthetic", uid) == [2, 25, 9, 29]
    c.bbox.cache_clear()
    monkeypatch.setattr(c, "page_words", lambda p, n: ("Limit\nOther", words))
    assert c.bbox("synthetic", uid) is None
    c.bbox.cache_clear()


def test_control_marker_in_wording():
    assert c.bbox("0cbb29a799a24e", "0cbb29a799a24e:2:241")


def test_optional_warming_uses_only_approved_editions(monkeypatch):
    monkeypatch.delenv("POLICY_WARM_EDITIONS", raising=False)
    from retrieval import warm62
    events = []
    monkeypatch.setattr(warm62, "encoder", lambda: events.append("encoder"))
    monkeypatch.setattr(warm62, "index", lambda p, *_: events.append(p))
    monkeypatch.setattr(warm62, "rules", lambda p: events.append("rules"))
    monkeypatch.setattr(warm62, "checked", lambda p: events.append("checked"))
    with pytest.raises(ValueError):
        warm62.warm("pdf-unknown")
    with pytest.raises(ValueError):
        warm62.warm(",".join(list(warm62.live.policies)[:25]))
    assert not events
    warm62.warm("0cbb29a799a24e,0cbb29a799a24e")
    assert events == ["encoder", "0cbb29a799a24e", "checked", "rules"]
