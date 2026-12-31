"""Snapshot-local visual material. Never open the lab or review database for writing."""
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SNAP = Path("data/active").read_text().strip()
ROOT = Path(".runtime/v7") / SNAP
MODELS = ROOT.parent / "models"
CATALOG = ROOT / "visual.sqlite"
POLICIES = {m["id"]: m for m in json.loads(Path(f"data/manifest-{SNAP}.json").read_text())}
PILOT = ["46915f85ad9db8","23c7acff75957f","06ce9d2853da81","189d691d73a98d","bb1896368b4b07","0cbb29a799a24e"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS pages(
 policy TEXT, page INTEGER, digest TEXT NOT NULL, width REAL, height REAL,
 rotation INTEGER, scan INTEGER, image_sha TEXT, parser TEXT, PRIMARY KEY(policy,page));
CREATE TABLE IF NOT EXISTS regions(
 id TEXT PRIMARY KEY,policy TEXT,page INTEGER,kind TEXT,box TEXT,body TEXT,source TEXT,
 FOREIGN KEY(policy,page) REFERENCES pages ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS find_regions ON regions(policy,page);
CREATE TABLE IF NOT EXISTS grids(
 id TEXT PRIMARY KEY REFERENCES regions ON DELETE CASCADE, header_rows INTEGER,
 original TEXT, notes TEXT, headers TEXT);
CREATE TABLE IF NOT EXISTS row_chunks(
 grid TEXT REFERENCES grids ON DELETE CASCADE,r INTEGER,body TEXT,PRIMARY KEY(grid,r));
CREATE TABLE IF NOT EXISTS cells(
 grid TEXT,r INTEGER,c INTEGER,row_name TEXT,header TEXT,value TEXT,
 unit TEXT,amount TEXT,box TEXT,rs INTEGER,cs INTEGER,PRIMARY KEY(grid,r,c),
 FOREIGN KEY(grid,r) REFERENCES row_chunks ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS named_cells ON cells(grid,header,row_name);
"""
@contextmanager
def connect(write=False):
    if write:
        ROOT.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(CATALOG if write else CATALOG.resolve().as_uri()+"?mode=ro",uri=not write,timeout=120)
    db.row_factory=sqlite3.Row
    db.execute("pragma foreign_keys=on")
    try:
        if write:
            db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def source(policy):
    row=POLICIES[policy]
    path=Path(row["file"])
    if digest(path)!=row["sha256"]:
        raise ValueError("PDF differs from the active manifest")
    return path

def image_path(p,n):
    if p not in POLICIES or not 1<=n<=POLICIES[p]["pages"]:
        raise ValueError("Unknown page")
    return ROOT / "images" / p / f"{n}.jpg"

def clean(value):
    return " ".join((value or "").split())

def classify(body, table=False):
    s=body.lower()
    if table and re.search(r"waiting\s+period|waiting time",s[:480]):
        return "waiting_period_table"
    if re.search(r"excl\d+|exclu(?:ded|sion)|not (?:payable|covered)|inadmissible",s[:240]):
        return "exclusion_list"
    if table:
        return "benefit_table" if re.search(r"benefit|insured|limit|charges|cover|reimburse|premium|hospital|payable|surgery|amount|instalment|surrender|discount",s[:360]) else "table"
    if re.search(r"\b(?:means|shall mean|refers to|defined as|definitions?|is defined)\b",s[:210]):
        return "definition"
    return "paragraph"

def numeric(value,header):
    # Never convert a conditional amount or combine two amounts in one cell.
    s=clean(value).lower().replace(",","")
    rupees=s.endswith("/-")
    if rupees:
        s=s[:-2].rstrip()
    daily=s.endswith(" per day")
    if daily:
        s=s[:-8]
    m=re.fullmatch(r"(?:rs\.?|₹|inr)?\s*(\d+(?:\.\d+)?)\s*(%|months?|days?|years?|lakhs?|crores?)?\.?",s)
    if not m:
        return None,None
    u=m[2]
    if not u:
        if rupees or re.match(r"rs|₹|inr",s) or re.search(r"\bRs\b|INR|₹",header,re.I):
            u="INR/day" if daily else "INR"
        elif "%" in header:
            u="%"
    return u,m[1]

def region(db,p,n,kind,box,body,provider,suffix):
    rid=f"{p}:page:{n}:{suffix}"
    db.execute("INSERT INTO regions VALUES(?,?,?,?,?,?,?)",
               (rid,p,n,kind,json.dumps(list(box)),body,provider))
    return rid

def grid(db,rid,rows,notes,locations,header_rows):
    # Keep original rows, including empty merged-cell slots. Store inherited labels
    # only within explicit header spans, never by filling missing benefit amounts.
    width=max(map(len,rows))
    heads=[[] for _ in range(width)]
    for r,c,box,rs,cs in locations:
        if r<header_rows and clean(rows[r][c]):
            for col in range(c,min(width,c+cs)):
                heads[col].append(clean(rows[r][c]))
    heads=[" / ".join(h) for h in heads]
    db.execute("INSERT INTO grids VALUES(?,?,?,?,?)",(rid,header_rows,json.dumps(rows),json.dumps(notes),json.dumps(heads)))
    for i,row in enumerate(rows):
        text=" | ".join(f"{heads[j] or j+1} = {clean(v)}" for j,v in enumerate(row) if clean(v))
        db.execute("INSERT INTO row_chunks VALUES(?,?,?)",(rid,i,text))
    for i,j,box,rs,cs in locations:
        value=clean(rows[i][j])
        if not value or not box:
            continue
        header=heads[j]
        unit,amount=numeric(value,header)
        label=" ".join(clean(v) for v in rows[i][:j] if clean(v))
        db.execute("INSERT INTO cells VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (rid,i,j,label,header,value,unit,amount,json.dumps(list(box)),rs,cs))
