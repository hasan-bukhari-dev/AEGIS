from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from aegis_api.core.config import get_settings
from aegis_api.core.errors import AegisError
from aegis_api.db.base import Base
from aegis_api.models.experience import AppPreference
from aegis_api.models.monitoring import Document
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.docx_parser import parse_docx
from aegis_api.services.experience import ExperienceService
from aegis_api.services.monitoring import MonitoringService, hash_file, norm_rel
from aegis_api.services.versioning import VersioningService
from tests.docx_factory import base_doc, write_docx


def memory_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)()


def test_hashing_and_path_normalization_are_stable(tmp_path):
    root = tmp_path / "lib"
    nested = root / "a" / "b"
    nested.mkdir(parents=True)
    f = nested / "x.docx"
    payload = (b"AEGIS" * 300_000) + b"end"
    f.write_bytes(payload)
    assert hash_file(f) == hashlib.sha256(payload).hexdigest()
    assert norm_rel(f, root) == "a/b/x.docx"


def test_source_root_disappearance_never_fabricates_removals(tmp_path):
    root = tmp_path / "lib"
    root.mkdir()
    base_doc(root / "a.docx")
    db = memory_session()
    svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Root loss", root_path=str(root)))
    svc.create_baseline(lib.library_id)
    doc = svc.repo.documents(lib.library_id)[0]
    did, original_hash = doc.document_id, doc.current_sha256

    # Simulate a disconnected share/root, not a legitimate empty library.
    (root / "a.docx").unlink()
    root.rmdir()
    with pytest.raises(AegisError) as exc:
        svc.reconcile(lib.library_id)
    assert exc.value.code == "LIBRARY_UNAVAILABLE"

    db.expire_all()
    doc = db.get(Document, did)
    assert doc is not None
    assert doc.current_sha256 == original_hash
    assert doc.status == "Healthy"
    assert not any(e.event_type == "DOCUMENT_REMOVED" for e in svc.versions.repo.events(did))


def test_duplicate_hashes_are_not_guessed_as_moves(tmp_path):
    root = tmp_path / "lib"
    root.mkdir()
    original = base_doc(root / "a.docx")
    # Same bytes, distinct controlled document.
    (root / "b.docx").write_bytes(original.read_bytes())
    db = memory_session()
    svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Duplicates", root_path=str(root)))
    svc.create_baseline(lib.library_id)
    docs_before = {d.current_filename: d.document_id for d in svc.repo.documents(lib.library_id)}
    assert len(docs_before) == 2

    # Move only one duplicate. Since two trusted docs share the exact hash, identity is ambiguous.
    (root / "a.docx").rename(root / "a_moved.docx")
    svc.reconcile(lib.library_id)
    docs = svc.repo.documents(lib.library_id)
    old_a = db.get(Document, docs_before["a.docx"])
    old_b = db.get(Document, docs_before["b.docx"])
    assert old_a.status == "Missing"
    assert old_b.status == "Healthy"
    assert old_b.current_filename == "b.docx"
    new_doc = next(d for d in docs if d.current_filename == "a_moved.docx")
    assert new_doc.document_id not in docs_before.values()
    assert not any(e.event_type in {"DOCUMENT_MOVED", "DOCUMENT_RENAMED"} for e in svc.versions.repo.events(old_a.document_id))


def test_copying_same_document_does_not_steal_original_identity(tmp_path):
    root = tmp_path / "lib"
    root.mkdir()
    f = base_doc(root / "original.docx")
    db = memory_session()
    svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Copy", root_path=str(root)))
    svc.create_baseline(lib.library_id)
    original_id = svc.repo.documents(lib.library_id)[0].document_id
    (root / "copy.docx").write_bytes(f.read_bytes())
    svc.reconcile(lib.library_id)
    docs = svc.repo.documents(lib.library_id)
    assert len(docs) == 2
    original = db.get(Document, original_id)
    assert original.current_filename == "original.docx" and original.status == "Healthy"
    copy = next(d for d in docs if d.current_filename == "copy.docx")
    assert copy.document_id != original_id


