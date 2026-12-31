"""Read-only visual evidence for a single cleared edition in Automatic chat."""
from decimal import Decimal
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Response
from PIL import Image, ImageDraw
from agent import room65, room_chat
from visual.store import CATALOG, POLICIES, ROOT, SNAP, clean, connect, source
from visual.search import check_image, evidence, exclusions, box_valid, numbered_rates

router = APIRouter(prefix="/api/v7/visual")
CONFIG = json.loads(Path("config/v7.json").read_text())
BACKEND = os.getenv("POLICY_VISUAL_BACKEND", CONFIG["backend"])
if BACKEND not in ("metal", "torch"):
    raise ValueError("Unknown visual backend")
PYTHON = ROOT.parent/"venv/bin/python"
INDEX = ROOT/("colpali-v13-" + BACKEND)


def indexed(p):
    return all((INDEX/p/f"{n}.npz").is_file() for n in range(1, POLICIES[p]["pages"]+1))


@router.get("/status")
def status():
    ready = []
    parsed = images = unresolved = 0
    if CATALOG.exists():
        with connect() as db:
            unresolved = db.execute("SELECT count(*) FROM regions WHERE kind='unresolved_table'").fetchone()[0]
            for p, count, docling in db.execute(
                "SELECT policy,count(*),sum(parser='docling') FROM pages GROUP BY policy"):
                if p in POLICIES:
                    images += count
                    parsed += docling
                    if count == POLICIES[p]["pages"] and indexed(p):
                        ready.append(p)
    return dict(snapshot=SNAP, backend=BACKEND, pages=images, docling_pages=parsed,
                indexed=ready, indexed_pages=sum(POLICIES[p]["pages"] for p in ready),
                runtime=PYTHON.is_file(), unresolved_tables=unresolved)


def worker(module, payload):
    # User text stays off command lines and logs. Model files are always local.
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HOME=str(ROOT.parent.resolve()/"cache"), TOKENIZERS_PARALLELISM="false",
               OMP_NUM_THREADS="2", PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    result = subprocess.run([str(PYTHON), "-B", "-m", "visual."+module],
                            input=json.dumps(payload), capture_output=True, text=True,
                            env=env, check=True, timeout=120)
    return json.loads(result.stdout)


def locate(db, rid, row=-1, col=-1):
    rec = db.execute("""SELECT regions.*,width,height,rotation FROM regions
          JOIN pages USING(policy,page) WHERE id=?""", (rid,)).fetchone()
    if not rec or rec["policy"] not in POLICIES:
        raise ValueError("Unknown region")
    data = dict(rec, box=json.loads(rec["box"]))
    if (row,col) != (-1,-1):
        cell = db.execute("""SELECT value,box,original,header,unit,header_rows FROM cells JOIN grids
             ON grid=id WHERE grid=? AND r=? AND c=?""", (rid,row,col)).fetchone()
        original=json.loads(cell["original"]) if cell else []
        if not cell or row < 0 or col < 0 or clean(original[row][col]) != cell["value"]:
            raise ValueError("Cannot verify cell")
        # A continued schedule can start with a benefit and its rate. Do not
        # repeat that rate as a heading in the preview or the vision prompt.
        header=cell["header"]
        if cell["header_rows"]==1 and numbered_rates(original):
            header="Percentage" if col==len(original[0])-1 else "Item"
        data.update(row=row, col=col, body=cell["value"], box=json.loads(cell["box"]),
                    header=header, unit=cell["unit"])
    if not box_valid(data):
        raise ValueError("Invalid page coordinates")
    return data


def citation(db, hit):
    params = dict(region=hit["id"], row=hit.get("row",-1), col=hit.get("col",-1))
    data = locate(db, *params.values())
    if hit["box"] != data["box"] or hit["body"] != data["body"]:
        raise ValueError("Changed evidence")
    p,n = data["policy"],data["page"]
    check_image(db,p,n)
    data.update(pdf=f"/api/pdf/{p}#page={n}", preview="/api/v7/visual/page?"+urlencode(params))
    if "row" in hit:
        data["label"] = hit["label"]
        notes = hit["notes"]
        if isinstance(notes, dict):
            notes = [clean(i["text"]) for key in ("before","after") for i in notes.get(key,[]) if i.get("text")]
        data["notes"] = notes
    return data


