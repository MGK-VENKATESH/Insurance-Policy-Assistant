"""Allowlisted trace payloads only. No free text from chats or uploads."""
import json,uuid,math
from pathlib import Path

def summary(result):
    stages={k:round(v,3) for k,v in result.get('stages',{}).items() if k in
        ('dense','bm25','rrf','retrieval','reranking','restrictions','generation','verification','sufficiency') and isinstance(v,(int,float)) and math.isfinite(v)}
    return dict(id=uuid.uuid4().hex,stages=stages,candidate_count=len(result.get('ranking',[])),
                cited_count=len(result.get('sources',[])),generated=bool(result.get('trace',{}).get('verified')),
                total_ms=round(result['ms'],3))

def record(result):
    # The synthetic fixture has no real customer or policy material. Only pass
    # prompt and text on that fixed input, never on a real policy or uploaded file.
    data=summary(result)
    if result.get('snapshot')=='demo' and result.get('question')=='What is the dental waiting period?':
        t=result['trace']
        data.update(example=dict(question=result['question'],ranking=result['ranking'],prompt=t.get('prompt'),answer=result['answer']))
    try:
        folder=Path('data/v5/telemetry');folder.mkdir(parents=True,exist_ok=True)
        (folder/(data['id']+'.json')).write_text(json.dumps(data))
    except OSError:return False
    return True
