from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy.orm import Session

from aegis_api.core.errors import AegisError, NotFoundError
from aegis_api.models.governance import (
    ChangeClassification, ChangeRequest, DocumentGovernance, GovernanceAction,
    LocalUser, Review, ReviewComment, WorkflowTransition,
)
from aegis_api.models.monitoring import Document
from aegis_api.repositories.governance import GovernanceRepository
from aegis_api.services.audit import AuditService
from aegis_api.services.risk import RiskService

WORKFLOW_STATES={"DETECTED","UNDER_REVIEW","DECISION_REQUIRED","ACCEPTED","DEFERRED","REJECTED","IMPLEMENTED","VERIFIED","CLOSED","WITHDRAWN"}
ALLOWED={
    "DETECTED":{"UNDER_REVIEW","WITHDRAWN"},
    "UNDER_REVIEW":{"DECISION_REQUIRED","ACCEPTED","DEFERRED","REJECTED","WITHDRAWN"},
    "DECISION_REQUIRED":{"ACCEPTED","DEFERRED","REJECTED","WITHDRAWN"},
    "DEFERRED":{"UNDER_REVIEW","WITHDRAWN"},
    "ACCEPTED":{"IMPLEMENTED","CLOSED"},
    "REJECTED":{"CLOSED","WITHDRAWN"},
    "IMPLEMENTED":{"VERIFIED"},
    "VERIFIED":{"CLOSED"},
    "CLOSED":set(), "WITHDRAWN":set(),
}
ACTION_STATES={"OPEN","IN_PROGRESS","AWAITING_VERIFICATION","CLOSED","CANCELLED"}
ACTION_ALLOWED={"OPEN":{"IN_PROGRESS","CANCELLED"},"IN_PROGRESS":{"AWAITING_VERIFICATION","CANCELLED"},"AWAITING_VERIFICATION":{"CLOSED","IN_PROGRESS","CANCELLED"},"CLOSED":set(),"CANCELLED":set()}
LIFECYCLES={"DRAFT","ACTIVE","UNDER_REVIEW","SUPERSEDED","MERGED","WITHDRAWN","ARCHIVED"}
DEFAULT_CLASSIFICATIONS=["Technical","Legal / Regulatory","Operational","Editorial","Learning from Incident","Audit Finding","Administrative","Other"]


def utcnow(): return datetime.now(timezone.utc)


