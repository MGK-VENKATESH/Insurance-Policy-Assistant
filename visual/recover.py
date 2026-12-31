"""Recover scanned, ruled lists when TableFormer returned conflicting cell origins."""
import json
import re
import numpy as np
import pymupdf as fitz

from agent.ocr import DATA
from .search import check_image
from .store import clean, connect, grid, source


def boundaries(gray, axis):
    # Only long strokes separate cells. Group adjacent pixels of a single line.
    pixels = np.flatnonzero((gray < 150).mean(axis=axis) > .64)
    groups = np.split(pixels, np.flatnonzero(np.diff(pixels)>1)+1)
    return [(int(g[0]),int(g[-1])) for g in groups if g.size]


def words(gray):
    # PyMuPDF's integrated Tesseract expects RGB for its OCR PDF path.
    mask=fitz.Pixmap(fitz.csGRAY,gray.shape[1],gray.shape[0],gray.tobytes(),False)
    rgb=fitz.Pixmap(fitz.csRGB,mask)
    rgb.set_dpi(288,288)
    with fitz.open(stream=rgb.pdfocr_tobytes(language="eng",tessdata=str(DATA)),filetype="pdf") as pdf:
        return pdf[0].get_text("words",sort=True)


def numbered_list(rows):
    # One or more pairs of number/description columns. Require a complete
    # sequence, including across a side-by-side column break. Never fill gaps.
    if len(rows)<3 or len(rows[0]) not in (2,4,6):
        return False
    ids=[]
    for col in range(0,len(rows[0]),2):
        if not re.fullmatch(r"(?:s|sl|sr)?no",re.sub("[^a-z]","",rows[0][col].lower())):
            return False
        if not rows[0][col+1] or rows[0][col+1]!=rows[0][1]:
            return False
        for row in rows[1:]:
            if not row[col].isdecimal() or not row[col+1]:
                return False
            ids.append(int(row[col]))
    return ids == list(range(ids[0],ids[0]+len(ids)))


def extract(page, box):
    rect=fitz.Rect(box)+(-5,-5,5,5)
    pix=page.get_pixmap(matrix=fitz.Matrix(4,4),clip=rect,alpha=False,colorspace=fitz.csGRAY)
    gray=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
    xs,ys=boundaries(gray,0),boundaries(gray,1)
    if len(xs) not in (3,5,7) or len(ys)<4 or any(
            v[0]-u[1]<18 for lines in (xs,ys) for u,v in zip(lines,lines[1:])):
        return None
    mask=gray.copy()
    for start,end in xs:
        mask[:,max(0,start-4):end+5]=255
    for start,end in ys:
        mask[max(0,start-4):end+5,:]=255
    mask[mask>150]=255
    text=words(mask)
    typical=np.median(np.diff([y[0] for y in ys]))
    rows,locations=[],[]
    for i,(top,bottom) in enumerate(zip(ys,ys[1:])):
        row=[]
        for j,(left,right) in enumerate(zip(xs,xs[1:])):
            # Map the OCR word centre in PDF points back to pixels at 4x.
            tokens=[w[4] for w in text if top[0]<(w[1]+w[3])*2<bottom[0]
                    and left[0]<(w[0]+w[2])*2<right[0]]
            if i and j%2==0:
                # A small border fragment can become a separate OCR token.
                tokens=[t for t in tokens if not re.fullmatch(r"[|_—–-]+",t)]
            bad_serial=i>0 and j%2==0 and not "".join(tokens).isdecimal()
            if bad_serial or (j%2 and (bottom[0]-top[1]>1.25*typical or not tokens)):
                crop=gray[top[1]+3:bottom[0]-3,left[1]+3:right[0]-3]
                tokens=[w[4] for w in words(np.pad(crop,40,constant_values=255))]
            row.append(clean(" ".join(tokens)))
            coords=((pix.x+left[1])/4,(pix.y+top[1])/4,
                    (pix.x+right[0])/4,(pix.y+bottom[0])/4)
            locations.append((i,j,coords,1,1))
        rows.append(row)
    return (rows,locations) if numbered_list(rows) else None


def run():
    with connect(True) as db:
        for item in db.execute("SELECT * FROM regions WHERE kind='unresolved_table'").fetchall():
            p,n=item["policy"],item["page"]
            check_image(db,p,n)
            with fitz.open(source(p)) as pdf:
                result=extract(pdf[n-1],json.loads(item["box"]))
            if not result:
                print("Needs inspection",item["id"])
                continue
            rows,locations=result
            body="\n".join(" | ".join(row) for row in rows)
            with db:
                updated=db.execute("""UPDATE regions SET source='ocr',kind='procedure_list',body=?
                    WHERE id=? AND kind='unresolved_table'""",(body,item["id"]))
                if updated.rowcount==1:
                    grid(db,item["id"],rows,[],locations,1)
                    print("Recovered",item["id"],len(rows),len(rows[0]))


if __name__=="__main__":
    run()
