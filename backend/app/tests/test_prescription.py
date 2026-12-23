from datetime import datetime
from uuid import uuid4

from app.db import audit_session_maker
from app.models import PRESCRIPTION_ACTIVE, AuditLog
from app.security import decode_access_token


def test_creating_prescription_limited(register, prescriptionjson, client):
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    json = prescriptionjson(decoded["sub"], "test_drugname", "testdose", 1, 2)
    r = client.post("/prescription/create", headers={"Authorization": f"Bearer {r.json()['access_token']}"}, json=json)
    assert r.status_code == 403


def test_prescription_creation_without_expiration(createprescription, prescriptionjson, register):
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    json = prescriptionjson(decoded["sub"], "test_drugname", "testdose", 1, 2)
    r = createprescription(json, 2)
    assert r.status_code == 200
    assert r.json()["drug_name"] == "test_drugname"
    assert r.json()["dosage"] == "testdose"
    assert r.json()["quantity"] == 2
    assert r.json()["refills_allowed"] == 1
    assert r.json()["refills_used"] == 0
    assert r.json()["status"] == PRESCRIPTION_ACTIVE
    with audit_session_maker() as db:
        # ai modified this row littlebit (i originally tried to just get latest 2)
        rows = (
            db.query(AuditLog)
            .where(AuditLog.target_patient == decoded["sub"])
            .order_by(AuditLog.seq.desc())
            .limit(20)
            .all()
        )
        # ai gave this row
        attempt = rows[1]
        assert attempt.action == "Prescription creation started"
        attempt = rows[0]
        assert attempt.action == "Prescription creation completed"


def test_prescription_creation_with_expiration(createprescription, prescriptionjson, register):
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    dt = datetime.now()
    json = prescriptionjson(decoded["sub"], "test_drugname", "testdose", 1, 2, dt)
    r = createprescription(json, 3)
    assert r.status_code == 200
    assert r.json()["drug_name"] == "test_drugname"
    assert r.json()["dosage"] == "testdose"
    assert r.json()["quantity"] == 2
    assert r.json()["refills_allowed"] == 1
    assert r.json()["refills_used"] == 0
    assert r.json()["status"] == PRESCRIPTION_ACTIVE
    assert r.json()["expires_at"] == dt.isoformat()
    with audit_session_maker() as db:
        # ai modified this row littlebit (i originally tried to just get latest 2)
        rows = (
            db.query(AuditLog)
            .where(AuditLog.target_patient == decoded["sub"])
            .order_by(AuditLog.seq.desc())
            .limit(20)
            .all()
        )
        # ai gave this row
        attempt = rows[1]
        assert attempt.action == "Prescription creation started"
        attempt = rows[0]
        assert attempt.action == "Prescription creation completed"


def test_failed_creation(createprescription, prescriptionjson):
    r1 = f"{uuid4()}"
    dt = datetime.now()
    json = prescriptionjson(r1, "test_drugname", "testdose", 1, 2, dt)
    r = createprescription(json, 3)
    assert r.status_code == 404


def test_prescription_mine(createprescription, prescriptionjson, register, client):
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    json = prescriptionjson(decoded["sub"], "test_drugname", "testdose", 1, 2, datetime.now())
    createprescription(json, 4)
    json = prescriptionjson(decoded["sub"], "test_drugname2", "testdose2", 12, 21, datetime.now())
    createprescription(json, 4)
    r = client.get("/prescription/mine", headers={"Authorization": f"Bearer {accesstoken}"})
    assert r.status_code == 200
    assert len(r.json()) == 2
    assert r.json()[0]["patient_id"] == decoded["sub"]
    assert r.json()[0]["drug_name"] == "test_drugname"
    assert r.json()[0]["dosage"] == "testdose"
    assert r.json()[0]["quantity"] == 2
    assert r.json()[0]["refills_allowed"] == 1
    assert r.json()[0]["refills_used"] == 0
    assert r.json()[0]["status"] == PRESCRIPTION_ACTIVE
    assert r.json()[1]["patient_id"] == decoded["sub"]
    assert r.json()[1]["drug_name"] == "test_drugname2"
    assert r.json()[1]["dosage"] == "testdose2"
    assert r.json()[1]["quantity"] == 21
    assert r.json()[1]["refills_allowed"] == 12
    assert r.json()[1]["refills_used"] == 0
    assert r.json()[1]["status"] == PRESCRIPTION_ACTIVE


def test_prescription_info(login, createprescription, prescriptionjson, register, client):
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    decoded = decode_access_token(accesstoken)
    json = prescriptionjson(decoded["sub"], "test_drugname", "testdose", 1, 2, datetime.now())
    r = createprescription(json, 2)
    prescriptionid = r.json()["id"]
    r = client.get(f"/prescription/{prescriptionid}", headers={"Authorization": f"Bearer {accesstoken}"})
    print("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", flush=True)
    assert r.status_code == 200
    assert r.json()["patient_id"] == decoded["sub"]
    assert r.json()["drug_name"] == "test_drugname"
    assert r.json()["dosage"] == "testdose"
    assert r.json()["quantity"] == 2
    assert r.json()["refills_allowed"] == 1
    assert r.json()["refills_used"] == 0
    assert r.json()["status"] == PRESCRIPTION_ACTIVE
    r1 = login("doctor3@demo.example", "demo-Passw0rd")
    accesstoken = r1.json()["access_token"]
    r = client.get(f"/prescription/{prescriptionid}", headers={"Authorization": f"Bearer {accesstoken}"})
    assert r.status_code == 200
    assert r.json()["patient_id"] == decoded["sub"]
    assert r.json()["drug_name"] == "test_drugname"
    assert r.json()["dosage"] == "testdose"
    assert r.json()["quantity"] == 2
    assert r.json()["refills_allowed"] == 1
    assert r.json()["refills_used"] == 0
    assert r.json()["status"] == PRESCRIPTION_ACTIVE
    r = client.get(f"/prescription/{prescriptionid}")
    assert r.status_code == 401
    r = register(f"{uuid4()}@testexample.com")
    accesstoken = r.json()["access_token"]
    r = client.get(f"/prescription/{prescriptionid}", headers={"Authorization": f"Bearer {accesstoken}"})
    assert r.status_code == 404
