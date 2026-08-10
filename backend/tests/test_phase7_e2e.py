from __future__ import annotations

import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aegis_api.core.errors import AegisError
from aegis_api.db.base import Base
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.analytics import AnalyticsFilters, AnalyticsService
from aegis_api.services.docx_parser import parse_docx
from aegis_api.services.governance import GovernanceService
from aegis_api.services.monitoring import MonitoringService
from tests.docx_factory import base_doc, write_docx


def make_db(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path/'e2e.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)()


def test_full_detect_review_action_close_analytics_journey(tmp_path):
    root = tmp_path / "controlled"
    root.mkdir()
    source = base_doc(root / "Isolation.docx")
    engine, db = make_db(tmp_path)
    monitor = MonitoringService(db)
    lib = monitor.create_library(LibraryCreate(name="Controlled", root_path=str(root)))
    monitor.create_baseline(lib.library_id)
    doc = monitor.repo.documents(lib.library_id)[0]

    # Exact deterministic edit.
    write_docx(source, [("4.2.3 Equipment Isolation", "Heading1"), ("Isolation should be independently verified before maintenance begins.", None)])
    monitor.reconcile(lib.library_id)
    event = monitor.versions.repo.events(doc.document_id)[0]
    assert event.event_type == "DOCUMENT_MODIFIED"
    assert event.fragment_count == 1

    gov = GovernanceService(db)
    risk = gov.event_governance(event.event_id)["risk"]
    assert risk["score"] >= 20
    assert any("shall" in (x.get("evidence") or "").lower() or "mandatory" in x.get("label", "").lower() for x in risk["factors"])

    gov.assign_reviewer(event.event_id, "QA Reviewer")
    gov.classify(event.event_id, "Technical")
    gov.add_comment(event.event_id, "Reviewed against the controlled requirement.")
    action = gov.create_action(
        event.event_id,
        "Confirm revised wording",
        "Confirm the intended obligation before closure.",
        "QA Reviewer",
        "HIGH",
        (date.today() + timedelta(days=7)).isoformat(),
    )
    gov.transition(event.event_id, "ACCEPTED")
    gov.transition(event.event_id, "IMPLEMENTED")
    gov.transition(event.event_id, "VERIFIED")
    gov.transition(event.event_id, "CLOSED")
    gov.update_action(action["action_id"], "IN_PROGRESS")
    gov.update_action(action["action_id"], "AWAITING_VERIFICATION")
    gov.update_action(action["action_id"], "CLOSED", "QA Reviewer")

    state = gov.event_governance(event.event_id)
    assert state["workflow_state"] == "CLOSED"
    assert [t["new_state"] for t in state["transitions"]][-3:] == ["IMPLEMENTED", "VERIFIED", "CLOSED"]
    assert gov.validate_audit()["valid"] is True

    intel = AnalyticsService(db).overview(AnalyticsFilters.from_query(period="30d"))
    assert intel["kpis"]["documents_changed"] == 1
    assert intel["kpis"]["changes_awaiting_review"] == 0
    assert intel["record_counts"]["events"] == 1
    drill = AnalyticsService(db).records(AnalyticsFilters.from_query(period="30d"), "documents_changed")
    assert len(drill) == 1 and drill[0]["document_id"] == doc.document_id
    db.close(); engine.dispose()


def test_delete_recreate_rename_modify_and_move_modify(tmp_path):
    root = tmp_path / "controlled"
    root.mkdir()
    source = base_doc(root / "A.docx")
    engine, db = make_db(tmp_path)
    svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Sequence", root_path=str(root)))
    svc.create_baseline(lib.library_id)
    did = svc.repo.documents(lib.library_id)[0].document_id
    original = source.read_bytes()

    source.unlink(); svc.reconcile(lib.library_id)
    source.write_bytes(original); svc.reconcile(lib.library_id)
    assert svc.repo.documents(lib.library_id)[0].document_id == did

    renamed = root / "Renamed.docx"
    source.rename(renamed); svc.reconcile(lib.library_id)
    write_docx(renamed, [("4.2.3 Equipment Isolation", "Heading1"), ("Isolation must be verified.", None)])
    svc.reconcile(lib.library_id)

    sub = root / "sub"; sub.mkdir()
    moved = sub / renamed.name
    renamed.rename(moved); svc.reconcile(lib.library_id)
    write_docx(moved, [("4.2.3 Equipment Isolation", "Heading1"), ("Isolation may be verified.", None)])
    svc.reconcile(lib.library_id)

    doc = svc.repo.documents(lib.library_id)[0]
    assert doc.document_id == did
    types = [e.event_type for e in svc.versions.repo.events(did)]
    assert "DOCUMENT_REMOVED" in types
    assert "DOCUMENT_RESTORED" in types
    assert "DOCUMENT_RENAMED" in types
    assert "DOCUMENT_MOVED" in types
    assert types.count("DOCUMENT_MODIFIED") >= 2
    db.close(); engine.dispose()


def test_defused_xml_rejects_entity_expansion(tmp_path):
    p = tmp_path / "entity.docx"
    xml = '''<?xml version="1.0"?>
<!DOCTYPE lolz [<!ENTITY a "1234567890"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>&b;</w:t></w:r></w:p></w:body></w:document>'''
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", xml)
    with pytest.raises(AegisError) as exc:
        parse_docx(p)
    assert exc.value.code == "DOCX_PARSE_FAILED"


def test_failed_event_creation_does_not_advance_trusted_document_hash(tmp_path, monkeypatch):
    root = tmp_path / "controlled"; root.mkdir(); source = base_doc(root / "A.docx")
    engine, db = make_db(tmp_path); svc = MonitoringService(db)
    lib = svc.create_library(LibraryCreate(name="Failure", root_path=str(root))); svc.create_baseline(lib.library_id)
    doc = svc.repo.documents(lib.library_id)[0]; trusted = doc.current_sha256
    write_docx(source, [("1 Changed", "Heading1"), ("Different content", None)])

    original_create = svc.versions.create_event
    monkeypatch.setattr(svc.versions, "create_event", lambda **kwargs: (_ for _ in ()).throw(RuntimeError("simulated event failure")))
    svc.reconcile(lib.library_id)
    db.refresh(doc)
    assert doc.current_sha256 == trusted
    assert doc.status == "Error"
    monkeypatch.setattr(svc.versions, "create_event", original_create)
    # Recovery on next reconciliation must create a real event and advance state.
    svc.reconcile(lib.library_id)
    db.refresh(doc)
    assert doc.status == "Healthy" and doc.current_sha256 != trusted
    assert svc.versions.repo.events(doc.document_id)[0].event_type == "DOCUMENT_MODIFIED"
    db.close(); engine.dispose()
