from __future__ import annotations

import hashlib
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aegis_api.db.base import Base
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.docx_parser import parse_docx
from aegis_api.services.diff_engine import compare_snapshots
from aegis_api.services.monitoring import MonitoringService
from tests.docx_factory import base_doc, write_docx


def session():
    engine=create_engine('sqlite:///:memory:',connect_args={'check_same_thread':False}); Base.metadata.create_all(engine)
    return sessionmaker(engine,expire_on_commit=False)()


def setup_library(tmp_path):
    root=tmp_path/'lib'; root.mkdir(); f=base_doc(root/'standard.docx')
    db=session(); svc=MonitoringService(db); lib=svc.create_library(LibraryCreate(name='Fixture',root_path=str(root))); svc.create_baseline(lib.library_id)
    doc=svc.repo.documents(lib.library_id)[0]
    return root,f,db,svc,lib,doc


def latest_event(svc, document_id):
    return svc.versions.repo.events(document_id)[0]


def test_parser_clause_table_and_core_properties(tmp_path):
    f=write_docx(tmp_path/'x.docx',[('1 General Requirements','Heading1'),('Inspect equipment monthly.',None)],tables=[[['A','B'],['C','D']]],modified_by='Alex',modified_at='2026-08-08T09:10:11Z')
    snap,ms=parse_docx(f)
    assert ms >= 0
    assert snap['core']['modified_by']=='Alex'
    clause=next(iter(snap['clauses'].values()))
    assert clause['clause_no']=='1'
    table_blocks=[b for b in clause['blocks'] if b['location_type']=='TableCell']
    assert len(table_blocks)==4 and table_blocks[-1]['table_row']==2 and table_blocks[-1]['table_column']==2


def test_exact_replacement_and_coordinates(tmp_path):
    old=base_doc(tmp_path/'old.docx'); new=base_doc(tmp_path/'new.docx')
    write_docx(new,[('4.2.3 Equipment Isolation','Heading1'),('Isolation should be independently verified before maintenance begins.',None)])
    a,_=parse_docx(old); b,_=parse_docx(new); fragments,_=compare_snapshots(a,b)
    changed=[f for f in fragments if f['fragment_type']=='REPLACED' and f['removed_text']=='shall']
    assert len(changed)==1
    f=changed[0]
    assert f['added_text']=='should'
    assert f['clause_number']=='4.2.3'
    assert f['paragraph_number']==2 and f['clause_paragraph_number']==2
    assert f['old_word_start']==2 and f['old_word_end']==2
    assert f['new_word_start']==2 and f['new_word_end']==2
    assert f['old_char_start']==11 and f['old_char_end']==15


def test_added_removed_phrase_paragraph_and_table(tmp_path):
    old=write_docx(tmp_path/'old.docx',[('2 Inspection','Heading1'),('Inspect equipment monthly.',None),('Keep records.',None)],tables=[[['Interval','30 days']]])
    new=write_docx(tmp_path/'new.docx',[('2 Inspection','Heading1'),('Inspect critical equipment every month.',None),('Notify the owner.',None)],tables=[[['Interval','45 days']]])
    a,_=parse_docx(old); b,_=parse_docx(new); frags,_=compare_snapshots(a,b)
    kinds={f['fragment_type'] for f in frags}
    assert {'ADDED','REPLACED'} <= kinds
    table=[f for f in frags if f.get('table_number')==1 and ('30' in (f.get('removed_text') or '') or '45' in (f.get('added_text') or ''))]
    assert table and table[0]['table_row']==1 and table[0]['table_column']==2


def test_reconcile_stores_version_and_modified_event(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path)
    assert len(svc.versions.repo.versions(doc.document_id))==1
    write_docx(f,[('4.2.3 Equipment Isolation','Heading1'),('Isolation should be independently verified before maintenance begins.',None)])
    svc.reconcile(lib.library_id)
    versions=svc.versions.repo.versions(doc.document_id); assert len(versions)==2
    event=latest_event(svc,doc.document_id); assert event.event_type=='DOCUMENT_MODIFIED' and event.fragment_count==1
    fragment=svc.versions.repo.fragments(event.event_id)[0]; assert fragment.removed_text=='shall' and fragment.added_text=='should'
    stored=Path(versions[-1].storage_path); assert stored.exists()
    assert hashlib.sha256(stored.read_bytes()).hexdigest()==versions[-1].sha256


def test_metadata_only_has_no_fake_fragments(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path)
    write_docx(f,[('4.2.3 Equipment Isolation','Heading1'),('Isolation shall be independently verified before maintenance begins.',None)],modified_by='Different User',modified_at='2026-08-08T10:00:00Z')
    svc.reconcile(lib.library_id)
    event=latest_event(svc,doc.document_id)
    assert event.event_type=='METADATA_CHANGED' and event.fragment_count==0


def test_format_only_has_no_fake_fragments(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path)
    # Same visible text/core, different paragraph style changes the package and semantic structure but not text.
    write_docx(f,[('4.2.3 Equipment Isolation','Heading1'),('Isolation shall be independently verified before maintenance begins.','BodyText')])
    svc.reconcile(lib.library_id)
    event=latest_event(svc,doc.document_id)
    assert event.event_type=='NON_CONTENT_CHANGED' and event.fragment_count==0


