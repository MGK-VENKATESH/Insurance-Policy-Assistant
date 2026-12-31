"""Build immutable per-policy indexes. Keep evidence IDs at character boundaries."""
from corpus import *
from functools import lru_cache
import numpy as np,re,time,os,threading
os.environ['TOKENIZERS_PARALLELISM']='false'
root=D/snap
model_id='sentence-transformers/all-MiniLM-L6-v2'
_encoder_lock = threading.Lock()


def encoder():
    # lru_cache alone can construct multiple models on simultaneous first use.
    with _encoder_lock:
        return _encoder()


@lru_cache(maxsize=1)
def _encoder():
    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(max(1, int(os.getenv('POLICY_CPU_THREADS', '1'))))
    m=SentenceTransformer(model_id,device=os.getenv('EMBED_DEVICE','cpu'),local_files_only=True)
    m.max_seq_length=512
    # Collect temporary import/model objects before the first search burst.
    # Keep cyclic GC enabled during serving, including for future uploads.
    import gc
    gc.collect()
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
from retrieval.fusion import fuse
from retrieval.lexical import lexical_tokens
@lru_cache(maxsize=320 if os.getenv('POLICY_READY') == '1' else 48)
def index(p,mode,directory=root):
    from retrieval import postings
    base=directory/f'{p}-{mode}'
    raw=base.with_suffix('.jsonl').read_bytes()
    chunks=[json.loads(line) for line in raw.decode().split('\n') if line]
    vectors=np.load(base.with_suffix('.npy'))
    if len(vectors)!=len(chunks) or any(c.get('snapshot',directory.name)!=directory.name or any(i.split(':')[0]!=p for i in c['ids']) for c in chunks):
        raise ValueError('Incompatible index')
    # Only a content-matched, public library shard can use prepared postings.
    bm=None
    if mode=='structure' and directory.parent==D and os.getenv('POLICY_BM25S65')=='1':
        from retrieval.sparse65 import index as build_sparse
        return chunks, vectors, build_sparse(chunks)
    if mode=='structure' and directory.parent==D and os.getenv('POLICY_POSTINGS','1')=='1':
        bm=postings.load(postings.ROOT/directory.name/(p+'.bm25'),raw,len(chunks))
    return chunks,vectors,bm if bm is not None else postings.reference(chunks)
from contextvars import ContextVar
from retrieval.batch65 import MicroBatch
batch_enabled = ContextVar('batch_enabled', default=False)
_batch = MicroBatch(embed)


@lru_cache(maxsize=128)
def query(q):
    return _batch(q) if batch_enabled.get() else embed([q])[0]
def search(p,q,method='hybrid',mode='structure',k=60,depth=20,directory=root,timing=None):
    chunks,v,bm=index(p,mode,directory)
    from agent.observe82 import CURRENT,ranking
    tracing=CURRENT.get() is not None
    stamp=time.perf_counter()
    if method!='bm25':
        d=v@query(q);dense=np.argsort(-d,kind='stable')[:depth]
    if timing is not None and method!='bm25':timing['dense']+=1000*(time.perf_counter()-stamp)
    if tracing and method!='bm25':
        ranking('dense',[chunks[j]['ids'][0] for j in dense],[float(d[j]) for j in dense],stamp)
    stamp=time.perf_counter()
    if method!='dense':
        b=bm.get_scores(lexical_tokens(q));sparse=np.argsort(-b,kind='stable')[:depth]
    if timing is not None and method!='dense':timing['bm25']+=1000*(time.perf_counter()-stamp)
    if tracing and method!='dense':
        ranking('bm25',[chunks[j]['ids'][0] for j in sparse],[float(b[j]) for j in sparse],stamp)
    stamp=time.perf_counter()
    if method=='bm25':order,scores=sparse,b
    elif method=='dense':order,scores=dense,d
    else:order,scores=fuse([dense,sparse],k)
    if timing is not None and method=='hybrid':timing['rrf']+=1000*(time.perf_counter()-stamp)
    if tracing and method=='hybrid':
        ranking('rrf',[chunks[j]['ids'][0] for j in order[:depth]],[float(scores[j]) for j in order[:depth]],stamp)
    return [dict(**chunks[j],score=float(scores[j])) for j in order[:depth]]
if __name__=='__main__':
    root.mkdir(exist_ok=True)
    for mode in ['fixed','overlap','structure']:
        for p in subset:build(p,mode)
