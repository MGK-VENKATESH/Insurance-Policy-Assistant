"""Surface verified restrictions without asserting their applicability to an individual."""
def annotate(answer,citations,candidates):
    wanted={u['id'] for u in candidates if 'exclusion' in u['tags']}
    shown=[]
    for n,u in enumerate(citations,1):
        if u['id'] not in wanted or u['text'] in answer:continue
        shown.append(f"“{u['text']}” [{n}]")
    if shown:return answer+'\n\nPossible exclusions to check in this wording\n'+'\n'.join(shown[:3])
    if not wanted:return answer+'\nI found no matching exclusion in the selected passages. Other restrictions may still apply.'
    return answer
