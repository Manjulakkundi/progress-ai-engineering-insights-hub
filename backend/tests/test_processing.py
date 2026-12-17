import pytest

from app.collectors.base import CollectedRecord
from app.processing.normalizer import normalize_collected_record


def test_normalize_github_payload():
    raw = CollectedRecord.from_payload(
        provider_slug="github",
        source_endpoint="/repos/fastapi/fastapi",
        external_entity_id="fastapi/fastapi",
        http_status=200,
        payload={
            "full_name": "fastapi/fastapi",
            "stargazers_count": 82500,
            "open_issues_count": 185,
            "forks_count": 7100,
            "language": "Python",
        },
    )

    metric = normalize_collected_record(raw, organisation_id="org-1", team_id="team-1")
    assert metric.metric_category == "repository_activity"
    assert metric.metric_value == 82500.0
    assert metric.dimensions["language"] == "Python"


def test_normalize_huggingface_payload():
    raw = CollectedRecord.from_payload(
        provider_slug="huggingface",
        source_endpoint="/api/models/BAAI/bge-large-en-v1.5",
        external_entity_id="BAAI/bge-large-en-v1.5",
        http_status=200,
        payload={"id": "BAAI/bge-large-en-v1.5", "downloads": 4120000, "likes": 1480, "pipeline_tag": "feature-extraction"},
    )

    metric = normalize_collected_record(raw, organisation_id="org-1")
    assert metric.metric_category == "model_adoption"
    assert metric.metric_value == 4120000.0
    assert metric.dimensions["pipeline_tag"] == "feature-extraction"


def test_normalize_stackexchange_payload():
    raw = CollectedRecord.from_payload(
        provider_slug="stackexchange",
        source_endpoint="/2.3/tags/fastapi/info",
        external_entity_id="tag:fastapi",
        http_status=200,
        payload={"items": [{"name": "fastapi", "count": 14820}]},
    )

    metric = normalize_collected_record(raw, organisation_id="org-1")
    assert metric.metric_category == "community_qa"
    assert metric.metric_value == 14820.0
    assert metric.entity_key == "tag:fastapi"


def test_normalize_rejects_unknown_provider():
    raw = CollectedRecord.from_payload(
        provider_slug="unknown_source",
        source_endpoint="/x",
        external_entity_id="x",
        http_status=200,
        payload={},
    )
    with pytest.raises(ValueError):
        normalize_collected_record(raw, organisation_id="org-1")
