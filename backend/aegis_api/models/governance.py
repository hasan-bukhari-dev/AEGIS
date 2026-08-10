from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aegis_api.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LocalUser(Base):
    __tablename__ = "local_users"
    user_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    display_name: Mapped[str] = mapped_column(String(160), nullable=False, default="Local User")
    role: Mapped[str] = mapped_column(String(48), nullable=False, default="Administrator")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DocumentGovernance(Base):
    __tablename__ = "document_governance"
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), primary_key=True)
    title: Mapped[str | None] = mapped_column(Text)
    document_number: Mapped[str | None] = mapped_column(String(120), index=True)
    owner: Mapped[str | None] = mapped_column(String(160), index=True)
    approver: Mapped[str | None] = mapped_column(String(160))
    category: Mapped[str | None] = mapped_column(String(120), index=True)
    lifecycle: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE", index=True)
    review_cycle_months: Mapped[int | None] = mapped_column(Integer)
    next_review_date: Mapped[datetime | None] = mapped_column(Date)
    tags: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_by: Mapped[str] = mapped_column(String(160), nullable=False, default="Local User")


class ChangeClassification(Base):
    __tablename__ = "change_classifications"
    classification_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Review(Base):
    __tablename__ = "reviews"
    review_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.event_id", ondelete="CASCADE"), index=True)
    reviewer: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)


class ReviewComment(Base):
    __tablename__ = "review_comments"
    comment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.event_id", ondelete="CASCADE"), index=True)
    fragment_id: Mapped[str | None] = mapped_column(ForeignKey("change_fragments.fragment_id", ondelete="SET NULL"), index=True)
    parent_comment_id: Mapped[str | None] = mapped_column(ForeignKey("review_comments.comment_id", ondelete="SET NULL"), index=True)
    actor: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GovernanceAction(Base):
    __tablename__ = "governance_actions"
    action_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str | None] = mapped_column(ForeignKey("change_events.event_id", ondelete="SET NULL"), index=True)
    fragment_id: Mapped[str | None] = mapped_column(ForeignKey("change_fragments.fragment_id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="MEDIUM", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN", index=True)
    due_date: Mapped[datetime | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by: Mapped[str] = mapped_column(String(160), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[str | None] = mapped_column(String(160))


class ChangeRequest(Base):
    __tablename__ = "change_requests"
    request_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    source_event_id: Mapped[str | None] = mapped_column(ForeignKey("change_events.event_id", ondelete="SET NULL"), index=True)
    raised_by: Mapped[str] = mapped_column(String(160), nullable=False)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    justification: Mapped[str | None] = mapped_column(Text)
    proposed_change: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="MEDIUM")
    owner: Mapped[str | None] = mapped_column(String(160))
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="NEW")
    decision_reason: Mapped[str | None] = mapped_column(Text)


class WorkflowTransition(Base):
    __tablename__ = "workflow_transitions"
    transition_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.event_id", ondelete="CASCADE"), index=True)
    actor: Mapped[str] = mapped_column(String(160), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    old_state: Mapped[str] = mapped_column(String(32), nullable=False)
    new_state: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)


class RiskRule(Base):
    __tablename__ = "risk_rules"
    rule_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    assessment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.event_id", ondelete="CASCADE"), unique=True, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    band: Mapped[str] = mapped_column(String(32), nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")


class RiskFactor(Base):
    __tablename__ = "risk_factors"
    factor_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    assessment_id: Mapped[str] = mapped_column(ForeignKey("risk_assessments.assessment_id", ondelete="CASCADE"), index=True)
    rule_code: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    audit_event_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    object_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    object_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    correlation_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(80), nullable=False, default="AEGIS Desktop")
    previous_audit_hash: Mapped[str | None] = mapped_column(String(64))
    audit_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


Index("ix_actions_owner_status", GovernanceAction.owner, GovernanceAction.status)
Index("ix_workflow_event_time", WorkflowTransition.event_id, WorkflowTransition.occurred_at)
Index("ix_audit_object_time", AuditEvent.object_type, AuditEvent.object_id, AuditEvent.timestamp)
