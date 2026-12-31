"""Make a blind, ungraded worksheet for PDF inspection. Never edit earlier reviews."""
import csv
from .evaluate import QUESTIONS
from .store import ROOT, POLICIES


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


if __name__=="__main__":
    path=ROOT/"visual-review.csv"
    if not path.exists():
        prepare(path)
    print(path)
