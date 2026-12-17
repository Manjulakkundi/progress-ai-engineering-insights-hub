from datetime import timezone
import pytest

from app.collectors.base import CollectedRecord
from app.processing.normalizer import (
    NormalizationError,
    normalize_collected_record,
    parse_utc_timestamp,
)


def test_normalize_github_payload_with_utc_timestamp():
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
            "language": None,
            "pushed_at": "2026-12-10T10:15:30Z",
        },
    )

    metric = normalize_collected_record(raw, organisation_id="org-1", team_id="team-1")
    assert metric.metric_category == "repository_activity"
    assert metric.metric_value == 82500.0
    assert metric.dimensions["language"] == "Unknown"
    assert metric.recorded_at.tzinfo == timezone.utc
    assert metric.recorded_at.year == 2026


def test_normalize_huggingface_payload_with_missing_optional_fields():
    raw = CollectedRecord.from_payload(
        provider_slug="huggingface",
        source_endpoint="/api/models/BAAI/bge-large-en-v1.5",
        external_entity_id="BAAI/bge-large-en-v1.5",
        http_status=200,
        payload={"id": "BAAI/bge-large-en-v1.5", "downloads": None, "likes": "bad-int"},
    )

    metric = normalize_collected_record(raw, organisation_id="org-1")
    assert metric.metric_category == "model_adoption"
    assert metric.metric_value == 0.0
    assert metric.dimensions["pipeline_tag"] == "unspecified"
    assert metric.dimensions["likes"] == 0


def test_normalize_stackexchange_question_and_tag_payloads():
    q_raw = CollectedRecord.from_payload(
        provider_slug="stackexchange",
        source_endpoint="/2.3/questions",
        external_entity_id="question:42",
        http_status=200,
        payload={
            "question_id": 42,
            "title": "Streaming FastAPI responses",
            "score": 19,
            "view_count": 500,
            "answer_count": 3,
            "is_answered": True,
            "creation_date": 1734000000,
            "tags": ["fastapi", "python"],
        },
    )
    q_metric = normalize_collected_record(q_raw, organisation_id="org-1")
    assert q_metric.metric_category == "community_qa"
    assert q_metric.metric_name == "question_score"
    assert q_metric.metric_value == 19.0
    assert q_metric.dimensions["view_count"] == 500

    tag_raw = CollectedRecord.from_payload(
        provider_slug="stackexchange",
        source_endpoint="/2.3/tags/fastapi/info",
        external_entity_id="tag:fastapi",
        http_status=200,
        payload={"items": [{"name": "fastapi", "count": 14820}]},
    )
    tag_metric = normalize_collected_record(tag_raw, organisation_id="org-1")
    assert tag_metric.metric_name == "question_count"
    assert tag_metric.metric_value == 14820.0


def test_normalize_rejects_invalid_types_and_negative_values():
    bad_type = CollectedRecord.from_payload(
        provider_slug="github",
        source_endpoint="/repos/a/b",
        external_entity_id="a/b",
        http_status=200,
        payload={"full_name": "a/b", "stargazers_count": "not-a-number"},
    )
    with pytest.raises(NormalizationError):
        normalize_collected_record(bad_type, organisation_id="org-1")

    negative_val = CollectedRecord.from_payload(
        provider_slug="huggingface",
        source_endpoint="/api/models/x/y",
        external_entity_id="x/y",
        http_status=200,
        payload={"id": "x/y", "downloads": -10},
    )
    with pytest.raises(NormalizationError):
        normalize_collected_record(negative_val, organisation_id="org-1")


def test_parse_utc_timestamp_converts_offset_to_utc():
    dt = parse_utc_timestamp("2026-12-17T15:30:00+05:30", fallback=parse_utc_timestamp(1700000000, None))
    assert dt.tzinfo == timezone.utc
    assert dt.hour == 10
    assert dt.minute == 0
