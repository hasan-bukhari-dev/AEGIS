from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from aegis_api.db.session import get_db
from aegis_api.services.governance import GovernanceService

router=APIRouter(tags=["governance"])
class TransitionIn(BaseModel): new_state:str; reason:str|None=None
class ReviewerIn(BaseModel): reviewer:str=Field(min_length=1,max_length=160)
class ClassificationIn(BaseModel): classification:str
class CommentIn(BaseModel): body:str=Field(min_length=1); fragment_id:str|None=None; parent_comment_id:str|None=None
class ActionIn(BaseModel): title:str=Field(min_length=1,max_length=240); description:str|None=None; owner:str=Field(min_length=1,max_length=160); priority:str="MEDIUM"; due_date:str|None=None; fragment_id:str|None=None
class ActionStatusIn(BaseModel): status:str; verified_by:str|None=None
class GovernanceUpdate(BaseModel): title:str|None=None; document_number:str|None=None; owner:str|None=None; approver:str|None=None; category:str|None=None; lifecycle:str|None=None; review_cycle_months:int|None=None; next_review_date:str|None=None; tags:str|None=None
class ProfileIn(BaseModel): display_name:str=Field(min_length=1,max_length=160)
class RequestIn(BaseModel): document_id:str; summary:str=Field(min_length=1,max_length=400); justification:str|None=None; proposed_change:str|None=None; priority:str="MEDIUM"; owner:str|None=None; source_event_id:str|None=None

@router.get("/governance/profile")
def profile(db:Session=Depends(get_db)): return GovernanceService(db).profile()
@router.put("/governance/profile")
def profile_update(body:ProfileIn,db:Session=Depends(get_db)): return GovernanceService(db).update_profile(body.display_name)
@router.get("/governance/classifications")
def classifications(db:Session=Depends(get_db)): return GovernanceService(db).classifications()
@router.get("/changes/{event_id}/governance")
def event_governance(event_id:str,db:Session=Depends(get_db)): return GovernanceService(db).event_governance(event_id)
@router.post("/changes/{event_id}/transition")
def transition(event_id:str,body:TransitionIn,db:Session=Depends(get_db)): return GovernanceService(db).transition(event_id,body.new_state,body.reason)
@router.post("/changes/{event_id}/assign")
def assign(event_id:str,body:ReviewerIn,db:Session=Depends(get_db)): return GovernanceService(db).assign_reviewer(event_id,body.reviewer)
@router.post("/changes/{event_id}/classify")
def classify(event_id:str,body:ClassificationIn,db:Session=Depends(get_db)): return GovernanceService(db).classify(event_id,body.classification)
@router.post("/changes/{event_id}/comments")
def comment(event_id:str,body:CommentIn,db:Session=Depends(get_db)): return GovernanceService(db).add_comment(event_id,body.body,body.fragment_id,body.parent_comment_id)
@router.post("/changes/{event_id}/actions")
def action_create(event_id:str,body:ActionIn,db:Session=Depends(get_db)): return GovernanceService(db).create_action(event_id,body.title,body.description,body.owner,body.priority,body.due_date,body.fragment_id)
@router.get("/actions")
def actions(owner:str|None=None,status:str|None=None,db:Session=Depends(get_db)): return GovernanceService(db).list_actions(owner,status)
@router.patch("/actions/{action_id}")
def action_update(action_id:str,body:ActionStatusIn,db:Session=Depends(get_db)): return GovernanceService(db).update_action(action_id,body.status,body.verified_by)
@router.get("/documents/{document_id}/governance")
def document_governance(document_id:str,db:Session=Depends(get_db)): return GovernanceService(db).document_governance(document_id)
@router.put("/documents/{document_id}/governance")
def document_governance_update(document_id:str,body:GovernanceUpdate,db:Session=Depends(get_db)): return GovernanceService(db).update_document_governance(document_id,body.model_dump(exclude_unset=True))
@router.post("/change-requests")
def change_request(body:RequestIn,db:Session=Depends(get_db)): return GovernanceService(db).create_request(**body.model_dump())
@router.get("/audit/validate/chain")
def audit_validate(db:Session=Depends(get_db)): return GovernanceService(db).validate_audit()
@router.get("/audit/{object_type}/{object_id}")
def audit(object_type:str,object_id:str,db:Session=Depends(get_db)): return GovernanceService(db).audit_for(object_type,object_id)
