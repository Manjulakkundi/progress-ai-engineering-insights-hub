from unittest.mock import MagicMock
import pytest
import requests

from app.collectors.base import CollectorError
from app.collectors.github_collector import GitHubCollector
from app.collectors.huggingface_collector import HuggingFaceCollector
from app.collectors.stackexchange_collector import StackExchangeCollector


def _mock_response(status_code: int, json_body: object, headers: dict | None = None) -> MagicMock:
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


def test_github_collector_paginates_and_deduplicates_search():
    session = MagicMock()
    session.get.side_effect = [
        _mock_response(
            200,
            {
                "items": [
                    {"full_name": "org/repo-a", "stargazers_count": 100},
                    {"full_name": "org/repo-b", "stargazers_count": 90},
                ]
            },
        ),
        _mock_response(
            200,
            {
                "items": [
                    {"full_name": "org/repo-b", "stargazers_count": 90},
                    {"full_name": "org/repo-c", "stargazers_count": 80},
                ]
            },
        ),
    ]

    collector = GitHubCollector(session=session, per_page=2, max_pages=2)
    records = collector.collect()

    assert [r.external_entity_id for r in records] == ["org/repo-a", "org/repo-b", "org/repo-c"]


def test_github_collector_raises_on_rate_limit():
    session = MagicMock()
    session.get.return_value = _mock_response(
        403,
        {"message": "API rate limit"},
        {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1735000000"},
    )

    collector = GitHubCollector(session=session)
    with pytest.raises(CollectorError) as exc_info:
        collector.collect(["fastapi/fastapi"])

    assert exc_info.value.status_code == 403


def test_github_collector_handles_network_timeout():
    session = MagicMock()
    session.get.side_effect = requests.Timeout("connect timed out")

    collector = GitHubCollector(session=session)
    with pytest.raises(CollectorError, match="Network error"):
        collector.collect()


def test_huggingface_collector_extracts_model_list():
    session = MagicMock()
    session.get.return_value = _mock_response(
        200,
        [
            {"id": "BAAI/bge-large-en-v1.5", "downloads": 4120000, "likes": 1480, "pipeline_tag": "feature-extraction"},
            {"id": "BAAI/bge-large-en-v1.5", "downloads": 4120000},  # duplicate in response
        ],
    )

    collector = HuggingFaceCollector(session=session, limit=10)
    records = collector.collect()

    assert len(records) == 1
    assert records[0].provider_slug == "huggingface"
    assert records[0].payload["downloads"] == 4120000


def test_huggingface_collector_rejects_malformed_response():
    session = MagicMock()
    session.get.return_value = _mock_response(200, {"unexpected": "object"})

    collector = HuggingFaceCollector(session=session)
    with pytest.raises(CollectorError, match="Expected list"):
        collector.collect()


def test_stackexchange_collector_collects_questions_and_respects_backoff():
    session = MagicMock()
    session.get.return_value = _mock_response(
        200,
        {
            "backoff": 5,
            "has_more": False,
            "items": [
                {
                    "question_id": 99123,
                    "title": "How to build RAG with FastAPI?",
                    "score": 14,
                    "view_count": 1200,
                    "answer_count": 2,
                    "creation_date": 1734400000,
                    "tags": ["python", "fastapi", "rag"],
                }
            ],
        },
    )

    collector = StackExchangeCollector(session=session)
    records = collector.collect()

    assert len(records) == 1
    assert records[0].external_entity_id == "question:99123"


def test_stackexchange_collector_handles_api_error_envelope_and_http_error():
    session = MagicMock()
    session.get.return_value = _mock_response(200, {"error_id": 502, "error_message": "throttle_violation"})

    collector = StackExchangeCollector(session=session)
    with pytest.raises(CollectorError, match="throttle_violation"):
        collector.collect()

    session.get.return_value = _mock_response(502, {"error_message": "bad gateway"})
    with pytest.raises(CollectorError) as exc_info:
        collector.collect(["fastapi"])
    assert exc_info.value.status_code == 502


def test_collectors_apply_team_query_options():
    gh_session = MagicMock()
    gh_session.get.return_value = _mock_response(200, {"items": []})
    GitHubCollector(session=gh_session).collect_with_options(
        options={"search_query": "topic:fastapi"}
    )
    assert gh_session.get.call_args.kwargs["params"]["q"] == "topic:fastapi"

    hf_session = MagicMock()
    hf_session.get.return_value = _mock_response(200, [])
    HuggingFaceCollector(session=hf_session).collect_with_options(
        options={"search": "coder", "sort": "downloads"}
    )
    assert hf_session.get.call_args.kwargs["params"]["search"] == "coder"

    se_session = MagicMock()
    se_session.get.return_value = _mock_response(200, {"items": [], "has_more": False})
    StackExchangeCollector(session=se_session).collect_with_options(
        options={"tagged": "fastapi;postgresql;python"}
    )
    assert se_session.get.call_args.kwargs["params"]["tagged"] == "fastapi;postgresql;python"


def test_github_collector_surfaces_422_validation_detail():
    session = MagicMock()
    session.get.return_value = _mock_response(
        422,
        {
            "message": "Validation Failed",
            "errors": [{"message": "Logical operators only apply to text, not to qualifiers."}],
        },
    )

    collector = GitHubCollector(session=session)
    with pytest.raises(CollectorError) as exc_info:
        collector.collect(search_query="topic:llm OR topic:rag")

    assert exc_info.value.status_code == 422
    assert "Validation Failed" in str(exc_info.value)
    assert "qualifiers" in str(exc_info.value)
