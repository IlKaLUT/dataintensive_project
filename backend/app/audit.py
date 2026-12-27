import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog


# original, made a wrapper when a target became relevant
def write(session: Session, actor_id, action: str, detail: dict) -> None:
    writewithtarget(session, actor_id, action, None, detail)


def writewithtarget(session: Session, actor_id=None, action=None, target=None, detail=None) -> None:
    data = {"actor_id": str(actor_id), "action": action, "detail": detail, "target": target}
    latest = None
    try:
        # fix by ai
        latest = session.scalar(select(AuditLog.entry_hash).order_by(AuditLog.seq.desc()).limit(1))
        if latest:
            data["prev_hash"] = latest.entry_hash
    except:  # noqa: E722
        print("skipping empty hash")
    entry_hash = hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    if latest:
        writableData = AuditLog(
            actor_id=actor_id,
            action=action,
            target_patient=target,
            detail=detail,
            entry_hash=entry_hash,
            prev_hash=latest,
        )
    else:
        writableData = AuditLog(
            actor_id=actor_id,
            action=action,
            target_patient=target,
            detail=detail,
            entry_hash=entry_hash,
            prev_hash=None,
        )
    session.add(writableData)
    session.flush()
    session.commit()