def test_parse_failure_preserves_trusted_version_and_hash(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path)
    old_hash=doc.current_sha256; old_versions=len(svc.versions.repo.versions(doc.document_id))
    f.write_bytes(b'not-a-docx-anymore')
    svc.reconcile(lib.library_id)
    db.refresh(doc)
    assert doc.status=='Error'
    assert doc.current_sha256==old_hash
    assert len(svc.versions.repo.versions(doc.document_id))==old_versions


def test_rename_and_move_do_not_create_content_change(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path); did=doc.document_id
    renamed=root/'renamed.docx'; f.rename(renamed); svc.reconcile(lib.library_id)
    assert svc.repo.documents(lib.library_id)[0].document_id==did
    assert latest_event(svc,did).event_type=='DOCUMENT_RENAMED'
    sub=root/'sub'; sub.mkdir(); moved=sub/'renamed.docx'; renamed.rename(moved); svc.reconcile(lib.library_id)
    assert svc.repo.documents(lib.library_id)[0].document_id==did
    assert latest_event(svc,did).event_type=='DOCUMENT_MOVED'
    assert all(e.fragment_count==0 for e in svc.versions.repo.events(did))


def test_compare_any_two_versions(tmp_path):
    root,f,db,svc,lib,doc=setup_library(tmp_path)
    write_docx(f,[('4.2.3 Equipment Isolation','Heading1'),('Isolation should be independently verified before maintenance begins.',None)])
    svc.reconcile(lib.library_id)
    versions=svc.versions.repo.versions(doc.document_id)
    result=svc.versions.compare_versions(doc.document_id,versions[0].version_id,versions[1].version_id)
    assert result['fragment_count']==1 and result['fragments'][0]['added_text']=='should'


def test_entire_paragraph_added_and_removed(tmp_path):
    common=[('3 Controls','Heading1'),('First requirement.',None)]
    old_add=write_docx(tmp_path/'old_add.docx',common)
    new_add=write_docx(tmp_path/'new_add.docx',common+[('New independent paragraph.',None)])
    a,_=parse_docx(old_add); b,_=parse_docx(new_add); added,_=compare_snapshots(a,b)
    assert any(f['fragment_type']=='ADDED' and f['added_text']=='New independent paragraph.' for f in added)

    old_remove=write_docx(tmp_path/'old_remove.docx',common+[('Obsolete paragraph.',None)])
    new_remove=write_docx(tmp_path/'new_remove.docx',common)
    a,_=parse_docx(old_remove); b,_=parse_docx(new_remove); removed,_=compare_snapshots(a,b)
    assert any(f['fragment_type']=='REMOVED' and f['removed_text']=='Obsolete paragraph.' for f in removed)

def test_heading_change_is_detected(tmp_path):
    old=write_docx(tmp_path/'old.docx',[('4.1 Isolation Requirements','Heading1'),('Keep isolated.',None)])
    new=write_docx(tmp_path/'new.docx',[('4.1 Revised Isolation Requirements','Heading1'),('Keep isolated.',None)])
    a,_=parse_docx(old); b,_=parse_docx(new); frags,_=compare_snapshots(a,b)
    assert any('Revised' in (f.get('added_text') or '') for f in frags)


def test_multiple_clauses_and_duplicate_clause_numbers_are_deterministic(tmp_path):
    old=write_docx(tmp_path/'old.docx',[
        ('1 General','Heading1'),('Alpha requirement.',None),
        ('2 Operations','Heading1'),('Beta requirement.',None),
        ('2 Duplicate Number','Heading1'),('Gamma requirement.',None),
    ])
    new=write_docx(tmp_path/'new.docx',[
        ('1 General','Heading1'),('Alpha revised requirement.',None),
        ('2 Operations','Heading1'),('Beta revised requirement.',None),
        ('2 Duplicate Number','Heading1'),('Gamma requirement.',None),
    ])
    a,_=parse_docx(old); b,_=parse_docx(new)
    first,_=compare_snapshots(a,b); second,_=compare_snapshots(a,b)
    assert first==second
    assert len(first)>=2

def test_version_history_persists_across_database_restart(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from aegis_api.core.config import get_settings
    monkeypatch.setenv('AEGIS_DATA_DIR', str(tmp_path/'runtime'))
    get_settings.cache_clear()
    db_path=tmp_path/'persist.db'
    engine=create_engine(f'sqlite:///{db_path}',connect_args={'check_same_thread':False}); Base.metadata.create_all(engine)
    maker=sessionmaker(engine,expire_on_commit=False)
    root=tmp_path/'libpersist'; root.mkdir(); f=base_doc(root/'standard.docx')
    first=maker(); svc=MonitoringService(first); lib=svc.create_library(LibraryCreate(name='Persistent',root_path=str(root))); svc.create_baseline(lib.library_id); did=svc.repo.documents(lib.library_id)[0].document_id; first.close(); engine.dispose()
    engine2=create_engine(f'sqlite:///{db_path}',connect_args={'check_same_thread':False}); maker2=sessionmaker(engine2,expire_on_commit=False)
    second=maker2(); svc2=MonitoringService(second)
    versions=svc2.versions.repo.versions(did)
    assert len(versions)==1 and Path(versions[0].storage_path).exists() and Path(versions[0].snapshot_path).exists()
    second.close(); engine2.dispose(); get_settings.cache_clear()
