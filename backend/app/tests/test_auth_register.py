from uuid import uuid4

from app.db import audit_session_maker
from app.models import ROLE_PATIENT, AuditLog
from app.security import decode_access_token


def test_valid_registration_responds_with_valid_token(register):
    r = register(f"{uuid4()}@testexample.com")
    assert r.status_code == 200
    assert r.json()["access_token"]
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    assert decoded["role"] == ROLE_PATIENT


def test_duplicate_register_409(register):
    email = f"{uuid4()}@testexample.com"
    register(email)
    r = register(email)
    assert r.status_code == 409
    assert r.json()["detail"] == "Email already registered"


def test_too_short_password_rejected(register):
    r = register(f"{uuid4()}@testexample.com", "short")
    assert r.status_code == 422


def test_not_valid_email(register):
    r = register("notvalidemail")
    assert r.status_code == 422


def test_successfull_registering_writes_auditting(register):
    email = f"{uuid4()}@testexample.com"
    token = register(email)
    with audit_session_maker() as db:
        # ai modified this row littlebit (i originally tried to just get latest 2)
        rows = db.query(AuditLog).order_by(AuditLog.seq.desc()).limit(20).all()
        # ai gave this row
        relevant = [row for row in rows if row.detail and row.detail.get("email") == email]
        attempt = relevant[1]
        assert attempt.action == "Registration attempt"
        assert attempt.detail["email"] == email
        assert attempt.entry_hash
        successfull = relevant[0]
        assert successfull.action == "User created"
        assert successfull.detail["email"] == email
        assert successfull.entry_hash
        accesstoken = token.json()["access_token"]
        decoded = decode_access_token(accesstoken)
        assert str(successfull.actor_id) == decoded["sub"]


def test_unsuccessful_registering_writes_auditting(register):
    email = f"{uuid4()}@testexample.com"
    register(email)
    register(email)
    with audit_session_maker() as db:
        # ai modified this row littlebit
        rows = db.query(AuditLog).order_by(AuditLog.seq.desc()).limit(20).all()
        # ai gave this row
        relevant = [row for row in rows if row.detail and row.detail.get("email") == email]
        attempt = relevant[1]
        assert attempt.action == "Registration attempt"
        assert attempt.detail["email"] == email
        assert attempt.entry_hash
        successfull = relevant[0]
        assert successfull.action == "Registration failed, email in use already"
        assert successfull.detail["email"] == email
        assert successfull.entry_hash
