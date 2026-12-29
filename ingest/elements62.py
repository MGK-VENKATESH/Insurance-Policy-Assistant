"""Standalone local search over pages, intact table grids and displayed images.

The active retrieval index, saved questions and reviewer labels are never written.
Coordinates use PyMuPDF's unrotated PDF page space in points, one-based pages.
"""
import argparse
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from ingest.provenance62 import read_manifest, require, sha

SCHEMA = """
CREATE TABLE release(snapshot TEXT PRIMARY KEY, edition_count INTEGER, unit_count INTEGER);
CREATE TABLE editions(policy TEXT PRIMARY KEY, issuer TEXT, source TEXT, sha256 TEXT, language TEXT,
                      uin TEXT, version TEXT, effective_date TEXT, file TEXT, table_count INTEGER);
CREATE TABLE spans(id TEXT PRIMARY KEY, policy TEXT REFERENCES editions, page INTEGER,
                   start INTEGER, end INTEGER, section TEXT, clause TEXT, table_number INTEGER, row_number INTEGER);
CREATE INDEX span_page ON spans(policy,page);
CREATE TABLE elements(id TEXT UNIQUE, policy TEXT REFERENCES editions, page INTEGER,
                      kind TEXT, bbox TEXT, location TEXT, section TEXT, clause TEXT,
                      basis TEXT, body TEXT, detail TEXT);
CREATE INDEX element_page ON elements(policy,page,kind);
CREATE VIRTUAL TABLE lookup USING fts5(body,section,content='elements',content_rowid='rowid');
"""


def nearby(blocks, box):
    """Preserve candidate adjacent notes verbatim. Do not infer applicability."""
    before, after = [], []
    for block in blocks:
        x0, y0, x1, y1, text = block[:5]
        if block[6] != 0 or not text.strip() or x1 <= box[0] or x0 >= box[2]:
            continue
        note = dict(box=list(block[:4]), text=text)
        if y1 <= box[1] + 2 and box[1] - y1 <= 120:
            before.append(note)
        if y0 >= box[3] - 2 and y0 - box[3] <= 120:
            after.append(note)
    return dict(before=sorted(before, key=lambda b: b["box"][1])[-2:],
                after=sorted(after, key=lambda b: b["box"][1])[:2])


def image_records(page, sparse):
    """Record actual displayed boxes, including logos. Suppress repeats as figure signals."""
    import pymupdf

    rect = page.rect * page.derotation_matrix
    images = page.get_image_info()
    areas = [(pymupdf.Rect(img["bbox"]) & rect).get_area() / rect.get_area() for img in images]
    if not sparse and any(0.05 <= area < 0.65 for area in areas):
        images = page.get_image_info(hashes=True)
    for image, area in zip(images, areas, strict=True):
        visible = pymupdf.Rect(image["bbox"]) & rect
        if visible.is_empty:
            continue
        yield dict(box=list(visible), original_box=list(image["bbox"]),
                   fraction=area, width=image["width"], height=image["height"],
                   scan_candidate=bool(sparse and area >= 0.65),
                   fingerprint=image["digest"].hex() if not sparse and 0.05 <= area < 0.65 else None)


def add_region(con, policy, n, kind, suffix, box, location, unit, body, detail):
    reference = f"{policy}:page:{n}{suffix}"
    # Only carry a section from an exact mapped source row. A page can span sections.
    section = (unit or {}).get("section") or ""
    clause = (unit or {}).get("clause") or ""
    basis = unit["id"] if unit and (section or clause) else "page-location-only"
    con.execute("INSERT INTO elements VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (reference, policy, n, kind, json.dumps(list(box)), location, section, clause, basis,
                 body, json.dumps(detail, ensure_ascii=False)))


