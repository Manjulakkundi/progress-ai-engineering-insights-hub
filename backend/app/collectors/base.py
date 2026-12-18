from abc import ABC, abstractmethod
from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any, Optional
from pydantic import BaseModel, Field


class CollectedRecord(BaseModel):
    """Immutable raw payload envelope returned by a data provider collector."""

    provider_slug: str
    source_endpoint: str
    external_entity_id: str
    http_status: int
    payload: dict[str, Any]
    payload_hash: str
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_payload(
        cls,
        provider_slug: str,
        source_endpoint: str,
        external_entity_id: str,
        http_status: int,
        payload: dict[str, Any],
    ) -> "CollectedRecord":
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = sha256(canonical.encode("utf-8")).hexdigest()
        return cls(
            provider_slug=provider_slug,
            source_endpoint=source_endpoint,
            external_entity_id=external_entity_id,
            http_status=http_status,
            payload=payload,
            payload_hash=digest,
        )


class CollectorError(Exception):
    """Raised when an external provider fails, times out, or returns invalid data."""

    def __init__(self, provider: str, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.status_code = status_code


class BaseCollector(ABC):
    """Contract for independent, testable external API collectors."""

    provider_slug: str

    @abstractmethod
    def collect(self, targets: Optional[list[str]] = None) -> list[CollectedRecord]:
        """Fetch raw records from the external provider."""

    def collect_with_options(
        self,
        targets: Optional[list[str]] = None,
        options: Optional[dict[str, Any]] = None,
    ) -> list[CollectedRecord]:
        """Optional hook allowing team-specific search/tag options while preserving collect()."""
        return self.collect(targets=targets)
