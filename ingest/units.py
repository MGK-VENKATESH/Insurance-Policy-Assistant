"""Index source sentences, enumerated conditions and schedule entries once per edition.
All intervals refer to characters of the original extracted page. Never pad the index.
"""
import re,json
from pathlib import Path
from ingest.parse import norm,tags
from collections import Counter
# Dotted identifiers, enumerations and sentences. Exclude decimals and abbreviations.
boundary=re.compile(r'(?m)^[ \t]*(?=(?:\(?[a-zA-ZivxIVX]{1,4}[.)]|\d{1,3}(?:\.\d+){0,4}[.)]?|[•●▪])\s+)|(?<=[;!?])\s+|(?<=\.)\s+(?=[A-Z(“"\d])|(?<=:)\s+(?=[A-Z(“"\d])|\n[ \t]*\n')
abbr=re.compile(r'(?i)\b(?:Mr|Mrs|Dr|Prof|Ms|Ltd|Co|e\.g|i\.e|Rs|No|Sr|Sl|sec|w\.e\.f|p\.a|viz|Regd|Govt|Pvt|Dept|Ref|Smt|Shri|etc|\d{1,2}|[a-z])\.$')
def segment(pid,pages):
    units=[];seen=set();section='';clause=''
    freq=Counter(norm(line) for pg in pages for line in set(pg['text'].splitlines()))
    for pg in pages:
        n=pg['page'];t=pg['text']
        cuts={0,len(t)}
        for m in boundary.finditer(t):
            if m.start() and abbr.search(t[max(0,m.start()-12):m.start()]):continue
            cuts.add(m.end())
        # Remove repeated running headers and page folios, preserving original offsets.
        skip=set()
        for line in re.finditer(r'(?m)^.+$',t):
            txt=norm(line[0])
            if not txt:continue
            if re.search(r'(?i)\bpage\s+\d+\s*(?:of|/)\s*\d+',txt) or (len(txt)<150 and freq[txt]>=max(4,len(pages)*.6) and (line.start()<200 or line.end()>len(t)-130)):
                cuts.update([line.start(),line.end()]);skip.add(line.start())
        # Only index tabular rows that map to one unbroken interval on this page.
        # Replace internal sentence cuts so row and prose can never overlap.
        table_rows={}
        words=list(re.finditer(r'\S+',t))
        starts={};ends={};pos=0
        for word in words:
            starts[pos]=word.start();pos+=len(word[0]);ends[pos]=word.end();pos+=1
        text=norm(t)
        for j,tab in enumerate(pg['tables']):
            rows=tab.get('rows',[])
            if len(rows)<2:continue
            cursor=0
            for k,row in enumerate(rows):
                value=norm(' '.join(cell for cell in row if cell))
                if len(value)<15 or len(re.findall('[A-Za-z]{2,}',value))<2:continue
                ix=text.find(value,cursor)
                if ix not in starts or ix+len(value) not in ends:continue
                cursor=ix+len(value)
                l,h=starts[ix],ends[cursor]
                if any(l<right and h>left for left,right in table_rows):continue
                cuts={x for x in cuts if x<=l or x>=h}|{l,h}
                table_rows[l,h]=[j,k]
        edges=sorted(cuts)
        for a,b in zip(edges,edges[1:]):
            if a in skip:continue
            txt=norm(t[a:b])
            m=re.match(r'^(\d+(?:\.\d+){0,4})[.)]?\s+[A-Za-z]',txt)
            if m:clause=m[1]
            if len(txt)<100 and re.search(r'(?i)^(?:part [a-g]\b|\d*\.?\s*(?:definitions|conditions|benefits|exclusions|waiting periods|surrender|policy schedule)\b)',txt):section=txt
            key=txt.casefold()
            if key in seen or ((a,b) not in table_rows and (len(txt)<30 or len(re.findall(r'[A-Za-z]{2,}',txt))<3)):continue
            if re.fullmatch(r'(?i)(?:life insurance corporation of india|the new india assurance co\.? ltd\.?|policy document.{0,80})',txt):continue
            seen.add(key)
            units.append(dict(id=f'{pid}:{n}:{a}',policy=pid,page=n,offset=a,end=b,clause=clause,section=section,text=txt,tags=tags(txt),table_row=table_rows.get((a,b))))
    return units
if __name__=='__main__':
    from corpus import *
    for folder in [D/'lic/pages',D/'processed']:
        total=[]
        for f in folder.glob('*.json'):
            doc=json.loads(f.read_text())
            total.append(len(segment(f.stem,doc['pages'] if isinstance(doc,dict) else doc)))
        print(folder,len(total),sum(total),flush=True)
