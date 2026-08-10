from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from aegis_api.db.session import get_db
from aegis_api.schemas.monitoring import LibraryCreate, LibraryUpdate, BaselineCreate
from aegis_api.services.monitoring import MonitoringService, parse_exts

router=APIRouter(tags=["monitoring"])
def out(lib):
    return {"library_id":lib.library_id,"name":lib.name,"source_type":lib.source_type,"root_path":lib.root_path,"status":lib.status,"extensions":parse_exts(lib.extensions),"realtime_enabled":lib.realtime_enabled,"reconciliation_interval_minutes":lib.reconciliation_interval_minutes,"is_paused":lib.is_paused,"created_at":lib.created_at,"last_scan_at":lib.last_scan_at,"current_baseline_id":lib.current_baseline_id}
@router.get('/libraries')
def libraries(db:Session=Depends(get_db)): return [out(x) for x in MonitoringService(db).list_libraries()]
@router.post('/libraries',status_code=201)
def create(data:LibraryCreate,db:Session=Depends(get_db)): return out(MonitoringService(db).create_library(data))
@router.patch('/libraries/{library_id}')
def update(library_id:str,data:LibraryUpdate,db:Session=Depends(get_db)): return out(MonitoringService(db).update_library(library_id,data))
@router.post('/libraries/{library_id}/pause')
def pause(library_id:str,db:Session=Depends(get_db)): return out(MonitoringService(db).pause(library_id,True))
@router.post('/libraries/{library_id}/resume')
def resume(library_id:str,db:Session=Depends(get_db)): return out(MonitoringService(db).pause(library_id,False))
@router.delete('/libraries/{library_id}',status_code=204)
def remove(library_id:str,db:Session=Depends(get_db)): MonitoringService(db).remove(library_id)
@router.get('/libraries/{library_id}/baseline/preview')
def preview(library_id:str,db:Session=Depends(get_db)): return MonitoringService(db).preview(library_id)
@router.post('/libraries/{library_id}/baseline',status_code=201)
def baseline(library_id:str,data:BaselineCreate,db:Session=Depends(get_db)):
    b=MonitoringService(db).create_baseline(library_id,data.created_by,data.notes)
    return {"baseline_id":b.baseline_id,"library_id":b.library_id,"created_at":b.created_at,"discovered_count":b.discovered_count,"successful_count":b.successful_count,"exception_count":b.exception_count,"manifest_sha256":b.manifest_sha256}
@router.post('/libraries/{library_id}/baseline/reset')
def reset(library_id:str,payload:dict,db:Session=Depends(get_db)): MonitoringService(db).reset_baseline(library_id,payload.get('confirmation','')); return {"status":"reset"}
@router.post('/libraries/{library_id}/reconcile')
def reconcile(library_id:str,db:Session=Depends(get_db)):
    r=MonitoringService(db).reconcile(library_id); return {"run_id":r.run_id,"status":r.status,"completed_at":r.completed_at}
@router.get('/libraries/{library_id}/health')
def health(library_id:str,db:Session=Depends(get_db)): return MonitoringService(db).health(library_id)
