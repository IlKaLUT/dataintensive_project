from uuid import uuid4

from fastapi.testclient import TestClient

from app.db import audit_session_maker
from app.main import app
from app.models import ROLE_PATIENT, AuditLog
from app.security import decode_access_token

client = TestClient(app)


def _register(email: str, pw: str = "Test_password"):
    return client.post("/auth/register", json={"name": "testuser", "email": email, "password": pw})


def test_valid_registration_responds_with_valid_token():
    r = _register(f"{uuid4()}@testexample.com")
    assert r.status_code == 200
    assert r.json()["access_token"]
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    assert decoded["role"] == ROLE_PATIENT


def test_duplicate_register_409():
    email = f"{uuid4()}@testexample.com"
    _register(email)
    r = _register(email)
    assert r.status_code == 409
    assert r.json()["detail"] == "Email already registered"


def test_too_short_password_rejected():
    r = _register(f"{uuid4()}@testexample.com", "short")
    assert r.status_code == 422


def test_not_valid_email():
    r = _register("notvalidemail")
    assert r.status_code == 422


def test_successfull_registering_writes_auditting():
    email = f"{uuid4()}@testexample.com"
    token = _register(email)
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


def test_unsuccessful_registering_writes_auditting():
    email = f"{uuid4()}@testexample.com"
    _register(email)
    _register(email)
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
