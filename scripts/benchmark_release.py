#!/usr/bin/env python3
from __future__ import annotations
import os, sys, tempfile, time, uuid, resource, shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import create_engine, insert, text
from sqlalchemy.orm import sessionmaker

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from aegis_api.db.base import Base
from aegis_api.models.monitoring import Library, Document
from aegis_api.models.versioning import ChangeEvent, ChangeFragment
from aegis_api.services.analytics import AnalyticsFilters, AnalyticsService
from aegis_api.services.presentation import PresentationService
from aegis_api.services.monitoring import MonitoringService
from aegis_api.schemas.monitoring import LibraryCreate
from tests.docx_factory import base_doc

DOCS=5000; EVENTS=50000; FRAGMENTS_PER_EVENT=10

def rss_mb():
    value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value/1024 if sys.platform!='darwin' else value/(1024*1024)

with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    dbp=td/'scale.db'
    engine=create_engine(f"sqlite:///{dbp.as_posix()}")
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        # Phase-5 production indexes, included explicitly because Base.metadata reflects models, not migration-only indexes.
        for sql in [
            'CREATE INDEX IF NOT EXISTS ix_change_events_detected_workflow ON change_events(detected_at, workflow_state)',
            'CREATE INDEX IF NOT EXISTS ix_change_events_document_detected ON change_events(document_id, detected_at)',
        ]: c.execute(text(sql))
        now=datetime.now(timezone.utc).replace(tzinfo=None); lib_id=str(uuid.uuid4())
        c.execute(insert(Library),[{"library_id":lib_id,"name":"Benchmark","root_path":str(td/'source'),"status":"PROTECTED"}])
        docs=[{"document_id":str(uuid.uuid4()),"library_id":lib_id,"current_relative_path":f"D{i:05}.docx","current_filename":f"D{i:05}.docx","extension":".docx","status":"Healthy","first_seen_at":now,"last_seen_at":now} for i in range(DOCS)]
        c.execute(insert(Document),docs)
        events=[]
        for i in range(EVENTS):
            events.append({"event_id":str(uuid.uuid4()),"document_id":docs[i%DOCS]["document_id"],"event_type":"DOCUMENT_MODIFIED","detected_at":now-timedelta(days=i%29),"fragment_count":FRAGMENTS_PER_EVENT,"workflow_state":"DETECTED","new_relative_path":docs[i%DOCS]["current_relative_path"]})
        for start in range(0,EVENTS,5000): c.execute(insert(ChangeEvent),events[start:start+5000])
        for start in range(0,EVENTS,500):
            batch=[]
            for e in events[start:start+500]:
                for j in range(FRAGMENTS_PER_EVENT):
                    batch.append({"fragment_id":str(uuid.uuid4()),"event_id":e["event_id"],"document_id":e["document_id"],"fragment_type":"REPLACED","removed_text":"old","added_text":"new","detected_at":e["detected_at"]})
            c.execute(insert(ChangeFragment),batch)
    Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db:
        t=time.perf_counter(); out=AnalyticsService(db).overview(AnalyticsFilters.from_query(period='30d')); analytics=time.perf_counter()-t
        t=time.perf_counter(); results=PresentationService(db).search('D049',limit=20); search=time.perf_counter()-t
        t=time.perf_counter(); detail=PresentationService(db).document_detail(docs[0]['document_id']); detail_s=time.perf_counter()-t
    print(f"scale.documents={DOCS}")
    print(f"scale.events={EVENTS}")
    print(f"scale.fragments={EVENTS*FRAGMENTS_PER_EVENT}")
    print(f"analytics.overview_seconds={analytics:.3f}")
    print(f"search.seconds={search:.3f}")
    print(f"document_detail.seconds={detail_s:.3f}")
    print(f"memory.peak_rss_mb={rss_mb():.1f}")
    print(f"database.mb={dbp.stat().st_size/1024/1024:.1f}")
    print(f"analytics.documents_changed={out['kpis']['documents_changed']}")
    print(f"search.results={len(results)}")

# Filesystem reconciliation benchmark with 1,000 actual DOCX files and an already-built baseline.
with tempfile.TemporaryDirectory() as td:
    td=Path(td); os.environ['AEGIS_DATA_DIR']=str(td/'runtime')
    from aegis_api.core.config import get_settings; get_settings.cache_clear()
    source=td/'docs'; source.mkdir(); template=base_doc(td/'template.docx').read_bytes()
    for i in range(1000): (source/f'D{i:04}.docx').write_bytes(template)
    engine=create_engine(f"sqlite:///{(td/'watch.db').as_posix()}",connect_args={'check_same_thread':False});Base.metadata.create_all(engine);Session=sessionmaker(engine,expire_on_commit=False)
    with Session() as db:
        svc=MonitoringService(db);lib=svc.create_library(LibraryCreate(name='Reconcile benchmark',root_path=str(source)))
        t=time.perf_counter();svc.create_baseline(lib.library_id);baseline=time.perf_counter()-t
        t=time.perf_counter();svc.reconcile(lib.library_id);reconcile=time.perf_counter()-t
    print('filesystem.documents=1000')
    print(f'filesystem.baseline_seconds={baseline:.3f}')
    print(f'filesystem.no_change_reconcile_seconds={reconcile:.3f}')
    get_settings.cache_clear()
