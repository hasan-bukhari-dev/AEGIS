from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from aegis_api.core.config import get_settings
from aegis_api.core.errors import AegisError
from aegis_api.models.versioning import ChangeEvent, ChangeFragment, DocumentVersion
from aegis_api.repositories.versioning import VersioningRepository
from aegis_api.services.diff_engine import compare_snapshots
from aegis_api.services.parser_registry import parse_document
from aegis_api.services.docx_parser import parse_docx


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_iso(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class VersioningService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = VersioningRepository(db)
        self.settings = get_settings()

    def _paths(self, document_id: str, version_id: str, suffix: str):
        version_dir = self.settings.versions_dir / document_id
        snapshot_dir = self.settings.snapshots_dir / document_id
        version_dir.mkdir(parents=True, exist_ok=True)
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        return version_dir / f"{version_id}{suffix}", snapshot_dir / f"{version_id}.json"

    def _atomic_copy_verified(self, source: Path, target: Path, expected_hash: str):
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".aegis-version-", suffix=target.suffix, dir=target.parent)
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            shutil.copy2(source, tmp)
            actual = _hash_file(tmp)
            if actual != expected_hash:
                raise AegisError("VERSION_HASH_MISMATCH", "Stored version failed SHA-256 verification.", 500)
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)

    def _atomic_json(self, target: Path, payload: dict):
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            temp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)

    def accept_version(self, document_id: str, source_path: Path, sha256: str, source_modified_at: datetime | None, file_size: int) -> tuple[DocumentVersion, dict]:
        existing = self.repo.version_by_hash(document_id, sha256)
        if existing:
            snapshot = json.loads(Path(existing.snapshot_path).read_text(encoding="utf-8"))
            return existing, snapshot

        # First preserve an exact, hash-verified binary, then parse THAT immutable copy.
        # Parsing the live source before copying creates a race where the semantic snapshot
        # could describe different bytes than the accepted SHA-256/version evidence.
        version_id = str(uuid.uuid4())
        stored_path, snapshot_path = self._paths(document_id, version_id, source_path.suffix.lower())
        try:
            self._atomic_copy_verified(source_path, stored_path, sha256)
            snapshot, parse_ms = (parse_docx(stored_path) if stored_path.suffix.lower() in {".docx",".docm"} else parse_document(stored_path))
            self._atomic_json(snapshot_path, snapshot)
        except Exception:
            stored_path.unlink(missing_ok=True)
            snapshot_path.unlink(missing_ok=True)
            raise

        version = DocumentVersion(
            version_id=version_id,
            document_id=document_id,
            version_number=self.repo.next_version_number(document_id),
            sha256=sha256,
            source_modified_at=source_modified_at,
            word_modified_at=_parse_iso(snapshot.get("core", {}).get("modified_at")),
            modified_by=snapshot.get("core", {}).get("modified_by"),
            detected_at=utcnow(),
            file_size=file_size,
            storage_path=str(stored_path),
            snapshot_path=str(snapshot_path),
            semantic_sha256=snapshot["semantic_sha256"],
            parse_duration_ms=parse_ms,
        )
        self.repo.add(version)
        return version, snapshot

    def snapshot_for(self, version: DocumentVersion) -> dict:
        try:
            return json.loads(Path(version.snapshot_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AegisError("SNAPSHOT_UNAVAILABLE", f"Stored semantic snapshot is unavailable: {exc}", 500) from exc

    def create_event(self, *, document_id: str, event_type: str, old_version: DocumentVersion | None, new_version: DocumentVersion | None, old_path: str | None, new_path: str | None, fragments: list[dict] | None = None, diff_ms: float | None = None) -> ChangeEvent:
        fragments = fragments or []
        event = ChangeEvent(
            document_id=document_id,
            old_version_id=old_version.version_id if old_version else None,
            new_version_id=new_version.version_id if new_version else None,
            event_type=event_type,
            old_relative_path=old_path,
            new_relative_path=new_path,
            detected_at=utcnow(),
            fragment_count=len(fragments),
            diff_duration_ms=diff_ms,
        )
        self.repo.add(event)
        for item in fragments:
            self.repo.add(ChangeFragment(
                event_id=event.event_id,
                document_id=document_id,
                old_version_id=old_version.version_id if old_version else None,
                new_version_id=new_version.version_id if new_version else None,
                clause_number=item.get("clause_number"), clause_title=item.get("clause_title"),
                fragment_type=item["fragment_type"], removed_text=item.get("removed_text"), added_text=item.get("added_text"),
                location_type=item.get("location_type"), paragraph_number=item.get("paragraph_number"),
                clause_paragraph_number=item.get("clause_paragraph_number"), table_number=item.get("table_number"),
                table_row=item.get("table_row"), table_column=item.get("table_column"),
                page_number=item.get("page_number"), sheet_name=item.get("sheet_name"),
                cell_reference=item.get("cell_reference"), slide_number=item.get("slide_number"),
                shape_name=item.get("shape_name"), line_start=item.get("line_start"), line_end=item.get("line_end"),
                old_word_start=item.get("old_word_start"), old_word_end=item.get("old_word_end"),
                new_word_start=item.get("new_word_start"), new_word_end=item.get("new_word_end"),
                old_char_start=item.get("old_char_start"), old_char_end=item.get("old_char_end"),
                new_char_start=item.get("new_char_start"), new_char_end=item.get("new_char_end"),
                context_before=item.get("context_before"), context_after=item.get("context_after"), detected_at=event.detected_at,
            ))
        return event

    def classify_and_diff(self, old_version: DocumentVersion, new_version: DocumentVersion) -> tuple[str, list[dict], float]:
        old_snapshot = self.snapshot_for(old_version)
        new_snapshot = self.snapshot_for(new_version)
        fragments, diff_ms = compare_snapshots(old_snapshot, new_snapshot)
        if fragments:
            return "DOCUMENT_MODIFIED", fragments, diff_ms
        old_core = old_snapshot.get("core", {})
        new_core = new_snapshot.get("core", {})
        if old_core != new_core:
            return "METADATA_CHANGED", [], diff_ms
        return "NON_CONTENT_CHANGED", [], diff_ms

    def compare_versions(self, document_id: str, old_version_id: str, new_version_id: str):
        old = self.repo.version(old_version_id); new = self.repo.version(new_version_id)
        if not old or not new or old.document_id != document_id or new.document_id != document_id:
            raise AegisError("VERSION_NOT_FOUND", "Both versions must belong to the requested document.", 404)
        fragments, diff_ms = compare_snapshots(self.snapshot_for(old), self.snapshot_for(new))
        return {"document_id": document_id, "old_version_id": old_version_id, "new_version_id": new_version_id, "fragment_count": len(fragments), "diff_duration_ms": round(diff_ms, 3), "fragments": fragments}
