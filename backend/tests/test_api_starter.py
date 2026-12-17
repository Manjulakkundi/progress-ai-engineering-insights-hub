from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_overview_endpoint_returns_scoped_kpis_and_providers():
    response = client.get("/api/v1/insights/overview", headers={"X-Demo-Persona": "admin"})
    assert response.status_code == 200
    data = response.json()

    assert "Public API demonstration seed data" in data["data_notice"]
    assert data["kpis"]["active_providers"] == 3
    assert len(data["providers"]) == 3
    assert len(data["metrics"]) >= 6


def test_overview_filters_by_provider():
    response = client.get(
        "/api/v1/insights/overview",
        params={"provider": "huggingface"},
        headers={"X-Demo-Persona": "admin"},
    )
    assert response.status_code == 200
    metrics = response.json()["metrics"]
    assert len(metrics) > 0
    assert all(m["provider_slug"] == "huggingface" for m in metrics)
