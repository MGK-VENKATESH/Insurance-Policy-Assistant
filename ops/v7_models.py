"""Fetch pinned public model assets only. Keep data and inference on this Mac."""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

MODELS = {
    "colpali": ("vidore/colpali-v1.3-merged", "c24894ff88e82f6e11d92e89a62572d324969bbc"),
    "vision": ("HuggingFaceTB/SmolVLM-256M-Instruct", "d039ab0d4b9311b617e8ffec1d06c8464364aeb3"),
    "docling/ds4sd--docling-layout-heron": ("ds4sd/docling-layout-heron", "8f39ad3c0b4c58e9c2d2c84a38465abf757272d8"),
    "docling/ds4sd--docling-models": ("ds4sd/docling-models", "2199320848bb9a8a519d22e4b528185a4f9a6f64"),
}

def download(job):
    name, repo, revision, info = job
    path = info["rfilename"]
    dest = Path(".runtime/v7/models") / name / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    size = info["size"]
    sha = info.get("lfs", {}).get("sha256")
    def verified(f):
        if not f.is_file() or f.stat().st_size != size:
            return False
        if sha:
            with f.open("rb") as stream:
                return hashlib.file_digest(stream,"sha256").hexdigest() == sha
        return hashlib.sha1(f"blob {size}\0".encode()+f.read_bytes()).hexdigest() == info["blobId"]
    if verified(dest):
        return
    tmp = dest.with_name(dest.name + ".part")
    if size > 900_000_000 and (not tmp.exists() or tmp.stat().st_size < size):
        # Append only verified, ordered ranges. A partial prefix survives interruptions.
        unit = 24 * 1024**2
        def get_part(start):
            end = min(size, start + unit) - 1
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{path}"
            for retry in range(6):
                try:
                    with requests.get(url, headers={"Range":f"bytes={start}-{end}"}, timeout=(20,100),stream=True) as r:
                        if r.status_code == 206 and r.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):
                            content=r.content
                            if len(content)==end-start+1:
                                return content
                except requests.RequestException:
                    pass
                time.sleep(2**retry)
            raise RuntimeError(f"Could not read weight range starting at {start}")
        with ThreadPoolExecutor(max_workers=10) as pool, tmp.open("ab") as stream:
            while stream.tell()<size:
                start=stream.tell()
                for data in pool.map(get_part, range(start,min(size,start+unit*10),unit)):
                    stream.write(data)
                print(path,stream.tell(),flush=True)
        if verified(tmp):
            tmp.replace(dest)
            return
    for attempt in range(6):
        start = tmp.stat().st_size if tmp.exists() and tmp.stat().st_size < size else 0
        try:
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{path}"
            with requests.get(url, headers={"Range": f"bytes={start}-"} if start else {},
                              stream=True, timeout=(15, 90)) as response:
                response.raise_for_status()
                with tmp.open("ab" if start and response.status_code == 206 else "wb") as out:
                    for chunk in response.iter_content(1024*1024):
                        out.write(chunk)
            if verified(tmp):
                tmp.replace(dest)
                print("Verified", name, path, size, flush=True)
                return
        except requests.RequestException as exc:
            print("Retry", path, type(exc).__name__,flush=True)
        time.sleep(2**attempt)
    raise RuntimeError(f"Download or integrity check failed for {path}")

if __name__ == "__main__":
    jobs=[]
    for name,(repo,revision) in MODELS.items():
        res=requests.get(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true", timeout=30)
        res.raise_for_status()
        for f in res.json()["siblings"]:
            p=f["rfilename"]
            if "/" in p and not p.startswith("model_artifacts/tableformer/"):
                continue
            if p.endswith((".safetensors",".json",".txt",".jinja")):
                jobs.append((name,repo,revision,f))
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(download, sorted(jobs,key=lambda j:j[3]["size"])))
