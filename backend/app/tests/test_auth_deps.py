from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _login(email, password="doesnotworkaspassword"):
    return client.post("/auth/login", json={"email": email, "password": password})


def _register(email: str, pw: str = "Test_password"):
    return client.post("/auth/register", json={"name": "testuser", "email": email, "password": pw})
