"""Narrow, read-only benefits table pilot. The two daily rates share a PDF cell."""
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
import pymupdf as pdf

from agent.ocr import pdf_lock
from retrieval.contract import checked
import live_corpus as live

router = APIRouter()
POLICY = '46915f85ad9db8'
UIN = 'NIAHLIP21315V022021'
DIGEST = '46915f85ad9db8fe0b747680845f49f79eb84e5828fec72e77dd355086709ac6'
GRID = '51be970c5d4636c94fdbef4bc682257d2eb25084e9d2b4ab09fc06e89418df33'
TABLE = POLICY + ':page:8:table:0'
Benefit = Literal['room','icu']


class Request(BaseModel):
    model_config = ConfigDict(extra='forbid')
    policy: str = ''
    benefit: Benefit = 'room'
    sum_insured: int | None = Field(None, strict=True, gt=0, le=9999999999)


def require(condition):
    if not condition:
        raise ValueError('Unverified table evidence')


def parse(rows, benefit):
    # Never infer column meanings on a different grid, even under a similar name.
    require(sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest() == GRID)
    require(rows[0][-1] == 'Limits' and rows[1][0] == 'A')
    line = 0 if benefit == 'room' else 1
    label = ('A(i) · Room rent', 'A(ii) · ICU / ICCU')[line]
    rates = re.findall(r'Up to (\d+)% of Sum Insured per day', rows[1][2])
    cap = re.search(r'Overall limit: (\d+)% of the Sum Insured', ' '.join(rows[1][2].split()))
    require(len(rates) == 2 and cap)
    return label, rows[1][2].splitlines()[line], int(rates[line]), int(cap[1])


def evidence(benefit, image=False):
    policy = live.policies[POLICY]
    require(policy['uin'] == UIN and policy['sha256'] == DIGEST)
    source = Path(policy['file']).read_bytes()
    require(sha256(source).hexdigest() == DIGEST)
    db = Path('data/v62') / live.snap / 'elements.sqlite'
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        require(con.execute('SELECT snapshot FROM release').fetchall()==[(live.snap,)])
        record = con.execute("""SELECT detail,bbox FROM elements WHERE id=? AND policy=?
                                AND kind='table' AND page=8""", (TABLE,POLICY)).fetchone()
        require(record)
    info = json.loads(record[0])
    label, phrase, rate, overall = parse(info['rows'], benefit)
    require(POLICY+':8:1186' in info['source_ids'])
    units = checked(POLICY)
    cites = []
    with pdf_lock, pdf.open(stream=source,filetype='pdf') as doc:
        page = doc[7]
        table = page.find_tables(strategy='lines_strict').tables[0]
        require(table.extract()==info['rows'] and list(table.bbox)==json.loads(record[1]))
        cell = pdf.Rect(table.rows[1].cells[2])
        matches = [box for box in page.search_for(phrase) if cell.contains(box)]
        require(len(matches)==1)
        for suffix, title in [('8:1152','Header'), ('8:1186','Row A'), ('8:863','Scope of cover'),
                              ('9:70','Illness and surgery limits'), ('9:175','Charges included'),
                              ('23:1413','Expenses and exclusions'), ('25:572','Room charge list')]:
            key = POLICY+':'+suffix
            unit = units[key]
            raw = doc[unit['page']-1].get_text()
            require(' '.join(raw[unit['offset']:unit['end']].split()) == unit['text'])
            cites.append(dict(id=key,title=title,page=unit['page'],text=unit['text'],
                              url=f"/api/pdf/{POLICY}#page={unit['page']}"))
        if image:
            # Annotate an in-memory rendering only. Keep the issuer PDF byte-identical.
            page.draw_rect(cell,color=(0,.43,.38),width=1.4)
            page.draw_rect(matches[0],color=None,fill=(1,.78,.1),fill_opacity=.38)
            clip = pdf.Rect(table.bbox) + (-5,-8,5,6)
            return page.get_pixmap(matrix=pdf.Matrix(2,2),clip=clip).tobytes('png')
    return dict(policy=POLICY,uin=UIN,insurer=policy['insurer'],snapshot=live.snap,
                element=TABLE,clause='3.1.1',page=8,row=label,column='Limits',quote=phrase,
                cell_bbox=list(cell),phrase_bbox=list(matches[0]),rate_pct=rate,overall_pct=overall,
                sources=cites,preview='/api/v6/room-rent/preview?benefit='+benefit)


def verified(benefit, image=False):
    try:
        return evidence(benefit, image)
    except (ValueError, TypeError, OSError, IndexError, KeyError, RuntimeError, sqlite3.Error) as exc:
        raise HTTPException(503,'Cannot verify this PDF and table. Recheck the local snapshot and element index.') from exc


@router.post('/api/v6/room-rent')
def lookup(request: Request, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return calculate(request)


def calculate(request: Request):
    if not request.policy:
        return dict(status='clarify',message='Select the exact policy edition from the schedule.')
    if request.policy != POLICY:
        raise HTTPException(404,'This table is available only for the listed edition.')
    item = verified(request.benefit)
    if request.sum_insured is None:
        return dict(**item,status='clarify',message='Enter the sum insured from your schedule in whole rupees to calculate the daily limit.')
    def amount(percent):
        return format(Decimal(request.sum_insured)*percent/100, '.2f')
    return dict(**item,status='calculated',daily_inr=amount(item['rate_pct']),
                overall_inr=amount(item['overall_pct']),
                message='These are wording limits. Eligibility, actual expenses and other sublimits can reduce the amount.')


@router.get('/api/v6/room-rent/preview')
def preview(benefit: Benefit='room'):
    return Response(verified(benefit,True),media_type='image/png',headers={'Cache-Control':'no-store'})
