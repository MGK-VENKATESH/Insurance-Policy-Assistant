"""Build a private OCR and layout supplement without mutating frozen indexes."""
from pathlib import Path
import csv,json,pymupdf as pdf
import live_corpus as live
from agent.ocr import read_page
from corpus import read
from collections import Counter

def main():
    out=Path('data/v5-review')/live.snap
    out.mkdir(parents=True,exist_ok=True)
    audit=[];profile=[];tables=0
    for key,r in live.policies.items():
        doc=live.load(key);layout=[]
        with pdf.open(r['file']) as src:
            for pg in doc['pages']:
                n=pg['page']
                if pg.get('scan'):
                    page=src[n-1]
                    layer=read_page(page)
                    if layer['method']=='native':
                        # Force recognition for sparse pages that contain a text overlay.
                        from agent.ocr import DATA
                        tp=page.get_textpage_ocr(full=True,dpi=200,tessdata=str(DATA),language='eng')
                        layer=dict(method='ocr',text=' '.join(page.get_text(textpage=tp).split()))
                    status='candidate' if len(layer['text'])>len(pg['text'].strip())+20 else 'no substantial gain'
                    audit.append([key,n,len(pg['text'].strip()),len(layer['text']),status,''])
                    layout.append(dict(kind='scan',page=n,**layer))
                for t in pg['tables']:
                    rows=t.get('rows',[])
                    if not rows:continue
                    tables+=1
                    layout.append(dict(kind='table',page=n,original=t,header_candidate=rows[0],body=rows[1:]))
        if layout:(out/(key+'.json')).write_text(json.dumps(layout,ensure_ascii=False))
        profile.append([key,r['insurer_id'],r['kind'],r['pages'],r['language'],r['scan_flags'],r['image_pages'],r['tables'],r['units'],r['version']])
    for filename,header,rows in [('scan-review','policy,page,original_chars,ocr_chars,status,reviewer_decision',audit),('profile','policy,issuer,type,pages,language,scan_flags,image_pages,tables,intervals,edition',profile)]:
        with open('docs/v5/'+filename+'.csv','w',newline='') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow(header.split(','));w.writerows(rows)
    print(len(profile),len(audit),Counter(r[4] for r in audit),tables)
if __name__=='__main__':main()
