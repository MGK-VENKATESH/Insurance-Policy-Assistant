"""Offline English OCR using the Tesseract engine bundled with PyMuPDF."""
from pathlib import Path
import re,math,threading
pdf_lock=threading.Lock()
from fastapi import HTTPException

DATA=Path(__file__).resolve().parents[1]/'.runtime/tessdata'
VERSION=2

def read_page(page):
    """Prefer native text. Read the full rendered page when a scan has only a header."""
    native=' '.join(page.get_text('text',sort=True).split())
    area=max(1,page.rect.get_area())
    images=page.get_image_info()
    fraction=sum((page.rect & img['bbox']).get_area() for img in images)/area
    sparse=len(re.findall(r'[a-zA-Z]{2,}',native))<16
    broken=native.count('\ufffd')>max(2,len(native)//20)
    scan=broken or (not native and (images or page.get_drawings())) or (fraction>.20 and sparse)
    if not scan:
        return dict(text=native,method='native' if native else 'empty')
    if not (DATA/'eng.traineddata').is_file():
        raise HTTPException(503,'English OCR data is missing. Run bash ops/ocr.sh from the project folder.')
    # Cap the raster size for unusual page formats before passing it to Tesseract.
    dpi=min(250,int(72*math.sqrt(9000000/area)),int(72*6000/max(1,page.rect.width,page.rect.height)))
    if dpi<30:raise HTTPException(422,'This scan has an oversized page. Resize it to a standard paper size first.')
    try:
        layer=page.get_textpage_ocr(full=True,language='eng',dpi=dpi,tessdata=str(DATA))
        text=' '.join(page.get_text('text',textpage=layer,sort=True).split())
    except Exception as error:
        raise HTTPException(422,f'OCR failed on PDF page {page.number+1}. Try a clearer copy.') from error
    if not re.search(r'[A-Za-z]{3,}',text):
        return dict(text='',method='unreadable')
    return dict(text=text,method='ocr',dpi=dpi)
