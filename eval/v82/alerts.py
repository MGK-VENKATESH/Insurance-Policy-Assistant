"""Exercise the actual dashboard inbox SQL against isolated, simulated UTC days."""
from datetime import date,timedelta
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from agent.monitor82 import CFG,ROOT,database,notify


def exercise():
    samples=[(8,10),(9,9),(8,10),None,(8,10),(7,10),(6,10),(17,20)]
    timeline=[]
    with TemporaryDirectory() as tmp,database(Path(tmp)/"simulation.sqlite") as db:
        start=date(2025,1,1)
        for offset,sample in enumerate(samples):
            day=start+timedelta(days=offset)
            if sample:
                db.execute("INSERT INTO daily VALUES(?,?,?)",(day.isoformat(),*sample))
            for _ in range(2):
                notify(db,(day+timedelta(days=1)).isoformat())
            entries=db.execute("SELECT kind FROM alerts WHERE day=?",(day.isoformat(),)).fetchall()
            timeline.append(dict(day=day.isoformat(),sample=sample,notifications=[k for k, in entries]))
    assert [r["notifications"] for r in timeline]==[[],[],[],[],[],["firing"],[],["resolved"]]
    return dict(source="alert-test",zone="UTC",threshold=CFG["quality_floor"],
                minimum=CFG["minimum_probes"],destination="isolated dashboard inbox",timeline=timeline)

if __name__=="__main__":
    ROOT.mkdir(exist_ok=True,parents=True)
    (ROOT/"alert-test.json").write_text(json.dumps(exercise(),indent=2)+"\n")
