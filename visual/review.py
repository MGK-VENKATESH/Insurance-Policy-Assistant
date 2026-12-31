"""Make a blind, ungraded worksheet for PDF inspection. Never edit earlier reviews."""
import csv
from .evaluate import QUESTIONS
from urllib.parse import urlencode
from .store import ROOT, POLICIES, connect


def prepare(path):
    # Exclusive creation protects any notes entered after the export.
    fields = ["id", "policy", "edition", "uin", "question", "pdf",
              "observed_page", "row_label", "column_label", "verbatim_value",
              "unit", "exceptions", "notes"]
    path.parent.mkdir(exist_ok=True,parents=True)
    with QUESTIONS.open() as questions, path.open("x",newline="",encoding="utf-8-sig") as file:
        writer=csv.DictWriter(file,fieldnames=fields)
        writer.writeheader()
        for item in csv.DictReader(questions):
            policy=item["policy"]
            m=POLICIES[policy]
            writer.writerow(dict(id=item["id"],policy=policy,edition=m["name"],uin=m["uin"],
                                 question=item["question"],pdf=f"http://127.0.0.1:8130/api/pdf/{policy}"))


def export_flagged(path):
    # This is a generated inventory only. Preserve the separate human worksheet.
    with connect() as db, path.with_suffix(".tmp").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.writer(file)
        writer.writerow(["edition_id","edition","page","region","original","highlight"])
        for p,n,rid in db.execute("""SELECT policy,page,id FROM regions WHERE kind='unresolved_table'
                                      ORDER BY policy,page,id"""):
            base="http://127.0.0.1:8130/api"
            writer.writerow([p,POLICIES[p]["name"],n,rid,f"{base}/pdf/{p}#page={n}",
                             base+"/v7/visual/page?"+urlencode({"region":rid})])
    path.with_suffix(".tmp").replace(path)


if __name__=="__main__":
    path=ROOT/"visual-review.csv"
    if not path.exists():
        prepare(path)
    print(path)
    flagged=ROOT/"flagged-tables.csv"
    export_flagged(flagged)
    print(flagged)
