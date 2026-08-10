from __future__ import annotations
import time
from pathlib import Path
from aegis_api.core.errors import AegisError
from aegis_api.services.parser_common import finalize_snapshot, normalize

def parse_pdf(path: Path):
    started=time.perf_counter()
    try:
        from pypdf import PdfReader
        reader=PdfReader(str(path))
        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0:
                    raise AegisError("PDF_ENCRYPTED","Encrypted PDF cannot be parsed without a password.",422)
            except AegisError: raise
            except Exception:
                raise AegisError("PDF_ENCRYPTED","Encrypted PDF cannot be parsed without a password.",422)
        clauses={}
        text_blocks=0
        para=0
        for i,page in enumerate(reader.pages,1):
            try: raw=page.extract_text() or ""
            except Exception as exc:
                raise AegisError("PDF_PARSE_FAILED",f"Cannot extract page {i} from '{path.name}': {exc}",422) from exc
            lines=[normalize(x) for x in raw.splitlines() if normalize(x)]
            blocks=[]
            for line_no,text in enumerate(lines,1):
                para+=1; text_blocks+=1
                blocks.append({"text":text,"location_type":"PdfPage","page_number":i,"line_start":line_no,"line_end":line_no,"paragraph_number":para})
            if blocks:
                clauses[f"PDF:PAGE:{i:06d}"]={"key":f"PDF:PAGE:{i:06d}","clause_no":str(i),"title":f"Page {i}","order":i-1,"blocks":blocks}
        if not text_blocks:
            raise AegisError("PDF_OCR_REQUIRED",f"'{path.name}' contains no extractable text. OCR is required for image-only/scanned PDFs.",422)
        meta=getattr(reader,"metadata",None) or {}
        core={"modified_by":getattr(meta,"author",None) if meta else None,"modified_at":None}
        return finalize_snapshot("PDF",clauses,core),(time.perf_counter()-started)*1000
    except AegisError: raise
    except Exception as exc:
        raise AegisError("PDF_PARSE_FAILED",f"Cannot parse '{path.name}': {exc}",422) from exc
