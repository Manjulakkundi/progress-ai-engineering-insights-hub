from fastapi.testclient import TestClient

from app.api.v1.routes_dashboard import get_ingestion_service
from app.collectors.base import BaseCollector, CollectedRecord
from app.main import app, create_app
from app.services.ingestion_service import IngestionService
from app.storage.repository import InMemoryDemoRepository

client = TestClient(app)


def test_health_endpoints():
    for path in ("/health", "/api/health"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["connected"] is True


def test_dashboard_aggregation_and_pagination_endpoints():
    summary = client.get("/api/dashboard/summary", headers={"X-Demo-Persona": "admin"})
    assert summary.status_code == 200
    assert summary.json()["active_providers"] == 3
    assert summary.json()["total_processed_records"] >= 6

    stats = client.get("/api/dashboard/provider-stats", headers={"X-Demo-Persona": "admin"})
    assert stats.status_code == 200
    assert len(stats.json()) == 3

    trends = client.get("/api/dashboard/trends", headers={"X-Demo-Persona": "admin"})
    assert trends.status_code == 200
    assert len(trends.json()) >= 1

    recent = client.get(
        "/api/dashboard/recent-records",
        params={"limit": 3},
        headers={"X-Demo-Persona": "admin"},
    )
    assert recent.status_code == 200
    assert len(recent.json()) == 3

    paged = client.get(
        "/api/records",
        params={"page": 1, "page_size": 2, "search": "FastAPI"},
        headers={"X-Demo-Persona": "admin"},
    )
    assert paged.status_code == 200
    body = paged.json()
    assert body["page"] == 1
    assert body["page_size"] == 2
    assert body["total"] >= 1
    assert all("fastapi" in r["entity_name"].lower() or "fastapi" in r["entity_key"].lower() for r in body["items"])


def test_validation_rejects_invalid_date_range_and_provider():
    bad_dates = client.get(
        "/api/records",
        params={"date_from": "2026-12-20T00:00:00Z", "date_to": "2026-12-01T00:00:00Z"},
        headers={"X-Demo-Persona": "admin"},
    )
    assert bad_dates.status_code == 400

    bad_provider = client.get(
        "/api/records",
        params={"provider": "invalid_provider"},
        headers={"X-Demo-Persona": "admin"},
    )
    assert bad_provider.status_code == 422


def test_admin_ingestion_trigger_endpoint_runs_pipeline():
    class StubCollector(BaseCollector):
        def __init__(self, slug: str, payload: dict, entity_id: str) -> None:
            self.provider_slug = slug
            self._payload = payload
            self._entity_id = entity_id

        def collect(self, targets=None):
            return [
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint="/stub",
                    external_entity_id=self._entity_id,
                    http_status=200,
                    payload=self._payload,
                )
            ]

    test_app = create_app()
    repo = InMemoryDemoRepository()
    from app.auth.dependencies import get_repo_dep

    test_app.dependency_overrides[get_repo_dep] = lambda: repo
    test_app.dependency_overrides[get_ingestion_service] = lambda: IngestionService(
        repo=repo,
        collectors={
            "github": StubCollector("github", {"full_name": "org/live-repo", "stargazers_count": 500}, "org/live-repo"),
            "huggingface": StubCollector("huggingface", {"id": "org/live-model", "downloads": 12000}, "org/live-model"),
            "stackexchange": StubCollector("stackexchange", {"question_id": 777, "title": "Live Q", "score": 5}, "question:777"),
        },
    )

    test_client = TestClient(test_app)
    resp = test_client.post("/api/ingestion/trigger", headers={"X-Demo-Persona": "admin"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["records_collected"] == 3
    assert data["records_processed"] == 3
