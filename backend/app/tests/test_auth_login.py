from uuid import uuid4

from app.db import audit_session_maker
from app.models import ROLE_DOCTOR, ROLE_PATIENT, ROLE_PHARMACY, AuditLog
from app.security import decode_access_token


def test_login_returns_correct_roles(login):
    """THIS TEST REQUIRES EITHER JUST SEEDDB OR CHANGING LOGINS HERE"""
    r = login("doctor1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_DOCTOR

    r = login("patient1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_PATIENT

    r = login("pharmacy1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_PHARMACY


def test_login_fail_pw(register, login):
    email = f"{uuid4()}@demo.example"
    register(email)
    r = login(email, "fasdail")
    assert r.status_code == 401
    with audit_session_maker() as db:
        # ai modified this row littlebit (i originally tried to just get latest 2)
        rows = db.query(AuditLog).order_by(AuditLog.seq.desc()).limit(20).all()
        # ai gave this row
        relevant = [row for row in rows if row.detail and row.detail.get("email") == email]
        attempt = relevant[0]
        assert attempt.action == "Failed login, password"
        assert attempt.detail["email"] == email
        assert attempt.entry_hash


def test_login_fail_user(login):
    email = f"{uuid4()}@demo.example"
    r = login(email, "fasdail")
    assert r.status_code == 401
    with audit_session_maker() as db:
        # ai modified this row littlebit (i originally tried to just get latest 2)
        rows = db.query(AuditLog).order_by(AuditLog.seq.desc()).limit(20).all()
        # ai gave this row
        relevant = [row for row in rows if row.detail and row.detail.get("email") == email]
        attempt = relevant[-1]
        assert attempt.action == "Failed login, email"
        assert attempt.detail["email"] == email
        assert attempt.entry_hash


def test_login_fail_symmetry(login, register):
    email = f"{uuid4()}@demo.example"
    register(email, "testpassword")
    r = login(email, "fasdail")
    assert r.status_code == 401
    r2 = login(f"{uuid4()}@demo.example", "fasdail")
    assert r2.status_code == 401
    assert r.content == r2.content


def test_ratelimiting(login):
    login("e@example.com")
    login("e@example.com")
    login("e@example.com")
    login("e@example.com")
    login("e@example.com")
    r = login("e@example.com")
    assert r.status_code == 429
