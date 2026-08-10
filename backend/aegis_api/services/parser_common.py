from __future__ import annotations
import hashlib, json, re
from pathlib import Path
from aegis_api.core.errors import AegisError

SUPPORTED_EXTENSIONS = [".docx",".docm",".pdf",".xlsx",".xlsm",".pptx",".pptm",".txt",".md",".csv"]

def normalize(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()

def semantic_payload(snapshot: dict) -> dict:
    return {
        "schema_version": snapshot.get("schema_version", 2),
        "document_type": snapshot.get("document_type"),
        "clauses": snapshot.get("clauses", {}),
    }

def semantic_sha256(snapshot: dict) -> str:
    payload=json.dumps(semantic_payload(snapshot), ensure_ascii=False, sort_keys=True, separators=(",",":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def finalize_snapshot(document_type: str, clauses: dict, core: dict | None = None) -> dict:
    snap={"schema_version":2,"document_type":document_type,"core":core or {},"clauses":clauses}
    snap["semantic_sha256"]=semantic_sha256(snap)
    return snap

def unsupported(path: Path):
    raise AegisError("UNSUPPORTED_FILE_TYPE", f"AEGIS does not support '{path.suffix.lower()}' files.", 422)
