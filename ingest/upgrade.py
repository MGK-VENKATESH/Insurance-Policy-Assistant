"""Build a release from the reviewed archive and explicitly classified additions."""
from ingest.audit import old,report
from ingest.parse import parse,norm,digest
from ingest.units import segment
from retrieval.index import D,read,write,embed,tokens,np
from pathlib import Path
from urllib.parse import urlsplit
import re,json,time,shutil
registry={x['id']:x for x in json.load(open('config/insurers.json'))}
titles="""3845f3 property Bharat Sookshma Udyam Suraksha
404e5d accident my:Credit Personal Accident (Group)
c64901 engineering Civil Engineering Completed Risk
dbadeb hospital-cash Hospital Daily Cash Rider
7a8f93 liability Public Liability
80ef7f fire Standard Fire and Special Perils Commercial
60d98a health my: Optima Secure
e16659 motor Private Car Liability
c67551 cyber Cyber Security Insurance
70cd6b travel TravelX
341984 liability Product Liability
343ea3 home Bharat Griha Raksha Plus Long Term
ba5ba3 cyber Cyber Sachet
b87b40 motor Compulsory Personal Accident under Motor
ba778f commercial Home Credit Assure
73438c accident Essential Personal Accident
f55c73 accident Individual Personal Accident Rider
e0fda7 group-health Group Mediclaim
f645a6 commercial Card Sure Package
cc8169 commercial Business Secure
bb00c2 marine Marine Cargo Open Policy
9d443e motor Two Wheeler Liability Only 5 Years
c3f91e crop Crop Insurance
273b25 motor Two Wheeler Bundled
15835a credit Trade Credit"""
labels={i:(c,n) for i,c,n in (s.split(' ',2) for s in titles.splitlines())}
def classify(r):
    name=r['name'].lower();cat=r['type']
    if cat=='life' and (r['uin'] or '').startswith('512L'):return 'unit-linked'
    for pat,c in [('rider','rider'),('griha|bgr','home'),('money back|money-back','money-back'),('whole life','whole-life'),('endowment','endowment'),('term insurance|term plan|tech.term|yuva term','term'),('senior citizen','senior-health'),('top.up','top-up'),('group mediclaim','group-health'),('family floater','family-health'),('personal accident','accident')]:
        if re.search(pat,name):return c
    return cat
def describe(r,org,pages,category):
    reg=registry[org]
    assert urlsplit(r['source']).hostname.endswith('.'+reg['domain'])
    # The broad product family comes from the source and product, independently of issuer sector.
    family=('life' if r['type'] in ('pension','group','life') else 'health' if r['type'] in ('group-health','health','hospital-cash','accident') else 'general')
    r.update(product_sector=family,insurer_id=org,insurer=reg['name'],aliases=reg['aliases'],sector=reg['sector'],category=category,
        subcategory=category if category not in ('life','health','rider') else (r['type']+' rider' if category=='rider' else None),
        product_name=r['name'],product_type=category,publication_date=r.get('publication_date'),active=True,
        text_length=sum(len(x['text']) for x in pages),source_verified='official catalogue and local copy' if org=='star' else 'issuer domain',duplicate_status='screened')
