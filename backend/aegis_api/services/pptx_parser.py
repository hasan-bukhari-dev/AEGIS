from __future__ import annotations
import time
from pathlib import Path
from aegis_api.core.errors import AegisError
from aegis_api.services.parser_common import finalize_snapshot, normalize

def parse_presentation(path: Path):
    started=time.perf_counter()
    try:
        from pptx import Presentation
        prs=Presentation(str(path))
        clauses={}
        para=0
        for slide_no,slide in enumerate(prs.slides,1):
            blocks=[]
            for shape_no,shape in enumerate(slide.shapes,1):
                shape_name=getattr(shape,"name",None) or f"Shape {shape_no}"
                if getattr(shape,"has_text_frame",False):
                    for p_no,p in enumerate(shape.text_frame.paragraphs,1):
                        text=normalize(p.text)
                        if text:
                            para+=1
                            blocks.append({"text":text,"location_type":"PowerPointShape","slide_number":slide_no,"shape_name":shape_name,"paragraph_number":para,"clause_paragraph_number":p_no})
                if getattr(shape,"has_table",False):
                    for r,row in enumerate(shape.table.rows,1):
                        for c,cell in enumerate(row.cells,1):
                            text=normalize(cell.text)
                            if text:
                                para+=1
                                blocks.append({"text":text,"location_type":"PowerPointTableCell","slide_number":slide_no,"shape_name":shape_name,"table_row":r,"table_column":c,"paragraph_number":para})
            clauses[f"SLIDE:{slide_no:06d}"]={"key":f"SLIDE:{slide_no:06d}","clause_no":str(slide_no),"title":f"Slide {slide_no}","order":slide_no-1,"blocks":blocks}
        props=prs.core_properties
        core={"modified_by":getattr(props,"last_modified_by",None),"modified_at":getattr(props,"modified",None).isoformat() if getattr(props,"modified",None) else None}
        return finalize_snapshot("POWERPOINT",clauses,core),(time.perf_counter()-started)*1000
    except AegisError: raise
    except Exception as exc:
        raise AegisError("PPTX_PARSE_FAILED",f"Cannot parse '{path.name}': {exc}",422) from exc
