import logging
from typing import Any, Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class HuggingFaceCollector(BaseCollector):
    """Collects public AI model adoption & task metadata from the Hugging Face Hub API."""

    provider_slug = "huggingface"
    base_url = "https://huggingface.co/api"

    def __init__(
        self,
        token: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
        limit: int = 15,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self.limit = limit
        self.headers = {"User-Agent": "ai-engineering-insights-hub/0.2"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def _get_json(self, endpoint: str, params: Optional[dict[str, Any]] = None) -> tuple[int, Any]:
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            logger.error("Hugging Face network error", extra={"ctx": {"endpoint": endpoint, "error": str(exc)}})
            raise CollectorError(self.provider_slug, f"Network error on {endpoint}: {exc}") from exc

        if response.status_code == 429:
            raise CollectorError(self.provider_slug, "Hugging Face API rate limit exceeded", status_code=429)

        if response.status_code >= 400:
            raise CollectorError(
                self.provider_slug,
                f"HTTP {response.status_code} on {endpoint}",
                status_code=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise CollectorError(self.provider_slug, f"Invalid JSON from {endpoint}") from exc

        return response.status_code, payload

    def collect_with_options(
        self,
        targets: Optional[list[str]] = None,
        options: Optional[dict[str, Any]] = None,
    ) -> list[CollectedRecord]:
        opts = options or {}
        return self.collect(
            targets=targets,
            search=opts.get("search"),
            sort=opts.get("sort"),
        )

    def collect(
        self,
        targets: Optional[list[str]] = None,
        search: Optional[str] = None,
        sort: Optional[str] = None,
    ) -> list[CollectedRecord]:
        """Collect either explicit model IDs or top downloaded public models."""
        records: list[CollectedRecord] = []
        seen_ids: set[str] = set()

        if targets:
            for model_id in targets:
                endpoint = f"/models/{model_id}"
                status_code, payload = self._get_json(endpoint)
                if not isinstance(payload, dict) or not (payload.get("id") or payload.get("modelId")):
                    raise CollectorError(self.provider_slug, f"Malformed model payload for {model_id}")
                resolved_id = str(payload.get("id") or payload.get("modelId"))
                if resolved_id in seen_ids:
                    continue
                seen_ids.add(resolved_id)
                records.append(
                    CollectedRecord.from_payload(
                        provider_slug=self.provider_slug,
                        source_endpoint=f"/api{endpoint}",
                        external_entity_id=resolved_id,
                        http_status=status_code,
                        payload=payload,
                    )
                )
            return records

        endpoint = "/models"
        params: dict[str, Any] = {
            "sort": sort or "downloads",
            "direction": "-1",
            "limit": self.limit,
            "full": "true",
        }
        if search:
            params["search"] = search
        status_code, payload = self._get_json(endpoint, params=params)
        if not isinstance(payload, list):
            raise CollectorError(self.provider_slug, "Expected list response from Hugging Face /models")

        for item in payload:
            if not isinstance(item, dict):
                continue
            resolved_id = str(item.get("id") or item.get("modelId") or "")
            if not resolved_id or resolved_id in seen_ids:
                continue
            seen_ids.add(resolved_id)
            # Strip oversized cardData/siblings arrays to keep raw storage compact
            compact_item = {
                "id": resolved_id,
                "downloads": item.get("downloads", 0),
                "likes": item.get("likes", 0),
                "pipeline_tag": item.get("pipeline_tag"),
                "library_name": item.get("library_name"),
                "tags": item.get("tags", [])[:10] if isinstance(item.get("tags"), list) else [],
                "lastModified": item.get("lastModified"),
                "createdAt": item.get("createdAt"),
            }
            records.append(
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint=f"/api{endpoint}",
                    external_entity_id=resolved_id,
                    http_status=status_code,
                    payload=compact_item,
                )
            )

        logger.info("Hugging Face collection finished", extra={"ctx": {"records": len(records)}})
        return records
