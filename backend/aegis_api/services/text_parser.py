from __future__ import annotations
import csv, io, time
from pathlib import Path
from aegis_api.core.errors import AegisError
from aegis_api.services.parser_common import finalize_snapshot, normalize

def _read(path: Path):
    last=None
    for enc in ("utf-8-sig","utf-8","utf-16","cp1252"):
        try: return path.read_text(encoding=enc)
        except UnicodeError as exc: last=exc
    raise last

def parse_text(path: Path):
    started=time.perf_counter()
    try:
        ext=path.suffix.lower()
        raw=_read(path)
        clauses={}
        para=0
        if ext==".csv":
            rows=list(csv.reader(io.StringIO(raw)))
            blocks=[]
            for r,row in enumerate(rows,1):
                for c,value in enumerate(row,1):
                    text=normalize(value)
                    if not text: continue
                    para+=1
                    col=""
                    n=c
                    while n:
                        n,rem=divmod(n-1,26); col=chr(65+rem)+col
                    ref=f"{col}{r}"
                    blocks.append({"text":f"{ref}: {text}","location_type":"CsvCell","cell_reference":ref,"table_row":r,"table_column":c,"paragraph_number":para})
            clauses["CSV"]={"key":"CSV","clause_no":"CSV","title":"CSV data","order":0,"blocks":blocks}
            dtype="CSV"
        else:
            blocks=[]
            for i,line in enumerate(raw.splitlines(),1):
                text=normalize(line)
                if not text: continue
                para+=1
                blocks.append({"text":text,"location_type":"TextLine","line_start":i,"line_end":i,"paragraph_number":para})
            clauses["TEXT"]={"key":"TEXT","clause_no":None,"title":"Text document","order":0,"blocks":blocks}
            dtype="MARKDOWN" if ext==".md" else "TEXT"
        return finalize_snapshot(dtype,clauses,{}),(time.perf_counter()-started)*1000
    except Exception as exc:
        raise AegisError("TEXT_PARSE_FAILED",f"Cannot parse '{path.name}': {exc}",422) from exc
