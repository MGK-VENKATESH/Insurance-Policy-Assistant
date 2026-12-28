"""Build immutable per-policy indexes. Keep evidence IDs at character boundaries."""
from corpus import *
from functools import lru_cache
import numpy as np,re,time,os
os.environ['TOKENIZERS_PARALLELISM']='false'
root=D/snap
model_id='sentence-transformers/all-MiniLM-L6-v2'
@lru_cache
def encoder():
    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(3)
    m=SentenceTransformer(model_id,device=os.getenv('EMBED_DEVICE','cpu'),local_files_only=True)
    m.max_seq_length=512
    return m
def embed(text):
    return encoder().encode(text,normalize_embeddings=True,batch_size=8,show_progress_bar=False)
def chunk(p,mode,loader=load):
    from llama_index.core.node_parser import TokenTextSplitter
    us=loader(p)['units']
    if mode=='structure':
        return [dict(text=u['text'],ids=[u['id']]) for u in us]
    overlap=128 if mode=='overlap' else 0
    splitter=TokenTextSplitter(chunk_size=512,chunk_overlap=overlap)
    s=' '.join(u['text'] for u in us)
    bounds=[];pos=0
    for u in us:
        end=pos+len(u['text'])
        bounds.append((pos,end,u['id']));pos=end+1
    chunks=[];start=0
    for part in splitter.split_text(s):
        a=s.index(part,start);b=a+len(part);start=a+1
        ids=[eid for l,r,eid in bounds if l<b and r>a]
        chunks.append(dict(text=part,ids=ids))
    return chunks
def build(p,mode):
    base=root/f'{p}-{mode}'
    if base.with_suffix('.npy').exists():return
    t=time.perf_counter();chunks=chunk(p,mode)
    vectors=embed([u['text'] for u in chunks])
    write(base.with_suffix('.jsonl'),chunks)
    np.save(base,vectors)
    print(p,mode,len(chunks),round(time.perf_counter()-t,2),vectors.nbytes,flush=True)
def tokens(s):return re.findall(r'[a-z0-9]+(?:\.[0-9]+)*',s.lower())
def fuse(lists,k=60):
    scores={}
    for ranking in lists:
        for i,x in enumerate(ranking,1):scores[int(x)]=scores.get(int(x),0)+1/(k+i)
    return sorted(scores,key=scores.get,reverse=True),scores
@lru_cache(maxsize=48)
def index(p,mode,directory=root):
    from rank_bm25 import BM25Okapi
    base=directory/f'{p}-{mode}'
    chunks=read(base.with_suffix('.jsonl'))
    sparse=directory/f'{p}.bm25'
    vectors=np.load(base.with_suffix('.npy'))
    if len(vectors)!=len(chunks) or any(c.get('snapshot',directory.name)!=directory.name or any(i.split(':')[0]!=p for i in c['ids']) for c in chunks):
        raise ValueError('Incompatible index')
    lex=read(sparse) if mode=='structure' and sparse.exists() else [tokens(c['text']) for c in chunks]
    return chunks,vectors,BM25Okapi(lex)
@lru_cache(maxsize=128)
def query(q):return embed([q])[0]
def search(p,q,method='hybrid',mode='structure',k=60,depth=20,directory=root,timing=None):
    chunks,v,bm=index(p,mode,directory)
    stamp=time.perf_counter()
    if method!='bm25':
        d=v@query(q);dense=np.argsort(-d,kind='stable')[:depth]
    if timing is not None and method!='bm25':timing['dense']+=1000*(time.perf_counter()-stamp)
    stamp=time.perf_counter()
    if method!='dense':
        b=bm.get_scores(tokens(q));sparse=np.argsort(-b,kind='stable')[:depth]
    if timing is not None and method!='dense':timing['bm25']+=1000*(time.perf_counter()-stamp)
    stamp=time.perf_counter()
    if method=='bm25':order,scores=sparse,b
    elif method=='dense':order,scores=dense,d
    else:order,scores=fuse([dense,sparse],k)
    if timing is not None and method=='hybrid':timing['rrf']+=1000*(time.perf_counter()-stamp)
    return [dict(**chunks[j],score=float(scores[j])) for j in order[:depth]]
if __name__=='__main__':
    root.mkdir(exist_ok=True)
    for mode in ['fixed','overlap','structure']:
        for p in subset:build(p,mode)
