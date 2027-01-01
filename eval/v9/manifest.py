"""Pin the development candidate and compare local model weights without reading questions."""
from pathlib import Path
import subprocess
from huggingface_hub import try_to_load_from_cache
from agent.graph9 import CONFIG
from eval.v81 import common
from eval.v82.manifest import model
from eval.v9.development import run_id,DOC


def weights():
    config=try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2","config.json")
    folders={"MiniLM":Path(config).parent,"TinyBERT":Path(".runtime/v65/tiny"),
             "ColPali":Path(".runtime/v7/models/metal-v13-q4"),"SmolVLM":Path(".runtime/v7/models/vision")}
    return {k:model(folder) for k,folder in folders.items()}


def build():
    common.manifest()
    base=CONFIG["baseline"]
    reference=common.read("docs/v8.2/manifest.json")
    paths=set(reference["files"])
    paths.update(["agent/duration.py","agent/dialog.py","retrieval/contract.py","retrieval/clauses.py",
                  "app.py","config/v9.json","web/chat.js","web/studio.js","agent/graph9.py",
                  "agent/verify9.py","agent/recovery9.py","visual/schedule8.py","visual/vision.py",
                  "eval/v81/worker.py","eval/v81/report.py","eval/v8/report.py","eval/v82/http.py",
                  "docs/v9/PROTOCOL.md"])
    paths.update(map(str,Path("eval/v9").glob("*.py")))
    files={p:common.sha(p) for p in sorted(paths)}
    for name in ("agent/automatic8.py","agent/graph8.py","agent/tools8.py","agent/visual7.py","agent/generation.py"):
        if files[name]!=reference["files"][name]:
            raise ValueError("Baseline source drift")
    models=weights()
    if models!=reference["models"]:
        raise ValueError("Model weights differ from V8.2")
    tracked=subprocess.check_output(["git","ls-tree","-r",base,"--",*sorted(paths)],text=True)
    return dict(run=run_id(),config=CONFIG,files=files,models=models,
                baseline_blobs={line.split("\t",1)[1]:line.split()[2] for line in tracked.splitlines()},
                bootstrap=dict(seed=1308,resamples=10000),rubric="PROTOCOL.md",
                review="pending",prompt="Verbatim quotations. Generation prompts are pinned by agent/generation.py.")


if __name__=="__main__":
    output=DOC/"manifest.json"
    candidate=build()
    if output.exists() and common.read(output)!=candidate:
        raise ValueError("Frozen candidate differs. Version the next experiment separately.")
    common.write(output,candidate)
    print("Candidate",common.digest(candidate))
