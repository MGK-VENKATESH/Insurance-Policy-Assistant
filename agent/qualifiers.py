"""Surface verified restrictions without asserting their applicability to an individual."""
def annotate(answer,citations,candidates):
    wanted={u['id'] for u in candidates if set(u['tags']) & {'exclusion','waiting','condition','limit'}}
    shown=[]
    for n,u in enumerate(citations,1):
        if u['id'] not in wanted or u['text'] in answer:continue
        shown.append(f"“{u['text']}” [{n}]")
    if shown:return answer+'\n\nPossible exclusions to check in this wording, including related limits and conditions\n'+'\n'.join(shown)
    if not any('exclusion' in u['tags'] for u in candidates):return answer+'\nI found no matching exclusion in the selected passages. Other restrictions may still apply.'
    return answer
