from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unbuilt_endpoints_return_501():
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 501


def test_openapi_lists_contracted_routes():
    paths = client.get("/openapi.json").json()["paths"]
    for p in (
        "/api/v1/auth/login",
        "/api/v1/patients",
        "/api/v1/patients/{patient_id}/ask",
        "/api/v1/patients/{patient_id}/documents",
        "/api/v1/me/sessions",
    ):
        assert p in paths, f"missing contracted route {p}"
