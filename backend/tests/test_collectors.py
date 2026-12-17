from unittest.mock import MagicMock
import pytest

from app.collectors.base import CollectorError
from app.collectors.github_collector import GitHubCollector
from app.collectors.huggingface_collector import HuggingFaceCollector
from app.collectors.stackexchange_collector import StackExchangeCollector


def _mock_response(status_code: int, json_body: dict, headers: dict | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_body
    resp.headers = headers or {}
    return resp


def test_github_collector_returns_hashed_record():
    session = MagicMock()
    session.get.return_value = _mock_response(
        200,
        {"full_name": "fastapi/fastapi", "stargazers_count": 82500, "language": "Python"},
    )

    collector = GitHubCollector(session=session)
    records = collector.collect(["fastapi/fastapi"])

    assert len(records) == 1
    assert records[0].provider_slug == "github"
    assert records[0].external_entity_id == "fastapi/fastapi"
    assert len(records[0].payload_hash) == 64


def test_github_collector_raises_on_rate_limit():
    session = MagicMock()
    session.get.return_value = _mock_response(403, {"message": "API rate limit"}, {"X-RateLimit-Remaining": "0"})

    collector = GitHubCollector(session=session)
    with pytest.raises(CollectorError) as exc_info:
        collector.collect(["fastapi/fastapi"])

    assert exc_info.value.status_code == 403


def test_huggingface_collector_extracts_model_payload():
    session = MagicMock()
    session.get.return_value = _mock_response(
        200,
        {"id": "BAAI/bge-large-en-v1.5", "downloads": 4120000, "likes": 1480},
    )

    collector = HuggingFaceCollector(session=session)
    records = collector.collect(["BAAI/bge-large-en-v1.5"])

    assert len(records) == 1
    assert records[0].provider_slug == "huggingface"
    assert records[0].payload["downloads"] == 4120000


def test_stackexchange_collector_handles_http_error():
    session = MagicMock()
    session.get.return_value = _mock_response(502, {"error_message": "bad gateway"})

    collector = StackExchangeCollector(session=session)
    with pytest.raises(CollectorError) as exc_info:
        collector.collect(["fastapi"])

    assert exc_info.value.status_code == 502
