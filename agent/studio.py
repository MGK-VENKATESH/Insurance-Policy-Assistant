"""Read-only dashboard data. Keep historical, live and adjudicated data separate."""
import json
from pathlib import Path
from collections import Counter
from fastapi.responses import FileResponse
from corpus import read
import live_corpus as live
import numpy as np

def artifact(name,default):
    path=Path(name)
    return json.loads(path.read_text()) if path.exists() else default

def report81():
    # Serve the aggregate report only. Never read private worksheets in this API.
    report = artifact("docs/v8.1/summary.json", {})
    if report.get("snapshot") != live.snap:
        return {}
    return {k:report[k] for k in ("overall","groups","coverage","targets","sample","judge","eligible","missing_rankings")}


def report8():
    # Publish counts only. Draft labels and answers never enter the reviewer queue.
    visual = artifact("docs/v7.1/paired.json", {})
    agent = artifact("docs/v8/calibration.json", {})
    regression = artifact("docs/v8/regression.json", {})
    tools = artifact("docs/v8/tools.json", {})
    result = {}
    if tools.get("snapshot")==live.snap and tools.get("fingerprint")==visual.get("fingerprint"):
        result["tools"]=tools["totals"]
    if visual.get("snapshot")==live.snap:
        result.update(metrics=visual["metrics"], totals=visual["totals"])
    if agent.get("snapshot")==live.snap:
        result.update(routing=agent["routing"], grading=agent["calibration"])
    if regression.get("snapshot")==live.snap and regression.get("fingerprint")==visual.get("fingerprint"):
        result["regression"]=regression["summary"]
    return result


def trial65(name):
    report = artifact(Path('docs/v6.5') / name, {})
    return report if report.get('snapshot') == live.snap else {}


def load_report(filename='load.json'):
    # Historical measurements belong to their own active corpus snapshot.
    report = artifact(Path('docs/v6.4') / filename, {})
    if report.get('snapshot') == live.snap:
        return report
    return {}


def validation():
    return [r for r in artifact('eval/v2/reports/summary.json',[]) if r['split']=='validation']

def attach(app,sql):
    @app.get('/modes.js')
    def modes():return FileResponse('web/modes.js',media_type='text/javascript')
    @app.get('/studio.js')
    def js():return FileResponse('web/studio.js',media_type='text/javascript')
    @app.get('/studio.css')
    def css():return FileResponse('web/studio.css',media_type='text/css')
    @app.get('/api/studio/labs/{number}')
    def lab(number:int):
        from fastapi import HTTPException
        path=Path(f'notebooks/v6/Lab_{number}.ipynb')
        if not 1<=number<=6 or not path.is_file():raise HTTPException(404,'Notebook not yet executed')
        return FileResponse(path,filename=path.name)
    @app.get('/api/studio')
    def studio():
        from eval.v6_review import metrics
        history=[]
        for body, in sql('SELECT body FROM dialogue ORDER BY updated DESC LIMIT 40'):
            for turn in json.loads(body):
                for run in turn['runs']:
                    if 'architecture' in run and turn['snapshot']==live.snap and 'timings' in run:
                        history.append(dict(time=turn['time'],architecture=run['architecture'],**run['timings']))
        history.sort(key=lambda r:r['time'])
        perf={}
        for arch in sorted({r['architecture'] for r in history}):
            times=[r['total'] for r in history if r['architecture']==arch]
            perf[arch]=dict(n=len(times),p50_ms=float(np.median(times)),p95_ms=float(np.percentile(times,95)))
        progress=[]
        from agent.review import ROOT
        measured=metrics() if (ROOT/'review.sqlite').exists() else {}
        for name,c in measured.get('progress',{}).items():
            progress.append(dict(method=name,sealed=c['Lead'],pending=c['total']-c['Lead'],roles=c))
        # Return aggregate scores only. Disputed case IDs belong to the Lead.
        scores={}
        for split in ('draft','gold','benchmark'):
            path = Path('docs/v6.4/draft-scores.json') if split == 'draft' else Path(f'docs/v6.2/{split}-scores.json')
            report = artifact(path, {})
            if report.get('snapshot')==live.snap and report.get('repeat_verified'):
                scores[split]=dict(n=report['n'],labels=report['labels'],methods=[
                    dict(method=name,**{key:round(values[key],4) for key in
                         ('ndcg10','mrr10','context_recall5','context_recall10')})
                    for name,values in report['results'].items()])
        replay=artifact('docs/v6/studio-results.json',{})
        return dict(snapshot=live.snap,labs=[i for i in range(1,7) if Path(f'notebooks/v6/Lab_{i}.ipynb').exists()],graph=Counter(e['rel'] for e in read('eval/v2/triples.jsonl') if e['snapshot']==live.snap),
            validation=progress,v81=report81(),v8=report8(),v62=scores,load65=trial65('load.json'),quality65=trial65('quality.json'),load64=load_report(),wide64=load_report('editions.json'),
            library_prepared=getattr(app.state,'library_prepared',False),agreement={k:{a:b for a,b in v.items() if a!='disagreement_ids'} for k,v in measured.get('agreement',{}).items()},relations=measured.get("relations"),history=history[-16:],performance=perf,bench=validation(),
            weights=artifact('docs/v6/weights.json',{}),replay=replay if replay.get('snapshot')==live.snap else {})
