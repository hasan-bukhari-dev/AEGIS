from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from aegis_api.models.versioning import ChangeEvent, ChangeFragment, DocumentVersion


class VersioningRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, obj):
        self.db.add(obj)
        self.db.flush()
        return obj

    def versions(self, document_id: str):
        return list(self.db.scalars(select(DocumentVersion).where(DocumentVersion.document_id == document_id).order_by(DocumentVersion.version_number)).all())

    def latest_version(self, document_id: str):
        return self.db.scalar(select(DocumentVersion).where(DocumentVersion.document_id == document_id).order_by(DocumentVersion.version_number.desc()).limit(1))

    def version(self, version_id: str):
        return self.db.get(DocumentVersion, version_id)

    def version_by_hash(self, document_id: str, sha256: str):
        return self.db.scalar(select(DocumentVersion).where(DocumentVersion.document_id == document_id, DocumentVersion.sha256 == sha256))

    def next_version_number(self, document_id: str) -> int:
        value = self.db.scalar(select(func.max(DocumentVersion.version_number)).where(DocumentVersion.document_id == document_id))
        return int(value or 0) + 1

    def events(self, document_id: str | None = None):
        stmt = select(ChangeEvent).order_by(ChangeEvent.detected_at.desc())
        if document_id:
            stmt = stmt.where(ChangeEvent.document_id == document_id)
        return list(self.db.scalars(stmt).all())

    def event(self, event_id: str):
        return self.db.get(ChangeEvent, event_id)

    def fragments(self, event_id: str):
        return list(self.db.scalars(select(ChangeFragment).where(ChangeFragment.event_id == event_id).order_by(ChangeFragment.detected_at, ChangeFragment.fragment_id)).all())
