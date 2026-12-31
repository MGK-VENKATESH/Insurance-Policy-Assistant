"""Offline Docling layout and TableFormer pass. Native grids remain traceable."""
import argparse
import os
import time

os.environ.update(HF_HUB_OFFLINE="1",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="2")
from .store import ROOT, PILOT, POLICIES, MODELS, classify, clean, connect, grid, region, source

def converter():
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.layout_model_specs import DOCLING_LAYOUT_HERON
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
    from docling.datamodel.accelerator_options import AcceleratorOptions, AcceleratorDevice
    from docling.document_converter import DocumentConverter, PdfFormatOption
    options=PdfPipelineOptions(artifacts_path=(MODELS/"docling").resolve(),do_ocr=False)
    options.layout_options.model_spec=DOCLING_LAYOUT_HERON
    options.table_structure_options.mode=TableFormerMode.FAST
    options.table_structure_options.do_cell_matching=True
    options.accelerator_options=AcceleratorOptions(num_threads=2,device=AcceleratorDevice.CPU)
    return DocumentConverter(format_options={InputFormat.PDF:PdfFormatOption(pipeline_options=options)})

def bbox(b,h):
    if not b:
        return None
    a=b.to_top_left_origin(page_height=h)
    return [a.l,a.t,a.r,a.b]

def dimensions(data):
    # TableFormer may count a merged heading as one column while assigning
    # cells their physical offsets. Retain all offsets without shifting columns.
    rows,cols=data.num_rows,data.num_cols
    used=set()
    for cell in data.table_cells:
        r,c=cell.start_row_offset_idx,cell.start_col_offset_idx
        if r<0 or c<0 or (r,c) in used:
            return None
        used.add((r,c))
        rows=max(rows, r+1, cell.end_row_offset_idx)
        cols=max(cols, c+1, cell.end_col_offset_idx)
    if rows*cols>500000 or not used:
        return None
    return rows,cols


def insert(db,p,doc):
    for j,(item,_) in enumerate(doc.iterate_items()):
        if not getattr(item,"prov",None):
            continue
        prov=item.prov[0]
        n=prov.page_no
        h=doc.pages[n].size.height
        box=bbox(prov.bbox,h)
        if not box or len({a.page_no for a in item.prov})>1:
            continue
        suffix=f"docling:{j}"
        kind=item.label.value
        if kind=="table":
            data=item.data
            size=dimensions(data)
            if size is None:
                region(db,p,n,"unresolved_table",box,"","docling",suffix)
                print("Unresolved table",p,n,suffix,flush=True)
                continue
            height,width=size
            if size!=(data.num_rows,data.num_cols):
                print("Grid extent from offsets",p,n,suffix,height,width,flush=True)
            rows=[[None]*width for _ in range(height)]
            locations=[]
            headers=0
            for cell in data.table_cells:
                r,c=cell.start_row_offset_idx,cell.start_col_offset_idx
                rows[r][c]=cell.text
                if cell.column_header and r<=headers:
                    headers=max(headers,cell.end_row_offset_idx)
                bounds=bbox(cell.bbox,h)
                if bounds:
                    a,b,A,B=bounds
                    if not (0<=a<A<=doc.pages[n].size.width+1 and 0<=b<B<=h+1):
                        print("Invalid cell coordinates",p,n,suffix,r,c,flush=True)
                        bounds=None
                locations.append((r,c,bounds,cell.row_span,cell.col_span))
            body="\n".join(" | ".join(clean(x) for x in row) for row in rows)
            rid=region(db,p,n,classify(body,True),box,body,"docling",suffix)
            notes=[clean(x.text) for x in (docref.resolve(doc) for docref in item.footnotes) if hasattr(x,"text")]
            grid(db,rid,rows,notes,locations,headers or 1)
        elif kind=="picture":
            region(db,p,n,"figure",box,item.caption_text(doc),"docling",suffix)
        elif hasattr(item,"text") and clean(item.text):
            tag=classify(item.text)
            region(db,p,n,kind if tag=="paragraph" else tag,box,clean(item.text),"docling",suffix)

def run(policies):
    failures=[]
    engine=None
    with connect(True) as db:
        for p in policies:
            if (ROOT.parent/"pause").exists():
                raise SystemExit("Paused before the next edition. Resume with bash ops/v7_build.sh expand")
            rows=db.execute("SELECT parser,rotation FROM pages WHERE policy=?",(p,)).fetchall()
            if len(rows)!=POLICIES[p]["pages"]:
                raise RuntimeError(f"Render all pages for {p} first")
            if all(r[0]=="docling" for r in rows):
                continue
            if any(r[1] for r in rows):
                print("Rotated PDF kept on native coordinates",p,flush=True)
                continue
            start=time.monotonic()
            if engine is None:
                engine=converter()
            try:
                result=engine.convert(source(p))
                if result.status.value!="success" or len(result.document.pages)!=len(rows):
                    raise ValueError("Incomplete layout")
                with db:
                    insert(db,p,result.document)
                    db.execute("UPDATE pages SET parser='docling' WHERE policy=?",(p,))
            except Exception as exc:
                # Each edition commits as a unit. Preserve native data and retry
                # failed editions on the next run without duplicating row chunks.
                print("Docling failed",p,type(exc).__name__,flush=True)
                failures.append(p)
                continue
            print("Docling",p,len(rows),round(time.monotonic()-start,2),flush=True)
            del result
    if failures:
        raise RuntimeError("Docling failed for "+", ".join(failures))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--all",action="store_true")
    parser.add_argument("--policy",choices=list(POLICIES))
    a=parser.parse_args()
    run([a.policy] if a.policy else POLICIES if a.all else PILOT)
