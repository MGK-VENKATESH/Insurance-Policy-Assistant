"""Keep historical chart keys while adding Appendix A.2 evidence fields."""
import csv
from pathlib import Path

FIELDS=("id fp_code description example_question_id trace_url first_failing_stage "
        "frequency severity_1to5 effort_days priority planned_fix status verified_in_commit "
        "owner residual_risk mode severity effort trace stage fix hybrid_remaining").split()


def catalogue(rows):
    with Path("docs/failures.csv").open("w",newline="") as file:
        writer=csv.DictWriter(file,FIELDS,lineterminator="\n")
        writer.writeheader()
        for i,row in enumerate(rows,1):
            ranking=row["stage"]=="ranking"
            example=row["trace"].split("#")[-1]
            item=dict(row,id=f"F{i:02}",fp_code="FP1–FP4" if ranking else "FP5–FP7",
                      description=row["mode"],example_question_id=example,
                      trace_url="../eval/reports/"+row["trace"],first_failing_stage=row["stage"],
                      severity_1to5=row["severity"],effort_days=row["effort"],planned_fix=row["fix"],
                      verified_in_commit="",owner="Retrieval" if ranking else "Agentic",
                      residual_risk=("The required clause may be absent from the ranked candidates."
                          if ranking else "Selected wording can omit a condition even when retrieval finds it."))
            writer.writerow(item)
