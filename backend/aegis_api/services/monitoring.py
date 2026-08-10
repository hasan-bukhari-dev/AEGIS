from __future__ import annotations

import hashlib
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from aegis_api.core.errors import AegisError
from aegis_api.models.monitoring import Baseline, BaselineDocument, Document, DocumentLocation, Library, MonitorError, MonitorRun
from aegis_api.repositories.monitoring import MonitoringRepository
from aegis_api.schemas.monitoring import LibraryCreate, LibraryUpdate
from aegis_api.services.versioning import VersioningService

VALID_STATES = {"Healthy", "Inaccessible", "Missing", "Unsupported", "ParsePending", "Error"}


def utcnow():
    return datetime.now(timezone.utc)


def norm_rel(path: Path, root: Path):
    return path.relative_to(root).as_posix()


def ext_string(values):
    vals = []
    for value in values:
        value = value.lower().strip()
        vals.append(value if value.startswith(".") else "." + value)
    return ",".join(dict.fromkeys(vals))


def parse_exts(value):
    return [x for x in value.split(",") if x]


def hash_file(path: Path, attempts=3, delay=.15):
    last = None
    for i in range(attempts):
        try:
            h = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    h.update(chunk)
            return h.hexdigest()
        except (OSError, PermissionError) as exc:
            last = exc
            if i + 1 < attempts:
                time.sleep(delay * (i + 1))
    raise last


def movement_type(old_path: str, new_path: str) -> str:
    old, new = Path(old_path), Path(new_path)
    same_parent = old.parent.as_posix().lower() == new.parent.as_posix().lower()
    same_name = old.name.lower() == new.name.lower()
    if same_parent and not same_name:
        return "DOCUMENT_RENAMED"
    return "DOCUMENT_MOVED"


