from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field

from app.collectors.base import CollectedRecord


class NormalizationError(ValueError):
    """Raised when a raw provider payload cannot be cleaned into a valid metric."""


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


def parse_utc_timestamp(value: Any, fallback: datetime) -> datetime:
    """Normalize ISO-8601 strings or Unix epoch timestamps strictly to UTC."""
    if value is None or value == "":
        return fallback.astimezone(timezone.utc)

    if isinstance(value, (int, float)):
        # Handle seconds vs milliseconds heuristically
        ts = float(value) / 1000.0 if value > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc)

    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = f"{cleaned[:-1]}+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError as exc:
            raise NormalizationError(f"Invalid timestamp format: {value!r}") from exc

    raise NormalizationError(f"Unsupported timestamp type: {type(value).__name__}")


def _coerce_non_negative_float(value: Any, field_name: str) -> float:
    if value is None:
        return 0.0
    if isinstance(value, bool):
        raise NormalizationError(f"Field '{field_name}' cannot be boolean.")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise NormalizationError(f"Field '{field_name}' has non-numeric value: {value!r}") from exc
    if numeric < 0:
        raise NormalizationError(f"Field '{field_name}' cannot be negative: {numeric}")
    return numeric


def _coerce_non_negative_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = int(value)
        return parsed if parsed >= 0 else default
    except (TypeError, ValueError):
        return default


def normalize_collected_record(
    record: CollectedRecord,
    organisation_id: str,
    team_id: Optional[str] = None,
    is_demo_seed: bool = False,
) -> ProcessedMetric:
    """Pure, deterministic transformation from a raw provider envelope to ProcessedMetric."""
    payload = record.payload
    if not isinstance(payload, dict):
        raise NormalizationError("Raw payload must be a JSON object.")

    if record.provider_slug == "github":
        full_name = str(payload.get("full_name") or record.external_entity_id or "").strip()
        if not full_name:
            raise NormalizationError("GitHub payload missing repository name.")
        stars = _coerce_non_negative_float(payload.get("stargazers_count"), "stargazers_count")
        recorded_at = parse_utc_timestamp(
            payload.get("pushed_at") or payload.get("updated_at"),
            fallback=record.fetched_at,
        )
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
                "language": str(payload.get("language") or "Unknown"),
                "open_issues": _coerce_non_negative_int(payload.get("open_issues_count")),
                "forks": _coerce_non_negative_int(payload.get("forks_count")),
                "html_url": payload.get("html_url"),
            },
            is_demo_seed=is_demo_seed,
            recorded_at=recorded_at,
        )

    if record.provider_slug == "huggingface":
        model_id = str(payload.get("id") or payload.get("modelId") or record.external_entity_id or "").strip()
        if not model_id:
            raise NormalizationError("Hugging Face payload missing model identifier.")
        downloads = _coerce_non_negative_float(payload.get("downloads"), "downloads")
        recorded_at = parse_utc_timestamp(
            payload.get("lastModified") or payload.get("createdAt"),
            fallback=record.fetched_at,
        )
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
                "pipeline_tag": str(payload.get("pipeline_tag") or "unspecified"),
                "likes": _coerce_non_negative_int(payload.get("likes")),
                "library_name": str(payload.get("library_name") or "unknown"),
            },
            is_demo_seed=is_demo_seed,
            recorded_at=recorded_at,
        )

    if record.provider_slug == "stackexchange":
        # Format 1: Individual question object from /2.3/questions
        if "question_id" in payload:
            qid = payload["question_id"]
            title = str(payload.get("title") or f"Question #{qid}").strip()
            score = float(payload.get("score", 0)) if not isinstance(payload.get("score"), bool) else 0.0
            recorded_at = parse_utc_timestamp(
                payload.get("creation_date") or payload.get("last_activity_date"),
                fallback=record.fetched_at,
            )
            tags = payload.get("tags") if isinstance(payload.get("tags"), list) else []
            return ProcessedMetric(
                provider_slug="stackexchange",
                organisation_id=organisation_id,
                team_id=team_id,
                metric_category="community_qa",
                metric_name="question_score",
                entity_key=f"question:{qid}",
                entity_name=title[:90],
                metric_value=score,
                unit="score",
                dimensions={
                    "tags": tags[:6],
                    "view_count": _coerce_non_negative_int(payload.get("view_count")),
                    "answer_count": _coerce_non_negative_int(payload.get("answer_count")),
                    "is_answered": bool(payload.get("is_answered", False)),
                    "link": payload.get("link"),
                },
                is_demo_seed=is_demo_seed,
                recorded_at=recorded_at,
            )

        # Format 2: Tag summary envelope from /2.3/tags/{tag}/info
        items = payload.get("items")
        if isinstance(items, list) and items:
            item = items[0]
            tag_name = str(item.get("name") or record.external_entity_id.replace("tag:", ""))
            question_count = _coerce_non_negative_float(item.get("count"), "count")
        elif "tag" in payload or "question_count" in payload:
            tag_name = str(payload.get("tag") or record.external_entity_id.replace("tag:", ""))
            question_count = _coerce_non_negative_float(payload.get("question_count"), "question_count")
        else:
            raise NormalizationError("Stack Exchange payload missing 'question_id', 'items', or 'tag' fields.")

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

    raise NormalizationError(f"Unsupported provider slug for normalization: {record.provider_slug}")