@router.get("/page")
def preview(region: str, row: int=-1, col: int=-1, detail: bool=False):
    try:
        with connect() as db:
            d = locate(db,region,row,col)
            source(d["policy"])
            path = check_image(db,d["policy"],d["page"])
            with Image.open(path) as image:
                page = image.convert("RGB")
        # Catalog coordinates are unrotated PDF points. Rendered JPEGs include rotation.
        x,y,X,Y = d["box"]
        w,h = d["width"],d["height"]
        for _ in range(d["rotation"]//90):
            x,y,X,Y = h-Y,x,h-y,X
            w,h = h,w
        box = (x*page.width/w,y*page.height/h,X*page.width/w,Y*page.height/h)
        ImageDraw.Draw(page,"RGBA").rectangle(box,fill=(255,203,36,53),outline=(0,108,100,255),width=3)
        if detail:
            # Preserve the left-hand row label and some neighbouring lines.
            page=page.crop((0,max(0,int(box[1])-55),page.width,min(page.height,int(box[3])+55)))
        out = BytesIO()
        page.save(out,format="PNG")
        return Response(out.getvalue(), media_type="image/png", headers={"Cache-Control":"no-store"})
    except (OSError,sqlite3.Error,KeyError,TypeError,IndexError,ValueError) as exc:
        raise HTTPException(404,"That page or region cannot be verified in the active release.") from exc


def calculation(db, p, question, pages):
    # Reuse the reviewed grid parser and compare the SQL result in integer paise.
    # Never extrapolate percentages from an arbitrary grid or a different edition.
    q = question.lower()
    room,icu = bool(room_chat.ROOM.search(q)),bool(room_chat.ICU.search(q))
    if p != room65.POLICY or room == icu or room_chat.OTHER.search(q):
        return None
    value, invalid = room_chat.amount(question)
    if invalid or not value or value > 9999999999:
        return None
    if pages is not None and 8 not in [n for n,_ in pages]:
        return None
    benefit = "room" if room else "icu"
    item = room65.calculate(room65.Request(policy=p, benefit=benefit, sum_insured=value))
    record = db.execute("""SELECT original,notes,row_name,? * ? AS daily,? * ? AS cap
        FROM grids JOIN cells ON grid=id WHERE grid=? AND r=1 AND c=2""",
        (value,item["rate_pct"],value,item["overall_pct"],item["element"])).fetchone()
    if not record:
        raise ValueError("Missing grid")
    _,_,rate,cap = room65.parse(json.loads(record["original"]),benefit)
    if (rate,cap) != (item["rate_pct"],item["overall_pct"]) or any(
        Decimal(record[k])/100 != Decimal(item[v]) for k,v in (("daily","daily_inr"),("cap","overall_inr"))):
        raise ValueError("Rate mismatch")
    hit = locate(db,item["element"],1,2)
    hit.update(label=record["row_name"],notes=json.loads(record["notes"]))
    message = (f"{item['row']} · INR {item['daily_inr']} per day ({rate}% of INR {value}). "
               f"Row A shares a limit of INR {item['overall_inr']} ({cap}%).")
    return hit,message


def answer(p, question):
    if p not in POLICIES or not CATALOG.exists():
        return dict(status="insufficient",message="Visual evidence is unavailable for this edition. Check the original PDF.")
    try:
        source(p)
        with connect() as db:
            if db.execute("SELECT count(*) FROM pages WHERE policy=?",(p,)).fetchone()[0] != POLICIES[p]["pages"]:
                raise ValueError("Missing pages")
            return lookup(db,p,question)
    except (OSError,sqlite3.Error,HTTPException,ValueError,KeyError,IndexError,TypeError):
        return dict(status="failed",message="I could not verify this page against the local edition. Check the original PDF and rebuild its visual index.")


def lookup(db,p,question):
    pages = None
    method = "SQL and page text · ColPali index incomplete"
    if indexed(p):
        try:
            pages = worker("query",dict(policy=p,question=question,backend=BACKEND))
            if len(pages) != min(5,POLICIES[p]["pages"]) or len({n for n,_ in pages}) != len(pages):
                raise ValueError("Invalid ranking")
            for n,_ in pages:
                check_image(db,p,n)
            method = "ColPali v1.3 · " + BACKEND + " · page search"
        except (OSError,subprocess.SubprocessError,json.JSONDecodeError):
            method = "SQL and page text · ColPali unavailable"
    related = exclusions(db,p,question)
    result = dict(policy=p, method=method, pages=[n for n,_ in pages or []],
                  exclusions=related, reader="No visual readback")
    computed = calculation(db,p,question,pages)
    from visual.schedule8 import explicit_cell
    constrained, address = explicit_cell(db,p,question) if not computed else (False,None)
    if constrained:
        if not address:
            return dict(result,status="insufficient",message="I could not resolve one table for that plan, year and sum insured. Please check the schedule.")
        hit = locate(db,address["id"],address["row"],address["col"])
        hit.update(address)
        result["method"] += " · exact SQL axes"
    else:
        hit = computed[0] if computed else evidence(db,p,question,pages)
    # Do not present an unstructured OCR number as a verified table value.
    # An uncertain layout may include two tables with different options.
    if not computed and (not hit or "row" not in hit):
        likely_page = pages[0][0] if pages else None
        for n in dict.fromkeys([hit["page"] if hit else None, likely_page]):
            if not n:
                continue
            pending = db.execute("""SELECT id FROM regions WHERE policy=? AND page=?
                AND kind='unresolved_table' ORDER BY id""",(p,n)).fetchall()
            if pending and (not hit or n==hit["page"] or re.search(r"\b(?:factor|table|grid|column|row|percentage|rate)\b",question,re.I)):
                refs = [citation(db,locate(db,item[0])) for item in pending]
                result.update(citation=refs[0],other_regions=refs[1:], reader="Unverified table layout")
                return dict(result,status="insufficient",message=f"The table on page {n} needs a visual check. I can’t reliably align its columns. Check the highlighted region and column headings in the original PDF.")
    if not hit:
        return dict(result,status="insufficient",message="I couldn’t isolate a reliable answer. Specify the benefit, plan tier and sum insured, or check the original pages.")
    ref = citation(db,hit)
    result["citation"] = ref
    result["selection_score"] = hit.get("score")
    result["location_only"] = bool(hit.get("location_only"))
    # Rerank within the retrieved pages. The vision model receives the selected page
    # and parsed evidence. Its free text can never add an amount or change a unit.
    body = ref["body"]
    location = hit.get("location_only")
    context = " | ".join([ref["kind"],ref.get("label",""),ref.get("header","")])
    focus = None
    if not ref["rotation"] and not location:
        focus = [min(1.,v/d) for v,d in zip(ref["box"],[ref["width"],ref["height"]]*2)]
    if "row" not in ref:
        # Include nearby extracted context, withholding the target region.
        context += " | " + " ".join(r[0] for r in db.execute(
            "SELECT substr(body,1,140) FROM regions WHERE policy=? AND page=? AND id!=? "
            "AND body!=? AND source='native' ORDER BY id LIMIT 3",(p,ref["page"],ref["id"],body)))
    try:
        response = worker("vision",dict(paths=[str(check_image(db,p,ref["page"]))],
                      question=question,evidence=context,focus=focus))
        result["image_tokens"] = response.get("image_tokens")
        read = response["readback"]
        match = bool(body and clean(read).casefold()==clean(body).casefold())
        result["reader"] = ("SmolVLM · matching transcription" if match else
                            "Source only · SmolVLM did not confirm the transcription")
    except (OSError,subprocess.SubprocessError,KeyError,ValueError):
        result["reader"] = "Source only · SmolVLM unavailable"
    if re.search(r"\b(?:am i|can i claim|is .*covered|will .*pay|eligible|cover(?:s|ed)? (?:my|this)|claim approval)\b",question,re.I):
        return dict(result,status="insufficient",message="This page alone cannot establish coverage. Check the highlighted wording, applicable exclusions, endorsements and your schedule.")
    if location:
        message = "I found a possible image match. Check the highlighted area in the PDF before interpreting it."
    elif ref["source"] == "ocr":
        message = "The scan appears to read “"+body+"”. Check the image for OCR errors."
    elif computed:
        message = computed[1]
    elif "row" in ref:
        heading = ref['header'] if len(ref['header'])<=80 else 'the highlighted column'
        message = f"{ref['label']} · {heading} reads “{body}”."
    else:
        message = f"The wording reads “{body}”."
    if not location and not computed and "row" in ref and re.search(r"\b(?:except(?:ion)?|endorsement|subject to|unless|footnote)\b",question,re.I):
        message += " Read the full row and any notes on the page before applying an exception."
    message += f" See page {ref['page']}. Check conditions and exclusions before applying this wording."
    return dict(result,status="answer",message=message)
