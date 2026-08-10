from __future__ import annotations
import logging, threading, time
from pathlib import Path
try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    WATCHDOG_AVAILABLE=True
except ImportError:
    WATCHDOG_AVAILABLE=False
    class FileSystemEventHandler: pass
    Observer=None
from aegis_api.db.session import SessionLocal
from aegis_api.models.monitoring import MonitorObservation
from aegis_api.repositories.monitoring import MonitoringRepository
from aegis_api.services.monitoring import MonitoringService

log=logging.getLogger('aegis.watch')

class Handler(FileSystemEventHandler):
    def __init__(self, library_id:str, root:str): self.library_id=library_id; self.root=Path(root)
    def _rel(self,p):
        try: return Path(p).resolve().relative_to(self.root.resolve()).as_posix()
        except Exception: return str(p)
    def _save(self,event_type,src,dst=None):
        if Path(src).name.startswith('~$'): return
        with SessionLocal() as db:
            db.add(MonitorObservation(library_id=self.library_id,event_type=event_type,source_path=self._rel(src),destination_path=self._rel(dst) if dst else None)); db.commit()
    def on_created(self,e):
        if not e.is_directory:self._save('CREATE',e.src_path)
    def on_modified(self,e):
        if not e.is_directory:self._save('MODIFY',e.src_path)
    def on_deleted(self,e):
        if not e.is_directory:self._save('DELETE',e.src_path)
    def on_moved(self,e):
        if not e.is_directory:self._save('MOVE',e.src_path,e.dest_path)

class WatchCoordinator:
    def __init__(self): self._stop=threading.Event(); self._thread=None; self._observers={}; self._last_reconcile={}
    def start(self):
        if self._thread and self._thread.is_alive(): return
        self._stop.clear(); self._thread=threading.Thread(target=self._loop,name='aegis-watch-coordinator',daemon=True); self._thread.start()
    def stop(self):
        self._stop.set()
        if self._thread:self._thread.join(timeout=3)
        for obs in list(self._observers.values()): obs.stop(); obs.join(timeout=2)
        self._observers.clear()
    def _sync_watchers(self,libs):
        wanted={l.library_id:l for l in libs if l.realtime_enabled and not l.is_paused and Path(l.root_path).is_dir()}
        for lid in list(self._observers):
            if lid not in wanted:
                self._observers[lid].stop(); self._observers[lid].join(timeout=2); del self._observers[lid]
        if not WATCHDOG_AVAILABLE:
            return
        for lid,lib in wanted.items():
            if lid not in self._observers:
                obs=Observer(); obs.schedule(Handler(lid,lib.root_path),lib.root_path,recursive=True); obs.start(); self._observers[lid]=obs; log.info('Realtime watcher active for %s',lib.name)
    def _loop(self):
        startup_done=set()
        while not self._stop.wait(2):
            try:
                with SessionLocal() as db:
                    svc=MonitoringService(db); libs=svc.list_libraries(); self._sync_watchers(libs)
                    now=time.time()
                    for lib in libs:
                        if lib.is_paused or not lib.current_baseline_id: continue
                        due=lib.library_id not in startup_done or now-self._last_reconcile.get(lib.library_id,0)>=lib.reconciliation_interval_minutes*60
                        if due:
                            try: svc.reconcile(lib.library_id,'STARTUP' if lib.library_id not in startup_done else 'SCHEDULED'); self._last_reconcile[lib.library_id]=now; startup_done.add(lib.library_id)
                            except Exception: log.exception('Reconciliation failed for %s',lib.library_id)
            except Exception: log.exception('Watch coordinator loop failed')

watch_coordinator=WatchCoordinator()
