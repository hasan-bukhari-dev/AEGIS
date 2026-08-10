from __future__ import annotations

import html
import zipfile
from pathlib import Path


def _p(text: str, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{html.escape(style)}"/></w:pPr>' if style else ''
    return f'<w:p>{ppr}<w:r><w:t>{html.escape(text)}</w:t></w:r></w:p>'


def _table(rows: list[list[str]]) -> str:
    parts=['<w:tbl>']
    for row in rows:
        parts.append('<w:tr>')
        for cell in row:
            parts.append(f'<w:tc>{_p(cell)}</w:tc>')
        parts.append('</w:tr>')
    parts.append('</w:tbl>')
    return ''.join(parts)


def write_docx(path: Path, paragraphs: list[tuple[str, str | None]], *, tables: list[list[list[str]]] | None = None,
               modified_by: str = 'Fixture User', modified_at: str = '2026-08-08T08:00:00Z', extra_xml: str = '') -> Path:
    body=''.join(_p(text, style) for text,style in paragraphs)
    for table in tables or []:
        body += _table(table)
    body += extra_xml
    document=f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}<w:sectPr/></w:body></w:document>'''
    core=f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><cp:lastModifiedBy>{html.escape(modified_by)}</cp:lastModifiedBy><dcterms:modified xsi:type="dcterms:W3CDTF">{modified_at}</dcterms:modified></cp:coreProperties>'''
    content_types='''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>'''
    path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',content_types)
        z.writestr('word/document.xml',document)
        z.writestr('docProps/core.xml',core)
    return path


def base_doc(path: Path, **kwargs):
    return write_docx(path,[('4.2.3 Equipment Isolation','Heading1'),('Isolation shall be independently verified before maintenance begins.',None)],**kwargs)
