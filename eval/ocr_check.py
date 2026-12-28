"""Deterministic rasterization stress test, never a substitute for manual transcription."""
import re,time,json,unicodedata
from pathlib import Path
from collections import Counter
import pymupdf as m
from agent.ocr import read_page

def distance(a,b):
    # Unit-cost Levenshtein using a bit vector for the reference column.
    if not a:return len(b)
    masks={}
    for i,c in enumerate(a):masks[c]=masks.get(c,0)|(1<<i)
    score=len(a);high=1<<(score-1);pos=-1;neg=0
    for c in b:
        x=masks.get(c,0)|neg
        d=(((x&pos)+pos)^pos)|x
        ph=neg|~(d|pos);mh=pos&d
        score+=bool(ph&high)-bool(mh&high)
        ph=(ph<<1)|1
        pos=(mh<<1)|~(d|ph);neg=ph&d
    return score

def normalize(s):return ' '.join(unicodedata.normalize('NFKC',s).split())
def numbers(s):return Counter(re.findall(r'\d+(?:[,.]\d+)*%?',s))
def main():
    assert distance('kitten','sitting')==3 and distance('thirty','thirty')==0
    snap=Path('data/active').read_text().strip()
    policies=json.loads(Path('data/manifest-'+snap+'.json').read_text())
    rows=[]
    for insurer,n in [('lic',3),('nia',3),('ergo',3),('star',1)]:
        for r in sorted((r for r in policies if r['insurer_id']==insurer and r['kind']=='wording'),key=lambda r:r['id']):
            with m.open(r['file']) as pdf:
                for p in pdf:
                    text=normalize(p.get_text('text',sort=True))
                    gold=numbers(text)
                    if not (700<=len(text)<=5000 and gold.total()>=5):continue
                    with m.open() as scan:
                        page=scan.new_page(width=p.rect.width,height=p.rect.height)
                        page.insert_image(page.rect,stream=p.get_pixmap(dpi=160,colorspace=m.csGRAY).tobytes())
                        assert not page.get_text().strip()
                        t=time.perf_counter();data=read_page(page)
                        seconds=round(time.perf_counter()-t,3)
                    assert data['method']=='ocr'
                    result=normalize(data['text']);pred=numbers(result)
                    rows.append(dict(policy=r['id'],insurer=insurer,page=p.number+1,chars=len(text),edits=distance(text,result),numbers=gold.total(),matched=(gold&pred).total(),recognized=pred.total(),seconds=seconds))
                    print(rows[-1],flush=True)
                    n-=1;break
            if n==0:break
    assert len(rows)==10
    total={k:sum(x[k] for x in rows) for k in ('chars','edits','numbers','matched','recognized','seconds')}
    total.update(cer=total['edits']/total['chars'],numeric_recall=total['matched']/total['numbers'],numeric_precision=total['matched']/total['recognized'])
    print(total)
    Path('docs/ocr/quality.json').write_text(json.dumps(dict(snapshot=snap,reference='Native PDF text, machine reference only',total=total,rows=rows),indent=2))
if __name__=='__main__':main()
