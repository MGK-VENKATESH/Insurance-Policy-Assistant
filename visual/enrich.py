"""Enrich sparse-page candidates with bounding boxes from local Tesseract."""
import pymupdf
from agent.ocr import DATA
from .store import connect,source,region,clean,numeric

def run():
    with connect(True) as db:
        for p,n in db.execute("SELECT policy,page FROM pages WHERE scan=1").fetchall():
            with db, pymupdf.open(source(p)) as doc:
                page=doc[n-1]
                ocr=page.get_textpage_ocr(full=True,language="eng",dpi=230,tessdata=str(DATA))
                blocks=page.get_text("blocks",textpage=ocr)
                db.execute("DELETE FROM regions WHERE policy=? AND page=? AND source='ocr'",(p,n))
                for j,b in enumerate(blocks):
                    if b[6]==0 and clean(b[4]):
                        region(db,p,n,"ocr",b[:4],clean(b[4]),"ocr",f"ocr:{j}")
                print(p,n,len(blocks))
        rows=db.execute("SELECT grid,r,c,value,header FROM cells").fetchall()
        db.executemany("UPDATE cells SET unit=?,amount=? WHERE grid=? AND r=? AND c=?",
                       [(*numeric(v,h),g,i,j) for g,i,j,v,h in rows])

if __name__=="__main__":
    run()
