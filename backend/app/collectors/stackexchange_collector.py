import logging
from typing import Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class StackExchangeCollector(BaseCollector):
    """Collects public developer Q&A tag metrics from Stack Exchange API v2.3."""

    provider_slug = "stackexchange"
    base_url = "https://api.stackexchange.com/2.3"

    def __init__(
        self,
        api_key: Optional[str] = None,
        site: str = "stackoverflow",
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
    ) -> None:
        self.api_key = api_key
        self.site = site
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds

    def collect(self, targets: list[str]) -> list[CollectedRecord]:
        """Fetch tag summary info for developer tags (e.g. `fastapi`, `langchain`)."""
        records: list[CollectedRecord] = []
        for tag in targets:
            endpoint = f"/tags/{tag}/info"
            url = f"{self.base_url}{endpoint}"
            params = {"site": self.site}
            if self.api_key:
                params["key"] = self.api_key

            try:
                response = self.session.get(url, params=params, timeout=self.timeout_seconds)
            except requests.RequestException as exc:
                logger.error("Stack Exchange request failed", extra={"ctx": {"tag": tag, "error": str(exc)}})
                raise CollectorError(self.provider_slug, f"Network error for {tag}: {exc}") from exc

            if response.status_code >= 400:
                raise CollectorError(
                    self.provider_slug,
                    f"HTTP {response.status_code} fetching tag {tag}",
                    status_code=response.status_code,
                )

            payload = response.json()
            if payload.get("backoff"):
                logger.warning(
                    "Stack Exchange requested backoff",
                    extra={"ctx": {"tag": tag, "backoff_seconds": payload["backoff"]}},
                )

            records.append(
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint=f"/2.3{endpoint}",
                    external_entity_id=f"tag:{tag}",
                    http_status=response.status_code,
                    payload=payload,
                )
            )
        return records
