from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.auth.dependencies import get_repo_dep
from app.auth.models import AuthenticatedUser, Role
from app.core.config import Settings, get_settings
from app.main import create_app
from app.storage.database import DatabaseError
from app.storage.postgres_repository import PostgresRepository


def _isolated_demo_settings() -> Settings:
    return Settings(
        app_env="development",
        enable_demo_seed_fallback=True,
        database_url="",
    )


def _mock_pool_for_cursor(cursor: MagicMock) -> MagicMock:
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = conn
    pool.connection.return_value.__exit__.return_value = False
    return pool


class BrokenPoolManager:
    def ping(self) -> bool:
        raise DatabaseError("Connection timed out.")

    @contextmanager
    def connection(self):
        raise DatabaseError("Database connection unavailable.")
        yield  # pragma: no cover


def test_postgres_repository_handles_connection_failure_gracefully():
    repo = PostgresRepository(BrokenPoolManager())
    health = repo.check_health()
    assert health["database"] == "supabase_postgresql"
    assert health["connected"] is False

    test_app = create_app()
    test_app.dependency_overrides[get_repo_dep] = lambda: repo
    client = TestClient(test_app)

    health_resp = client.get("/api/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "degraded"
    assert health_resp.json()["connected"] is False

    # Protected query returns clean 503 JSON without leaking stack traces
    summary_resp = client.get("/api/dashboard/summary", headers={"X-Demo-Persona": "admin"})
    assert summary_resp.status_code == 503
    assert "Database" in summary_resp.json()["detail"]


def test_postgres_repository_executes_parameterized_queries():
    cursor = MagicMock()
    cursor.fetchone.side_effect = [
        {"repositories_collected": 4, "models_collected": 5, "questions_collected": 6, "total_processed_records": 15, "contains_demo_seed": False},
        {"total_raw_records": 15},
        {"active_providers": 3, "last_refresh_at": datetime.now(timezone.utc)},
    ]

    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = conn
    pool.connection.return_value.__exit__.return_value = False

    repo = PostgresRepository(pool)
    summary = repo.get_dashboard_summary(organisation_id="11111111-1111-1111-1111-111111111111")

    assert summary.repositories_collected == 4
    assert summary.total_processed_records == 15
    assert summary.contains_demo_seed is False
    assert cursor.execute.call_count == 3


def test_postgres_provider_stats_counts_raw_data_independently_and_preserves_api_schema():
    now = datetime.now(timezone.utc)
    cursor = MagicMock()
    cursor.fetchall.return_value = [
        {
            "provider_slug": "github",
            "provider_name": "GitHub",
            "status": "healthy",
            "processed_count": 8,
            "raw_count": 12,
            "total_metric_value": 1600.0,
            "avg_metric_value": 200.0,
            "last_refresh_at": now,
        },
        {
            "provider_slug": "huggingface",
            "provider_name": "Hugging Face",
            "status": "healthy",
            "processed_count": 0,
            "raw_count": 3,
            "total_metric_value": 0.0,
            "avg_metric_value": 0.0,
            "last_refresh_at": now,
        },
        {
            "provider_slug": "stackexchange",
            "provider_name": "Stack Exchange",
            "status": "healthy",
            "processed_count": 5,
            "raw_count": 5,
            "total_metric_value": 250.0,
            "avg_metric_value": 50.0,
            "last_refresh_at": now,
        },
    ]

    repo = PostgresRepository(_mock_pool_for_cursor(cursor))
    stats = repo.get_provider_stats(organisation_id="11111111-1111-1111-1111-111111111111")

    sql_executed, params_executed = cursor.execute.call_args.args
    assert "FROM public.raw_data rd" in sql_executed
    assert "FROM public.processed_data pd" in sql_executed
    assert "raw_agg" in sql_executed
    assert len(params_executed) == 16

    by_slug = {item.provider_slug: item for item in stats}
    # Raw count > processed count (including raw-only rows when processed_count == 0)
    assert by_slug["github"].raw_count == 12
    assert by_slug["github"].processed_count == 8
    assert by_slug["huggingface"].raw_count == 3
    assert by_slug["huggingface"].processed_count == 0
    # Equal raw and processed counts
    assert by_slug["stackexchange"].raw_count == 5
    assert by_slug["stackexchange"].processed_count == 5

    # Verify API route preserves exact ProviderStatOut response schema
    from app.auth.dependencies import get_current_user

    test_app = create_app()
    test_app.dependency_overrides[get_settings] = _isolated_demo_settings
    test_app.dependency_overrides[get_repo_dep] = lambda: repo
    test_app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="90000000-0000-0000-0000-000000000001",
        email="admin@example.com",
        full_name="Admin",
        role=Role.ADMIN,
        organisation_id="11111111-1111-1111-1111-111111111111",
        team_id=None,
    )
    client = TestClient(test_app)
    resp = client.get("/api/dashboard/provider-stats")
    assert resp.status_code == 200
    payload = {row["provider_slug"]: row for row in resp.json()}
    assert set(payload["github"].keys()) == {
        "provider_slug",
        "provider_name",
        "status",
        "processed_count",
        "raw_count",
        "total_metric_value",
        "avg_metric_value",
        "last_refresh_at",
    }
    assert payload["github"]["raw_count"] == 12
    assert payload["github"]["processed_count"] == 8
    assert payload["huggingface"]["raw_count"] == 3
    assert payload["huggingface"]["processed_count"] == 0
    assert payload["stackexchange"]["raw_count"] == 5
    assert payload["stackexchange"]["processed_count"] == 5


