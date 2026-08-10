from __future__ import annotations
from pathlib import Path
from aegis_api.services.docx_parser import parse_docx
from aegis_api.services.pdf_parser import parse_pdf
from aegis_api.services.spreadsheet_parser import parse_spreadsheet
from aegis_api.services.pptx_parser import parse_presentation
from aegis_api.services.text_parser import parse_text
from aegis_api.services.parser_common import SUPPORTED_EXTENSIONS, unsupported

def parse_document(path: Path):
    ext=path.suffix.lower()
    if ext in {".docx",".docm"}: return parse_docx(path)
    if ext==".pdf": return parse_pdf(path)
    if ext in {".xlsx",".xlsm"}: return parse_spreadsheet(path)
    if ext in {".pptx",".pptm"}: return parse_presentation(path)
    if ext in {".txt",".md",".csv"}: return parse_text(path)
    return unsupported(path)
