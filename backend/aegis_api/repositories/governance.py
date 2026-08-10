from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from aegis_api.models.governance import (
    AuditEvent, ChangeClassification, ChangeRequest, DocumentGovernance, GovernanceAction,
    LocalUser, Review, ReviewComment, RiskAssessment, RiskFactor, RiskRule, WorkflowTransition,
)
from aegis_api.models.versioning import ChangeEvent


class GovernanceRepository:
    def __init__(self, db: Session): self.db = db
    def add(self, obj): self.db.add(obj); self.db.flush(); return obj
    def delete(self, obj): self.db.delete(obj); self.db.flush()
    def event(self, event_id: str): return self.db.get(ChangeEvent, event_id)
    def local_user(self): return self.db.scalar(select(LocalUser).where(LocalUser.is_active.is_(True)).order_by(LocalUser.created_at).limit(1))
    def governance(self, document_id: str): return self.db.get(DocumentGovernance, document_id)
    def classifications(self): return list(self.db.scalars(select(ChangeClassification).where(ChangeClassification.is_active.is_(True)).order_by(ChangeClassification.sort_order, ChangeClassification.name)).all())
    def reviews(self, event_id: str): return list(self.db.scalars(select(Review).where(Review.event_id == event_id).order_by(Review.started_at)).all())
    def comments(self, event_id: str): return list(self.db.scalars(select(ReviewComment).where(ReviewComment.event_id == event_id).order_by(ReviewComment.created_at)).all())
    def actions(self, event_id: str | None = None):
        stmt = select(GovernanceAction).order_by(GovernanceAction.created_at.desc())
        if event_id: stmt = stmt.where(GovernanceAction.event_id == event_id)
        return list(self.db.scalars(stmt).all())
    def action(self, action_id: str): return self.db.get(GovernanceAction, action_id)
    def requests(self, document_id: str | None = None):
        stmt = select(ChangeRequest).order_by(ChangeRequest.raised_at.desc())
        if document_id: stmt = stmt.where(ChangeRequest.document_id == document_id)
        return list(self.db.scalars(stmt).all())
    def transitions(self, event_id: str): return list(self.db.scalars(select(WorkflowTransition).where(WorkflowTransition.event_id == event_id).order_by(WorkflowTransition.occurred_at)).all())
    def risk_rules(self): return list(self.db.scalars(select(RiskRule).where(RiskRule.is_active.is_(True)).order_by(RiskRule.sort_order)).all())
    def assessment(self, event_id: str): return self.db.scalar(select(RiskAssessment).where(RiskAssessment.event_id == event_id))
    def factors(self, assessment_id: str): return list(self.db.scalars(select(RiskFactor).where(RiskFactor.assessment_id == assessment_id).order_by(RiskFactor.points.desc(), RiskFactor.rule_code)).all())
    def last_audit(self): return self.db.scalar(select(AuditEvent).order_by(AuditEvent.timestamp.desc(), AuditEvent.audit_event_id.desc()).limit(1))
    def audit_for(self, object_type: str, object_id: str): return list(self.db.scalars(select(AuditEvent).where(AuditEvent.object_type == object_type, AuditEvent.object_id == object_id).order_by(AuditEvent.timestamp)).all())
    def all_audit(self): return list(self.db.scalars(select(AuditEvent).order_by(AuditEvent.timestamp, AuditEvent.audit_event_id)).all())