def test_postgres_provider_stats_enforces_org_and_team_scoping():
    org_1 = "11111111-1111-1111-1111-111111111111"
    org_2 = "22222222-2222-2222-2222-222222222222"
    team_a = "aaaa1111-1111-1111-1111-111111111111"
    team_b = "aaaa2222-2222-2222-2222-222222222222"
    team_c = "bbbb1111-1111-1111-1111-111111111111"
    now = datetime.now(timezone.utc)

    raw_rows = [
        {"provider": "github", "org": org_1, "team": team_a, "ts": now},
        {"provider": "github", "org": org_1, "team": team_a, "ts": now},
        {"provider": "github", "org": org_1, "team": team_a, "ts": now},
        {"provider": "github", "org": org_1, "team": None, "ts": now},
        {"provider": "github", "org": org_1, "team": team_b, "ts": now},
        {"provider": "github", "org": org_2, "team": team_c, "ts": now},
        {"provider": "huggingface", "org": org_1, "team": team_a, "ts": now},
        {"provider": "huggingface", "org": org_2, "team": team_c, "ts": now},
    ]
    processed_rows = [
        {"provider": "github", "org": org_1, "team": team_a, "val": 10.0, "ts": now},
        {"provider": "github", "org": org_1, "team": None, "val": 20.0, "ts": now},
        {"provider": "github", "org": org_1, "team": team_b, "val": 50.0, "ts": now},
        {"provider": "github", "org": org_2, "team": team_c, "val": 99.0, "ts": now},
        {"provider": "huggingface", "org": org_1, "team": team_a, "val": 30.0, "ts": now},
    ]

    class ScopedCursor:
        def __init__(self) -> None:
            self.calls: list[tuple[str, tuple]] = []
            self._rows: list[dict] = []

        def execute(self, sql: str, params: tuple = ()) -> None:
            self.calls.append((sql, params))
            assert "FROM public.processed_data pd" in sql
            assert "FROM public.raw_data rd" in sql
            assert "rd.organisation_id = %s::uuid" in sql
            assert "rd.team_id = %s::uuid OR rd.team_id IS NULL" in sql
            assert len(params) == 16

            p_org, p_org_dup, p_team, p_team_dup, p_from, p_from_dup, p_to, p_to_dup = params[:8]
            r_org, r_org_dup, r_team, r_team_dup, r_from, r_from_dup, r_to, r_to_dup = params[8:]
            assert (p_org, p_org_dup, p_team, p_team_dup, p_from, p_from_dup, p_to, p_to_dup) == (
                r_org, r_org_dup, r_team, r_team_dup, r_from, r_from_dup, r_to, r_to_dup
            )

            def _matches(row: dict, org_f, team_f) -> bool:
                if org_f is not None and row["org"] != org_f:
                    return False
                if team_f is not None and row["team"] not in (team_f, None):
                    return False
                return True

            self._rows = []
            for slug, name in [("github", "GitHub"), ("huggingface", "Hugging Face")]:
                p_items = [r for r in processed_rows if r["provider"] == slug and _matches(r, p_org, p_team)]
                r_items = [r for r in raw_rows if r["provider"] == slug and _matches(r, r_org, r_team)]
                total = sum(r["val"] for r in p_items)
                self._rows.append(
                    {
                        "provider_slug": slug,
                        "provider_name": name,
                        "status": "healthy",
                        "last_refresh_at": now,
                        "processed_count": len(p_items),
                        "raw_count": len(r_items),
                        "total_metric_value": float(total),
                        "avg_metric_value": float(total / len(p_items)) if p_items else 0.0,
                    }
                )

        def fetchall(self) -> list[dict]:
            return self._rows

    cursor = ScopedCursor()
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = conn
    pool.connection.return_value.__exit__.return_value = False

    repo = PostgresRepository(pool)

    # 1. Team-scoped query (org_1 + team_a): excludes team_b and org_2 in BOTH raw and processed counts
    team_stats = {s.provider_slug: s for s in repo.get_provider_stats(organisation_id=org_1, team_id=team_a)}
    assert team_stats["github"].raw_count == 4       # 3 team_a + 1 org-shared (team=None)
    assert team_stats["github"].processed_count == 2 # 1 team_a + 1 org-shared (team=None)
    assert team_stats["huggingface"].raw_count == 1
    assert team_stats["huggingface"].processed_count == 1

    # 2. Organisation-wide query (org_1, no team filter): includes team_a + team_b, still excludes org_2
    org_stats = {s.provider_slug: s for s in repo.get_provider_stats(organisation_id=org_1, team_id=None)}
    assert org_stats["github"].raw_count == 5        # excludes org_2 row
    assert org_stats["github"].processed_count == 3  # excludes org_2 row

    # 3. API endpoint preserves Member team/org isolation
    from app.auth.dependencies import get_current_user

    test_app = create_app()
    test_app.dependency_overrides[get_settings] = _isolated_demo_settings
    test_app.dependency_overrides[get_repo_dep] = lambda: repo
    test_app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="90000000-0000-0000-0000-000000000003",
        email="member@example.com",
        full_name="Member",
        role=Role.MEMBER,
        organisation_id=org_1,
        team_id=team_a,
    )
    client = TestClient(test_app)

    allowed = client.get("/api/dashboard/provider-stats")
    assert allowed.status_code == 200
    allowed_by_slug = {row["provider_slug"]: row for row in allowed.json()}
    assert allowed_by_slug["github"]["raw_count"] == 4
    assert allowed_by_slug["github"]["processed_count"] == 2

    assert client.get("/api/dashboard/provider-stats", params={"team_id": team_b}).status_code == 403
    assert client.get("/api/dashboard/provider-stats", params={"organisation_id": org_2}).status_code == 403
