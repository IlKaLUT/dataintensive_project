import hashlib
import json

from sqlalchemy.orm import Session

from app.models import AuditLog


def write(session: Session, actor_id, action: str, detail: dict) -> None:
    data = {"actor_id": str(actor_id), "action": action, "detail": detail}
    data["prev_hash"] = None
    entry_hash = hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()
    writableData = AuditLog(actor_id=actor_id, action=action, detail=detail, entry_hash=entry_hash, prev_hash=None)
    session.add(writableData)
    session.flush()
    session.commit()
