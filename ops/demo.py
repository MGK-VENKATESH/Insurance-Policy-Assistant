"""Prepare a self-contained synthetic snapshot in a separate working directory."""
import os,sys,shutil,json
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
root=base/'.runtime/demo'
root.mkdir(parents=True,exist_ok=True)
os.chdir(root)
for folder in ['web','node_modules','notebooks']:
    if not Path(folder).exists() and (base/folder).exists():Path(folder).symlink_to(base/folder,target_is_directory=True)
for name in ['data/processed','data/demo','config','eval/v2/reports','docs/upgrade','.runtime']:
    Path(name).mkdir(parents=True,exist_ok=True)
if (base/'.runtime/tessdata').exists() and not Path('.runtime/tessdata').exists():Path('.runtime/tessdata').symlink_to(base/'.runtime/tessdata',target_is_directory=True)
def dump(file,value):Path(file).write_text(json.dumps(value))
def lines(file,rows):Path(file).write_text(''.join(json.dumps(r)+'\n' for r in rows))
dump('config/current.json',dict(snapshot='demo',k=20,depth=20))
dump('config/insurers.json',[dict(name='Example Mutual',aliases=['Example Mutual'],id='example')])
Path('data/snapshot').write_text('demo')
ids=[x+'0'*10 for x in '06ce 23c7 2a81 607d 6e91 73b5 a75b d3fd df24 e6c4'.split()]
import pymupdf
manifest=[]
for j,p in enumerate(ids,1):
    name=f'Example Plan {j} (fictional)'
    wording=[('definition','Hospitalisation means admission to a hospital for at least 24 hours.'),
        ('waiting',f'The waiting period for dental treatment is {30+j} days from enrollment.'),
        ('benefit','Dental treatment after an accident is covered subject to the schedule.'),
        ('exclusion','Cosmetic dental procedures are excluded from coverage.'),
        ('condition','A written claim must include the original invoice.'),
        ('limit','The annual dental limit is 4000 fictional units.')]
    pages=[];units=[]
    with pymupdf.open() as pdf:
        for n,(tag,text) in enumerate(wording,1):
            page=pdf.new_page();page.insert_text((40,60),name);page.insert_text((40,100),text)
            pages.append(dict(text=text,page=n,tables=[]))
            units.append(dict(id=f'{p}:{n}:0',policy=p,page=n,text=text,offset=0,end=len(text),clause=str(n),section=tag,tags=[tag],table_row=None))
        file=f'data/{p}.pdf';Path(file).write_bytes(pdf.tobytes())
    dump(f'data/processed/{p}.json',dict(pages=pages,units=units))
    manifest.append(dict(id=p,snapshot='demo',name=name,product_name=name,insurer='Example Mutual',insurer_id='example',aliases=['Example Mutual'],file=file,uin=f'DEMO{j:02d}',version='demo',source='/api/pdf/'+p,sector='general',product_sector='health',type='health',category='health',subcategory='example',language='English',effective_date='',units=len(units),pages=len(pages),kind='wording'))
    lines(f'data/demo/{p}-structure.jsonl',[dict(text=u['text'],ids=[u['id']]) for u in units])
dump('data/manifest-demo.json',manifest)
dump('eval/v2/subset.json',dict(snapshot='demo',documents=ids))
dump('eval/v2/graph.json',dict(mentions=0))
for file in ['docs/upgrade/inactive.jsonl','eval/v2/lab.jsonl','eval/v2/questions.jsonl','eval/v2/triples.jsonl','eval/v2/reports/probes.jsonl']:lines(file,[])
shutil.copy(base/'docs/failures.csv','docs')
import numpy as np
from retrieval.index import model_id
from sentence_transformers import SentenceTransformer
model=SentenceTransformer(model_id,device='cpu',local_files_only='--download' not in sys.argv)
for p in ids:
    path=Path('data/demo/'+p+'-structure.npy')
    if not path.exists():
        values=[json.loads(s)['text'] for s in path.with_suffix('.jsonl').read_text().splitlines()]
        np.save(path,model.encode(values,normalize_embeddings=True))
if '--trace' in sys.argv:
    from agent.baseline import answer
    result=answer(ids[0],'What is the dental waiting period?')
    print(result['answer'],result['ms'])
    assert result['trace_saved']
elif '--prepare' not in sys.argv:
    import app,uvicorn
    # No proprietary benchmark, reranker or graph is bundled with the demo.
    if not app.recent('settings',1):app.save('settings',app.Settings(chat_bge=False).model_dump())
    uvicorn.run(app.app,host='127.0.0.1',port=8135,access_log=False)
