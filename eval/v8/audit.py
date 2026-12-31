"""Exercise the scripted routes end to end. No credentials or reviewer data."""
import json
from collections import Counter
from eval.v8.calibrate import ROUTES, ROOM, OUT
from eval.v8.replay import fingerprint
from agent.graph8 import run

# Expectations describe the questions, independently of the router's patterns.
# Zero-based positions within each group. Definitions, locations and fields alone
# need no coverage assessment. Stopped requests should never initiate retrieval.
RESTRICTIONS = {"hybrid": {3,4,6,7}, "visual": {0,1,4,5,7},
                "sql": set(range(4)), "duration": set(range(4)), "aggregate": set(range(4))}
STOP = {"personal", "refuse", "clarify"}


def audit():
    calibration = json.loads((OUT/"calibration.json").read_text())
    rows = []
    for expected, questions in ROUTES.items():
        for pos, question in enumerate(questions):
            case = calibration["routes"][len(rows)]
            if case["expected"] != expected or case["question"] != question:
                raise ValueError("Rebuild routing worksheets for the current fixtures")
            result = run(question, case["policy"], allowed=[ROOM])
            tools = result["tools"]
            required = [] if expected in STOP else [expected]
            if pos in RESTRICTIONS.get(expected, set()):
                required.append("exclusions")
            missing = sorted(set(required)-set(tools))
            checks = result["checks"]
            verified = all(r["policy"] == ROOM and r["searched"] > 0 for r in checks)
            if "exclusions" in required and not (checks and verified):
                missing.append("completed exclusion scan")
            unexpected = bool(tools) and expected in STOP
            sources = result["primary"]
            if any(r["policy"] != ROOM for r in sources) or not verified:
                raise ValueError("Out-of-scope result")
            rows.append(dict(id=f"routing-{len(rows)+1:02d}", expected=expected, route=result["route"],
                             required=required, tools=tools, missing=missing, unexpected=unexpected,
                             checked=len(checks), status=result["status"], citations=len(sources),
                             reader=result.get("visual",{}).get("reader"), ms=result["ms"]))
            print(rows[-1]["id"],tools,missing,result["status"],flush=True)
    totals = dict(cases=len(rows), correct=sum(r["expected"]==r["route"] for r in rows),
                  required_checks=sum("exclusions" in r["required"] for r in rows),
                  missing_tools=[r["id"] for r in rows if r["missing"]],
                  unexpected_tools=[r["id"] for r in rows if r["unexpected"]],
                  statuses=Counter(r["status"] for r in rows))
    report = dict(snapshot=calibration["snapshot"],fingerprint=fingerprint(), scope=[ROOM],
                  status="Single-edition scripted development checks. Tool execution does not measure relevance.",
                  totals=totals, cases=rows)
    (OUT/"tools.json").write_text(json.dumps(report,indent=2)+"\n")
    print(totals)


if __name__=="__main__":
    audit()
