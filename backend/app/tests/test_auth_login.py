from uuid import uuid4

from fastapi.testclient import TestClient

from app.db import audit_session_maker
from app.main import app
from app.models import ROLE_DOCTOR, ROLE_PATIENT, ROLE_PHARMACY, AuditLog
from app.security import decode_access_token

client = TestClient(app)


def _login(email, password="doesnotworkaspassword"):
    return client.post("/auth/login", json={"email": email, "password": password})


def _register(email: str, pw: str = "Test_password"):
    return client.post("/auth/register", json={"name": "testuser", "email": email, "password": pw})


def test_login_returns_correct_roles():
    """THIS TEST REQUIRES EITHER JUST SEEDDB OR CHANGING LOGINS HERE"""
    r = _login("doctor1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_DOCTOR

    r = _login("patient1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_PATIENT

    r = _login("pharmacy1@demo.example", "demo-Passw0rd")
    assert r.status_code == 200
    assert r.json()["access_token"]
    token = r.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == ROLE_PHARMACY


def test_login_fail_pw():
    email = f"{uuid4()}@demo.example"
    _register(email)
    r = _login(email, "fasdail")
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


def test_login_fail_user():
    email = f"{uuid4()}@demo.example"
    r = _login(email, "fasdail")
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


def test_login_fail_symmetry():
    email = f"{uuid4()}@demo.example"
    _register(email, "testpassword")
    r = _login(email, "fasdail")
    assert r.status_code == 401
    r2 = _login(f"{uuid4()}@demo.example", "fasdail")
    assert r2.status_code == 401
    assert r.content == r2.content


def test_ratelimiting():
    _login("e@example.com")
    _login("e@example.com")
    _login("e@example.com")
    _login("e@example.com")
    _login("e@example.com")
    r = _login("e@example.com")
    assert r.status_code == 429
