from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def test_member_cannot_access_admin_audit_endpoint():
    client = TestClient(create_app())
    response = client.get("/api/v1/admin/raw-audit-summary", headers={"X-Demo-Persona": "member"})
    assert response.status_code == 403


def test_admin_can_access_admin_audit_endpoint():
    client = TestClient(create_app())
    response = client.get("/api/v1/admin/raw-audit-summary", headers={"X-Demo-Persona": "admin"})
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_member_cannot_query_another_organisation():
    client = TestClient(create_app())
    response = client.get(
        "/api/v1/insights/overview",
        params={"organisation_id": "22222222-2222-2222-2222-222222222222"},
        headers={"X-Demo-Persona": "member"},
    )
    assert response.status_code == 403


def test_member_cannot_trigger_ingestion():
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/ingestion/trigger",
        params={"provider": "github"},
        headers={"X-Demo-Persona": "member"},
    )
    assert response.status_code == 403


def test_manager_can_trigger_ingestion_stub():
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/ingestion/trigger",
        params={"provider": "github"},
        headers={"X-Demo-Persona": "manager"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "manager"


def test_production_mode_rejects_unauthenticated_requests():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        enable_demo_seed_fallback=False,
    )
    client = TestClient(app)
    response = client.get("/api/v1/insights/overview", headers={"X-Demo-Persona": "admin"})
    assert response.status_code == 401
