from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from aegis_api.db.session import get_db
from aegis_api.services.experience import ExperienceService
router=APIRouter(tags=['experience'])
class SetupIn(BaseModel): workspace_name:str='My Controlled Documents'
class PrefIn(BaseModel): value:str
class RestoreIn(BaseModel): path:str; confirmation:str
@router.get('/experience/setup')
def setup(db:Session=Depends(get_db)): return ExperienceService(db).setup_state()
@router.post('/experience/setup/complete')
def complete(body:SetupIn,db:Session=Depends(get_db)): return ExperienceService(db).complete_setup(body.workspace_name)
@router.get('/experience/preferences')
def prefs(db:Session=Depends(get_db)): return ExperienceService(db).preferences()
@router.put('/experience/preferences/{key}')
def pref(key:str,body:PrefIn,db:Session=Depends(get_db)): return ExperienceService(db).set_pref(key,body.value)
@router.post('/experience/backup')
def backup(db:Session=Depends(get_db)): return ExperienceService(db).backup()
@router.post('/experience/restore')
def restore(body:RestoreIn,db:Session=Depends(get_db)): return ExperienceService(db).restore(body.path,body.confirmation)
@router.post('/changes/{event_id}/evidence-package')
def evidence(event_id:str,db:Session=Depends(get_db)): return ExperienceService(db).evidence_package(event_id)
@router.get('/experience/about')
def about(db:Session=Depends(get_db)): return ExperienceService(db).about()
@router.post('/experience/diagnostics')
def diag(db:Session=Depends(get_db)): return ExperienceService(db).diagnostics()

@router.get("/experience/notifications")
def notifications(db:Session=Depends(get_db)): return ExperienceService(db).notifications()
