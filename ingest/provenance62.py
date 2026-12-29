"""Recompute the active PDF profile or verify a separate, checksum-pinned download.

Run at the project root. No imports from the live service, no model downloads, and
no edits to the active index. Only the explicit fetch command contacts issuers.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import time
from collections import Counter
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
from urllib.robotparser import RobotFileParser

OUT = Path("docs/v6.2")
COPIES = Path("data/verification62")
HOSTS = {
    "lic": "www.licindia.in",
    "nia": "www.newindia.co.in",
    "ergo": "customer-portal-assets.hdfcergo.com",
    "star": "cdn.starhealth.in",
}
AGENT = "PolicyLensCoursework/6.2"
LIMIT = 64 * 1024 * 1024  # A changed source must not fill the staging disk.
MIN_SIMILARITY = 0.90


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_source(row):
    """Only previously profiled HTTPS issuer hosts and public query keys."""
    issuer = row["insurer_id"]
    parts = urlsplit(row["source"])
    require(issuer in HOSTS and parts.netloc == HOSTS[issuer] and
            parts.scheme == "https" and not parts.fragment, "Unexpected issuer URL")
    for key, value in parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True):
        require((key == "t" and re.fullmatch(r"\d+", value)) or
                (key == "guest" and value == "true"), "Unexpected URL parameter")
    require(re.fullmatch("[a-f0-9]{64}", row["sha256"]) and
            row["id"] == row["sha256"][:14], "Invalid checksum or document ID")


def read_manifest():
    snapshot = Path("data/active").read_text().strip()
    require(re.fullmatch("[a-f0-9]{12}", snapshot), "Malformed snapshot")
    rows = json.loads(Path(f"data/manifest-{snapshot}.json").read_text())
    # ingest.upgrade hashes all original fields before adding the snapshot field.
    payload = [{k: v for k, v in row.items() if k != "snapshot"} for row in rows]
    require(sha(json.dumps(payload, sort_keys=True).encode())[:12] == snapshot,
            "Active manifest differs from snapshot digest")
    for row in rows:
        check_source(row)
        require(row["active"] and row["snapshot"] == snapshot, "Wrong edition or release")
    require(len({row["id"] for row in rows}) == len(rows), "Repeated PDF ID")
    return snapshot, rows


def verify_index(folder, row, pages, units):
    import numpy as np

    key = row["id"]
    # The historical tables used sorted JSON keys. The two additions used insertion order.
    sorted_keys = row["insurer_id"] in ("lic", "nia")
    require(sha(json.dumps(units, sort_keys=sorted_keys).encode()) == row["unit_hash"],
            f"{key} unit hash mismatch")
    require(len(units) == row["units"], f"{key} unit count")
    base = folder / f"{key}-structure"
    vectors = np.load(base.with_suffix(".npy"), mmap_mode="r", allow_pickle=False)
    require(vectors.shape == (len(units), 384) and vectors.dtype == np.float32 and
            np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=0.0001), f"{key} vectors")
    with base.with_suffix(".jsonl").open() as indexed, (folder / f"{key}.bm25").open() as sparse:
        for unit, line, tokens in zip(units, indexed, sparse, strict=True):
            hit = json.loads(line)
            page, start, end = unit["page"], unit["offset"], unit["end"]
            require(1 <= page <= len(pages) and 0 <= start < end <= len(pages[page-1]["text"]),
                    f"{key} source interval")
            excerpt = " ".join(pages[page-1]["text"][start:end].split())
            require(hit["ids"] == [unit["id"]] == [f"{key}:{page}:{start}"] and
                    hit["policy"] == key and hit["page"] == page and hit["snapshot"] == row["snapshot"]
                    and hit["text"] == unit["text"] == excerpt, f"{key} row or source mismatch")
            terms = json.loads(tokens)
            require(isinstance(terms, list) and all(isinstance(t, str) for t in terms),
                    f"{key} malformed sparse vocabulary")


def inspect_pdf(row, folder):
    import pymupdf

    path = Path(row["file"])
    key = row["id"]
    require(path.resolve().is_relative_to(Path("data").resolve()) and path.suffix == ".pdf",
            f"{key} unexpected PDF location")
    require(sha(path.read_bytes()) == row["sha256"], f"{key} local PDF digest mismatch")
    doc = json.loads((folder / f"{key}.json").read_text())
    pages, units = doc["pages"], doc["units"]
    text = " ".join(" ".join(pg["text"] for pg in pages).split())
    require(sha(text.encode()) == row["text_hash"], f"{key} extracted text mismatch")
    verify_index(folder, row, pages, units)
    low, scans, tables, image_pages, table_errors = [], [], [], [], []
    figure_candidates = {}
    with pymupdf.open(path) as pdf:
        require(pdf.is_pdf and not pdf.needs_pass and len(pdf) == row["pages"] == len(pages),
                f"{key} invalid PDF or page count")
        for n, (page, pg) in enumerate(zip(pdf, pages, strict=True), 1):
            require(pg["page"] == n, f"{key} wrong page sequence")
            sparse = len(" ".join(pg["text"].split())) < 90
            if sparse:
                low.append(n)
            if any(tab.get("rows") for tab in pg["tables"]):
                tables.append(n)
            if any("error" in tab for tab in pg["tables"]):
                table_errors.append(n)
            # Measure displayed area, rather than counting repeated image resources.
            # A large scan is different from a diagram embedded inside a text page.
            images = page.get_image_info()
            if images:
                image_pages.append(n)
            rect = page.rect * page.derotation_matrix
            ratios = [(pymupdf.Rect(img["bbox"]) & rect).get_area() / rect.get_area()
                      for img in images]
            if sparse and any(area >= 0.65 for area in ratios):
                scans.append(n)
            elif not sparse and any(0.05 <= area < 0.65 for area in ratios):
                figure_candidates[n] = {img["digest"] for img, area in
                                        zip(page.get_image_info(hashes=True), ratios, strict=True)
                                        if 0.05 <= area < 0.65}
    # Repeated letterheads and watermarks dominated the first pass. Retain only
    # graphics unique to one page within this PDF. Repeated diagrams can be missed.
    frequency = Counter(key for images in figure_candidates.values() for key in images)
    figures = [n for n, images in figure_candidates.items() if any(frequency[k] == 1 for k in images)]
    require(len(low) == row["scan_flags"], f"{key} scan flags differ")
    profile = {k: row[k] for k in ("id", "insurer_id", "kind", "uin", "version", "effective_date",
                                   "pages", "units", "language", "retrieved", "source", "sha256")}
    profile.update(file_type="PDF", pdf_bytes=path.stat().st_size, words=len(text.split()),
                   indic_script=bool(re.search(r"[\u0900-\u0dff]", text)),
                   unheaded_units=sum(not u["section"] for u in units),
                   image_pages=len(image_pages))
    for label, numbers in [("low_text", low), ("likely_scan", scans), ("table", tables),
                           ("table_error", table_errors), ("possible_figure", figures)]:
        profile[label+"_pages"] = len(numbers)
        profile[label+"_page_ids"] = " ".join(map(str, numbers))
    return profile, text


def shingles(text):
    """Stable fingerprints of five consecutive word tokens, once per unique sequence."""
    tokens = re.findall(r"[^\W_]+", text.casefold())
    return {hashlib.blake2s(" ".join(tokens[i:i+5]).encode(), digest_size=12).digest()
            for i in range(len(tokens) - 4)}


def similar(left, right):
    # min(size)/max(size) is an upper bound on Jaccard. Only skip impossible matches.
    if not left or not right or min(len(left), len(right)) < MIN_SIMILARITY * max(len(left), len(right)):
        return None
    shared = len(left & right)
    score = shared / (len(left) + len(right) - shared)
    return score if score >= MIN_SIMILARITY else None


def csv_text(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def profile(check):
    snapshot, rows = read_manifest()
    profiles, fingerprints = [], {}
    for row in sorted(rows, key=lambda r: r["id"]):
        record, text = inspect_pdf(row, Path("data") / snapshot)
        profiles.append(record)
        fingerprints[row["id"]] = shingles(text)
    pairs = []
    for a, b in combinations(profiles, 2):
        score = similar(fingerprints[a["id"]], fingerprints[b["id"]])
        same_uin = bool(a["uin"] and a["uin"] == b["uin"])
        if score is not None or same_uin:
            pairs.append(dict(left=a["id"], right=b["id"], same_uin=same_uin,
                              jaccard_ge_90=round(score, 6) if score is not None else None))
    totals = {k: sum(row[k] for row in profiles) for k in profiles[0] if k.endswith("_pages")
              or k in ("pages", "units", "words", "pdf_bytes", "unheaded_units", "indic_script")}
    totals.update(snapshot=snapshot, documents=len(rows), unique_text=len({r["text_hash"] for r in rows}),
                  by_issuer=Counter(row["insurer_id"] for row in rows),
                  by_kind=Counter(row["kind"] for row in rows),
                  missing={k: sum(not r[k] for r in rows) for k in
                           ("uin", "version", "effective_date", "retrieved", "language")},
                  review_pairs=pairs)
    artifacts = {"PROFILE.csv": csv_text(profiles),
                 "DATA-COUNTS.json": json.dumps(totals, indent=2, sort_keys=True)+"\n"}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in artifacts.items():
        path = OUT / name
        if check:
            require(path.read_text() == body, f"{path} differs from current audit")
        else:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(body)
            tmp.replace(path)
    print(snapshot, len(rows), "PDFs,", totals["units"], "indexed units,", len(pairs), "pairs to inspect")


def fetch_pdf(row, rules):
    """Fail closed on redirects, missing robots rules, changed bytes or rate limits."""
    import requests

    check_source(row)
    issuer = row["insurer_id"]
    require(issuer in ("lic", "nia"), "Personal-use sources require manual review")
    host = HOSTS[issuer]
    if host not in rules:
        response = requests.get("https://" + host + "/robots.txt", timeout=15,
                                allow_redirects=False, headers={"User-Agent": AGENT})
        require(response.status_code == 200, f"{host} crawler rules unavailable")
        parser = RobotFileParser()
        parser.parse(response.text.splitlines())
        rules[host] = parser
    robots = rules[host]
    require(robots.can_fetch(AGENT, row["source"]), f"{host} disallows this URL")
    rate = robots.request_rate(AGENT)
    time.sleep(max(2, robots.crawl_delay(AGENT) or 0, rate.seconds / rate.requests if rate else 0))
    with requests.get(row["source"], stream=True, timeout=30, allow_redirects=False,
                      headers={"User-Agent": AGENT}) as response:
        require(response.status_code == 200, f"{row['id']} HTTP {response.status_code}")
        raw = bytearray()
        for part in response.iter_content(65536):
            raw.extend(part)
            require(len(raw) <= LIMIT, "PDF exceeds staging limit")
    require(raw.startswith(b"%PDF-") and sha(raw) == row["sha256"], f"{row['id']} unexpected PDF")
    return raw


def copies(command, issuer, doc_id):
    with (OUT / "PROFILE.csv").open() as stream:
        rows = [row for row in csv.DictReader(stream) if (not issuer or row["insurer_id"] == issuer)
                and (not doc_id or row["id"] == doc_id)]
    require(rows, "No profiled document matched")
    rules = {}
    for row in rows:
        check_source(row)
        staged = COPIES / (row["id"] + ".pdf")
        if command == "fetch" and not staged.exists():
            data = fetch_pdf(row, rules)
            COPIES.mkdir(parents=True, exist_ok=True)
            with staged.open("xb") as stream:
                stream.write(data)
        require(staged.exists() and sha(staged.read_bytes()) == row["sha256"],
                f"{row['id']} missing or changed staged copy")
    print(len(rows), "independent copies verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["profile", "check", "fetch", "verify-copies"])
    parser.add_argument("--issuer", choices=sorted(HOSTS))
    parser.add_argument("--id")
    args = parser.parse_args()
    if args.command in ("profile", "check"):
        require(not args.issuer and not args.id, "A release audit always checks every PDF")
        profile(args.command == "check")
    else:
        if args.command == "fetch" and args.issuer not in ("lic", "nia"):
            parser.error("fetch requires an explicit --issuer lic or --issuer nia")
        copies(args.command, args.issuer, args.id)


if __name__ == "__main__":
    main()
