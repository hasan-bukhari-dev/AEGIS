from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Iterable

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from aegis_api.models.governance import (
    DocumentGovernance,
    GovernanceAction,
    Review,
    RiskAssessment,
    WorkflowTransition,
)
from aegis_api.models.monitoring import Document, Library, MonitorRun
from aegis_api.models.versioning import ChangeEvent, ChangeFragment

OPEN_WORKFLOW = {"DETECTED", "UNDER_REVIEW", "DECISION_REQUIRED", "DEFERRED"}
HIGH_RISK = {"HIGH", "CRITICAL"}
CLOSED_ACTIONS = {"CLOSED", "CANCELLED"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


@dataclass(frozen=True)
class AnalyticsFilters:
    start: datetime | None = None
    end: datetime | None = None
    library_id: str | None = None
    document_id: str | None = None
    owner: str | None = None
    lifecycle: str | None = None
    risk: str | None = None
    workflow_state: str | None = None
    change_type: str | None = None

    @classmethod
    def from_query(
        cls,
        *,
        period: str = "30d",
        start: str | None = None,
        end: str | None = None,
        library_id: str | None = None,
        document_id: str | None = None,
        owner: str | None = None,
        lifecycle: str | None = None,
        risk: str | None = None,
        workflow_state: str | None = None,
        change_type: str | None = None,
    ) -> "AnalyticsFilters":
        now = utcnow()
        if start:
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            if start_dt.tzinfo is None:
                start_dt = start_dt.replace(tzinfo=timezone.utc)
        else:
            days = {"7d": 7, "30d": 30, "90d": 90, "365d": 365}.get(period.lower())
            start_dt = now - timedelta(days=days) if days else None
        if end:
            end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
            if end_dt.tzinfo is None:
                end_dt = end_dt.replace(tzinfo=timezone.utc)
        else:
            end_dt = now
        return cls(
            start=_naive_utc(start_dt), end=_naive_utc(end_dt), library_id=library_id,
            document_id=document_id, owner=owner, lifecycle=lifecycle,
            risk=risk.upper() if risk else None,
            workflow_state=workflow_state.upper() if workflow_state else None,
            change_type=change_type.upper() if change_type else None,
        )


class AnalyticsService:
    """Single analytics query layer for AEGIS Intelligence.

    UI components never assemble SQL or recompute KPI definitions. All metrics and
    drill-through records originate here so every number has one auditable meaning.
    """

    def __init__(self, db: Session):
        self.db = db

    def overview(self, filters: AnalyticsFilters) -> dict:
        event_rows = self._event_rows(filters)
        event_ids = [row[0].event_id for row in event_rows]
        document_ids = {row[0].document_id for row in event_rows}

        monitored = self._monitored_documents(filters)
        health = self._monitoring_health(filters)
        awaiting = sum(1 for event, *_ in event_rows if event.workflow_state in OPEN_WORKFLOW)
        high = sum(1 for _, _, _, risk, _ in event_rows if risk and risk.band in HIGH_RISK)
        overdue_actions = self._overdue_actions(filters)

        return {
            "filters": self.filter_options(filters),
            "kpis": {
                "monitored_documents": monitored,
                "documents_changed": len(document_ids),
                "changes_awaiting_review": awaiting,
                "high_critical_changes": high,
                "overdue_actions": len(overdue_actions),
                "monitoring_coverage": health["coverage_percent"],
            },
            "change_activity": self._change_activity(event_rows),
            "risk_distribution": self._risk_distribution(event_rows),
            "change_type_distribution": self._change_type_distribution(event_rows),
            "governance_funnel": self._governance_funnel(event_rows),
            "review_performance": self._review_performance(event_rows, event_ids),
            "top_documents": self._top_documents(event_rows),
            "owner_workload": self._owner_workload(filters),
            "monitoring_health": health,
            "record_counts": {
                "events": len(event_ids),
                "documents": len(document_ids),
            },
        }

    def filter_options(self, filters: AnalyticsFilters | None = None) -> dict:
        libraries = list(self.db.execute(select(Library.library_id, Library.name).order_by(Library.name)).all())
        docs = list(self.db.execute(select(Document.document_id, Document.current_filename).order_by(Document.current_filename)).all())
        owners = [x for x in self.db.scalars(select(DocumentGovernance.owner).where(DocumentGovernance.owner.is_not(None)).distinct().order_by(DocumentGovernance.owner)).all() if x]
        lifecycles = [x for x in self.db.scalars(select(DocumentGovernance.lifecycle).distinct().order_by(DocumentGovernance.lifecycle)).all() if x]
        risks = [x for x in self.db.scalars(select(RiskAssessment.band).distinct().order_by(RiskAssessment.band)).all() if x]
        workflows = [x for x in self.db.scalars(select(ChangeEvent.workflow_state).distinct().order_by(ChangeEvent.workflow_state)).all() if x]
        change_types = [x for x in self.db.scalars(select(ChangeEvent.event_type).distinct().order_by(ChangeEvent.event_type)).all() if x]
        return {
            "libraries": [{"id": i, "name": n} for i, n in libraries],
            "documents": [{"id": i, "name": n} for i, n in docs],
            "owners": owners,
            "lifecycles": lifecycles,
            "risks": risks,
            "workflow_states": workflows,
            "change_types": change_types,
        }

    def records(self, filters: AnalyticsFilters, metric: str | None = None, value: str | None = None, limit: int = 500) -> list[dict]:
        metric = (metric or "events").lower()
        if metric == "monitored_documents":
            return self._document_records(filters, limit)
        if metric == "overdue_actions":
            return [self._action_record(a) for a in self._overdue_actions(filters)[:limit]]
        if metric == "monitoring_health":
            return self._health_records(filters, value, limit)

        rows = self._event_rows(filters)
        if metric == "documents_changed":
            seen: set[str] = set(); out = []
            for event, doc, gov, risk, lib in rows:
                if event.document_id in seen: continue
                seen.add(event.document_id)
                out.append(self._event_record(event, doc, gov, risk, lib))
            return out[:limit]
        if metric == "changes_awaiting_review":
            rows = [r for r in rows if r[0].workflow_state in OPEN_WORKFLOW]
        elif metric == "high_critical_changes":
            rows = [r for r in rows if r[3] and r[3].band in HIGH_RISK]
        elif metric == "risk" and value:
            rows = [r for r in rows if r[3] and r[3].band == value.upper()]
        elif metric == "change_type" and value:
            rows = [r for r in rows if r[0].event_type == value.upper()]
        elif metric == "workflow" and value:
            rows = [r for r in rows if r[0].workflow_state == value.upper()]
        elif metric == "owner" and value:
            rows = [r for r in rows if r[2] and (r[2].owner or "") == value]
        elif metric == "document" and value:
            rows = [r for r in rows if r[0].document_id == value]
        return [self._event_record(*r) for r in rows[:limit]]

    def records_csv(self, filters: AnalyticsFilters, metric: str | None = None, value: str | None = None) -> str:
        rows = self.records(filters, metric, value, limit=10000)
        if not rows:
            return ""
        stream = io.StringIO()
        fieldnames = list(rows[0].keys())
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
        return stream.getvalue()

    def _event_rows(self, f: AnalyticsFilters):
        stmt = (
            select(ChangeEvent, Document, DocumentGovernance, RiskAssessment, Library)
            .join(Document, Document.document_id == ChangeEvent.document_id)
            .join(Library, Library.library_id == Document.library_id)
            .outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id)
            .outerjoin(RiskAssessment, RiskAssessment.event_id == ChangeEvent.event_id)
            .order_by(ChangeEvent.detected_at.desc())
        )
        conditions = []
        if f.start: conditions.append(ChangeEvent.detected_at >= f.start)
        if f.end: conditions.append(ChangeEvent.detected_at <= f.end)
        if f.library_id: conditions.append(Document.library_id == f.library_id)
        if f.document_id: conditions.append(Document.document_id == f.document_id)
        if f.owner: conditions.append(DocumentGovernance.owner == f.owner)
        if f.lifecycle: conditions.append(DocumentGovernance.lifecycle == f.lifecycle)
        if f.risk: conditions.append(RiskAssessment.band == f.risk)
        if f.workflow_state: conditions.append(ChangeEvent.workflow_state == f.workflow_state)
        if f.change_type: conditions.append(ChangeEvent.event_type == f.change_type)
        if conditions: stmt = stmt.where(and_(*conditions))
        return list(self.db.execute(stmt).all())

    def _monitored_documents(self, f: AnalyticsFilters) -> int:
        stmt = select(func.count(Document.document_id)).select_from(Document).outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id)
        conditions = []
        if f.library_id: conditions.append(Document.library_id == f.library_id)
        if f.document_id: conditions.append(Document.document_id == f.document_id)
        if f.owner: conditions.append(DocumentGovernance.owner == f.owner)
        if f.lifecycle: conditions.append(DocumentGovernance.lifecycle == f.lifecycle)
        if conditions: stmt = stmt.where(and_(*conditions))
        return int(self.db.scalar(stmt) or 0)

    def _change_activity(self, rows) -> list[dict]:
        grouped: dict[str, dict] = {}
        for event, *_ in rows:
            day = event.detected_at.date().isoformat()
            item = grouped.setdefault(day, {"date": day, "documents": set(), "events": 0, "fragments": 0})
            item["documents"].add(event.document_id); item["events"] += 1; item["fragments"] += event.fragment_count
        return [{"date": k, "documents_changed": len(v["documents"]), "change_events": v["events"], "content_fragments": v["fragments"]} for k, v in sorted(grouped.items())]

    def _risk_distribution(self, rows) -> list[dict]:
        order = ["INFORMATIONAL", "LOW", "MODERATE", "HIGH", "CRITICAL", "UNASSESSED"]
        counts = {k: 0 for k in order}
        for _, _, _, risk, _ in rows: counts[risk.band if risk else "UNASSESSED"] = counts.get(risk.band if risk else "UNASSESSED", 0) + 1
        return [{"name": k.title(), "value": counts[k], "key": k} for k in order if counts[k] or k != "UNASSESSED"]

    def _change_type_distribution(self, rows) -> list[dict]:
        counts: dict[str, int] = {}
        for event, *_ in rows: counts[event.event_type] = counts.get(event.event_type, 0) + 1
        return [{"name": k.replace("_", " ").title(), "value": v, "key": k} for k, v in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]

    def _governance_funnel(self, rows) -> list[dict]:
        # Cumulative milestones: a closed record has necessarily reached all prior milestones only
        # when corresponding workflow transitions exist. This uses transition history rather than
        # guessing from the current state.
        event_ids = [r[0].event_id for r in rows]
        if not event_ids:
            return [{"name": n, "value": 0, "key": n.upper()} for n in ["Detected", "Reviewed", "Accepted", "Implemented", "Verified", "Closed"]]
        transitions = list(self.db.execute(select(WorkflowTransition.event_id, WorkflowTransition.new_state).where(WorkflowTransition.event_id.in_(event_ids))).all())
        reached: dict[str, set[str]] = {eid: {"DETECTED"} for eid in event_ids}
        for eid, state in transitions: reached.setdefault(eid, {"DETECTED"}).add(state)
        stages = [
            ("Detected", lambda s: True),
            ("Reviewed", lambda s: bool(s & {"UNDER_REVIEW", "DECISION_REQUIRED", "ACCEPTED", "DEFERRED", "REJECTED", "IMPLEMENTED", "VERIFIED", "CLOSED"})),
            ("Accepted", lambda s: "ACCEPTED" in s),
            ("Implemented", lambda s: "IMPLEMENTED" in s),
            ("Verified", lambda s: "VERIFIED" in s),
            ("Closed", lambda s: "CLOSED" in s),
        ]
        return [{"name": name, "value": sum(1 for s in reached.values() if pred(s)), "key": name.upper()} for name, pred in stages]

    def _review_performance(self, event_rows, event_ids: list[str]) -> dict:
        if not event_ids:
            return {"median_review_hours": None, "median_open_review_age_hours": None, "open_reviews": 0, "overdue_reviews": 0, "median_closure_hours": None}
        reviews = list(self.db.scalars(select(Review).where(Review.event_id.in_(event_ids))).all())
        now = utcnow().replace(tzinfo=None)
        completed = [(_naive_utc(r.completed_at) - _naive_utc(r.started_at)).total_seconds()/3600 for r in reviews if r.completed_at]
        open_ages = [(now - _naive_utc(r.started_at)).total_seconds()/3600 for r in reviews if r.status == "OPEN"]
        # Default review SLA is intentionally transparent and local-only for v1 analytics.
        overdue = sum(1 for hours in open_ages if hours > 72)
        transitions = list(self.db.scalars(select(WorkflowTransition).where(WorkflowTransition.event_id.in_(event_ids)).order_by(WorkflowTransition.event_id, WorkflowTransition.occurred_at)).all())
        by_event: dict[str, list[WorkflowTransition]] = {}
        for t in transitions: by_event.setdefault(t.event_id, []).append(t)
        closure_hours = []
        event_detected = {r[0].event_id: _naive_utc(r[0].detected_at) for r in event_rows}
        for eid, items in by_event.items():
            closed = next((x for x in items if x.new_state == "CLOSED"), None)
            if closed and eid in event_detected: closure_hours.append((_naive_utc(closed.occurred_at) - event_detected[eid]).total_seconds()/3600)
        return {
            "median_review_hours": round(median(completed), 1) if completed else None,
            "median_open_review_age_hours": round(median(open_ages), 1) if open_ages else None,
            "open_reviews": len(open_ages),
            "overdue_reviews": overdue,
            "review_sla_hours": 72,
            "median_closure_hours": round(median(closure_hours), 1) if closure_hours else None,
        }

    def _top_documents(self, rows) -> list[dict]:
        grouped: dict[str, dict] = {}
        for event, doc, gov, _, lib in rows:
            item = grouped.setdefault(doc.document_id, {"document_id": doc.document_id, "name": (gov.title if gov and gov.title else doc.current_filename), "library": lib.name, "events": 0, "fragments": 0})
            item["events"] += 1; item["fragments"] += event.fragment_count
        return sorted(grouped.values(), key=lambda x: (-x["events"], -x["fragments"], x["name"]))[:10]

    def _owner_workload(self, f: AnalyticsFilters) -> list[dict]:
        stmt = select(GovernanceAction).where(GovernanceAction.status.not_in(CLOSED_ACTIONS))
        if f.owner:
            stmt = stmt.where(GovernanceAction.owner == f.owner)
        if f.library_id or f.document_id or f.lifecycle:
            stmt = stmt.outerjoin(ChangeEvent, ChangeEvent.event_id == GovernanceAction.event_id).outerjoin(Document, Document.document_id == ChangeEvent.document_id).outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id)
            if f.library_id: stmt = stmt.where(Document.library_id == f.library_id)
            if f.document_id: stmt = stmt.where(Document.document_id == f.document_id)
            if f.lifecycle: stmt = stmt.where(DocumentGovernance.lifecycle == f.lifecycle)
        actions = list(self.db.scalars(stmt).all())
        grouped: dict[str, dict] = {}
        today = date.today()
        for a in actions:
            item = grouped.setdefault(a.owner or "Unassigned", {"owner": a.owner or "Unassigned", "open_actions": 0, "overdue_actions": 0})
            item["open_actions"] += 1
            if a.due_date and a.due_date < today: item["overdue_actions"] += 1
        return sorted(grouped.values(), key=lambda x: (-x["open_actions"], x["owner"]))[:12]

    def _monitoring_health(self, f: AnalyticsFilters) -> dict:
        stmt = select(Document.status, func.count(Document.document_id)).select_from(Document).outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id).group_by(Document.status)
        if f.library_id: stmt = stmt.where(Document.library_id == f.library_id)
        if f.document_id: stmt = stmt.where(Document.document_id == f.document_id)
        if f.owner: stmt = stmt.where(DocumentGovernance.owner == f.owner)
        if f.lifecycle: stmt = stmt.where(DocumentGovernance.lifecycle == f.lifecycle)
        counts = {status: int(count) for status, count in self.db.execute(stmt).all()}
        total = sum(counts.values()); healthy = counts.get("Healthy", 0)
        last_run_stmt = select(MonitorRun).order_by(MonitorRun.completed_at.desc()).limit(1)
        if f.library_id: last_run_stmt = last_run_stmt.where(MonitorRun.library_id == f.library_id)
        last_run = self.db.scalar(last_run_stmt)
        return {
            "total": total,
            "healthy": healthy,
            "inaccessible": counts.get("Inaccessible", 0),
            "missing": counts.get("Missing", 0),
            "unsupported": counts.get("Unsupported", 0),
            "error": counts.get("Error", 0),
            "parse_pending": counts.get("ParsePending", 0),
            "coverage_percent": round((healthy / total * 100), 1) if total else 100.0,
            "last_reconciliation_at": last_run.completed_at if last_run else None,
            "last_reconciliation_status": last_run.status if last_run else None,
        }

    def _overdue_actions(self, f: AnalyticsFilters) -> list[GovernanceAction]:
        stmt = select(GovernanceAction).where(GovernanceAction.status.not_in(CLOSED_ACTIONS), GovernanceAction.due_date.is_not(None), GovernanceAction.due_date < date.today())
        if f.owner: stmt = stmt.where(GovernanceAction.owner == f.owner)
        if f.library_id or f.document_id or f.lifecycle:
            stmt = stmt.outerjoin(ChangeEvent, ChangeEvent.event_id == GovernanceAction.event_id).outerjoin(Document, Document.document_id == ChangeEvent.document_id).outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id)
            if f.library_id: stmt = stmt.where(Document.library_id == f.library_id)
            if f.document_id: stmt = stmt.where(Document.document_id == f.document_id)
            if f.lifecycle: stmt = stmt.where(DocumentGovernance.lifecycle == f.lifecycle)
        return list(self.db.scalars(stmt.order_by(GovernanceAction.due_date)).all())

    def _document_records(self, f: AnalyticsFilters, limit: int) -> list[dict]:
        stmt = select(Document, Library, DocumentGovernance).join(Library, Library.library_id == Document.library_id).outerjoin(DocumentGovernance, DocumentGovernance.document_id == Document.document_id).order_by(Document.current_filename).limit(limit)
        cond=[]
        if f.library_id: cond.append(Document.library_id == f.library_id)
        if f.document_id: cond.append(Document.document_id == f.document_id)
        if f.owner: cond.append(DocumentGovernance.owner == f.owner)
        if f.lifecycle: cond.append(DocumentGovernance.lifecycle == f.lifecycle)
        if cond: stmt=stmt.where(and_(*cond))
        return [{"record_type":"document","document_id":d.document_id,"document_name":g.title if g and g.title else d.current_filename,"library":l.name,"owner":g.owner if g else None,"lifecycle":g.lifecycle if g else "ACTIVE","status":d.status,"relative_path":d.current_relative_path} for d,l,g in self.db.execute(stmt).all()]

    def _health_records(self, f: AnalyticsFilters, value: str | None, limit: int):
        stmt = select(Document, Library).join(Library, Library.library_id == Document.library_id).order_by(Document.status, Document.current_filename).limit(limit)
        conditions=[]
        if f.library_id: conditions.append(Document.library_id == f.library_id)
        if value: conditions.append(func.lower(Document.status) == value.lower())
        if conditions: stmt=stmt.where(and_(*conditions))
        return [{"record_type":"document","document_id":d.document_id,"document_name":d.current_filename,"library":l.name,"status":d.status,"relative_path":d.current_relative_path,"last_error":d.last_error} for d,l in self.db.execute(stmt).all()]

    def _event_record(self, event, doc, gov, risk, lib):
        return {
            "record_type": "change",
            "event_id": event.event_id,
            "document_id": doc.document_id,
            "document_name": gov.title if gov and gov.title else doc.current_filename,
            "library": lib.name,
            "owner": gov.owner if gov else None,
            "lifecycle": gov.lifecycle if gov else "ACTIVE",
            "detected_at": event.detected_at.isoformat() if event.detected_at else None,
            "change_type": event.event_type,
            "fragment_count": event.fragment_count,
            "workflow_state": event.workflow_state,
            "risk_band": risk.band if risk else "UNASSESSED",
            "risk_score": risk.score if risk else None,
        }

    def _action_record(self, a: GovernanceAction):
        return {"record_type":"action","action_id":a.action_id,"event_id":a.event_id,"title":a.title,"owner":a.owner,"priority":a.priority,"status":a.status,"due_date":a.due_date.isoformat() if a.due_date else None,"overdue":bool(a.due_date and a.due_date < date.today() and a.status not in CLOSED_ACTIONS)}
