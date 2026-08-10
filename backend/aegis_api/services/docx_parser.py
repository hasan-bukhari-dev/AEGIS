from __future__ import annotations

import hashlib
import json
import re
import time
import zipfile
from datetime import datetime
from pathlib import Path
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from aegis_api.core.errors import AegisError

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC = "http://purl.org/dc/elements/1.1/"
DCT = "http://purl.org/dc/terms/"
NS = {"w": W, "cp": CP, "dc": DC, "dcterms": DCT}

CLAUSE_RES = [
    re.compile(r"^\s*((?:\d+)(?:\.\d+)*)(?:\s*[.):-]\s*|\s+)(.+?)\s*$"),
    re.compile(r"^\s*((?:[A-Z])(?:\.\d+)+)(?:\s*[.):-]\s*|\s+)(.+?)\s*$"),
]
ANNEX_RE = re.compile(r"^\s*((?:Annex|Appendix)\s+[A-Z0-9]+)(?:\s*[.):-]\s*|\s+)?(.*?)\s*$", re.I)


def normalize(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def visible_text(element: ET.Element) -> str:
    out: list[str] = []
    for node in element.iter():
        if node.tag == f"{{{W}}}t" and node.text:
            out.append(node.text)
        elif node.tag == f"{{{W}}}tab":
            out.append("\t")
        elif node.tag in {f"{{{W}}}br", f"{{{W}}}cr"}:
            out.append("\n")
    return normalize("".join(out))


def paragraph_style(paragraph: ET.Element) -> str:
    props = paragraph.find("w:pPr", NS)
    if props is None:
        return ""
    style = props.find("w:pStyle", NS)
    return "" if style is None else style.attrib.get(f"{{{W}}}val", "")


def identify_heading(text: str, style: str, heading_index: int):
    text = normalize(text)
    if not text:
        return None
    annex = ANNEX_RE.match(text)
    if annex:
        number = normalize(annex.group(1)).upper()
        return number, normalize(annex.group(2)), f"CLAUSE:{number}"
    for pattern in CLAUSE_RES:
        m = pattern.match(text)
        if not m:
            continue
        number, title = m.group(1), normalize(m.group(2))
        likely = style.lower().startswith("heading") or "." in number or len(title.split()) >= 2 or (number.isdigit() and int(number) <= 50)
        if likely:
            return number, title, f"CLAUSE:{number}"
    if style.lower().startswith("heading"):
        return f"HEADING-{heading_index:03d}", text, f"HEADING:{heading_index:03d}:{text.lower()}"
    return None


def _core_properties(archive: zipfile.ZipFile) -> dict:
    result = {"modified_by": None, "modified_at": None}
    try:
        root = ET.fromstring(archive.read("docProps/core.xml"))
        editor = root.find("cp:lastModifiedBy", NS)
        modified = root.find("dcterms:modified", NS)
        if editor is not None and editor.text:
            result["modified_by"] = editor.text.strip()
        if modified is not None and modified.text:
            raw = modified.text.strip().replace("Z", "+00:00")
            try:
                result["modified_at"] = datetime.fromisoformat(raw).isoformat()
            except ValueError:
                result["modified_at"] = modified.text.strip()
    except Exception:
        pass
    return result


def semantic_payload(snapshot: dict) -> dict:
    """Return content-only payload. Core properties intentionally excluded."""
    return {"schema_version": snapshot["schema_version"], "clauses": snapshot["clauses"]}


def semantic_sha256(snapshot: dict) -> str:
    payload = json.dumps(semantic_payload(snapshot), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_docx(path: Path) -> tuple[dict, float]:
    started = time.perf_counter()
    try:
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
            core = _core_properties(archive)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, DefusedXmlException, OSError) as exc:
        raise AegisError("DOCX_PARSE_FAILED", f"Cannot parse '{path.name}': {exc}", 422) from exc

    body = root.find("w:body", NS)
    clauses: dict[str, dict] = {}
    current_key = "PREAMBLE"
    current_number = "PREAMBLE"
    current_title = "Document preamble"
    paragraph_number = 0
    clause_paragraph_number = 0
    heading_index = 0
    clause_order = 0
    table_number = 0
    heading_key_counts: dict[str, int] = {}

    def ensure_clause() -> dict:
        nonlocal clause_order
        if current_key not in clauses:
            clauses[current_key] = {
                "key": current_key,
                "clause_no": current_number,
                "title": current_title,
                "order": clause_order,
                "blocks": [],
            }
            clause_order += 1
        return clauses[current_key]

    def add_block(text: str, style: str, location: dict) -> None:
        nonlocal paragraph_number, clause_paragraph_number
        text = normalize(text)
        if not text:
            return
        paragraph_number += 1
        clause_paragraph_number += 1
        ensure_clause()["blocks"].append({
            "text": text,
            "paragraph_number": paragraph_number,
            "clause_paragraph_number": clause_paragraph_number,
            "paragraph_style": style,
            "location_type": location.get("location_type", "Paragraph"),
            "table_number": location.get("table_number"),
            "table_row": location.get("table_row"),
            "table_column": location.get("table_column"),
            "cell_paragraph": location.get("cell_paragraph"),
        })

    if body is not None:
        for child in list(body):
            if child.tag == f"{{{W}}}p":
                text = visible_text(child)
                if not text:
                    continue
                style = paragraph_style(child)
                heading_index += 1
                detected = identify_heading(text, style, heading_index)
                if detected:
                    current_number, current_title, base_key = detected
                    heading_key_counts[base_key] = heading_key_counts.get(base_key, 0) + 1
                    occurrence = heading_key_counts[base_key]
                    current_key = base_key if occurrence == 1 else f"{base_key}#{occurrence}"
                    clause_paragraph_number = 0
                    ensure_clause()
                add_block(text, style, {"location_type": "Paragraph"})
            elif child.tag == f"{{{W}}}tbl":
                table_number += 1
                for rnum, row in enumerate(child.findall("w:tr", NS), 1):
                    for cnum, cell in enumerate(row.findall("w:tc", NS), 1):
                        for pnum, paragraph in enumerate(cell.findall("w:p", NS), 1):
                            text = visible_text(paragraph)
                            if text:
                                add_block(text, paragraph_style(paragraph), {
                                    "location_type": "TableCell", "table_number": table_number,
                                    "table_row": rnum, "table_column": cnum, "cell_paragraph": pnum,
                                })

    clauses = {k: v for k, v in clauses.items() if v["blocks"]}
    snapshot = {"schema_version": 1, "core": core, "clauses": clauses}
    snapshot["semantic_sha256"] = semantic_sha256(snapshot)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return snapshot, elapsed_ms
