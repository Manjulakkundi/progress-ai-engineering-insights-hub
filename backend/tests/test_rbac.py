from datetime import datetime, timedelta, timezone
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def _make_supabase_token(sub: str, secret: str, expired: bool = False) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    return jwt.encode(
        {"sub": sub, "aud": "authenticated", "exp": exp},
        secret,
        algorithm="HS256",
    )


def test_member_cannot_access_admin_audit_or_ingestion_runs():
    client = TestClient(create_app())
    assert client.get("/api/v1/admin/raw-audit-summary", headers={"X-Demo-Persona": "member"}).status_code == 403
    assert client.get("/api/ingestion/runs", headers={"X-Demo-Persona": "member"}).status_code == 403


def test_admin_can_access_admin_audit_and_runs():
    client = TestClient(create_app())
    resp = client.get("/api/v1/admin/raw-audit-summary", headers={"X-Demo-Persona": "admin"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "admin"

    runs_resp = client.get("/api/ingestion/runs", headers={"X-Demo-Persona": "admin"})
    assert runs_resp.status_code == 200
    assert len(runs_resp.json()) >= 1


def test_manager_can_view_runs_but_cannot_trigger_ingestion():
    client = TestClient(create_app())
    assert client.get("/api/ingestion/runs", headers={"X-Demo-Persona": "manager"}).status_code == 200
    assert client.post("/api/ingestion/trigger", headers={"X-Demo-Persona": "manager"}).status_code == 403
    assert client.post("/api/ingestion/trigger", headers={"X-Demo-Persona": "member"}).status_code == 403


def test_org_and_team_isolation_enforced():
    client = TestClient(create_app())
    # Member cannot access another organisation
    cross_org = client.get(
        "/api/dashboard/summary",
        params={"organisation_id": "22222222-2222-2222-2222-222222222222"},
        headers={"X-Demo-Persona": "member"},
    )
    assert cross_org.status_code == 403

    # Manager assigned to aaaa1111... cannot query aaaa2222...
    cross_team = client.get(
        "/api/records",
        params={"team_id": "aaaa2222-2222-2222-2222-222222222222"},
        headers={"X-Demo-Persona": "manager"},
    )
    assert cross_team.status_code == 403


def test_production_mode_rejects_demo_headers_and_verifies_jwt():
    secret = "unit-test-only-hs256-secret-32-bytes"
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        enable_demo_seed_fallback=False,
        supabase_jwt_secret=secret,
        database_url="",
    )
    # Also override repo via get_repo_dep by letting test use InMemoryDemoRepository only when explicitly injected
    from app.auth.dependencies import get_repo_dep
    from app.storage.repository import InMemoryDemoRepository

    demo_repo = InMemoryDemoRepository()
    app.dependency_overrides[get_repo_dep] = lambda: demo_repo

    client = TestClient(app)

    # 1. Demo header bypassed in production -> 401
    assert client.get("/api/dashboard/summary", headers={"X-Demo-Persona": "admin"}).status_code == 401

    # 2. Expired JWT -> 401
    expired_token = _make_supabase_token("90000000-0000-0000-0000-000000000001", secret, expired=True)
    assert (
        client.get("/api/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401
    )

    # 3. Valid JWT for unknown user -> 403
    unknown_token = _make_supabase_token("00000000-0000-0000-0000-999999999999", secret)
    assert (
        client.get("/api/me", headers={"Authorization": f"Bearer {unknown_token}"}).status_code == 403
    )

    # 4. Valid JWT for seeded Admin -> 200 and role resolved from DB/repo
    admin_token = _make_supabase_token("90000000-0000-0000-0000-000000000001", secret)
    me_resp = client.get("/api/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "admin"
