"""Render a release once and attach exact, unrotated PDF evidence boxes."""
import json
import argparse
import sqlite3
import time
from contextlib import closing
from pathlib import Path
import pymupdf as fitz
from .store import (SNAP, POLICIES, PILOT, clean, classify, connect, digest,
                    grid, image_path, region, source)

def physical_cells(tab):
    xs=sorted({round(b[0],1) for b in tab.cells})
    ys=sorted({round(b[1],1) for b in tab.cells})
    for r,row in enumerate(tab.rows):
        for c,b in enumerate(row.cells):
            if b:
                yield (r,c,b,1+sum(b[1]+1<v<b[3]-1 for v in ys),1+sum(b[0]+1<v<b[2]-1 for v in xs))

def parse_page(db,old,p,page):
    n=page.number+1
    path=image_path(p,n)
    path.parent.mkdir(parents=True,exist_ok=True)
    # Coordinates stored in PDF points. The viewer applies page rotation once.
    tmp=path.with_suffix(".part")
    pix=page.get_pixmap(matrix=fitz.Matrix(1.55,1.55),alpha=False,colorspace=fitz.csRGB)
    tmp.write_bytes(pix.tobytes("jpeg",jpg_quality=86))
    tmp.replace(path)
    rect=page.rect*page.derotation_matrix
    elements=old.execute("SELECT id,kind,bbox,detail,body FROM elements WHERE policy=? AND page=?",(p,n)).fetchall()
    meta=next(json.loads(r[3]) for r in elements if r[1]=="page")
    db.execute("INSERT INTO pages VALUES(?,?,?,?,?,?,?,?,?)",
               (p,n,POLICIES[p]["sha256"],rect.width,rect.height,page.rotation,
                int(bool(meta["low_text"])),digest(path),"native"))
    seen=[]
    for rid,k,box,info,body in elements:
        info=json.loads(info)
        if k=="image" and (info.get("figure_candidate") or info.get("scan_candidate")):
            region(db,p,n,"scan" if info.get("scan_candidate") else "figure",json.loads(box),body,
                   "release",rid.split(":page:")[1].split(":",1)[1])
        if k=="table":
            seen.append((rid,json.loads(box),info))
    found=page.find_tables(strategy="lines_strict").tables if seen else []
    for rid,box,info in seen:
        rows=info["rows"]
        tab=next((t for t in found if max(abs(x-y) for x,y in zip(t.bbox,box))<1 and t.extract()==rows),None)
        body="\n".join(" | ".join(clean(x) for x in row) for row in rows)
        key=region(db,p,n,classify(body,True),box,body,"release",rid.split(":page:")[1].split(":",1)[1])
        # Refuse cell-level answers if the source cannot be reproduced exactly.
        locations=list(physical_cells(tab)) if tab else []
        headers=2 if len(rows)>2 and sum(bool(v) for v in rows[0])==1 and len(rows[0])>1 else 1
        grid(db,key,rows,info["adjacent"],locations,headers)
    for j,block in enumerate(page.get_text("blocks")):
        body=clean(block[4])
        if block[6]==0 and len(body)>3:
            region(db,p,n,classify(body),block[:4],body,"native",f"text:{j}")

def build(policies):
    base=Path(f"data/v62/{SNAP}/elements.sqlite").resolve()
    with closing(sqlite3.connect(base.as_uri()+"?mode=ro",uri=True)) as old,connect(True) as db:
        if old.execute("SELECT snapshot FROM release").fetchone()[0]!=SNAP:
            raise ValueError("Wrong release index")
        for p in policies:
            start=time.monotonic()
            with fitz.open(source(p)) as pdf:
                if len(pdf)!=POLICIES[p]["pages"]:
                    raise ValueError("Page count changed")
                for page in pdf:
                    n=page.number+1
                    prior=db.execute("SELECT image_sha,digest FROM pages WHERE policy=? AND page=?",(p,n)).fetchone()
                    if prior:
                        if prior[1]!=POLICIES[p]["sha256"] or digest(image_path(p,n))!=prior[0]:
                            raise ValueError(f"Changed image or PDF at {p} {n}. Build a new snapshot.")
                        continue
                    with db:
                        parse_page(db,old,p,page)
                print(p,len(pdf),round(time.monotonic()-start,2),flush=True)
        print("Total pages",db.execute("SELECT count(*) FROM pages").fetchone()[0])

if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--all",action="store_true")
    opts=args.parse_args()
    build(list(dict.fromkeys(PILOT+list(POLICIES))) if opts.all else PILOT)