def add_edition(con, row, folder):
    import pymupdf

    key, path = row["id"], Path(row["file"])
    require(path.resolve().is_relative_to(Path("data").resolve()) and
            path.suffix == ".pdf" and sha(path.read_bytes()) == row["sha256"], f"{key} PDF mismatch")
    data = json.loads((folder / f"{key}.json").read_text())
    pages, units = data["pages"], data["units"]
    require(sha(" ".join(" ".join(pg["text"] for pg in pages).split()).encode()) == row["text_hash"],
            f"{key} page digest")
    require(sha(json.dumps(units, sort_keys=row["insurer_id"] in ("lic", "nia")).encode())
            == row["unit_hash"], f"{key} unit digest")
    con.execute("INSERT INTO editions VALUES(?,?,?,?,?,?,?,?,?,?)",
                tuple(row[k] for k in ("id", "insurer_id", "source", "sha256", "language", "uin",
                                       "version", "effective_date", "file")) +
                (sum(len(pg["tables"]) for pg in pages),))
    tables = defaultdict(list)
    for unit in units:
        n, tab = unit["page"], unit.get("table_row")
        if tab is not None:
            tables[n, tab[0]].append(unit)
        con.execute("INSERT INTO spans VALUES(?,?,?,?,?,?,?,?,?)",
                    (unit["id"], key, n, unit["offset"], unit["end"], unit["section"],
                     unit["clause"],
                     tab[0] if tab is not None else None, tab[1] if tab is not None else None))

    # Retain each page and its complete source grid, even when no single span
    # could be matched to an individual cell by the original text retriever.
    pictures, frequency = [], Counter()
    with pymupdf.open(path) as pdf:
        require(len(pdf) == len(pages) == row["pages"], f"{key} page count")
        for n, (page, pg) in enumerate(zip(pdf, pages, strict=True), 1):
            require(pg["page"] == n, f"{key} page order")
            page_box = page.rect * page.derotation_matrix
            location = f"PDF page {n}"
            add_region(con, key, n, "page", "", page_box, location, None, pg["text"],
                       {"low_text": pg["scan"], "rotation": page.rotation})
            images = list(image_records(page, pg["scan"]))
            blocks = page.get_text("blocks") if pg["tables"] or images else []
            for j, table in enumerate(pg["tables"]):
                rows, box = table["rows"], table["box"]
                notes = nearby(blocks, box)
                mapped = tables[n, j]
                info = dict(rows=rows, first_row_candidate=rows[0] if rows else [], adjacent=notes,
                            source_ids=[u["id"] for u in mapped], header_verified=False)
                lines = ["\t".join(cell or "" for cell in line) for line in rows]
                body = "\n".join(lines + [b["text"] for b in notes["before"] + notes["after"]])
                add_region(con, key, n, "table", f":table:{j}", box, f"{location}, table {j+1}",
                           mapped[0] if mapped else None, body, info)
            frequency.update({image["fingerprint"] for image in images if image["fingerprint"]})
            for j, image in enumerate(images):
                image["adjacent"] = nearby(blocks, image["box"])
                pictures.append((n, j, image))
    for n, j, info in pictures:
        fingerprint = info.pop("fingerprint")
        info["figure_candidate"] = bool(fingerprint and frequency[fingerprint] == 1)
        notes = info["adjacent"]
        body = "\n".join(b["text"] for b in notes["before"] + notes["after"])
        add_region(con, key, n, "image", f":image:{j}", info["box"],
                   f"PDF page {n}, image {j+1}", None, body, info)


def verify(con, snapshot, rows):
    counts = dict(con.execute("SELECT kind, count(*) FROM elements GROUP BY kind"))
    spans = con.execute("SELECT count(*) FROM spans").fetchone()[0]
    require(con.execute("SELECT * FROM release").fetchall() == [(snapshot, len(rows), spans)],
            "Wrong snapshot or unit count")
    require(con.execute("PRAGMA quick_check").fetchone() == ("ok",), "SQLite check failed")
    require(not con.execute("PRAGMA foreign_key_check").fetchall(), "Orphaned page references")
    require(counts.get("page") == sum(r["pages"] for r in rows), "Page count differs")
    actual = dict(con.execute("SELECT policy,table_count FROM editions"))
    require(len(actual) == len(rows) and counts.get("table", 0) == sum(actual.values()), "Table count differs")
    counts.update(spans=spans, snapshot=snapshot, manifest_table_differences=[
        dict(id=r["id"], manifest=r["tables"], extracted=actual[r["id"]])
        for r in rows if r["tables"] != actual[r["id"]]])
    for field in ("figure_candidate", "scan_candidate"):
        counts[field+"_pages"] = con.execute(
            "SELECT count(*) FROM (SELECT policy,page FROM elements WHERE kind='image' "
            "AND json_extract(detail,?) GROUP BY policy,page)", ("$."+field,)).fetchone()[0]
    return counts


