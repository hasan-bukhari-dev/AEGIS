from __future__ import annotations

from collections import Counter
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from aegis_api.models.monitoring import Document, Library
from aegis_api.models.versioning import ChangeEvent, DocumentVersion
from aegis_api.models.governance import DocumentGovernance, RiskAssessment
from aegis_api.repositories.versioning import VersioningRepository


class PresentationService:
    """Read-only projection layer for the AEGIS product UI.

    Keeps display-oriented aggregation out of API route handlers and avoids
    coupling the frontend directly to persistence details.
    """

    def __init__(self, db: Session):
        self.db = db
        self.version_repo = VersioningRepository(db)

    def documents(self, query: str | None = None, status: str | None = None, library_id: str | None = None):
        stmt = select(Document, Library).join(Library, Library.library_id == Document.library_id)
        if query:
            needle = f"%{query.strip()}%"
            stmt = stmt.where(or_(Document.current_filename.ilike(needle), Document.current_relative_path.ilike(needle)))
        if status:
            stmt = stmt.where(Document.status == status)
        if library_id:
            stmt = stmt.where(Document.library_id == library_id)
        stmt = stmt.order_by(Document.current_filename.asc())
        rows = self.db.execute(stmt).all()
        return [self._document_summary(doc, lib) for doc, lib in rows]

    def document_detail(self, document_id: str):
        row = self.db.execute(
            select(Document, Library).join(Library, Library.library_id == Document.library_id).where(Document.document_id == document_id)
        ).first()
        if not row:
            return None
        doc, lib = row
        result = self._document_summary(doc, lib)
        versions = self.version_repo.versions(document_id)
        events = self.version_repo.events(document_id)
        gov = self.db.get(DocumentGovernance, document_id)
        result.update({
            "first_seen_at": doc.first_seen_at,
            "last_seen_at": doc.last_seen_at,
            "file_modified_at": doc.file_modified_at,
            "size_bytes": doc.size_bytes,
            "last_error": doc.last_error,
            "current_sha256": doc.current_sha256,
            "version_count": len(versions),
            "change_event_count": len(events),
            "title": (gov.title if gov and gov.title else Path(doc.current_filename).stem),
            "document_number": gov.document_number if gov else None,
            "lifecycle": gov.lifecycle if gov else "ACTIVE",
            "owner": gov.owner if gov else None,
            "reviewer": next((e.assigned_reviewer for e in events if e.assigned_reviewer), None),
            "approver": gov.approver if gov else None,
            "category": gov.category if gov else None,
            "review_cycle_months": gov.review_cycle_months if gov else None,
            "next_review_date": gov.next_review_date if gov else None,
            "tags": [x.strip() for x in (gov.tags or "").split(",") if x.strip()] if gov else [],
        })
        return result

    def overview(self):
        libraries = list(self.db.scalars(select(Library).order_by(Library.name)).all())
        documents = list(self.db.scalars(select(Document)).all())
        events = list(self.db.scalars(select(ChangeEvent).order_by(ChangeEvent.detected_at.desc())).all())
        healthy = sum(1 for d in documents if d.status == "Healthy")
        needs_attention = sum(1 for d in documents if d.status in {"Inaccessible", "Missing", "Error"})
        coverage = round((healthy / len(documents) * 100), 1) if documents else 100.0
        last_scan = max((lib.last_scan_at for lib in libraries if lib.last_scan_at), default=None)
        return {
            "libraries": len(libraries),
            "protected_documents": len(documents),
            "healthy_documents": healthy,
            "needs_attention": needs_attention,
            "coverage_percent": coverage,
            "last_reconciliation_at": last_scan,
            "recent_changes": [self._event_summary(e) for e in events[:6]],
            "new_changes": len(events),
        }

    def search(self, query: str, limit: int = 20):
        text = query.strip()
        if not text:
            return []
        needle = f"%{text}%"
        results = []
        for doc, lib in self.db.execute(
            select(Document, Library)
            .join(Library, Library.library_id == Document.library_id)
            .where(or_(Document.current_filename.ilike(needle), Document.current_relative_path.ilike(needle)))
            .limit(limit)
        ).all():
            results.append({
                "type": "document",
                "id": doc.document_id,
                "title": doc.current_filename,
                "subtitle": f"{lib.name} · {doc.current_relative_path}",
            })
        remaining = max(0, limit - len(results))
        if remaining:
            for event in self.db.scalars(
                select(ChangeEvent)
                .where(or_(ChangeEvent.old_relative_path.ilike(needle), ChangeEvent.new_relative_path.ilike(needle), ChangeEvent.event_type.ilike(needle)))
                .order_by(ChangeEvent.detected_at.desc())
                .limit(remaining)
            ).all():
                results.append({
                    "type": "change",
                    "id": event.event_id,
                    "document_id": event.document_id,
                    "title": (event.new_relative_path or event.old_relative_path or "Document change").split("/")[-1],
                    "subtitle": f"{event.event_type.replace('_', ' ').title()} · {event.fragment_count} change fragments",
                })
        return results

    def version_history(self, document_id: str):
        versions = self.version_repo.versions(document_id)
        events = self.version_repo.events(document_id)
        by_new = Counter()
        for e in events:
            if e.new_version_id:
                by_new[e.new_version_id] += e.fragment_count
        return [
            {
                "version_id": v.version_id,
                "version_number": v.version_number,
                "sha256": v.sha256,
                "source_modified_at": v.source_modified_at,
                "word_modified_at": v.word_modified_at,
                "modified_by": v.modified_by,
                "detected_at": v.detected_at,
                "file_size": v.file_size,
                "change_count": by_new.get(v.version_id, 0),
            }
            for v in versions
        ]

    def _document_summary(self, doc: Document, lib: Library):
        latest = self.version_repo.latest_version(doc.document_id)
        latest_event = self.db.scalar(
            select(ChangeEvent).where(ChangeEvent.document_id == doc.document_id).order_by(ChangeEvent.detected_at.desc()).limit(1)
        )
        gov = self.db.get(DocumentGovernance, doc.document_id)
        risk = self.db.scalar(select(RiskAssessment).where(RiskAssessment.event_id == latest_event.event_id)) if latest_event else None
        return {
            "document_id": doc.document_id,
            "library_id": doc.library_id,
            "library_name": lib.name,
            "filename": doc.current_filename,
            "relative_path": doc.current_relative_path,
            "extension": doc.extension,
            "monitoring_status": doc.status,
            "current_version": latest.version_number if latest else None,
            "last_changed_at": latest_event.detected_at if latest_event else None,
            "modified_by": latest.modified_by if latest else None,
            "title": (gov.title if gov and gov.title else Path(doc.current_filename).stem),
            "document_number": gov.document_number if gov else None,
            "lifecycle": gov.lifecycle if gov else "ACTIVE",
            "owner": gov.owner if gov else None,
            "workflow_state": latest_event.workflow_state if latest_event else None,
            "risk_band": risk.band if risk else None,
        }

    def _event_summary(self, event: ChangeEvent):
        doc = self.db.get(Document, event.document_id)
        latest = self.version_repo.version(event.new_version_id) if event.new_version_id else None
        assessment = self.db.scalar(select(RiskAssessment).where(RiskAssessment.event_id == event.event_id))
        return {
            "event_id": event.event_id,
            "document_id": event.document_id,
            "document_name": doc.current_filename if doc else (event.new_relative_path or event.old_relative_path or "Document"),
            "event_type": event.event_type,
            "detected_at": event.detected_at,
            "fragment_count": event.fragment_count,
            "modified_by": latest.modified_by if latest else None,
            "workflow_state": event.workflow_state,
            "classification": event.classification,
            "assigned_reviewer": event.assigned_reviewer,
            "risk_band": assessment.band if assessment else None,
            "risk_score": assessment.score if assessment else None,
        }