def test_version_parser_uses_verified_stored_copy(tmp_path, monkeypatch):
    from aegis_api.services import versioning as versioning_module

    root = tmp_path / "runtime"
    monkeypatch.setenv("AEGIS_DATA_DIR", str(root))
    get_settings.cache_clear()
    f = base_doc(tmp_path / "source.docx")
    digest = hashlib.sha256(f.read_bytes()).hexdigest()
    db = memory_session()
    from aegis_api.models.monitoring import Library
    lib = Library(name="Stored copy", root_path=str(tmp_path / "library"), status="UNBASELINED")
    db.add(lib); db.flush()
    doc = Document(document_id="11111111-1111-1111-1111-111111111111", library_id=lib.library_id, current_relative_path="source.docx", current_filename="source.docx", extension=".docx")
    db.add(doc); db.flush()
    observed = {}
    real_parse = versioning_module.parse_docx

    def recording_parse(path: Path):
        observed["path"] = Path(path)
        return real_parse(path)

    monkeypatch.setattr(versioning_module, "parse_docx", recording_parse)
    svc = VersioningService(db)
    version, _ = svc.accept_version(doc.document_id, f, digest, None, f.stat().st_size)
    assert observed["path"].resolve() != f.resolve()
    assert observed["path"] == Path(version.storage_path)
    assert hashlib.sha256(Path(version.storage_path).read_bytes()).hexdigest() == version.sha256
    get_settings.cache_clear()


def test_hash_race_rejected_without_accepted_version(tmp_path, monkeypatch):
    monkeypatch.setenv("AEGIS_DATA_DIR", str(tmp_path / "runtime"))
    get_settings.cache_clear()
    f = base_doc(tmp_path / "source.docx")
    stale_hash = hashlib.sha256(f.read_bytes()).hexdigest()
    write_docx(f, [("1 Changed", "Heading1"), ("Different bytes", None)])
    db = memory_session()
    svc = VersioningService(db)
    with pytest.raises(AegisError) as exc:
        svc.accept_version("doc-race", f, stale_hash, None, f.stat().st_size)
    assert exc.value.code == "VERSION_HASH_MISMATCH"
    assert not svc.repo.versions("doc-race")
    get_settings.cache_clear()


def test_parser_rejects_corrupt_missing_and_malformed_document_xml(tmp_path):
    corrupt = tmp_path / "corrupt.docx"
    corrupt.write_bytes(b"not a zip")
    with pytest.raises(AegisError):
        parse_docx(corrupt)

    missing = tmp_path / "missing.docx"
    with zipfile.ZipFile(missing, "w") as z:
        z.writestr("docProps/core.xml", "<x/>")
    with pytest.raises(AegisError):
        parse_docx(missing)

    malformed = tmp_path / "malformed.docx"
    with zipfile.ZipFile(malformed, "w") as z:
        z.writestr("word/document.xml", "<not-closed")
    with pytest.raises(AegisError):
        parse_docx(malformed)


def test_parser_handles_empty_heading_unicode_tabs_docm_and_large_table(tmp_path):
    empty = write_docx(tmp_path / "empty.docx", [])
    snap, _ = parse_docx(empty)
    assert snap["clauses"] == {}

    heading = write_docx(tmp_path / "heading.docx", [("1 Scope", "Heading1")])
    snap, _ = parse_docx(heading)
    assert next(iter(snap["clauses"].values()))["clause_no"] == "1"

    unicode_doc = write_docx(tmp_path / "unicode.docm", [("1 Unicode", "Heading1"), ("Café — 安全 ✓", None)])
    snap, _ = parse_docx(unicode_doc)
    assert any("Café" in b["text"] for c in snap["clauses"].values() for b in c["blocks"])

    table = [[f"R{r}C{c}" for c in range(20)] for r in range(100)]
    large = write_docx(tmp_path / "large.docx", [("1 Table", "Heading1")], tables=[table])
    snap, _ = parse_docx(large)
    blocks = [b for c in snap["clauses"].values() for b in c["blocks"] if b["location_type"] == "TableCell"]
    assert len(blocks) == 2000
    assert blocks[-1]["table_row"] == 100 and blocks[-1]["table_column"] == 20


def test_restore_rejects_zip_path_traversal(tmp_path):
    db = memory_session()
    svc = ExperienceService(db)
    bad = tmp_path / "evil.aegisbackup"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("../escape.txt", "owned")
        z.writestr("manifest.json", json.dumps({"format": "AEGIS_BACKUP_V1", "checksums": {}}))
    with pytest.raises(AegisError) as exc:
        svc.restore(str(bad), "RESTORE BACKUP")
    assert exc.value.code == "INVALID_BACKUP"
    assert not (tmp_path / "escape.txt").exists()


