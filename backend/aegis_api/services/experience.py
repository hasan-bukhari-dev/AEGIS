from __future__ import annotations
import csv, hashlib, io, json, os, platform, shutil, sqlite3, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from aegis_api.core.config import APP_NAME, APP_VERSION, get_settings
from aegis_api.core.errors import AegisError
from aegis_api.models.experience import AppPreference
from aegis_api.models.monitoring import Library
from aegis_api.models.versioning import ChangeEvent, ChangeFragment, DocumentVersion
from aegis_api.models.governance import AuditEvent, RiskAssessment, GovernanceAction, LocalUser
from aegis_api.models.monitoring import MonitorError
from aegis_api.models.experience import NotificationDelivery

DEFAULTS={'workspace_name':'My Controlled Documents','onboarding_complete':'false','automatic_backup':'recommended','notification_high_risk':'true','notification_critical':'true','notification_review':'true','notification_overdue':'true','notification_monitoring':'true'}

def _sha(path:Path):
    h=hashlib.sha256();
    with path.open('rb') as f:
        for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
    return h.hexdigest()

def _zip_add(z:zipfile.ZipFile,path:Path,arc:str,checks:dict):
    if path.exists() and path.is_file(): z.write(path,arc); checks[arc]=_sha(path)

def _safe_extract(z: zipfile.ZipFile, root: Path) -> None:
    """Extract a backup without allowing ZIP path traversal or symlink entries."""
    root = root.resolve()
    for member in z.infolist():
        name = member.filename.replace("\\", "/")
        if not name or name.endswith("/"):
            continue
        # ZIP external attributes can encode symlinks on Unix. Reject them rather than
        # allowing a crafted archive to redirect writes outside the staging directory.
        mode = (member.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise AegisError("INVALID_BACKUP", "Backup contains an unsupported symbolic link.", 400)
        target = (root / name).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise AegisError("INVALID_BACKUP", "Backup contains an unsafe path.", 400) from exc
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(member, "r") as src, target.open("wb") as dst:
            shutil.copyfileobj(src, dst)

class ExperienceService:
    def __init__(self,db:Session): self.db=db; self.settings=get_settings()
    def pref(self,key):
        row=self.db.get(AppPreference,key); return row.value if row else DEFAULTS.get(key,'')
    def set_pref(self,key,value):
        row=self.db.get(AppPreference,key)
        if row: row.value=str(value); row.updated_at=datetime.now(timezone.utc)
        else: self.db.add(AppPreference(key=key,value=str(value)))
        self.db.commit(); return {'key':key,'value':str(value)}
    def setup_state(self):
        libs=self.db.scalars(select(Library)).all(); baselined=any(x.current_baseline_id for x in libs)
        complete=self.pref('onboarding_complete')=='true' or baselined
        return {'onboarding_complete':complete,'workspace_name':self.pref('workspace_name'),'library_count':len(libs),'baselined':baselined,'defaults':{'realtime_monitoring':True,'reconciliation_interval_minutes':360,'version_retention':True,'automatic_backup':'recommended','extensions':['.docx','.docm']}}
    def complete_setup(self,workspace_name):
        self.set_pref('workspace_name',workspace_name or 'My Controlled Documents'); self.set_pref('onboarding_complete','true'); return self.setup_state()
    def preferences(self): return {k:self.pref(k) for k in DEFAULTS}
    def backup(self):
        self.settings.ensure_runtime_directories(); ts=datetime.now().strftime('%Y%m%d_%H%M%S'); out=self.settings.backups_dir/f'AEGIS_{ts}.aegisbackup'
        with tempfile.TemporaryDirectory() as td:
            tempdb=Path(td)/'aegis.db'; src=sqlite3.connect(self.settings.database_path); dst=sqlite3.connect(tempdb); src.backup(dst); dst.close(); src.close()
            checks={};
            with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
                _zip_add(z,tempdb,'database/aegis.db',checks)
                for base,name in [(self.settings.versions_dir,'versions'),(self.settings.snapshots_dir,'snapshots')]:
                    if base.exists():
                        for f in base.rglob('*'):
                            if f.is_file(): _zip_add(z,f,f'{name}/{f.relative_to(base).as_posix()}',checks)
                prefs=json.dumps(self.preferences(),indent=2).encode(); z.writestr('settings/preferences.json',prefs); checks['settings/preferences.json']=hashlib.sha256(prefs).hexdigest()
                manifest={'format':'AEGIS_BACKUP_V1','created_at':datetime.now(timezone.utc).isoformat(),'app_version':APP_VERSION,'checksums':checks}; z.writestr('manifest.json',json.dumps(manifest,indent=2))
        return {'path':str(out),'filename':out.name,'sha256':_sha(out)}
    def restore(self,path:str,confirmation:str):
        if confirmation!='RESTORE BACKUP': raise AegisError('CONFIRMATION_REQUIRED','Type RESTORE BACKUP to continue.',400)
        src=Path(path).expanduser().resolve()
        if not src.is_file(): raise AegisError('BACKUP_NOT_FOUND','The selected backup could not be found.',404)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            try:
                with zipfile.ZipFile(src) as archive:
                    _safe_extract(archive, root)
                manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
            except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, OSError) as exc:
                raise AegisError('INVALID_BACKUP','The selected file is not a valid AEGIS backup.',400) from exc
            if manifest.get('format')!='AEGIS_BACKUP_V1': raise AegisError('INVALID_BACKUP','This is not a supported AEGIS backup.',400)
            for rel,expected in manifest['checksums'].items():
                p=root/rel
                if not p.exists() or _sha(p)!=expected: raise AegisError('BACKUP_INTEGRITY_FAILED',f'Backup verification failed for {rel}.',400)
            staged=root/'database/aegis.db'; live=sqlite3.connect(self.settings.database_path); incoming=sqlite3.connect(staged); incoming.backup(live); live.close(); incoming.close()
            for name,target in [('versions',self.settings.versions_dir),('snapshots',self.settings.snapshots_dir)]:
                source=root/name
                if source.exists():
                    shutil.rmtree(target,ignore_errors=True); shutil.copytree(source,target)
        return {'restored':True,'restart_recommended':True}
    def evidence_package(self,event_id:str):
        event=self.db.get(ChangeEvent,event_id)
        if not event: raise AegisError('NOT_FOUND','Change event not found.',404)
        frags=self.db.scalars(select(ChangeFragment).where(ChangeFragment.event_id==event_id)).all(); audits=self.db.scalars(select(AuditEvent).where(AuditEvent.object_id==event_id).order_by(AuditEvent.timestamp)).all(); out=self.settings.exports_dir/f'AEGIS_Evidence_{event_id}.zip'; checks={}
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            report={'event_id':event_id,'document_id':event.document_id,'event_type':event.event_type,'detected_at':event.detected_at.isoformat() if event.detected_at else None,'old_version_id':event.old_version_id,'new_version_id':event.new_version_id,'fragment_count':len(frags)}; data=json.dumps(report,indent=2).encode(); z.writestr('event_report.json',data); checks['event_report.json']=hashlib.sha256(data).hexdigest()
            rows=[{c:getattr(f,c) for c in ['fragment_id','fragment_type','clause_number','clause_title','removed_text','added_text','paragraph_number','table_number','table_row','table_column','context_before','context_after']} for f in frags]; jd=json.dumps(rows,indent=2,default=str).encode(); z.writestr('fragments.json',jd); checks['fragments.json']=hashlib.sha256(jd).hexdigest(); sio=io.StringIO(); w=csv.DictWriter(sio,fieldnames=list(rows[0]) if rows else ['fragment_id']); w.writeheader(); w.writerows(rows); cd=sio.getvalue().encode(); z.writestr('fragments.csv',cd); checks['fragments.csv']=hashlib.sha256(cd).hexdigest()
            ad=json.dumps([{'timestamp':a.timestamp.isoformat(),'actor':a.actor,'action':a.action,'old_value':a.old_value,'new_value':a.new_value,'audit_hash':a.audit_hash} for a in audits],indent=2).encode(); z.writestr('audit_excerpt.json',ad); checks['audit_excerpt.json']=hashlib.sha256(ad).hexdigest()
            for label,vid in [('previous',event.old_version_id),('current',event.new_version_id)]:
                if vid:
                    v=self.db.get(DocumentVersion,vid)
                    if v and Path(v.storage_path).exists(): _zip_add(z,Path(v.storage_path),f'{label}_version.docx',checks)
            manifest={'format':'AEGIS_EVIDENCE_V1','generated_at':datetime.now(timezone.utc).isoformat(),'checksums':checks}; z.writestr('manifest.json',json.dumps(manifest,indent=2)); z.writestr('SHA256SUMS.txt','\n'.join(f'{h}  {n}' for n,h in checks.items()))
        return {'path':str(out),'filename':out.name,'sha256':_sha(out)}

    def notifications(self):
        from datetime import date
        now=datetime.now(timezone.utc); items=[]
        profile=self.db.scalar(select(LocalUser).where(LocalUser.is_active.is_(True)))
        high=self.db.execute(select(ChangeEvent,RiskAssessment).join(RiskAssessment,RiskAssessment.event_id==ChangeEvent.event_id).where(RiskAssessment.band.in_(["HIGH","CRITICAL"]),ChangeEvent.workflow_state.notin_(["CLOSED","WITHDRAWN"]))).all()
        for event,risk in high:
            typ="critical_change" if risk.band=="CRITICAL" else "high_risk_change"; items.append((f"{typ}:{event.event_id}",typ,f"{risk.band.title()}-risk change",f"AEGIS detected a {risk.band.lower()}-risk change requiring attention."))
        if profile:
            assigned=self.db.scalars(select(ChangeEvent).where(ChangeEvent.assigned_reviewer==profile.display_name,ChangeEvent.workflow_state.in_(["DETECTED","UNDER_REVIEW","DECISION_REQUIRED","DEFERRED"]))).all()
            for event in assigned: items.append((f"assigned_review:{event.event_id}","assigned_review","Review assigned to you","A detected change is waiting for your review."))
        overdue=self.db.scalars(select(GovernanceAction).where(GovernanceAction.due_date < date.today(),GovernanceAction.status.notin_(["CLOSED","CANCELLED"]))).all()
        for a in overdue: items.append((f"overdue_action:{a.action_id}","overdue_action","Action overdue",a.title))
        failures=self.db.scalars(select(MonitorError).order_by(MonitorError.created_at.desc()).limit(10)).all()
        for e in failures: items.append((f"monitoring_failure:{e.error_id}","monitoring_failure","Monitoring needs attention",e.message[:180]))
        out=[]
        for key,typ,title,body in items:
            if self.db.scalar(select(NotificationDelivery).where(NotificationDelivery.dedup_key==key)): continue
            row=NotificationDelivery(dedup_key=key,notification_type=typ,title=title,body=body,delivered_at=now); self.db.add(row); out.append({"type":typ,"title":title,"body":body})
        self.db.commit(); return out

    def about(self):
        schema='unknown'
        try: schema=self.db.execute(__import__('sqlalchemy').text('select version_num from alembic_version')).scalar_one()
        except Exception: pass
        return {'application':APP_NAME,'version':APP_VERSION,'build':'1.0.0','data_location':str(self.settings.data_dir),'database_schema':schema,'license':'Apache-2.0','platform':platform.platform(),'python':platform.python_version()}
    def diagnostics(self):
        out=self.settings.exports_dir/f'AEGIS_Diagnostics_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'; about=self.about()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('system_info.json',json.dumps(about,indent=2)); z.writestr('preferences.json',json.dumps(self.preferences(),indent=2))
            if self.settings.log_dir.exists():
                for f in self.settings.log_dir.glob('*.log*'): z.write(f,f'logs/{f.name}')
        return {'path':str(out),'filename':out.name,'sha256':_sha(out)}
