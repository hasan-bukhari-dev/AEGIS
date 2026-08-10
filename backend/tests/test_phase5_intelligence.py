from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from aegis_api.db.base import Base
from aegis_api.db.session import get_db
from aegis_api.main import app
from aegis_api.models.governance import DocumentGovernance, GovernanceAction, Review, RiskAssessment, WorkflowTransition
from aegis_api.models.monitoring import Document, Library, MonitorRun
from aegis_api.models.versioning import ChangeEvent, ChangeFragment
from aegis_api.services.analytics import AnalyticsFilters, AnalyticsService


def seed(db):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    lib1=Library(name="Policies",root_path="/qa/policies",status="ACTIVE",last_scan_at=now)
    lib2=Library(name="Procedures",root_path="/qa/procedures",status="ACTIVE",last_scan_at=now)
    db.add_all([lib1,lib2]); db.flush()
    d1=Document(library_id=lib1.library_id,current_relative_path="Policy-01.docx",current_filename="Policy-01.docx",extension=".docx",status="Healthy",first_seen_at=now,last_seen_at=now)
    d2=Document(library_id=lib1.library_id,current_relative_path="Policy-02.docx",current_filename="Policy-02.docx",extension=".docx",status="Inaccessible",first_seen_at=now,last_seen_at=now)
    d3=Document(library_id=lib2.library_id,current_relative_path="Procedure-01.docx",current_filename="Procedure-01.docx",extension=".docx",status="Healthy",first_seen_at=now,last_seen_at=now)
    db.add_all([d1,d2,d3]); db.flush()
    db.add_all([
        DocumentGovernance(document_id=d1.document_id,title="Isolation Policy",owner="Alice",lifecycle="ACTIVE",updated_by="QA"),
        DocumentGovernance(document_id=d2.document_id,title="Permit Policy",owner="Bob",lifecycle="UNDER_REVIEW",updated_by="QA"),
        DocumentGovernance(document_id=d3.document_id,title="Inspection Procedure",owner="Alice",lifecycle="ACTIVE",updated_by="QA"),
    ])
    e1=ChangeEvent(document_id=d1.document_id,event_type="DOCUMENT_MODIFIED",detected_at=now-timedelta(days=2),fragment_count=3,workflow_state="CLOSED")
    e2=ChangeEvent(document_id=d2.document_id,event_type="DOCUMENT_MODIFIED",detected_at=now-timedelta(days=1),fragment_count=2,workflow_state="UNDER_REVIEW")
    e3=ChangeEvent(document_id=d3.document_id,event_type="DOCUMENT_RENAMED",detected_at=now-timedelta(hours=3),fragment_count=0,workflow_state="DETECTED")
    e_old=ChangeEvent(document_id=d1.document_id,event_type="DOCUMENT_MODIFIED",detected_at=now-timedelta(days=60),fragment_count=1,workflow_state="CLOSED")
    db.add_all([e1,e2,e3,e_old]);db.flush()
    db.add_all([
        RiskAssessment(event_id=e1.event_id,score=70,band="HIGH",assessed_at=now),
        RiskAssessment(event_id=e2.event_id,score=85,band="CRITICAL",assessed_at=now),
        RiskAssessment(event_id=e3.event_id,score=0,band="INFORMATIONAL",assessed_at=now),
        RiskAssessment(event_id=e_old.event_id,score=10,band="INFORMATIONAL",assessed_at=now),
    ])
    db.add_all([
        Review(event_id=e1.event_id,reviewer="Alice",status="COMPLETED",started_at=now-timedelta(days=2),completed_at=now-timedelta(days=2)+timedelta(hours=4),decision="ACCEPTED"),
        Review(event_id=e2.event_id,reviewer="Bob",status="OPEN",started_at=now-timedelta(hours=80)),
    ])
    for state,hrs in [("UNDER_REVIEW",47),("ACCEPTED",46),("IMPLEMENTED",30),("VERIFIED",20),("CLOSED",10)]:
        db.add(WorkflowTransition(event_id=e1.event_id,actor="QA",occurred_at=now-timedelta(hours=hrs),old_state="DETECTED",new_state=state))
    db.add(WorkflowTransition(event_id=e2.event_id,actor="QA",occurred_at=now-timedelta(hours=20),old_state="DETECTED",new_state="UNDER_REVIEW"))
    db.add(GovernanceAction(event_id=e2.event_id,title="Resolve wording",owner="Bob",priority="HIGH",status="OPEN",due_date=date.today()-timedelta(days=2),created_by="QA"))
    db.add(GovernanceAction(event_id=e1.event_id,title="Complete",owner="Alice",priority="LOW",status="CLOSED",due_date=date.today()-timedelta(days=5),created_by="QA"))
    db.add(MonitorRun(library_id=lib1.library_id,run_type="RECONCILIATION",status="COMPLETED",started_at=now-timedelta(minutes=5),completed_at=now,discovered_count=2,healthy_count=1,inaccessible_count=1,missing_count=0))
    for e in (e1,e2):
        for i in range(e.fragment_count): db.add(ChangeFragment(event_id=e.event_id,document_id=e.document_id,fragment_type="REPLACED",removed_text=f"old{i}",added_text=f"new{i}",detected_at=e.detected_at))
    db.commit()
    return {"lib1":lib1,"lib2":lib2,"d1":d1,"d2":d2,"d3":d3,"e1":e1,"e2":e2,"e3":e3}


