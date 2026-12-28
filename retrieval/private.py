"""Fuse only candidates that passed document, interval and topic checks."""
import hashlib,numpy as np
from retrieval.index import embed,fuse,model_id
from retrieval.rerank import rerank

def hybrid(sql,key,question,units,candidates,bge):
    if not candidates:return [],'no eligible intervals'
    signature=hashlib.sha256((model_id+'\0'+'\0'.join(u['text'] for u in units)).encode()).hexdigest()
    try:
        rows=sql('SELECT vectors FROM pdf_vectors WHERE id=? AND version=?',(key,signature))
        if rows:vectors=np.frombuffer(rows[0][0],dtype='float32').reshape(len(units),384)
        else:
            vectors=embed([u['text'] for u in units]).astype('float32')
            sql('INSERT OR REPLACE INTO pdf_vectors SELECT id,?,? FROM user_pdf WHERE id=?',(signature,vectors.tobytes(),key))
        # Private queries bypass the shared query LRU.
        dense=vectors@embed([question])[0]
        sparse=[i for _,i in candidates]
        order,scores=fuse([sparse,sorted(sparse,key=lambda i:-dense[i])],20)
        ranked=[(float(scores[i]),int(i)) for i in order]
    except (OSError,RuntimeError,ValueError):
        return candidates,'BM25 only · local embedding unavailable'
    if bge:
        try:
            top=rerank(question,[dict(text=units[j]['text'],position=j) for _,j in ranked[:10]])
            return [(float(h['rerank']),h['position']) for h in top],'BM25 + MiniLM + RRF + BGE'
        except (OSError,RuntimeError,ValueError):pass
    return ranked,'BM25 + MiniLM + RRF'
