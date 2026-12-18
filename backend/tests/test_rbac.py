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

    # 5. Unsigned alg=none token -> 401
    unsigned = jwt.encode({"sub": "90000000-0000-0000-0000-000000000001", "aud": "authenticated"}, None, algorithm="none")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_asymmetric_es256_jwt_uses_jwks_even_when_hs256_secret_is_set(monkeypatch):
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.auth import dependencies as auth_deps
    from app.auth.dependencies import get_repo_dep
    from app.storage.repository import InMemoryDemoRepository

    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    es256_token = jwt.encode(
        {
            "sub": "90000000-0000-0000-0000-000000000003",
            "aud": "authenticated",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "test-es256-key"},
    )

    class StubSigningKey:
        key = public_key

    class StubJWKClient:
        def get_signing_key_from_jwt(self, _token):
            return StubSigningKey()

    monkeypatch.setattr(auth_deps, "_get_jwk_client", lambda _url: StubJWKClient())

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        enable_demo_seed_fallback=False,
        supabase_jwt_secret="hs256-secret-is-also-present",
        supabase_url="https://demo-project.supabase.co",
    )
    app.dependency_overrides[get_repo_dep] = lambda: InMemoryDemoRepository()

    client = TestClient(app)
    resp = client.get("/api/me", headers={"Authorization": f"Bearer {es256_token}"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "member"


def test_admin_trigger_rejects_mismatched_team_and_member_remains_isolated():
    from app.api.v1.routes_dashboard import get_ingestion_service
    from app.auth.dependencies import get_repo_dep
    from app.collectors.base import BaseCollector, CollectedRecord
    from app.services.ingestion_service import IngestionService
    from app.storage.repository import InMemoryDemoRepository

    class MinimalStub(BaseCollector):
        def __init__(self, slug: str) -> None:
            self.provider_slug = slug

        def collect(self, targets=None):
            return [
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint="/stub",
                    external_entity_id=f"{self.provider_slug}:dev-only",
                    http_status=200,
                    payload=(
                        {"full_name": "dev/only-repo", "stargazers_count": 100}
                        if self.provider_slug == "github"
                        else {"id": "dev/only-model", "downloads": 200}
                        if self.provider_slug == "huggingface"
                        else {"question_id": 555, "title": "Dev only Q", "score": 3}
                    ),
                )
            ]

    app = create_app()
    repo = InMemoryDemoRepository()
    app.dependency_overrides[get_repo_dep] = lambda: repo
    app.dependency_overrides[get_ingestion_service] = lambda: IngestionService(
        repo=repo,
        collectors={
            "github": MinimalStub("github"),
            "huggingface": MinimalStub("huggingface"),
            "stackexchange": MinimalStub("stackexchange"),
        },
    )
    client = TestClient(app)

    # 1. Mismatched team (belongs to org 2, not org 1) -> 400 Bad Request
    bad_resp = client.post(
        "/api/ingestion/trigger",
        json={
            "organisation_id": "11111111-1111-1111-1111-111111111111",
            "team_id": "bbbb1111-1111-1111-1111-111111111111",
        },
        headers={"X-Demo-Persona": "admin"},
    )
    assert bad_resp.status_code == 400

    # 2. Admin triggers ingestion for Developer Platform team
    ok_resp = client.post(
        "/api/ingestion/trigger",
        json={
            "organisation_id": "11111111-1111-1111-1111-111111111111",
            "team_id": "aaaa2222-2222-2222-2222-222222222222",
        },
        headers={"X-Demo-Persona": "admin"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["team_id"] == "aaaa2222-2222-2222-2222-222222222222"

    # 3. Developer Platform Member sees the newly ingested team records, not Applied ML records
    member_records = client.get("/api/records", params={"page_size": 50}, headers={"X-Demo-Persona": "member"})
    assert member_records.status_code == 200
    items = member_records.json()["items"]
    assert any(r["entity_key"] == "dev/only-repo" for r in items)
    assert all(r["team_id"] in ("aaaa2222-2222-2222-2222-222222222222", None) for r in items)

    # 4. Applied ML Manager does NOT see Developer Platform's newly ingested records
    manager_records = client.get("/api/records", params={"page_size": 50}, headers={"X-Demo-Persona": "manager"})
    assert manager_records.status_code == 200
    assert all(r["entity_key"] != "dev/only-repo" for r in manager_records.json()["items"])