def test_full_backup_restore_preserves_database_and_version_history(tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    monkeypatch.setenv("AEGIS_DATA_DIR", str(runtime))
    get_settings.cache_clear()
    settings = get_settings()
    engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Maker = sessionmaker(engine, expire_on_commit=False)

    source = tmp_path / "controlled"; source.mkdir(); base_doc(source / "A.docx")
    db = Maker()
    monitor = MonitoringService(db)
    lib = monitor.create_library(LibraryCreate(name="Backup QA", root_path=str(source)))
    monitor.create_baseline(lib.library_id)
    doc = monitor.repo.documents(lib.library_id)[0]
    version = monitor.versions.repo.versions(doc.document_id)[0]
    expected_hash = version.sha256
    stored_path = Path(version.storage_path)
    assert stored_path.exists()
    backup = ExperienceService(db).backup()
    db.close(); engine.dispose()

    # Damage both DB and version storage after the backup.
    stored_path.unlink()
    engine_damage = create_engine(settings.database_url, connect_args={"check_same_thread": False})
    damaged = sessionmaker(engine_damage, expire_on_commit=False)()
    damaged_doc = damaged.get(Document, doc.document_id); damaged_doc.status = "Error"; damaged.commit(); damaged.close(); engine_damage.dispose()

    dummy = memory_session()
    ExperienceService(dummy).restore(backup["path"], "RESTORE BACKUP")
    dummy.close()

    engine2 = create_engine(settings.database_url, connect_args={"check_same_thread": False})
    db2 = sessionmaker(engine2, expire_on_commit=False)()
    restored_doc = db2.get(Document, doc.document_id)
    restored_version = VersioningService(db2).repo.versions(doc.document_id)[0]
    restored_file = Path(restored_version.storage_path)
    assert restored_doc.status == "Healthy"
    assert restored_file.exists()
    assert hashlib.sha256(restored_file.read_bytes()).hexdigest() == expected_hash == restored_version.sha256
    db2.close(); engine2.dispose(); get_settings.cache_clear()


def test_unsafe_filename_is_stored_as_data_not_executed(tmp_path):
    root = tmp_path / "lib"
    root.mkdir()
    name = 'semi;$(echo hacked) [x].docx'
    base_doc(root / name)
    db = memory_session(); svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Unsafe names", root_path=str(root)))
    svc.create_baseline(lib.library_id)
    doc = svc.repo.documents(lib.library_id)[0]
    assert doc.current_filename == name
    assert not (tmp_path / "hacked").exists()


def test_sqlalchemy_filters_treat_injection_text_as_literal(tmp_path):
    # Smoke-test user-provided owner filters against ORM parameterization.
    from aegis_api.services.governance import GovernanceService
    db = memory_session()
    rows = GovernanceService(db).list_actions(owner="x' OR 1=1 --")
    assert rows == []

def test_inaccessible_known_file_preserves_trusted_hash(tmp_path, monkeypatch):
    root = tmp_path / "lib"; root.mkdir(); f = base_doc(root / "A.docx")
    db = memory_session(); svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Permission", root_path=str(root))); svc.create_baseline(lib.library_id)
    doc = svc.repo.documents(lib.library_id)[0]; trusted = doc.current_sha256
    import aegis_api.services.monitoring as monitoring_module
    real_hash = monitoring_module.hash_file
    monkeypatch.setattr(monitoring_module, "hash_file", lambda path, attempts=3, delay=.15: (_ for _ in ()).throw(PermissionError("simulated lock")))
    svc.reconcile(lib.library_id)
    db.refresh(doc)
    assert doc.status == "Inaccessible" and doc.current_sha256 == trusted
    assert not any(e.event_type == "DOCUMENT_REMOVED" for e in svc.versions.repo.events(doc.document_id))
    monkeypatch.setattr(monitoring_module, "hash_file", real_hash)


def test_rapid_successive_saves_create_only_real_content_events(tmp_path):
    root = tmp_path / "lib"; root.mkdir(); f = base_doc(root / "A.docx")
    db = memory_session(); svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Rapid", root_path=str(root))); svc.create_baseline(lib.library_id)
    did = svc.repo.documents(lib.library_id)[0].document_id
    for word in ["should", "must", "may"]:
        write_docx(f, [("4.2.3 Equipment Isolation", "Heading1"), (f"Isolation {word} be independently verified before maintenance begins.", None)])
        svc.reconcile(lib.library_id)
    events = [e for e in svc.versions.repo.events(did) if e.event_type == "DOCUMENT_MODIFIED"]
    assert len(events) == 3
    assert all(e.fragment_count >= 1 for e in events)
