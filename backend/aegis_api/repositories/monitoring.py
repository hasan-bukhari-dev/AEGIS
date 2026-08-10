from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from aegis_api.models.monitoring import Library, Document, DocumentLocation, Baseline, BaselineDocument, MonitorRun, MonitorError, MonitorObservation

class MonitoringRepository:
    def __init__(self, db: Session): self.db=db
    def libraries(self): return list(self.db.scalars(select(Library).order_by(Library.created_at)).all())
    def library(self, library_id: str): return self.db.get(Library, library_id)
    def add(self, obj): self.db.add(obj); self.db.flush(); return obj
    def documents(self, library_id: str): return list(self.db.scalars(select(Document).where(Document.library_id==library_id)).all())
    def document_by_path(self, library_id: str, rel: str): return self.db.scalar(select(Document).where(Document.library_id==library_id, Document.current_relative_path==rel))
    def document_by_hash(self, library_id: str, digest: str): return self.db.scalar(select(Document).where(Document.library_id==library_id, Document.current_sha256==digest, Document.status!="Missing"))
    def current_location(self, document_id: str): return self.db.scalar(select(DocumentLocation).where(DocumentLocation.document_id==document_id, DocumentLocation.is_current==True))
    def active_baseline(self, library_id: str): return self.db.scalar(select(Baseline).where(Baseline.library_id==library_id, Baseline.is_active==True).order_by(Baseline.created_at.desc()))
    def observations(self, library_id: str): return list(self.db.scalars(select(MonitorObservation).where(MonitorObservation.library_id==library_id).order_by(MonitorObservation.observed_at.desc()).limit(100)).all())
