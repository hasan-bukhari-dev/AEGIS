from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aegis_api.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    version_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    word_modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modified_by: Mapped[str | None] = mapped_column(String(255))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_path: Mapped[str] = mapped_column(Text, nullable=False)
    semantic_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    parse_duration_ms: Mapped[float | None] = mapped_column(Float)

    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_document_version_number"),
        UniqueConstraint("document_id", "sha256", name="uq_document_version_sha256"),
    )


class ChangeEvent(Base):
    __tablename__ = "change_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    old_version_id: Mapped[str | None] = mapped_column(ForeignKey("document_versions.version_id", ondelete="SET NULL"), index=True)
    new_version_id: Mapped[str | None] = mapped_column(ForeignKey("document_versions.version_id", ondelete="SET NULL"), index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    old_relative_path: Mapped[str | None] = mapped_column(Text)
    new_relative_path: Mapped[str | None] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    fragment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    diff_duration_ms: Mapped[float | None] = mapped_column(Float)
    workflow_state: Mapped[str] = mapped_column(String(32), nullable=False, default="DETECTED", index=True)
    classification: Mapped[str | None] = mapped_column(String(120), index=True)
    assigned_reviewer: Mapped[str | None] = mapped_column(String(160), index=True)


class ChangeFragment(Base):
    __tablename__ = "change_fragments"

    fragment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.event_id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    old_version_id: Mapped[str | None] = mapped_column(ForeignKey("document_versions.version_id", ondelete="SET NULL"), index=True)
    new_version_id: Mapped[str | None] = mapped_column(ForeignKey("document_versions.version_id", ondelete="SET NULL"), index=True)
    clause_number: Mapped[str | None] = mapped_column(String(100))
    clause_title: Mapped[str | None] = mapped_column(Text)
    fragment_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    removed_text: Mapped[str | None] = mapped_column(Text)
    added_text: Mapped[str | None] = mapped_column(Text)
    location_type: Mapped[str | None] = mapped_column(String(32))
    paragraph_number: Mapped[int | None] = mapped_column(Integer)
    clause_paragraph_number: Mapped[int | None] = mapped_column(Integer)
    table_number: Mapped[int | None] = mapped_column(Integer)
    table_row: Mapped[int | None] = mapped_column(Integer)
    table_column: Mapped[int | None] = mapped_column(Integer)
    page_number: Mapped[int | None] = mapped_column(Integer)
    sheet_name: Mapped[str | None] = mapped_column(Text)
    cell_reference: Mapped[str | None] = mapped_column(String(64))
    slide_number: Mapped[int | None] = mapped_column(Integer)
    shape_name: Mapped[str | None] = mapped_column(Text)
    line_start: Mapped[int | None] = mapped_column(Integer)
    line_end: Mapped[int | None] = mapped_column(Integer)
    old_word_start: Mapped[int | None] = mapped_column(Integer)
    old_word_end: Mapped[int | None] = mapped_column(Integer)
    new_word_start: Mapped[int | None] = mapped_column(Integer)
    new_word_end: Mapped[int | None] = mapped_column(Integer)
    old_char_start: Mapped[int | None] = mapped_column(Integer)
    old_char_end: Mapped[int | None] = mapped_column(Integer)
    new_char_start: Mapped[int | None] = mapped_column(Integer)
    new_char_end: Mapped[int | None] = mapped_column(Integer)
    context_before: Mapped[str | None] = mapped_column(Text)
    context_after: Mapped[str | None] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


Index("ix_change_fragments_document_detected", ChangeFragment.document_id, ChangeFragment.detected_at)
