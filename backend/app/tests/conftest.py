from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def prescriptionjson():
    def create(
        patientid: str, drugname: str, dosage: str, refills_allowed: int, quantity: int, expires: datetime | None = None
    ):
        if expires:
            return {
                "patient_id": patientid,
                "drug_name": drugname,
                "dosage": dosage,
                "refills_allowed": refills_allowed,
                "quantity": quantity,
                "expires_at": expires.isoformat(),
            }
        else:
            return {
                "patient_id": patientid,
                "drug_name": drugname,
                "dosage": dosage,
                "refills_allowed": refills_allowed,
                "quantity": quantity,
            }

    return create


@pytest.fixture
def login(client):
    def _login(email, password="doesnotworkaspassword"):
        return client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )

    return _login


@pytest.fixture
def register(client):
    def _register(email: str, pw: str = "Test_password"):
        return client.post(
            "/auth/register",
            json={"name": "testuser", "email": email, "password": pw},
        )

    return _register


@pytest.fixture
def createprescription(client, login):
    def _createprescription(prescription: dict, docid: int):
        r = login(f"doctor{docid}@demo.example", "demo-Passw0rd")
        return client.post(
            "/prescription/create", headers={"Authorization": f"Bearer {r.json()['access_token']}"}, json=prescription
        )

    return _createprescription
