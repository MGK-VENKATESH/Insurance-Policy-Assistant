"""CI checks of tracked release evidence. No live corpus, credentials or model required."""
import hashlib
import json
import sys
from pathlib import Path

folder=Path("docs/v9.1")


def read(name):
    return json.loads((folder/(name+".json")).read_text())


def scorecard():
    d=read("development")
    audit=d["audit"]
    r=read("regression")["current"]
    p=read("probes")["metrics"]
    w=read("load")["warm"]
    return f"""## V9.1 measured results

| Open development check | Result |
| --- | --- |
| Draft regressions | {r['passed']}/{r['n']} |
| Expected actions | {round(d['open']['expected_action']['mean']*d['open']['n'])}/{d['open']['n']} |
| Citation locations | {audit['located']}/{audit['records']} |
| Restriction searches on flagged retrieval turns | {audit['searched']}/{audit['coverage']} |
| Operational probes | {p['probe_pass']}/{p['n']} |
| Fixed {d['fixed_n']} text cases, last attempt / retained NDCG@10 | {d['ndcg10']['final_ranking']:.4f} / {d['ndcg10']['ranking']:.4f} |
| Warm retrieval p99 | {w['retrieve']['p99_ms']} ms at {w['retrieve']['rps']} requests/s |
| Mixed assistant p99 | {w['mixed']['p99_ms']} ms at {w['mixed']['rps']} requests/s |

These are private, repeated-prompt measurements. Independent claim and exclusion judgments remain pending."""


def check():
    manifest=read("manifest")
    cfg=json.loads(Path("config/v91.json").read_text())
    assert cfg["public"] is False and manifest["snapshot"]==cfg["snapshot"]
    assert len(cfg["roles"])==2 and not set(cfg["roles"]["reader"]) & set(cfg["roles"]["research"])
    for name,digest in manifest["files"].items():
        path=Path(name)
        assert path.resolve().is_relative_to(Path.cwd()) and ".runtime" not in path.parts
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,name
    for name in ("regression","development","probes","repeat","comparison"):
        assert read(name)["run"]==manifest["run"],name
    assert read("regression")["current"]["n"]==30
    assert read("comparison")["n"]==160 and read("comparison")["external_clearance"] is False
    assert read("security")["denied"]==20 and read("security")["foreign_payloads"]==0
    assert read("development")["fixed_n"]==90
    path=Path("README.md")
    text=path.read_text()
    start,end="<!-- measured-v91 -->","<!-- end-measured-v91 -->"
    assert text.count(start)==text.count(end)==1
    rendered=text.split(start)[0]+start+"\n"+scorecard()+"\n"+end+text.split(end)[1]
    if sys.argv[1:]==["--update"]:
        path.write_text(rendered)
    else:
        assert text==rendered,"Regenerate V9.1 scorecard"
    print("V9.1 source and aggregate checks passed")


if __name__=="__main__":
    check()
