import logging
from typing import Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class GitHubCollector(BaseCollector):
    """Collects public repository activity from the GitHub REST API."""

    provider_slug = "github"
    base_url = "https://api.github.com"

    def __init__(
        self,
        token: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self.headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-engineering-insights-hub/0.1",
        }
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def collect(self, targets: list[str]) -> list[CollectedRecord]:
        """Fetch metadata for `owner/repo` targets."""
        records: list[CollectedRecord] = []
        for repo in targets:
            endpoint = f"/repos/{repo}"
            url = f"{self.base_url}{endpoint}"
            try:
                response = self.session.get(url, headers=self.headers, timeout=self.timeout_seconds)
            except requests.RequestException as exc:
                logger.error("GitHub request failed", extra={"ctx": {"repo": repo, "error": str(exc)}})
                raise CollectorError(self.provider_slug, f"Network error for {repo}: {exc}") from exc

            if response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
                raise CollectorError(self.provider_slug, "GitHub API rate limit exceeded", status_code=403)

            if response.status_code >= 400:
                raise CollectorError(
                    self.provider_slug,
                    f"HTTP {response.status_code} fetching {repo}",
                    status_code=response.status_code,
                )

            payload = response.json()
            records.append(
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint=endpoint,
                    external_entity_id=repo,
                    http_status=response.status_code,
                    payload=payload,
                )
            )
        return records
