from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aegis_api.db.base import Base
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.monitoring import MonitoringService
from tests.docx_factory import base_doc


def db():
    engine=create_engine('sqlite:///:memory:',connect_args={'check_same_thread':False}); Base.metadata.create_all(engine)
    return sessionmaker(engine,expire_on_commit=False)()


def test_baseline_persists_and_move_identity(tmp_path):
    root=tmp_path/'lib'; root.mkdir(); base_doc(root/'a.docx')
    session=db(); svc=MonitoringService(session); lib=svc.create_library(LibraryCreate(name='Test',root_path=str(root))); svc.create_baseline(lib.library_id)
    docs=svc.repo.documents(lib.library_id); assert len(docs)==1; did=docs[0].document_id
    (root/'a.docx').rename(root/'renamed.docx'); svc.reconcile(lib.library_id)
    doc=svc.repo.documents(lib.library_id)[0]; assert doc.document_id==did; assert doc.current_filename=='renamed.docx'; assert doc.status=='Healthy'
    assert svc.versions.repo.events(did)[0].event_type=='DOCUMENT_RENAMED'


def test_delete_restore_preserves_identity(tmp_path):
    root=tmp_path/'lib'; root.mkdir(); f=base_doc(root/'a.docx')
    session=db(); svc=MonitoringService(session); lib=svc.create_library(LibraryCreate(name='Test',root_path=str(root))); svc.create_baseline(lib.library_id); did=svc.repo.documents(lib.library_id)[0].document_id
    original=f.read_bytes(); f.unlink(); svc.reconcile(lib.library_id); assert svc.repo.documents(lib.library_id)[0].status=='Missing'
    f.write_bytes(original); svc.reconcile(lib.library_id); doc=svc.repo.documents(lib.library_id)[0]
    assert doc.document_id==did and doc.status=='Healthy'
    types=[e.event_type for e in svc.versions.repo.events(did)]
    assert 'DOCUMENT_REMOVED' in types and 'DOCUMENT_RESTORED' in types


def test_baseline_cannot_silently_rebuild(tmp_path):
    root=tmp_path/'lib'; root.mkdir(); base_doc(root/'a.docx')
    session=db(); svc=MonitoringService(session); lib=svc.create_library(LibraryCreate(name='Test',root_path=str(root))); svc.create_baseline(lib.library_id)
    try: svc.create_baseline(lib.library_id); assert False
    except Exception as exc: assert 'baseline' in str(exc).lower()
