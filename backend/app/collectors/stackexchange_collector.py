import logging
from typing import Any, Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class StackExchangeCollector(BaseCollector):
    """Collects public AI & developer community Q&A from Stack Exchange API v2.3."""

    provider_slug = "stackexchange"
    base_url = "https://api.stackexchange.com/2.3"

    def __init__(
        self,
        api_key: Optional[str] = None,
        site: str = "stackoverflow",
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
        pagesize: int = 15,
        max_pages: int = 1,
    ) -> None:
        self.api_key = api_key
        self.site = site
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self.pagesize = pagesize
        self.max_pages = max_pages

    def _get_json(self, endpoint: str, params: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        url = f"{self.base_url}{endpoint}"
        merged_params = {"site": self.site, **params}
        if self.api_key:
            merged_params["key"] = self.api_key

        try:
            response = self.session.get(url, params=merged_params, timeout=self.timeout_seconds)
        except requests.RequestException as exc:
            logger.error("Stack Exchange network error", extra={"ctx": {"endpoint": endpoint, "error": str(exc)}})
            raise CollectorError(self.provider_slug, f"Network error on {endpoint}: {exc}") from exc

        if response.status_code in (400, 429, 502, 503):
            raise CollectorError(
                self.provider_slug,
                f"HTTP {response.status_code} on {endpoint}",
                status_code=response.status_code,
            )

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

        if not isinstance(payload, dict):
            raise CollectorError(self.provider_slug, "Expected JSON object from Stack Exchange")

        if payload.get("error_id"):
            raise CollectorError(
                self.provider_slug,
                f"API error {payload.get('error_id')}: {payload.get('error_message', 'unknown')}",
                status_code=400,
            )

        if payload.get("backoff"):
            logger.warning(
                "Stack Exchange requested backoff",
                extra={"ctx": {"backoff_seconds": payload["backoff"]}},
            )

        return response.status_code, payload

    def collect_with_options(
        self,
        targets: Optional[list[str]] = None,
        options: Optional[dict[str, Any]] = None,
    ) -> list[CollectedRecord]:
        tagged = (options or {}).get("tagged")
        return self.collect(targets=targets, tagged=tagged)

    def collect(
        self,
        targets: Optional[list[str]] = None,
        tagged: Optional[str] = None,
    ) -> list[CollectedRecord]:
        """Collect tag summaries when explicit tag targets are passed, or recent AI/dev questions."""
        records: list[CollectedRecord] = []
        seen_ids: set[str] = set()

        if targets:
            for tag in targets:
                endpoint = f"/tags/{tag}/info"
                status_code, payload = self._get_json(endpoint, params={})
                if not isinstance(payload.get("items"), list):
                    raise CollectorError(self.provider_slug, f"Missing 'items' for tag {tag}")
                entity_id = f"tag:{tag}"
                if entity_id in seen_ids:
                    continue
                seen_ids.add(entity_id)
                records.append(
                    CollectedRecord.from_payload(
                        provider_slug=self.provider_slug,
                        source_endpoint=f"/2.3{endpoint}",
                        external_entity_id=entity_id,
                        http_status=status_code,
                        payload=payload,
                    )
                )
            return records

        for page in range(1, self.max_pages + 1):
            endpoint = "/questions"
            status_code, payload = self._get_json(
                endpoint,
                params={
                    "order": "desc",
                    "sort": "activity",
                    "tagged": tagged or "python;fastapi;langchain",
                    "pagesize": self.pagesize,
                    "page": page,
                },
            )
            items = payload.get("items")
            if not isinstance(items, list):
                raise CollectorError(self.provider_slug, "Stack Exchange /questions response missing 'items' list")

            for q in items:
                if not isinstance(q, dict) or not q.get("question_id"):
                    continue
                qid = f"question:{q['question_id']}"
                if qid in seen_ids:
                    continue
                seen_ids.add(qid)
                records.append(
                    CollectedRecord.from_payload(
                        provider_slug=self.provider_slug,
                        source_endpoint=f"/2.3{endpoint}?page={page}",
                        external_entity_id=qid,
                        http_status=status_code,
                        payload=q,
                    )
                )

            if not payload.get("has_more"):
                break

        logger.info("Stack Exchange collection finished", extra={"ctx": {"records": len(records)}})
        return records
