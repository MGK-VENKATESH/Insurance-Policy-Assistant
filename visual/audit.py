"""Check provenance and parsing coverage without updating the catalog."""
import argparse
import json
from collections import Counter
from .index import vector_path,load
from .store import POLICIES,SNAP,connect,source,image_path,digest,clean
from .search import box_valid


def report(backend, verify):
    counts=Counter()
    missing=[]
    with connect() as db:
        if verify and (db.execute("PRAGMA quick_check").fetchone()[0]!="ok" or
                       db.execute("PRAGMA foreign_key_check").fetchone()):
            raise ValueError("Visual database integrity check failed")
        for p,m in POLICIES.items():
            if verify:
                source(p)
            rows=db.execute("SELECT page,digest,image_sha,parser,scan FROM pages WHERE policy=?",(p,)).fetchall()
            if len(rows)!=m["pages"]:
                missing.append(p)
            complete=bool(rows) and len(rows)==m["pages"]
            for n,sha,img,parser,scan in rows:
                path=image_path(p,n)
                if verify and (sha!=m["sha256"] or digest(path)!=img):
                    raise ValueError(f"Page drift {p} {n}")
                counts["page_images"]+=int(path.is_file())
                counts["docling_pages"]+=int(parser=="docling")
                counts["sparse_candidates"]+=scan
                vec=vector_path(backend,p,n)
                if vec.exists():
                    if verify:
                        load(vec,img)
                    counts["indexed_pages"]+=1
                    counts["index_bytes"]+=vec.stat().st_size
                else:
                    complete=False
            counts["indexed_editions"]+=int(complete)
        counts["ocr_pages_with_text"]=db.execute("SELECT count(distinct policy||':'||page) FROM regions WHERE source='ocr'").fetchone()[0]
        sources={}
        for origin in ("release","docling","ocr"):
            kinds=dict(db.execute("SELECT kind,count(*) FROM regions WHERE source=? GROUP BY kind",(origin,)))
            tables=db.execute("SELECT count(*) FROM grids JOIN regions USING(id) WHERE source=?",(origin,)).fetchone()[0]
            rows=db.execute("SELECT count(*) FROM row_chunks JOIN regions ON grid=id WHERE source=?",(origin,)).fetchone()[0]
            cells=db.execute("""SELECT count(*),sum(unit IS NOT NULL),sum(rs>1 OR cs>1)
                   FROM cells JOIN regions ON grid=id WHERE source=?""",(origin,)).fetchone()
            sources[origin]=dict(kinds=kinds,tables=tables,rows=rows,cells=cells[0],with_units=cells[1],spanning=cells[2])
        if verify:
            counts["out_of_bounds_cells"]=0
            counts["cell_text_mismatches"]=0
            # Iterate one grid at a time to avoid materialising joined table JSON per cell.
            for grid,raw,w,h in db.execute("""SELECT id,original,width,height FROM grids JOIN regions
                           USING(id) JOIN pages USING(policy,page)"""):
                original=json.loads(raw)
                for r,c,val,box in db.execute("SELECT r,c,value,box FROM cells WHERE grid=?",(grid,)):
                    counts["out_of_bounds_cells"]+=int(not box_valid(dict(box=json.loads(box),width=w,height=h)))
                    counts["cell_text_mismatches"]+=int(clean(original[r][c])!=val)
        sources["native"]=dict(db.execute("SELECT kind,count(*) FROM regions WHERE source='native' GROUP BY kind"))
    return dict(snapshot=SNAP,backend=backend,verified=verify,editions=len(POLICIES),
                expected_pages=sum(m["pages"] for m in POLICIES.values()),missing_pages_for=missing,
                totals=dict(counts),sources=sources)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--backend",choices=["metal","torch"],default="metal")
    args=parser.parse_args()
    print(json.dumps(report(args.backend,args.verify),indent=2))
