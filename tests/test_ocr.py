"""Image-only policy fixture and mixed-page persistence checks."""
import json,pymupdf as m
from test_uploads import client,turn
from agent import generation,uploads

def fixture_pdf(mixed=False):
    with m.open() as output,m.open() as original:
        for i,text in enumerate(['Example group insurance policy for testing only.',
                                 'The waiting period for dental treatment is 73 days from enrollment.',
                                 'Exclusions. Cosmetic procedures are excluded.']):
            source=original.new_page(width=600,height=780)
            source.insert_text((35,100),text,fontsize=15)
            page=output.new_page(width=600,height=780)
            if mixed and not i:page.insert_text((35,100),text)
            else:
                page.insert_image(page.rect,stream=source.get_pixmap(dpi=160).tobytes())
                assert not page.get_text().strip()
                if mixed:page.insert_text((35,30),'Policy schedule',fontsize=10)
        return output.tobytes()

def test_scans(client,monkeypatch):
    monkeypatch.setattr(generation,'health',lambda:{'models':{}})
    data=fixture_pdf()
    def send():return client.post('/api/uploads?name=scan.pdf',content=data,headers={'content-type':'application/pdf'}).json()
    item=send();key=item['id']
    assert item['ocr_pages']==[1,2,3] and not item['skipped']
    assert client.get('/api/uploads/'+key).content==data
    t=turn(client,'What is the dental waiting period?',upload=key)
    d=t['runs'][0]['documents'][0]
    assert '73 days' in d['response'] and d['citations'][0]['page']==2
    assert d['citations'][0]['method']=='ocr'
    import app
    app.sql("UPDATE user_pdf SET content=? WHERE id=?",('{"units":[]}',key))
    assert send()==item
    monkeypatch.setattr(uploads,'parse',lambda *args:1/0)
    assert send()==item and len(client.get('/api/uploads').json())==1

def test_mixed():
    content,pages,count=uploads.parse(fixture_pdf(True),'test')
    doc=json.loads(content)
    assert pages==3 and count>=3 and doc['ocr_pages']==[2,3]
    assert doc['pages'][0]['method']=='native'
    assert '73 days' in doc['pages'][1]['text']

if __name__=='__main__':
    from pathlib import Path
    Path('.runtime/ocr-policy.pdf').write_bytes(fixture_pdf())
