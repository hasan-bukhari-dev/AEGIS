from pathlib import Path
import pytest
from aegis_api.services.parser_registry import parse_document
from aegis_api.core.errors import AegisError

def test_text_and_csv(tmp_path: Path):
    txt=tmp_path/"a.txt"; txt.write_text("alpha\nbeta\n",encoding="utf-8")
    snap,_=parse_document(txt); assert snap["document_type"]=="TEXT"; assert snap["semantic_sha256"]
    csv=tmp_path/"a.csv"; csv.write_text("name,value\nx,24\n",encoding="utf-8")
    snap,_=parse_document(csv); assert snap["document_type"]=="CSV"; assert "CSV" in snap["clauses"]

def test_pdf_image_only_reports_ocr_required(tmp_path: Path):
    pypdf=pytest.importorskip("pypdf")
    writer=pypdf.PdfWriter(); writer.add_blank_page(width=100,height=100)
    path=tmp_path/"scan.pdf"
    with path.open("wb") as f: writer.write(f)
    with pytest.raises(AegisError) as exc: parse_document(path)
    assert exc.value.code=="PDF_OCR_REQUIRED"

def test_xlsx(tmp_path: Path):
    openpyxl=pytest.importorskip("openpyxl")
    p=tmp_path/"book.xlsx"; wb=openpyxl.Workbook(); ws=wb.active; ws.title="Ops"; ws["A1"]="Interval"; ws["B1"]=24; wb.save(p)
    snap,_=parse_document(p); assert snap["document_type"]=="EXCEL"; assert "SHEET:Ops" in snap["clauses"]

def test_pptx(tmp_path: Path):
    pptx=pytest.importorskip("pptx")
    prs=pptx.Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[1]); slide.shapes.title.text="Inspection"; slide.placeholders[1].text="Every 24 hours"
    p=tmp_path/"deck.pptx"; prs.save(p)
    snap,_=parse_document(p); assert snap["document_type"]=="POWERPOINT"; assert snap["clauses"]