def build(path, snapshot, rows, folder):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".elements-", suffix=".sqlite")
    os.close(fd)
    try:
        with closing(sqlite3.connect(name)) as con:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript(SCHEMA)
            with con:
                con.execute("INSERT INTO release VALUES(?,?,?)",
                            (snapshot, len(rows), sum(row["units"] for row in rows)))
                for row in rows:
                    add_edition(con, row, folder)
                con.execute("INSERT INTO lookup(lookup) VALUES('rebuild')")
                con.execute("INSERT INTO lookup(lookup, rank) VALUES('integrity-check', 1)")
            counts = verify(con, snapshot, rows)
        os.replace(name, path)
        return counts
    finally:
        Path(name).unlink(missing_ok=True)


def find(con, policy, query=None, page=None, kind=None, item=None, limit=5):
    """Require one edition. Treat search words literally, never as SQL or FTS syntax."""
    require(1 <= limit <= 50, "Use a limit from 1 to 50")
    source, order = "elements e", "e.page,e.rowid"
    clauses, args = ["e.policy=?"], [policy]
    for field, value in [("page", page), ("kind", kind), ("id", item)]:
        if value is not None:
            clauses.append(f"e.{field}=?")
            args.append(value)
    if query is not None:
        words = re.findall(r"[^\W_]+", query)[:12]
        require(words, "Use at least one searchable word")
        source += " JOIN lookup ON lookup.rowid=e.rowid"
        clauses.append("lookup MATCH ?")
        args.append(" AND ".join(f'"{word}"' for word in words))
        order = "bm25(lookup),e.rowid"
    records = con.execute(f"SELECT e.* FROM {source} WHERE {' AND '.join(clauses)} "
                          f"ORDER BY {order} LIMIT ?", [*args, limit])
    for row in records:
        result = dict(zip([c[0] for c in records.description], row))
        result["bbox"] = json.loads(result["bbox"])
        result["detail"] = json.loads(result["detail"])
        # Do not fabricate a missing heading from an adjacent page.
        result["section_path"] = [value for value in
                                  [result["section"], result["clause"], result["location"]] if value]
        yield result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=("build", "check", "find"))
    ap.add_argument("--policy")
    ap.add_argument("--page", type=int)
    ap.add_argument("--kind", choices=("page", "table", "image"))
    ap.add_argument("--query")
    ap.add_argument("--id")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--full", action="store_true", help="Include local page text and grid or image details")
    args = ap.parse_args()
    snap, rows = read_manifest()
    path = Path("data/v62") / snap / "elements.sqlite"
    if args.command == "build":
        print(json.dumps(build(path, snap, rows, Path("data") / snap), indent=2))
        return
    if not path.exists():
        ap.error("Build the local sidecar first.")
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as con:
        if args.command == "check":
            print(json.dumps(verify(con, snap, rows), indent=2))
            return
        if args.policy not in {r["id"] for r in rows}:
            ap.error("Specify a valid --policy ID from PROFILE.csv.")
        require(con.execute("SELECT snapshot FROM release").fetchone() == (snap,), "Wrong snapshot")
        for result in find(con, args.policy, args.query, args.page, args.kind, args.id, args.limit):
            if not args.full:
                for column in ("body", "detail", "section", "clause", "section_path"):
                    result.pop(column)
            print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
