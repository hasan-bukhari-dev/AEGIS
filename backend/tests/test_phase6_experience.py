from pathlib import Path
import zipfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from aegis_api.db.base import Base
from aegis_api.services.experience import ExperienceService


def make_session(tmp_path:Path):
    engine=create_engine(f"sqlite:///{(tmp_path/'phase6.db').as_posix()}",connect_args={'check_same_thread':False}); Base.metadata.create_all(engine); return sessionmaker(bind=engine,expire_on_commit=False)()

def test_setup_defaults(tmp_path):
    db=make_session(tmp_path); s=ExperienceService(db).setup_state(); assert s['onboarding_complete'] is False; assert s['defaults']['extensions']==['.docx','.docm']; assert s['defaults']['realtime_monitoring'] is True; db.close()

def test_backup_and_diagnostics(tmp_path):
    db=make_session(tmp_path); svc=ExperienceService(db); b=svc.backup(); p=Path(b['path']); assert p.exists(); assert p.suffix=='.aegisbackup'
    with zipfile.ZipFile(p) as z: assert 'manifest.json' in z.namelist() and 'database/aegis.db' in z.namelist()
    d=svc.diagnostics(); assert Path(d['path']).exists(); db.close()

def test_restore_confirmation_required(tmp_path):
    db=make_session(tmp_path); svc=ExperienceService(db); b=svc.backup()
    try: svc.restore(b['path'],'wrong'); assert False
    except Exception as e: assert 'RESTORE BACKUP' in str(e)
    db.close()