class GovernanceService:
    def __init__(self, db: Session):
        self.db=db; self.repo=GovernanceRepository(db); self.audit=AuditService(db); self.risk=RiskService(db); self.seed_defaults()
    def seed_defaults(self):
        if not self.repo.local_user(): self.repo.add(LocalUser(display_name="Local User", role="Administrator"))
        existing={x.name for x in self.repo.classifications()}
        for i,name in enumerate(DEFAULT_CLASSIFICATIONS):
            if name not in existing: self.repo.add(ChangeClassification(name=name,sort_order=i))
        self.risk.seed_rules()
    def actor(self): return self.repo.local_user().display_name
    def profile(self):
        u=self.repo.local_user(); return {"user_id":u.user_id,"display_name":u.display_name,"role":u.role}
    def update_profile(self, display_name: str):
        u=self.repo.local_user(); old={"display_name":u.display_name}; u.display_name=display_name.strip() or "Local User"; self.audit.record(actor=u.display_name,action="LOCAL_USER_UPDATED",object_type="user",object_id=u.user_id,old_value=old,new_value={"display_name":u.display_name}); self.db.commit(); return self.profile()
    def classifications(self): return [{"classification_id":c.classification_id,"name":c.name,"sort_order":c.sort_order} for c in self.repo.classifications()]
    def _event(self,event_id):
        e=self.repo.event(event_id)
        if not e: raise NotFoundError("Change event not found.")
        return e
    def event_governance(self,event_id):
        e=self._event(event_id); risk=self.risk.assess(event_id); reviews=self.repo.reviews(event_id); comments=self.repo.comments(event_id); actions=self.repo.actions(event_id); transitions=self.repo.transitions(event_id)
        return {"event_id":event_id,"workflow_state":e.workflow_state,"classification":e.classification,"assigned_reviewer":e.assigned_reviewer,"risk":risk,"reviews":[self._review(r) for r in reviews],"comments":[self._comment(c) for c in comments],"actions":[self._action(a) for a in actions],"transitions":[self._transition(t) for t in transitions]}
    def transition(self,event_id,new_state,reason=None,actor=None):
        e=self._event(event_id); actor=actor or self.actor(); new_state=new_state.upper()
        if new_state not in WORKFLOW_STATES: raise AegisError("INVALID_WORKFLOW_STATE","Unknown workflow state.",400)
        if new_state not in ALLOWED.get(e.workflow_state,set()): raise AegisError("INVALID_WORKFLOW_TRANSITION",f"Cannot move from {e.workflow_state} to {new_state}.",409,{"allowed":sorted(ALLOWED.get(e.workflow_state,set()))})
        if new_state in {"DEFERRED","REJECTED","WITHDRAWN"} and not (reason or "").strip(): raise AegisError("REASON_REQUIRED",f"A reason is required when marking a change {new_state.lower()}.",400)
        old=e.workflow_state; e.workflow_state=new_state; t=self.repo.add(WorkflowTransition(event_id=event_id,actor=actor,old_state=old,new_state=new_state,reason=reason))
        self.audit.record(actor=actor,action="WORKFLOW_TRANSITION",object_type="change_event",object_id=event_id,old_value={"state":old},new_value={"state":new_state,"reason":reason})
        # Complete open review for terminal decision states.
        if new_state in {"ACCEPTED","DEFERRED","REJECTED","WITHDRAWN"}:
            for r in self.repo.reviews(event_id):
                if r.status=="OPEN": r.status="COMPLETED"; r.completed_at=utcnow(); r.decision=new_state; r.notes=reason or r.notes
        self.db.commit(); return self.event_governance(event_id)
    def assign_reviewer(self,event_id,reviewer):
        e=self._event(event_id); actor=self.actor(); reviewer=reviewer.strip()
        if not reviewer: raise AegisError("REVIEWER_REQUIRED","Reviewer name is required.",400)
        old=e.assigned_reviewer; e.assigned_reviewer=reviewer; open_review=next((r for r in self.repo.reviews(event_id) if r.status=="OPEN"),None)
        if not open_review: self.repo.add(Review(event_id=event_id,reviewer=reviewer,status="OPEN"))
        else: open_review.reviewer=reviewer
        if e.workflow_state=="DETECTED": self.repo.add(WorkflowTransition(event_id=event_id,actor=actor,old_state="DETECTED",new_state="UNDER_REVIEW",reason="Reviewer assigned")); e.workflow_state="UNDER_REVIEW"
        self.audit.record(actor=actor,action="REVIEWER_ASSIGNED",object_type="change_event",object_id=event_id,old_value={"reviewer":old},new_value={"reviewer":reviewer})
        self.db.commit(); return self.event_governance(event_id)
    def classify(self,event_id,classification):
        e=self._event(event_id); names={c.name for c in self.repo.classifications()}
        if classification not in names: raise AegisError("INVALID_CLASSIFICATION","Choose a configured change classification.",400)
        old=e.classification; e.classification=classification; self.audit.record(actor=self.actor(),action="CHANGE_CLASSIFIED",object_type="change_event",object_id=event_id,old_value={"classification":old},new_value={"classification":classification}); self.db.commit(); return self.event_governance(event_id)
    def add_comment(self,event_id,body,fragment_id=None,parent_comment_id=None):
        self._event(event_id); body=body.strip()
        if not body: raise AegisError("COMMENT_REQUIRED","Comment cannot be empty.",400)
        c=self.repo.add(ReviewComment(event_id=event_id,fragment_id=fragment_id,parent_comment_id=parent_comment_id,actor=self.actor(),body=body)); self.audit.record(actor=self.actor(),action="COMMENT_ADDED",object_type="change_event",object_id=event_id,new_value={"comment_id":c.comment_id,"fragment_id":fragment_id}); self.db.commit(); return self._comment(c)
    def create_action(self,event_id,title,description,owner,priority="MEDIUM",due_date=None,fragment_id=None):
        e=self._event(event_id); actor=self.actor(); priority=priority.upper()
        if priority not in {"LOW","MEDIUM","HIGH","CRITICAL"}: raise AegisError("INVALID_PRIORITY","Invalid action priority.",400)
        a=self.repo.add(GovernanceAction(event_id=event_id,fragment_id=fragment_id,title=title.strip(),description=description,owner=owner.strip(),priority=priority,status="OPEN",due_date=date.fromisoformat(due_date) if due_date else None,created_by=actor))
        if e.workflow_state=="DETECTED": self.repo.add(WorkflowTransition(event_id=event_id,actor=actor,old_state="DETECTED",new_state="UNDER_REVIEW",reason="Governance action created")); e.workflow_state="UNDER_REVIEW"
        self.audit.record(actor=actor,action="ACTION_CREATED",object_type="action",object_id=a.action_id,new_value=self._action(a)); self.db.commit(); return self._action(a)
    def list_actions(self,owner=None,status=None):
        rows=self.repo.actions();
        if owner: rows=[a for a in rows if a.owner.lower()==owner.lower()]
        if status: rows=[a for a in rows if a.status==status.upper()]
        return [self._action(a) for a in rows]
    def update_action(self,action_id,status,verified_by=None):
        a=self.repo.action(action_id)
        if not a: raise NotFoundError("Action not found.")
        status=status.upper(); old=a.status
        if status not in ACTION_ALLOWED.get(old,set()): raise AegisError("INVALID_ACTION_TRANSITION",f"Cannot move action from {old} to {status}.",409,{"allowed":sorted(ACTION_ALLOWED.get(old,set()))})
        a.status=status
        if status=="AWAITING_VERIFICATION": a.completed_at=utcnow()
        if status=="CLOSED": a.verified_at=utcnow(); a.verified_by=verified_by or self.actor()
        self.audit.record(actor=self.actor(),action="ACTION_STATUS_CHANGED",object_type="action",object_id=action_id,old_value={"status":old},new_value={"status":status}); self.db.commit(); return self._action(a)
    def document_governance(self,document_id):
        doc=self.db.get(Document,document_id)
        if not doc: raise NotFoundError("Document not found.")
        g=self.repo.governance(document_id)
        if not g:
            g=self.repo.add(DocumentGovernance(document_id=document_id,title=None,lifecycle="ACTIVE",updated_by=self.actor())); self.db.commit()
        return self._governance(g)
    def update_document_governance(self,document_id,payload):
        g=self.repo.governance(document_id)
        if not g: self.document_governance(document_id); g=self.repo.governance(document_id)
        old=self._governance(g)
        if payload.get("lifecycle") and payload["lifecycle"] not in LIFECYCLES: raise AegisError("INVALID_LIFECYCLE","Invalid lifecycle state.",400)
        for key in ("title","document_number","owner","approver","category","review_cycle_months","tags"):
            if key in payload: setattr(g,key,payload[key])
        if "lifecycle" in payload: g.lifecycle=payload["lifecycle"]
        if "next_review_date" in payload: g.next_review_date=date.fromisoformat(payload["next_review_date"]) if payload["next_review_date"] else None
        g.updated_at=utcnow(); g.updated_by=self.actor(); self.audit.record(actor=self.actor(),action="DOCUMENT_GOVERNANCE_UPDATED",object_type="document",object_id=document_id,old_value=old,new_value=self._governance(g)); self.db.commit(); return self._governance(g)
    def create_request(self,document_id,summary,justification=None,proposed_change=None,priority="MEDIUM",owner=None,source_event_id=None):
        if not self.db.get(Document,document_id): raise NotFoundError("Document not found.")
        r=self.repo.add(ChangeRequest(document_id=document_id,source_event_id=source_event_id,raised_by=self.actor(),summary=summary.strip(),justification=justification,proposed_change=proposed_change,priority=priority.upper(),owner=owner)); self.audit.record(actor=self.actor(),action="CHANGE_REQUEST_CREATED",object_type="change_request",object_id=r.request_id,new_value={"document_id":document_id,"summary":r.summary}); self.db.commit(); return {"request_id":r.request_id,"document_id":r.document_id,"source_event_id":r.source_event_id,"summary":r.summary,"decision":r.decision,"raised_at":r.raised_at}
    def audit_for(self,object_type,object_id): return [self._audit(a) for a in self.repo.audit_for(object_type,object_id)]
    def validate_audit(self): return self.audit.validate_chain()
    def _review(self,r): return {"review_id":r.review_id,"event_id":r.event_id,"reviewer":r.reviewer,"status":r.status,"started_at":r.started_at,"completed_at":r.completed_at,"decision":r.decision,"notes":r.notes}
    def _comment(self,c): return {"comment_id":c.comment_id,"event_id":c.event_id,"fragment_id":c.fragment_id,"parent_comment_id":c.parent_comment_id,"actor":c.actor,"body":c.body,"created_at":c.created_at}
    def _action(self,a): return {"action_id":a.action_id,"event_id":a.event_id,"fragment_id":a.fragment_id,"title":a.title,"description":a.description,"owner":a.owner,"priority":a.priority,"status":a.status,"due_date":a.due_date,"created_at":a.created_at,"created_by":a.created_by,"completed_at":a.completed_at,"verified_at":a.verified_at,"verified_by":a.verified_by,"overdue":bool(a.due_date and a.due_date < date.today() and a.status not in {"CLOSED","CANCELLED"})}
    def _transition(self,t): return {"transition_id":t.transition_id,"actor":t.actor,"occurred_at":t.occurred_at,"old_state":t.old_state,"new_state":t.new_state,"reason":t.reason}
    def _governance(self,g): return {"document_id":g.document_id,"title":g.title,"document_number":g.document_number,"owner":g.owner,"approver":g.approver,"category":g.category,"lifecycle":g.lifecycle,"review_cycle_months":g.review_cycle_months,"next_review_date":g.next_review_date,"tags":[x.strip() for x in (g.tags or "").split(",") if x.strip()],"updated_at":g.updated_at,"updated_by":g.updated_by}
    def _audit(self,a): return {"audit_event_id":a.audit_event_id,"timestamp":a.timestamp,"actor":a.actor,"action":a.action,"object_type":a.object_type,"object_id":a.object_id,"old_value":a.old_value,"new_value":a.new_value,"correlation_id":a.correlation_id,"previous_audit_hash":a.previous_audit_hash,"audit_hash":a.audit_hash}
