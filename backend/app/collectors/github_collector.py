import logging
from typing import Any, Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class GitHubCollector(BaseCollector):
    """Collects public AI/engineering repository activity from the GitHub REST API."""

    provider_slug = "github"
    base_url = "https://api.github.com"

    def __init__(
        self,
        token: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
        per_page: int = 10,
        max_pages: int = 2,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self.per_page = per_page
        self.max_pages = max_pages
        self.headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-engineering-insights-hub/0.2",
        }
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
            logger.error("GitHub network error", extra={"ctx": {"endpoint": endpoint, "error": str(exc)}})
            raise CollectorError(self.provider_slug, f"Network error on {endpoint}: {exc}") from exc

        if response.status_code in (403, 429) and (
            response.headers.get("X-RateLimit-Remaining") == "0" or response.status_code == 429
        ):
            reset_at = response.headers.get("X-RateLimit-Reset", "unknown")
            logger.warning("GitHub rate limit hit", extra={"ctx": {"reset_at": reset_at}})
            raise CollectorError(
                self.provider_slug,
                f"GitHub API rate limit exceeded (reset={reset_at})",
                status_code=response.status_code,
            )

        if response.status_code >= 400:
            error_detail = ""
            try:
                err_body = response.json()
                if isinstance(err_body, dict):
                    first_err = (
                        err_body["errors"][0].get("message", "")
                        if isinstance(err_body.get("errors"), list) and err_body["errors"]
                        else ""
                    )
                    msg = err_body.get("message", "")
                    parts = [p for p in (msg, first_err) if p]
                    if parts:
                        error_detail = f" ({': '.join(parts)})"
            except ValueError:
                pass
            logger.warning(
                "GitHub API HTTP error",
                extra={
                    "ctx": {
                        "endpoint": endpoint,
                        "status_code": response.status_code,
                        "detail": error_detail,
                    }
                },
            )
            raise CollectorError(
                self.provider_slug,
                f"HTTP {response.status_code} on {endpoint}{error_detail}",
                status_code=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise CollectorError(self.provider_slug, f"Invalid JSON from {endpoint}") from exc

        if not isinstance(payload, (dict, list)):
            raise CollectorError(self.provider_slug, f"Unexpected payload type from {endpoint}")

        return response.status_code, payload

    def collect_with_options(
        self,
        targets: Optional[list[str]] = None,
        options: Optional[dict[str, Any]] = None,
    ) -> list[CollectedRecord]:
        query = (options or {}).get("search_query")
        return self.collect(targets=targets, search_query=query)

    def collect(
        self,
        targets: Optional[list[str]] = None,
        search_query: Optional[str] = None,
    ) -> list[CollectedRecord]:
        """Collect either explicit `owner/repo` targets or paginated AI repo search results."""
        records: list[CollectedRecord] = []
        seen_ids: set[str] = set()

        if targets:
            for repo in targets:
                endpoint = f"/repos/{repo}"
                status_code, payload = self._get_json(endpoint)
                if not isinstance(payload, dict) or "full_name" not in payload:
                    raise CollectorError(self.provider_slug, f"Malformed repository payload for {repo}")
                entity_id = str(payload["full_name"])
                if entity_id in seen_ids:
                    continue
                seen_ids.add(entity_id)
                records.append(
                    CollectedRecord.from_payload(
                        provider_slug=self.provider_slug,
                        source_endpoint=endpoint,
                        external_entity_id=entity_id,
                        http_status=status_code,
                        payload=payload,
                    )
                )
            return records

        # Default live search across public AI & Python engineering repositories (paginated)
        active_query = search_query or "topic:llm"
        for page in range(1, self.max_pages + 1):
            endpoint = "/search/repositories"
            status_code, payload = self._get_json(
                endpoint,
                params={
                    "q": active_query,
                    "sort": "stars",
                    "order": "desc",
                    "per_page": self.per_page,
                    "page": page,
                },
            )
            if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
                raise CollectorError(self.provider_slug, "GitHub search response missing 'items' list")

            items = payload["items"]
            if not items:
                break

            for item in items:
                if not isinstance(item, dict) or not item.get("full_name"):
                    continue
                entity_id = str(item["full_name"])
                if entity_id in seen_ids:
                    continue
                seen_ids.add(entity_id)
                records.append(
                    CollectedRecord.from_payload(
                        provider_slug=self.provider_slug,
                        source_endpoint=f"{endpoint}?page={page}",
                        external_entity_id=entity_id,
                        http_status=status_code,
                        payload=item,
                    )
                )

            if len(items) < self.per_page:
                break

        logger.info("GitHub collection finished", extra={"ctx": {"records": len(records)}})
        return records
