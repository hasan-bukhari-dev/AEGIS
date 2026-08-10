from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from aegis_api.core.errors import AegisError
from aegis_api.db.session import get_db
from aegis_api.models.monitoring import Document
from aegis_api.services.versioning import VersioningService

router = APIRouter(tags=["versioning"])


def version_out(v):
    return {
        "version_id": v.version_id,
        "document_id": v.document_id,
        "version_number": v.version_number,
        "sha256": v.sha256,
        "source_modified_at": v.source_modified_at,
        "word_modified_at": v.word_modified_at,
        "modified_by": v.modified_by,
        "detected_at": v.detected_at,
        "file_size": v.file_size,
        "storage_path": v.storage_path,
        "semantic_sha256": v.semantic_sha256,
        "parse_duration_ms": v.parse_duration_ms,
    }


def event_out(service, event, include_fragments=False):
    out = {
        "event_id": event.event_id,
        "document_id": event.document_id,
        "old_version_id": event.old_version_id,
        "new_version_id": event.new_version_id,
        "event_type": event.event_type,
        "old_relative_path": event.old_relative_path,
        "new_relative_path": event.new_relative_path,
        "detected_at": event.detected_at,
        "fragment_count": event.fragment_count,
        "diff_duration_ms": event.diff_duration_ms,
        "workflow_state": event.workflow_state,
        "classification": event.classification,
        "assigned_reviewer": event.assigned_reviewer,
    }
    if include_fragments:
        out["fragments"] = [fragment_out(f) for f in service.repo.fragments(event.event_id)]
    return out


def fragment_out(f):
    return {
        "fragment_id": f.fragment_id, "event_id": f.event_id, "document_id": f.document_id,
        "old_version_id": f.old_version_id, "new_version_id": f.new_version_id,
        "clause_number": f.clause_number, "clause_title": f.clause_title,
        "fragment_type": f.fragment_type, "removed_text": f.removed_text, "added_text": f.added_text,
        "location_type": f.location_type, "paragraph_number": f.paragraph_number,
        "clause_paragraph_number": f.clause_paragraph_number, "table_number": f.table_number,
        "table_row": f.table_row, "table_column": f.table_column,
        "page_number": f.page_number, "sheet_name": f.sheet_name, "cell_reference": f.cell_reference,
        "slide_number": f.slide_number, "shape_name": f.shape_name,
        "line_start": f.line_start, "line_end": f.line_end,
        "old_word_start": f.old_word_start, "old_word_end": f.old_word_end,
        "new_word_start": f.new_word_start, "new_word_end": f.new_word_end,
        "old_char_start": f.old_char_start, "old_char_end": f.old_char_end,
        "new_char_start": f.new_char_start, "new_char_end": f.new_char_end,
        "context_before": f.context_before, "context_after": f.context_after, "detected_at": f.detected_at,
    }



@router.get("/changes")
def list_all_changes(db: Session = Depends(get_db)):
    service = VersioningService(db)
    return [event_out(service, e) for e in service.repo.events()]

@router.get("/documents/{document_id}/versions")
def list_versions(document_id: str, db: Session = Depends(get_db)):
    if not db.get(Document, document_id):
        raise AegisError("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    service = VersioningService(db)
    return [version_out(v) for v in service.repo.versions(document_id)]


@router.get("/documents/{document_id}/events")
def list_events(document_id: str, db: Session = Depends(get_db)):
    if not db.get(Document, document_id):
        raise AegisError("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    service = VersioningService(db)
    return [event_out(service, e) for e in service.repo.events(document_id)]


@router.get("/changes/{event_id}")
def get_event(event_id: str, db: Session = Depends(get_db)):
    service = VersioningService(db); event = service.repo.event(event_id)
    if not event: raise AegisError("CHANGE_NOT_FOUND", "Change event not found.", 404)
    return event_out(service, event, include_fragments=True)


@router.get("/documents/{document_id}/compare")
def compare(document_id: str, old_version_id: str, new_version_id: str, db: Session = Depends(get_db)):
    return VersioningService(db).compare_versions(document_id, old_version_id, new_version_id)
