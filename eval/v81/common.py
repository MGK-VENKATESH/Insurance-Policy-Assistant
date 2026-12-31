"""Private V8.1 runs are separate from all previous releases and review databases."""
import hashlib
import json
import os
from pathlib import Path

CONFIG = json.loads(Path("config/v81.json").read_text())
ROOT = Path(".runtime/v81") / CONFIG["snapshot"] / "release1"
DOC = Path("docs/v8.1")


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value, lines=False):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    content = ("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in value)
               if lines else json.dumps(value,indent=2,ensure_ascii=False)+"\n")
    tmp.write_text(content)
    tmp.replace(path)


def records(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def check():
    if Path("data/active").read_text().strip()!=CONFIG["snapshot"]:
        raise ValueError("Active edition snapshot changed. Create a new evaluation release.")
    if Path(".runtime").is_symlink() or not ROOT.resolve().is_relative_to(Path.cwd()):
        raise ValueError("Evaluation storage must be local to this checkout")


def manifest():
    check()
    m = read(ROOT/"manifest.json")
    if m["config"]!=CONFIG or m["inputs"]!={p:sha(p) for p in m["inputs"]}:
        raise ValueError("Evaluation inputs have changed. Freeze a new manifest.")
    return m


def split(name):
    if name not in ("evaluation","judge"):
        raise ValueError("Step 13 is sealed")
    m = manifest()
    path = ROOT/(name+".jsonl")
    if sha(path)!=m["sets"][name]:
        raise ValueError("Case set changed")
    return records(path)


def runtime_id():
    sources = ["agent/automatic8.py","agent/graph8.py","agent/tools8.py","agent/visual7.py",
               "agent/duration.py","visual/schedule8.py","visual/vision.py","retrieval/contract.py",
               "eval/v81/replay.py","eval/v81/worker.py","config/current.json","config/v8.json","config/v7.json","config/v81.json"]
    return digest([sha(ROOT/"manifest.json"),{p:sha(p) for p in sources}])
