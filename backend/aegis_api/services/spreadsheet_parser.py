from __future__ import annotations
import time
from pathlib import Path
from aegis_api.core.errors import AegisError
from aegis_api.services.parser_common import finalize_snapshot, normalize

def _display(v):
    if v is None: return ""
    if isinstance(v,float) and v.is_integer(): return str(int(v))
    return normalize(str(v))

def parse_spreadsheet(path: Path):
    started=time.perf_counter()
    try:
        from openpyxl import load_workbook
        keep_vba=path.suffix.lower()==".xlsm"
        formulas=load_workbook(path,read_only=True,data_only=False,keep_vba=keep_vba)
        values=load_workbook(path,read_only=True,data_only=True,keep_vba=keep_vba)
        clauses={}
        order=0
        para=0
        for ws_formula in formulas.worksheets:
            ws_value=values[ws_formula.title]
            blocks=[]
            for row in ws_formula.iter_rows():
                for cell in row:
                    fv=cell.value
                    vv=ws_value[cell.coordinate].value
                    if fv is None and vv is None: continue
                    para+=1
                    formula = str(fv) if isinstance(fv,str) and fv.startswith("=") else None
                    visible=_display(vv if formula is not None and vv is not None else fv)
                    if formula:
                        text=f"{cell.coordinate}: {visible} [formula: {formula}]" if visible else f"{cell.coordinate}: {formula}"
                    else:
                        text=f"{cell.coordinate}: {visible}"
                    blocks.append({
                        "text":text,"location_type":"SpreadsheetCell","sheet_name":ws_formula.title,
                        "cell_reference":cell.coordinate,"table_row":cell.row,"table_column":cell.column,
                        "paragraph_number":para,
                    })
            clauses[f"SHEET:{ws_formula.title}"]={"key":f"SHEET:{ws_formula.title}","clause_no":ws_formula.title,"title":f"Sheet {ws_formula.title}","order":order,"blocks":blocks}
            order+=1
        props=formulas.properties
        core={"modified_by":getattr(props,"lastModifiedBy",None),"modified_at":getattr(props,"modified",None).isoformat() if getattr(props,"modified",None) else None}
        formulas.close(); values.close()
        return finalize_snapshot("EXCEL",clauses,core),(time.perf_counter()-started)*1000
    except AegisError: raise
    except Exception as exc:
        raise AegisError("XLSX_PARSE_FAILED",f"Cannot parse '{path.name}': {exc}",422) from exc
