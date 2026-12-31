"""One atomic index entry per verified page. No question labels enter the index."""
import argparse
import json
import time
import numpy as np
from PIL import Image
from .store import PILOT, POLICIES, ROOT, MODELS, connect, digest, image_path, source

def index_root(backend):
    return ROOT / ("colpali-v13-" + backend)

def vector_path(backend,p,n):
    return index_root(backend)/p/f"{n}.npz"

class TorchEncoder:
    def __init__(self):
        import torch
        from colpali_engine.models import ColPali,ColPaliProcessor
        self.torch=torch
        self.device="cuda" if torch.cuda.is_available() else "cpu"
        path=str(MODELS/"colpali")
        self.proc=ColPaliProcessor.from_pretrained(path,local_files_only=True)
        self.model=ColPali.from_pretrained(path,local_files_only=True,
                  torch_dtype=torch.bfloat16 if self.device=="cuda" else torch.float32).to(self.device).eval()

    def encode(self,question=None,image=None):
        inp=self.proc.process_images([image]) if image is not None else self.proc.process_queries([question])
        with self.torch.inference_mode():
            return self.model(**inp.to(self.device),logits_to_keep=1)[0].float().cpu().numpy()

def encoder(backend,query_only=False):
    if backend=="metal":
        from .metal import Encoder
        return Encoder(query_only=query_only)
    if backend=="torch":
        return TorchEncoder()
    raise ValueError("Unknown encoder")

def load(path,sha):
    with np.load(path,allow_pickle=False) as entry:
        if str(entry["image_sha"])!=sha:
            raise ValueError("Stale page vector")
        v=entry["patches"]
        if v.shape!=(1031,128) or v.dtype!=np.int8:
            raise ValueError("Unexpected page dimensions")
        x=v.astype("float32")
        lengths=np.linalg.norm(x,axis=1,keepdims=True)
        if np.any(lengths==0):
            raise ValueError("Zero page vector")
        return x/lengths

def build(policies,backend):
    model=None
    with connect() as db:
        for p in policies:
            source(p)
            rows=db.execute("SELECT page,image_sha FROM pages WHERE policy=? ORDER BY page",(p,)).fetchall()
            if len(rows)!=POLICIES[p]["pages"]:
                raise ValueError(f"Missing page images for {p}")
            for n,sha in rows:
                if (ROOT.parent/"pause").exists():
                    raise SystemExit("Paused before the next page. Resume with bash ops/v7_build.sh expand")
                t=time.monotonic()
                path=vector_path(backend,p,n)
                if path.exists():
                    load(path,sha)
                    continue
                original=image_path(p,n)
                if digest(original)!=sha:
                    raise ValueError("Page image differs from catalog")
                if model is None:
                    model=encoder(backend)
                with Image.open(original) as img:
                    x=model.encode(image=img)
                if x.shape!=(1031,128) or not np.isfinite(x).all():
                    raise ValueError("Invalid ColPali output")
                # Per-token symmetric quantization. Cosine scoring restores unit norms.
                q=np.rint(127*x/np.maximum(np.max(np.abs(x),axis=1,keepdims=True),1e-9)).astype(np.int8)
                path.parent.mkdir(parents=True,exist_ok=True)
                tmp=path.with_suffix(".part.npz")
                np.savez(tmp,image_sha=sha,patches=q)
                cosine=(load(tmp,sha)*x).sum(axis=1).mean()
                if cosine<.995:
                    raise ValueError("Quantization error too high")
                tmp.replace(path)
                print(json.dumps(dict(policy=p,page=n,seconds=round(time.monotonic()-t,3),
                                      cosine=float(cosine),size=path.stat().st_size)),flush=True)

def rank(db,model,p,question,backend):
    # ColBERT late interaction. Sum each query token's best matching patch.
    query=model.encode(question=question)
    scores=[]
    for n,sha in db.execute("SELECT page,image_sha FROM pages WHERE policy=? ORDER BY page",(p,)):
        patches=load(vector_path(backend,p,n),sha)
        scores.append((n,float((query@patches.T).max(axis=1).sum())))
    if len(scores)!=POLICIES[p]["pages"]:
        raise ValueError("Incomplete edition")
    return sorted(scores,key=lambda pair:(-pair[1],pair[0]))[:5]

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--all",action="store_true")
    parser.add_argument("--policy",choices=list(POLICIES))
    parser.add_argument("--backend",choices=["metal","torch"],default="metal")
    a=parser.parse_args()
    build([a.policy] if a.policy else list(dict.fromkeys(PILOT+list(POLICIES))) if a.all else PILOT,a.backend)
