"""Offline checks with tiny synthetic data. Never download or disclose policy text."""
import csv
import json
from types import SimpleNamespace

import pytest

from ingest import provenance62 as audit


def fixture_row(data=b"%PDF-1.4\n"):
    digest = audit.sha(data)
    return dict(id=digest[:14], sha256=digest, insurer_id="lic",
                source="https://www.licindia.in/doc?t=12345")


def test_allowlist_rejects_unknown_hosts_and_query_secrets():
    row = fixture_row()
    audit.check_source(row)
    for url in ("http://www.licindia.in/doc", "https://www.licindia.in.example/doc",
                "https://user@www.licindia.in/doc", "https://www.licindia.in/doc?token=abc",
                "https://www.licindia.in/doc?guest=false"):
        with pytest.raises(ValueError):
            audit.check_source({**row, "source": url})
    with pytest.raises(ValueError):
        audit.check_source({**row, "id": "../test"})


def test_hash_and_edition_identity(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    row = {**fixture_row(), "active": True}
    snap = audit.sha(json.dumps([row], sort_keys=True).encode())[:12]
    manifest = tmp_path / "data" / f"manifest-{snap}.json"
    manifest.parent.mkdir()
    (manifest.parent / "active").write_text(snap)
    original = {**row, "snapshot": snap}
    manifest.write_text(json.dumps([original]))
    assert audit.read_manifest() == (snap, [original])
    manifest.write_text(json.dumps([{**original, "version": "V03"}]))
    with pytest.raises(ValueError, match="manifest"):
        audit.read_manifest()


def test_duplicate_and_edition_similarity():
    one = audit.shingles("Alpha, Beta Gamma delta epsilon zeta eta")
    two = audit.shingles("alpha beta gamma DELTA   epsilon zeta eta")
    assert audit.similar(one, two) == 1.0
    assert audit.similar(set(), one) is None
    assert audit.similar(set(range(90)), set(range(100))) == .9
    assert audit.similar(set(range(89)), set(range(100))) is None
    assert audit.similar(set(range(100)), set(range(20, 120))) is None


def test_no_staging_on_download_mismatch(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "COPIES", tmp_path / "staged")
    monkeypatch.setattr(audit, "OUT", tmp_path)
    monkeypatch.setattr(audit.time, "sleep", lambda n: None)
    row = fixture_row()
    (tmp_path / "PROFILE.csv").write_text(audit.csv_text([row]))

    class Response:
        status_code = 200
        text = "User-agent: *\nAllow: /"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def iter_content(self, size):
            yield b"%PDF-1.5\n"

    monkeypatch.setattr("requests.get", lambda *args, **kw: Response())
    with pytest.raises(ValueError, match="unexpected PDF"):
        audit.copies("fetch", "lic", None)
    assert not audit.COPIES.exists()
    monkeypatch.setattr("requests.get", lambda *args, **kw: SimpleNamespace(status_code=403))
    with pytest.raises(ValueError, match="crawler rules"):
        audit.copies("fetch", "lic", None)
    assert not audit.COPIES.exists()


def test_manual_copies_and_publication_hold(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "COPIES", tmp_path / "staged")
    monkeypatch.setattr(audit, "OUT", tmp_path)
    row = {**fixture_row(), "insurer_id": "star", "source": "https://cdn.starhealth.in/doc.pdf"}
    (tmp_path / "PROFILE.csv").write_text(audit.csv_text([row]))
    with pytest.raises(ValueError, match="manual review"):
        audit.copies("fetch", "star", None)
    audit.COPIES.mkdir()
    staged = audit.COPIES / (row["id"] + ".pdf")
    staged.write_bytes(b"%PDF-1.4\n")
    audit.copies("verify-copies", None, row["id"])
    staged.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        audit.copies("verify-copies", None, row["id"])


def test_published_profile_matches_manifest_counts():
    # CI has just the metadata reports, with no restricted corpus dependency.
    counts = json.loads((audit.OUT / "DATA-COUNTS.json").read_text())
    with (audit.OUT / "PROFILE.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == counts["documents"] == len({r["sha256"] for r in rows})
    assert sum(int(r["pages"]) for r in rows) == counts["pages"]
    assert sum(int(r["units"]) for r in rows) == counts["units"] >= 100000
    assert sum(r["kind"] == "wording" for r in rows) >= 100
    for row in rows:
        audit.check_source(row)
        for field, value in row.items():
            if field.endswith("_page_ids"):
                assert len(value.split()) == int(row[field.removesuffix("_page_ids")+"_pages"])
                assert all(1 <= int(n) <= int(row["pages"]) for n in value.split())


def test_table_index_roundtrip_and_atomic_failure(tmp_path, monkeypatch):
    import sqlite3
    from contextlib import closing
    import pymupdf
    from ingest import elements62 as elements

    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "data"
    folder.mkdir()
    pdf = folder / "example.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((26, 38), "Optional benefit")
        page.insert_text((26, 82), "Day limit")
        page.insert_text((26, 139), "See footnote")
        doc.save(pdf)
    row = fixture_row(pdf.read_bytes())
    key = row["id"]
    with pymupdf.open(pdf) as doc:
        text = doc[0].get_text()
    unit = dict(id=key+":1:0", page=1, offset=0, end=len(text), section="Cover",
                clause="1", table_row=[0, 1])
    rows = [["Benefit", "Day limit"], ["Optional", None]]
    table = dict(box=[20, 55, 240, 110], rows=rows)
    pages = [dict(page=1, text=text, scan=True, tables=[table])]
    row.update(file=str(pdf), uin=None, version=None, language=None, effective_date=None,
               pages=1, units=1, tables=1, text_hash=audit.sha(" ".join(text.split()).encode()),
               unit_hash=audit.sha(json.dumps([unit], sort_keys=True).encode()))
    (folder / f"{key}.json").write_text(json.dumps(dict(pages=pages, units=[unit])))
    index = tmp_path / "index.sqlite"
    counts = elements.build(index, "fixture", [row], folder)
    assert counts["page"] == counts["table"] == counts["spans"] == 1
    with closing(sqlite3.connect(index)) as con:
        hit, = elements.find(con, key, query="benefit", kind="table")
        assert hit["detail"]["rows"] == rows and hit["section"] == "Cover"
        assert hit["detail"]["source_ids"] == [unit["id"]]
        assert hit["detail"]["header_verified"] is False
        assert hit["detail"]["adjacent"]["after"][0]["text"].strip() == "See footnote"
        assert not list(elements.find(con, "other-edition", item=hit["id"]))
        page, = elements.find(con, key, item=key+":page:1")
        assert page["basis"] == "page-location-only"
        assert page["body"] == text
        with pytest.raises(ValueError, match="searchable"):
            list(elements.find(con, key, query="!!!"))
    original = index.read_bytes()
    with pytest.raises(ValueError, match="PDF mismatch"):
        elements.build(index, "fixture", [{**row, "sha256": "f"*64}], folder)
    assert index.read_bytes() == original
