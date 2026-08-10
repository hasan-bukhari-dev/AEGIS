from __future__ import annotations

import hashlib, json, uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from aegis_api.models.governance import AuditEvent
from aegis_api.repositories.governance import GovernanceRepository


def utcnow(): return datetime.now(timezone.utc)


def canonical_payload(*, timestamp, actor, action, object_type, object_id, old_value, new_value, correlation_id, source, previous_hash):
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    else:
        timestamp = timestamp.astimezone(timezone.utc)
    return json.dumps({
        "timestamp": timestamp.isoformat(), "actor": actor, "action": action, "object_type": object_type,
        "object_id": object_id, "old_value": old_value, "new_value": new_value,
        "correlation_id": correlation_id, "source": source, "previous_audit_hash": previous_hash,
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class AuditService:
    def __init__(self, db: Session): self.db=db; self.repo=GovernanceRepository(db)
    def record(self, *, actor: str, action: str, object_type: str, object_id: str, old_value=None, new_value=None, correlation_id=None, source="AEGIS Desktop"):
        previous=self.repo.last_audit(); previous_hash=previous.audit_hash if previous else None; timestamp=utcnow(); correlation_id=correlation_id or str(uuid.uuid4())
        old_json=json.dumps(old_value, sort_keys=True, default=str) if old_value is not None else None
        new_json=json.dumps(new_value, sort_keys=True, default=str) if new_value is not None else None
        payload=canonical_payload(timestamp=timestamp, actor=actor, action=action, object_type=object_type, object_id=object_id, old_value=old_json, new_value=new_json, correlation_id=correlation_id, source=source, previous_hash=previous_hash)
        digest=hashlib.sha256(payload.encode("utf-8")).hexdigest()
        row=AuditEvent(timestamp=timestamp, actor=actor, action=action, object_type=object_type, object_id=object_id, old_value=old_json, new_value=new_json, correlation_id=correlation_id, source=source, previous_audit_hash=previous_hash, audit_hash=digest)
        return self.repo.add(row)
    def validate_chain(self):
        previous=None; checked=0
        for row in self.repo.all_audit():
            payload=canonical_payload(timestamp=row.timestamp, actor=row.actor, action=row.action, object_type=row.object_type, object_id=row.object_id, old_value=row.old_value, new_value=row.new_value, correlation_id=row.correlation_id, source=row.source, previous_hash=row.previous_audit_hash)
            expected=hashlib.sha256(payload.encode("utf-8")).hexdigest()
            if row.previous_audit_hash != previous or row.audit_hash != expected:
                return {"valid":False,"checked":checked,"broken_at":row.audit_event_id}
            previous=row.audit_hash; checked+=1
        return {"valid":True,"checked":checked,"broken_at":None}
