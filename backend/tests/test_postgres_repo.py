from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.auth.dependencies import get_repo_dep
from app.main import create_app
from app.storage.database import DatabaseError
from app.storage.postgres_repository import PostgresRepository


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
