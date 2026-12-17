from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field

from app.collectors.base import CollectedRecord


class ProcessedMetric(BaseModel):
    """Cleaned, typed analytical metric separated from raw external payloads."""

    provider_slug: str
    organisation_id: str
    team_id: Optional[str] = None
    metric_category: str
    metric_name: str
    entity_key: str
    entity_name: str
    metric_value: float
    unit: str
    dimensions: dict[str, Any] = Field(default_factory=dict)
    is_demo_seed: bool = False
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def normalize_collected_record(
    record: CollectedRecord,
    organisation_id: str,
    team_id: Optional[str] = None,
    is_demo_seed: bool = False,
) -> ProcessedMetric:
    """Pure, deterministic transformation from a raw provider envelope to ProcessedMetric.

    Kept free of network and database dependencies so processing rules can be
    unit-tested in isolation.
    """
    payload = record.payload

    if record.provider_slug == "github":
        full_name = str(payload.get("full_name") or record.external_entity_id)
        stars = float(payload.get("stargazers_count", 0))
        return ProcessedMetric(
            provider_slug="github",
            organisation_id=organisation_id,
            team_id=team_id,
            metric_category="repository_activity",
            metric_name="stargazers_count",
            entity_key=full_name,
            entity_name=full_name.split("/")[-1],
            metric_value=stars,
            unit="stars",
            dimensions={
                "language": payload.get("language") or "Unknown",
                "open_issues": int(payload.get("open_issues_count", 0)),
                "forks": int(payload.get("forks_count", 0)),
            },
            is_demo_seed=is_demo_seed,
            recorded_at=record.fetched_at,
        )

    if record.provider_slug == "huggingface":
        model_id = str(payload.get("id") or record.external_entity_id)
        downloads = float(payload.get("downloads", 0))
        return ProcessedMetric(
            provider_slug="huggingface",
            organisation_id=organisation_id,
            team_id=team_id,
            metric_category="model_adoption",
            metric_name="monthly_downloads",
            entity_key=model_id,
            entity_name=model_id.split("/")[-1],
            metric_value=downloads,
            unit="downloads",
            dimensions={
                "pipeline_tag": payload.get("pipeline_tag") or "unspecified",
                "likes": int(payload.get("likes", 0)),
                "library_name": payload.get("library_name") or "unknown",
            },
            is_demo_seed=is_demo_seed,
            recorded_at=record.fetched_at,
        )

    if record.provider_slug == "stackexchange":
        # Stack Exchange /tags/{tag}/info returns {"items": [{"name": ..., "count": ...}]}
        items = payload.get("items")
        if isinstance(items, list) and items:
            item = items[0]
            tag_name = str(item.get("name") or record.external_entity_id.replace("tag:", ""))
            question_count = float(item.get("count", 0))
        else:
            tag_name = str(payload.get("tag") or record.external_entity_id.replace("tag:", ""))
            question_count = float(payload.get("question_count", 0))

        return ProcessedMetric(
            provider_slug="stackexchange",
            organisation_id=organisation_id,
            team_id=team_id,
            metric_category="community_qa",
            metric_name="question_count",
            entity_key=f"tag:{tag_name}",
            entity_name=f"{tag_name} Q&A",
            metric_value=question_count,
            unit="questions",
            dimensions={
                "tag": tag_name,
                "answered_rate": payload.get("answered_rate"),
            },
            is_demo_seed=is_demo_seed,
            recorded_at=record.fetched_at,
        )

    raise ValueError(f"Unsupported provider slug for normalization: {record.provider_slug}")