def build():
    audit=read(report/'audit.jsonl');inactive=[x for x in audit if x['status']!='retained']
    rows=[];docs={};seen=set();grams={}
    for r in json.loads((D/f'manifest-{old}.json').read_text()):
        p=r['id']
        if any(x['id']==p for x in inactive):continue
        pages=json.loads((D/old/f'{p}.json').read_text())['pages']
        describe(r,'lic' if 'licindia.in' in r['source'] else 'nia',pages,classify(r))
        rows.append(r);seen.update([r['sha256'],r['text_hash']])
        grams[p]=shingles(pages)
    for f in sorted((D/'official').glob('*.json')):
        m=json.loads(f.read_text());org=m['issuer'];key=f.stem[:6]
        issue={'d39a69':'customer information sheet','4ed597':'prospectus'}.get(key)
        if org=='star' and 'Comprehensive' in m['url']:labels[key]=('health','Star Comprehensive Insurance Policy')
        if key=='cc8169':
            inactive.append(dict(**m,status='quarantined',reason='Business Secure has control characters in 405 of 2395 extracted units. Review fonts and OCR.'));continue
        if key not in labels:
            inactive.append(dict(**m,status='excluded' if issue else 'quarantined',reason=issue or 'await classification'));continue
        category,title=labels[key]
        cache=D/'93c74444424e';p=m['sha256'][:14]
        if (cache/f'{p}.json').exists():
            r=next(x for x in json.loads((D/'manifest-93c74444424e.json').read_text()) if x['id']==p)
            r.pop('snapshot',None)
            pages=json.loads((cache/f'{p}.json').read_text())['pages']
        else:r,pages,_=parse(f)
        assert m['sha256']==r['sha256']==digest(f.with_suffix('.pdf').read_bytes())
        units=segment(p,pages);text=' '.join(norm(pg['text']) for pg in pages)
        g=shingles(pages)
        sim,peer=max((len(g&b)/len(g|b),k) for k,b in grams.items() if g or b)
        if sim>.95 or seen.intersection([r['sha256'],r['text_hash']]) or not units or r['status']!='parsed':
            inactive.append(dict(**m,status='quarantined',reason='duplicate or parsing review',nearest=peer,similarity=sim));continue
        grams[p]=g;seen.update([r['sha256'],r['text_hash']])
        code=re.search(r'\b(?:(?:HDF|SHA|HDH|APO|HDE)[A-Z]{3,7}\d{4,6}|IRDAN\d{3}[A-Z]{2,5}\d{4})V\d{5,8}\b',text)
        r.update(type=category,name=title,kind='rider' if 'Rider' in title else 'wording',units=len(units),uin=code[0] if code else None,version=re.search('V..',code[0])[0] if code else None,
            historical=None,license=m['terms'],origin=m.get('origin','issuer download'),nearest_prior=peer,jaccard=round(sim,5),unit_hash=digest(json.dumps(units).encode()))
        describe(r,org,pages,category);docs[p]=dict(pages=pages,units=units);rows.append(r)
        print('parsed',title,len(units),r['uin'],flush=True)
    write(report/'inactive.jsonl',inactive)
    snap=digest(json.dumps(rows,sort_keys=True).encode())[:12];root=D/snap;root.mkdir(exist_ok=True)
    print('release',snap,len(rows),flush=True)
    for r in rows:
        p=r['id'];r['snapshot']=snap;base=root/f'{p}-structure';t=time.monotonic()
        if (root/f'{p}.ready').exists():continue
        path=root/f'{p}.json'
        if p in docs:path.write_text(json.dumps(docs[p]))
        else:shutil.copyfile(D/old/path.name,path)
        units=json.loads(path.read_text())['units'];chunks=[]
        for u in units:
            chunks.append(dict(text=u['text'],ids=[u['id']],policy=p,insurer_id=r['insurer_id'],version=r['version'],category=r['category'],page=u['page'],section=u['section'],clause=u['clause'],tags=u['tags'],snapshot=snap))
        write(base.with_suffix('.jsonl'),chunks)
        write(root/f'{p}.bm25',[tokens(u['text']) for u in units])
        target=base.with_suffix('.npy')
        if p in docs and (cache/target.name).exists():
            assert [c['text'] for c in read(cache/base.with_suffix('.jsonl').name)]==[u['text'] for u in units]
            shutil.copyfile(cache/target.name,target)
        elif p in docs:np.save(target,embed([u['text'] for u in units]))
        else:
            assert [c['text'] for c in read(D/old/base.with_suffix('.jsonl').name)]==[u['text'] for u in units]
            shutil.copyfile(D/old/target.name,target)
        v=np.load(target);assert v.shape==(len(units),384) and np.allclose(np.linalg.norm(v,axis=1),1,atol=.0001)
        (root/f'{p}.ready').write_text(str(time.monotonic()-t))
        if p in docs:print('indexed',r['name'],flush=True)
    (D/f'manifest-{snap}.json').write_text(json.dumps(rows,indent=2))
    (D/'active.tmp').write_text(snap);(D/'active.tmp').replace(D/'active')
def shingles(pages):
    a=re.findall('[a-z0-9]+',' '.join(x['text'] for x in pages).lower())
    return set(map(hash,zip(*(a[i:] for i in range(5)))))
if __name__=='__main__':build()
