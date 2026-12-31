"""Measure release inputs without opening any held-out questions."""
import hashlib
import json
from pathlib import Path
import subprocess
from huggingface_hub import try_to_load_from_cache
from agent.observe82 import ROOT,CFG


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def model(folder):
    # Fingerprint the sorted weights without recording workstation paths.
    files=sorted(p for p in folder.rglob("*") if p.suffix in (".safetensors",".bin"))
    if not files:
        raise ValueError("Missing local model weights")
    return dict(count=len(files),sha256=hashlib.sha256(json.dumps(
        [(str(p.relative_to(folder)),digest(p)) for p in files]).encode()).hexdigest())


if __name__=="__main__":
    assert Path("data/active").read_text().strip()==CFG["snapshot"]
    paths=["config/"+k for k in ("current.json","tiny65.sha256","v7.json","v8.json","v81.json","v82.json")]
    paths+=["agent/"+k+".py" for k in ("generation","graph8","tools8","automatic8","visual7","observe82","monitor82")]
    paths+=["retrieval/index.py","retrieval/tiny65.py","eval/v82/probes.py","ops/v82/compose.yaml","ops/v82/export.py"]
    encoder=Path(try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2","config.json")).parent
    folders={"MiniLM":encoder,"TinyBERT":Path(".runtime/v65/tiny"),
             "ColPali":Path(".runtime/v7/models/metal-v13-q4"),"SmolVLM":Path(".runtime/v7/models/vision")}
    report=dict(config=CFG,base_commit=subprocess.check_output(["git","rev-parse",CFG["baseline"]],text=True).strip(),
                files={p:digest(Path(p)) for p in paths},models={k:model(v) for k,v in folders.items()},
                clock="perf_counter milliseconds, UTC wall timestamps",scope="Local retrieval and visual probes")
    ROOT.mkdir(parents=True,exist_ok=True)
    (ROOT/"manifest.json").write_text(json.dumps(report,indent=2)+"\n")