class MonitoringService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MonitoringRepository(db)
        self.versions = VersioningService(db)

    def _require(self, library_id):
        library = self.repo.library(library_id)
        if not library:
            raise AegisError("LIBRARY_NOT_FOUND", "Library not found.", 404)
        return library

    def list_libraries(self):
        return self.repo.libraries()

    def create_library(self, data: LibraryCreate):
        root = Path(data.root_path).expanduser().resolve()
        if not root.is_dir():
            raise AegisError("INVALID_LIBRARY_PATH", "Choose an existing folder.", 422)
        source_type = data.source_type
        if source_type == "LOCAL_FOLDER" and "onedrive" in str(root).lower():
            source_type = "ONEDRIVE_SYNC_FOLDER"
        library = Library(name=data.name.strip(), root_path=str(root), source_type=source_type,
                          extensions=ext_string(data.extensions), realtime_enabled=data.realtime_enabled,
                          reconciliation_interval_minutes=data.reconciliation_interval_minutes)
        try:
            self.repo.add(library); self.db.commit()
        except Exception:
            self.db.rollback(); raise AegisError("LIBRARY_EXISTS", "This folder is already monitored.", 409)
        return library

    def update_library(self, library_id, data: LibraryUpdate):
        library = self._require(library_id)
        if data.name is not None: library.name = data.name.strip()
        if data.root_path is not None:
            root = Path(data.root_path).expanduser().resolve()
            if not root.is_dir(): raise AegisError("INVALID_LIBRARY_PATH", "Choose an existing folder.", 422)
            if library.current_baseline_id and str(root).lower() != library.root_path.lower():
                raise AegisError("BASELINE_PATH_PROTECTED", "Reset the trusted baseline before changing this library path.", 409)
            library.root_path = str(root)
            library.source_type = "ONEDRIVE_SYNC_FOLDER" if "onedrive" in str(root).lower() else "LOCAL_FOLDER"
        if data.extensions is not None: library.extensions = ext_string(data.extensions)
        if data.realtime_enabled is not None: library.realtime_enabled = data.realtime_enabled
        if data.reconciliation_interval_minutes is not None: library.reconciliation_interval_minutes = data.reconciliation_interval_minutes
        self.db.commit(); return library

    def pause(self, library_id, paused):
        library = self._require(library_id); library.is_paused = paused
        library.status = "PAUSED" if paused else ("PROTECTED" if library.current_baseline_id else "UNBASELINED")
        self.db.commit(); return library

    def remove(self, library_id):
        library = self._require(library_id)
        if library.current_baseline_id:
            raise AegisError("BASELINE_PROTECTED", "A baselined library cannot be removed silently. Reset its baseline first.", 409)
        self.db.delete(library); self.db.commit()

    def discover(self, library_id):
        library = self._require(library_id); root = Path(library.root_path); allowed = set(parse_exts(library.extensions)); items = []
        # A missing/disconnected source root is an availability failure, never an empty library.
        # Treating it as empty would fabricate DOCUMENT_REMOVED events for every known document.
        try:
            if not root.is_dir():
                raise AegisError("LIBRARY_UNAVAILABLE", "The monitored library is not currently available.", 503)
            paths = sorted((p for p in root.rglob("*") if p.is_file() and not p.name.startswith("~$")), key=lambda p: str(p).lower())
            # Re-check after enumeration so a disappearing network root cannot become a partial,
            # apparently-successful reconciliation.
            if not root.is_dir():
                raise AegisError("LIBRARY_UNAVAILABLE", "The monitored library became unavailable during discovery.", 503)
        except AegisError:
            raise
        except OSError as exc:
            raise AegisError("LIBRARY_UNAVAILABLE", f"Library cannot be read: {exc}", 503)
        for path in paths:
            rel = norm_rel(path, root); ext = path.suffix.lower()
            if ext not in allowed: continue
            try:
                stat = path.stat(); digest = hash_file(path)
                items.append(dict(relative_path=rel, filename=path.name, extension=ext, status="Healthy", sha256=digest,
                                  size_bytes=stat.st_size, error=None, file_modified_at=datetime.fromtimestamp(stat.st_mtime, timezone.utc), absolute_path=path))
            except (OSError, PermissionError) as exc:
                items.append(dict(relative_path=rel, filename=path.name, extension=ext, status="Inaccessible", sha256=None,
                                  size_bytes=None, error=str(exc), file_modified_at=None, absolute_path=path))
        return items

    def preview(self, library_id):
        items = self.discover(library_id); healthy = sum(x["status"] == "Healthy" for x in items)
        public = [{k: v for k, v in x.items() if k != "absolute_path"} for x in items]
        return {"library_id": library_id, "discovered_count": len(items), "healthy_count": healthy,
                "exception_count": len(items) - healthy, "items": public}

    def create_baseline(self, library_id, created_by="Local user", notes=None):
        library = self._require(library_id)
        if self.repo.active_baseline(library_id):
            raise AegisError("BASELINE_EXISTS", "A trusted baseline already exists. Use explicit reset before rebuilding.", 409)
        items = self.discover(library_id)
        baseline = Baseline(library_id=library_id, created_by=created_by, discovered_count=len(items), successful_count=0,
                            exception_count=0, manifest_sha256="0" * 64, notes=notes)
        self.repo.add(baseline)
        existing = self.repo.documents(library_id); by_path = {d.current_relative_path: d for d in existing}; by_hash = {d.current_sha256: d for d in existing if d.current_sha256}; used = set(); manifest_rows=[]
        try:
            for item in items:
                doc = by_path.get(item["relative_path"]) or (by_hash.get(item["sha256"]) if item["sha256"] else None)
                if doc and doc.document_id in used: doc = None
                if doc is None:
                    doc = Document(library_id=library_id, current_relative_path=item["relative_path"], current_filename=item["filename"], extension=item["extension"])
                    self.repo.add(doc); self.repo.add(DocumentLocation(document_id=doc.document_id, relative_path=item["relative_path"]))
                elif doc.current_relative_path != item["relative_path"]:
                    loc = self.repo.current_location(doc.document_id)
                    if loc: loc.is_current=False; loc.observed_to=utcnow()
                    self.repo.add(DocumentLocation(document_id=doc.document_id, relative_path=item["relative_path"]))
                used.add(doc.document_id)
                doc.current_relative_path=item["relative_path"]; doc.current_filename=item["filename"]; doc.extension=item["extension"]
                if item["status"] != "Healthy":
                    doc.status="Inaccessible"; doc.last_error=item["error"]; baseline.exception_count += 1
                    self.repo.add(BaselineDocument(baseline_id=baseline.baseline_id, document_id=doc.document_id, relative_path=item["relative_path"], sha256=None, status="Inaccessible", size_bytes=None))
                    continue
                try:
                    version, _ = self.versions.accept_version(doc.document_id, item["absolute_path"], item["sha256"], item["file_modified_at"], item["size_bytes"])
                except Exception as exc:
                    doc.status="Error"; doc.last_error=str(exc); baseline.exception_count += 1
                    self.repo.add(BaselineDocument(baseline_id=baseline.baseline_id, document_id=doc.document_id, relative_path=item["relative_path"], sha256=None, status="Error", size_bytes=item["size_bytes"]))
                    continue
                doc.status="Healthy"; doc.current_sha256=item["sha256"]; doc.size_bytes=item["size_bytes"]; doc.file_modified_at=item["file_modified_at"]; doc.last_seen_at=utcnow(); doc.last_error=None
                baseline.successful_count += 1; manifest_rows.append(f'{item["relative_path"]}|{version.sha256}|{version.semantic_sha256}')
                self.repo.add(BaselineDocument(baseline_id=baseline.baseline_id, document_id=doc.document_id, relative_path=item["relative_path"], sha256=item["sha256"], status="Healthy", size_bytes=item["size_bytes"]))
            for doc in existing:
                if doc.document_id not in used: doc.status="Missing"; doc.last_error="Not found while rebuilding trusted baseline."
            baseline.manifest_sha256=hashlib.sha256("\n".join(sorted(manifest_rows)).encode()).hexdigest()
            library.current_baseline_id=baseline.baseline_id; library.status="PROTECTED" if not library.is_paused else "PAUSED"; library.last_scan_at=utcnow()
            self.db.commit(); return baseline
        except Exception:
            self.db.rollback(); raise

    def reset_baseline(self, library_id, confirmation):
        if confirmation != "RESET BASELINE": raise AegisError("CONFIRMATION_REQUIRED", "Type RESET BASELINE to confirm.", 422)
        library=self._require(library_id); active=self.repo.active_baseline(library_id)
        if active: active.is_active=False
        library.current_baseline_id=None; library.status="UNBASELINED"; self.db.commit()

    def _record_parse_error(self, run, library, doc, item, exc):
        # Preserve hash/version from last trusted parse. Only status/error changes.
        doc.status="Error"; doc.last_error=str(exc)
        self.repo.add(MonitorError(run_id=run.run_id, library_id=library.library_id, relative_path=item["relative_path"], error_type="PARSE_FAILED", message=str(exc)))

    def reconcile(self, library_id, run_type="MANUAL"):
        library=self._require(library_id)
        if not library.current_baseline_id: raise AegisError("BASELINE_REQUIRED", "Create a trusted baseline first.", 409)
        run=MonitorRun(library_id=library_id, run_type=run_type); self.repo.add(run); self.db.flush()
        try:
            current=self.discover(library_id); by_path={x["relative_path"]:x for x in current}; known=self.repo.documents(library_id); matched=set()
            # Exact hashes are strong continuity evidence only when unambiguous. If multiple
            # known/current files share a hash, AEGIS must not guess which one moved.
            current_hash_counts = Counter(x["sha256"] for x in current if x["status"] == "Healthy" and x.get("sha256"))
            known_hash_counts = Counter(d.current_sha256 for d in known if d.current_sha256)
            for doc in known:
                old_status=doc.status; old_path=doc.current_relative_path
                # Compare against the version represented by the document's last trusted SHA,
                # not merely the newest stored candidate. A prior interrupted event may have
                # preserved verified bytes without successfully advancing trusted state.
                old_version=(self.versions.repo.version_by_hash(doc.document_id, doc.current_sha256)
                             if doc.current_sha256 else self.versions.repo.latest_version(doc.document_id))
                item=by_path.get(old_path)
                if item:
                    matched.add(item["relative_path"])
                    if item["status"] != "Healthy":
                        doc.status="Inaccessible"; doc.last_error=item["error"]
                        self.repo.add(MonitorError(run_id=run.run_id, library_id=library_id, relative_path=old_path, error_type="INACCESSIBLE", message=item["error"] or "Unreadable")); continue
                    if doc.current_sha256 == item["sha256"]:
                        doc.status="Healthy"; doc.size_bytes=item["size_bytes"]; doc.file_modified_at=item["file_modified_at"]; doc.last_seen_at=utcnow(); doc.last_error=None
                        if old_status == "Missing": self.versions.create_event(document_id=doc.document_id,event_type="DOCUMENT_RESTORED",old_version=old_version,new_version=old_version,old_path=old_path,new_path=old_path)
                        continue
                    try:
                        new_version,_=self.versions.accept_version(doc.document_id,item["absolute_path"],item["sha256"],item["file_modified_at"],item["size_bytes"])
                        if old_version:
                            event_type,fragments,diff_ms=self.versions.classify_and_diff(old_version,new_version)
                        else:
                            event_type,fragments,diff_ms="DOCUMENT_CREATED",[],0.0
                        self.versions.create_event(document_id=doc.document_id,event_type=event_type,old_version=old_version,new_version=new_version,old_path=old_path,new_path=old_path,fragments=fragments,diff_ms=diff_ms)
                        doc.current_sha256=item["sha256"]; doc.size_bytes=item["size_bytes"]; doc.file_modified_at=item["file_modified_at"]; doc.last_seen_at=utcnow(); doc.status="Healthy"; doc.last_error=None
                    except Exception as exc:
                        self._record_parse_error(run,library,doc,item,exc)
                    continue

                # Stable rename/move: exact trusted binary hash, but only when identity is
                # unambiguous on both sides. Duplicate/copy scenarios are intentionally not
                # guessed; reconciliation will represent the old record as Missing and the
                # unmatched path as a new document instead of fabricating a move.
                candidate=None
                if doc.current_sha256 and known_hash_counts[doc.current_sha256] == 1 and current_hash_counts[doc.current_sha256] == 1:
                    candidates=[(rel, other) for rel, other in by_path.items()
                                if rel not in matched and other["status"] == "Healthy" and other.get("sha256") == doc.current_sha256]
                    if len(candidates) == 1:
                        candidate=candidates[0]
                if candidate:
                    rel,item=candidate; matched.add(rel); loc=self.repo.current_location(doc.document_id)
                    if loc: loc.is_current=False; loc.observed_to=utcnow()
                    self.repo.add(DocumentLocation(document_id=doc.document_id,relative_path=rel))
                    doc.current_relative_path=rel; doc.current_filename=item["filename"]; doc.status="Healthy"; doc.last_seen_at=utcnow(); doc.last_error=None
                    self.versions.create_event(document_id=doc.document_id,event_type=("DOCUMENT_RESTORED" if old_status=="Missing" else movement_type(old_path,rel)),old_version=old_version,new_version=old_version,old_path=old_path,new_path=rel)
                else:
                    if old_status != "Missing":
                        self.versions.create_event(document_id=doc.document_id,event_type="DOCUMENT_REMOVED",old_version=old_version,new_version=None,old_path=old_path,new_path=None)
                    doc.status="Missing"; doc.last_error="Not found during successful reconciliation."

            for rel,item in by_path.items():
                if rel in matched: continue
                if item["status"] != "Healthy":
                    self.repo.add(MonitorError(run_id=run.run_id,library_id=library_id,relative_path=rel,error_type="INACCESSIBLE",message=item["error"] or "Unreadable")); continue
                doc=Document(library_id=library_id,current_relative_path=rel,current_filename=item["filename"],extension=item["extension"],status="ParsePending")
                self.repo.add(doc); self.repo.add(DocumentLocation(document_id=doc.document_id,relative_path=rel))
                try:
                    version,_=self.versions.accept_version(doc.document_id,item["absolute_path"],item["sha256"],item["file_modified_at"],item["size_bytes"])
                    self.versions.create_event(document_id=doc.document_id,event_type="DOCUMENT_CREATED",old_version=None,new_version=version,old_path=None,new_path=rel)
                    doc.current_sha256=item["sha256"]; doc.size_bytes=item["size_bytes"]; doc.file_modified_at=item["file_modified_at"]; doc.last_seen_at=utcnow(); doc.status="Healthy"; doc.last_error=None
                except Exception as exc:
                    self._record_parse_error(run,library,doc,item,exc)

            counts=self.health_counts(library_id,flush=True); run.discovered_count=len(current); run.healthy_count=counts["healthy"]; run.inaccessible_count=counts["inaccessible"]; run.missing_count=counts["missing"]; run.status="SUCCESS"; run.completed_at=utcnow(); library.last_scan_at=run.completed_at
            self.db.commit(); return run
        except Exception:
            self.db.rollback(); raise

    def health_counts(self, library_id, flush=False):
        if flush: self.db.flush()
        docs=self.repo.documents(library_id); total=len(docs); counts={s:0 for s in VALID_STATES}
        for doc in docs: counts[doc.status]=counts.get(doc.status,0)+1
        covered=counts.get("Healthy",0)+counts.get("ParsePending",0)
        return {"total":total,"healthy":counts.get("Healthy",0),"inaccessible":counts.get("Inaccessible",0),"missing":counts.get("Missing",0),"unsupported":counts.get("Unsupported",0),"errors":counts.get("Error",0),"coverage_percent":round(100*covered/total,2) if total else 100.0}

    def health(self, library_id):
        library=self._require(library_id); c=self.health_counts(library_id)
        return {"library_id":library_id,"library_name":library.name,"status":library.status,"documents_monitored":c["total"],"healthy":c["healthy"],"inaccessible":c["inaccessible"],"missing":c["missing"],"unsupported":c["unsupported"],"errors":c["errors"],"coverage_percent":c["coverage_percent"],"last_scan_at":library.last_scan_at}