def test_intelligence_metrics_reconcile_and_filter(tmp_path: Path):
    engine=create_engine(f"sqlite:///{(tmp_path/'intel.db').as_posix()}",connect_args={"check_same_thread":False}); Base.metadata.create_all(engine); Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db:
        ids=seed(db); svc=AnalyticsService(db); f=AnalyticsFilters.from_query(period="30d")
        out=svc.overview(f)
        assert out["kpis"] == {"monitored_documents":3,"documents_changed":3,"changes_awaiting_review":2,"high_critical_changes":2,"overdue_actions":1,"monitoring_coverage":66.7}
        assert sum(x["change_events"] for x in out["change_activity"]) == 3
        assert sum(x["content_fragments"] for x in out["change_activity"]) == 5
        assert {x["key"]:x["value"] for x in out["risk_distribution"]}["CRITICAL"] == 1
        funnel={x["key"]:x["value"] for x in out["governance_funnel"]}
        assert funnel["DETECTED"]==3 and funnel["ACCEPTED"]==1 and funnel["CLOSED"]==1
        assert out["review_performance"]["overdue_reviews"] == 1
        alice=svc.overview(AnalyticsFilters.from_query(period="30d",owner="Alice"))
        assert alice["kpis"]["monitored_documents"] == 2
        assert alice["kpis"]["documents_changed"] == 2
        policies=svc.overview(AnalyticsFilters.from_query(period="30d",library_id=ids["lib1"].library_id))
        assert policies["kpis"]["monitored_documents"] == 2
        assert policies["kpis"]["documents_changed"] == 2


def test_drill_through_and_csv_match_kpi(tmp_path: Path):
    engine=create_engine(f"sqlite:///{(tmp_path/'drill.db').as_posix()}",connect_args={"check_same_thread":False}); Base.metadata.create_all(engine); Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db:
        seed(db); svc=AnalyticsService(db); f=AnalyticsFilters.from_query(period="30d")
        overview=svc.overview(f)
        rows=svc.records(f,"high_critical_changes")
        assert len(rows)==overview["kpis"]["high_critical_changes"]==2
        assert all(r["record_type"]=="change" and r["event_id"] for r in rows)
        csv_text=svc.records_csv(f,"high_critical_changes")
        assert "event_id" in csv_text and csv_text.count("\n")>=3


def test_analytics_api(tmp_path: Path):
    engine=create_engine(f"sqlite:///{(tmp_path/'api.db').as_posix()}",connect_args={"check_same_thread":False}); Base.metadata.create_all(engine); Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db: seed(db)
    def override():
        db=Session()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db]=override
    try:
        with TestClient(app) as c:
            r=c.get('/api/v1/analytics/overview?period=30d'); assert r.status_code==200 and r.json()['kpis']['documents_changed']==3
            r=c.get('/api/v1/analytics/records?period=30d&metric=overdue_actions'); assert r.status_code==200 and len(r.json())==1
            r=c.get('/api/v1/analytics/records.csv?period=30d&metric=high_critical_changes'); assert r.status_code==200 and 'text/csv' in r.headers['content-type']
    finally: app.dependency_overrides.clear()
