from __future__ import annotations

from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aegis_api.core.errors import AegisError
from aegis_api.db.base import Base
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.governance import GovernanceService
from aegis_api.services.monitoring import MonitoringService
from tests.docx_factory import write_docx


def make_session():
    engine=create_engine("sqlite:///:memory:",connect_args={"check_same_thread":False}); Base.metadata.create_all(engine)
    return sessionmaker(engine,expire_on_commit=False)()


def changed_event(tmp_path: Path):
    root=tmp_path/"library"; root.mkdir(); source=root/"Procedure.docx"
    write_docx(source,[("4.2 Equipment Isolation","Heading1"),("Isolation shall be verified before maintenance begins.",None)])
    db=make_session(); monitor=MonitoringService(db); lib=monitor.create_library(LibraryCreate(name="Procedures",root_path=str(root))); monitor.create_baseline(lib.library_id)
    doc=monitor.repo.documents(lib.library_id)[0]
    write_docx(source,[("4.2 Equipment Isolation","Heading1"),("Isolation should be verified before maintenance begins.",None)])
    monitor.reconcile(lib.library_id); event=monitor.versions.repo.events(doc.document_id)[0]
    return db,doc,event


def test_explainable_risk_and_default_seed(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db)
    result=gov.event_governance(event.event_id)
    assert result["workflow_state"]=="DETECTED"
    assert result["risk"]["score"]>=30
    assert any(f["rule_code"]=="SHALL_TO_SHOULD" for f in result["risk"]["factors"])
    assert "Technical" in {x["name"] for x in gov.classifications()}


def test_full_happy_path_and_audit_chain(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db)
    gov.assign_reviewer(event.event_id,"Alex Reviewer")
    gov.classify(event.event_id,"Technical")
    comment=gov.add_comment(event.event_id,"Change reviewed against the approved source.")
    assert comment["actor"]=="Local User"
    gov.transition(event.event_id,"ACCEPTED")
    gov.transition(event.event_id,"IMPLEMENTED","Change implemented")
    gov.transition(event.event_id,"VERIFIED","Implementation verified")
    final=gov.transition(event.event_id,"CLOSED","Governance complete")
    assert final["workflow_state"]=="CLOSED"
    transitions=final["transitions"]
    assert transitions[0]["old_state"]=="DETECTED" and transitions[0]["new_state"]=="UNDER_REVIEW"
    assert gov.validate_audit()["valid"] is True
    assert len(gov.repo.all_audit())>=6


def test_invalid_transition_is_blocked(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db)
    with pytest.raises(AegisError) as exc: gov.transition(event.event_id,"CLOSED")
    assert exc.value.code=="INVALID_WORKFLOW_TRANSITION"
    db.refresh(event); assert event.workflow_state=="DETECTED"


def test_reject_and_defer_require_reason(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db); gov.transition(event.event_id,"UNDER_REVIEW")
    with pytest.raises(AegisError) as exc: gov.transition(event.event_id,"REJECTED")
    assert exc.value.code=="REASON_REQUIRED"
    result=gov.transition(event.event_id,"DEFERRED","Awaiting policy owner confirmation")
    assert result["workflow_state"]=="DEFERRED"


def test_action_lifecycle_and_overdue_flag(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db)
    action=gov.create_action(event.event_id,"Confirm requirement wording","Review with process owner","Local User","HIGH","2020-01-01")
    assert action["status"]=="OPEN" and action["overdue"] is True
    action=gov.update_action(action["action_id"],"IN_PROGRESS")
    action=gov.update_action(action["action_id"],"AWAITING_VERIFICATION")
    action=gov.update_action(action["action_id"],"CLOSED")
    assert action["status"]=="CLOSED" and action["verified_by"]=="Local User"


def test_document_governance_is_separate_from_monitoring(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db); old_status=doc.status
    result=gov.update_document_governance(doc.document_id,{"title":"Isolation Procedure","document_number":"PR-004","owner":"Sam Owner","approver":"A. Approver","category":"Procedure","lifecycle":"UNDER_REVIEW","review_cycle_months":24,"next_review_date":"2027-08-08","tags":"safety, isolation"})
    assert result["document_number"]=="PR-004" and result["lifecycle"]=="UNDER_REVIEW" and result["tags"]==["safety","isolation"]
    db.refresh(doc); assert doc.status==old_status


def test_change_request_is_independent_object(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db)
    request=gov.create_request(doc.document_id,"Clarify inspection interval","Current wording is ambiguous","Specify a 30-day interval",source_event_id=event.event_id)
    assert request["document_id"]==doc.document_id and request["source_event_id"]==event.event_id and request["decision"]=="NEW"


def test_audit_tamper_is_detected(tmp_path):
    db,doc,event=changed_event(tmp_path); gov=GovernanceService(db); gov.assign_reviewer(event.event_id,"Reviewer"); gov.classify(event.event_id,"Operational")
    rows=gov.repo.all_audit(); assert gov.validate_audit()["valid"] is True
    rows[0].new_value='{"tampered": true}'; db.commit()
    assert gov.validate_audit()["valid"] is False
