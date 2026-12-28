def fuse(lists,k=60):
    scores={}
    for ranking in lists:
        for i,x in enumerate(ranking,1):scores[int(x)]=scores.get(int(x),0)+1/(k+i)
    return sorted(scores,key=scores.get,reverse=True),scores
