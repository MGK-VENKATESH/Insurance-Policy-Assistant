"""Snapshot the original V7 text path without touching the dashboard database."""
import csv
import hashlib
import json
from pathlib import Path
from agent.assistant import ask
import live_corpus as live

ROOT = Path(".runtime/v8")
VISUAL = Path("eval/v7/questions.csv")
REGRESSION = Path("data/v62") / live.snap / "gold.jsonl"


def cases():
    visual = list(csv.DictReader(VISUAL.open()))
    regression = [json.loads(line) for line in REGRESSION.read_text().splitlines()]
    if (len(visual) != 40 or len(regression) != 30 or
            [r["id"] for r in regression] != [f"T13-{i:02}" for i in range(1, 31)] or
            any(r["snapshot"] != live.snap for r in regression)):
        raise ValueError("Unexpected case set or snapshot")
    return visual, regression


def manifest():
    return dict(snapshot=live.snap, inputs={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                          for p in (VISUAL, REGRESSION, Path("config/current.json"))},
                baseline="65d01a5", encoder="all-MiniLM-L6-v2", mode="hybrid", generator="quotes")


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    rows = []
    for group in cases():
        for case in group:
            out = ask(case["policy"], case["question"])
            rows.append(dict(id=case["id"], status=out["status"], ms=out["ms"],
                             answer=out["message"], evidence=out["primary"], scores=out["scores"]))
            print(case["id"], out["status"], flush=True)
    (ROOT / "baseline.json").write_text(json.dumps(dict(manifest=manifest(), rows=rows)))
    Path("docs/v7.1/manifest.json").write_text(json.dumps(manifest(), indent=2) + "\n")
