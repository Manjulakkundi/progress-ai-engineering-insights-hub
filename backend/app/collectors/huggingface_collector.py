import logging
from typing import Optional
import requests

from app.collectors.base import BaseCollector, CollectedRecord, CollectorError

logger = logging.getLogger(__name__)


class HuggingFaceCollector(BaseCollector):
    """Collects public AI model metadata from the Hugging Face Hub API."""

    provider_slug = "huggingface"
    base_url = "https://huggingface.co/api"

    def __init__(
        self,
        token: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout_seconds: int = 10,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self.headers = {"User-Agent": "ai-engineering-insights-hub/0.1"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def collect(self, targets: list[str]) -> list[CollectedRecord]:
        """Fetch metadata for Hugging Face model IDs (e.g. `BAAI/bge-large-en-v1.5`)."""
        records: list[CollectedRecord] = []
        for model_id in targets:
            endpoint = f"/models/{model_id}"
            url = f"{self.base_url}{endpoint}"
            try:
                response = self.session.get(url, headers=self.headers, timeout=self.timeout_seconds)
            except requests.RequestException as exc:
                logger.error("Hugging Face request failed", extra={"ctx": {"model_id": model_id, "error": str(exc)}})
                raise CollectorError(self.provider_slug, f"Network error for {model_id}: {exc}") from exc

            if response.status_code >= 400:
                raise CollectorError(
                    self.provider_slug,
                    f"HTTP {response.status_code} fetching {model_id}",
                    status_code=response.status_code,
                )

            payload = response.json()
            records.append(
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint=f"/api{endpoint}",
                    external_entity_id=model_id,
                    http_status=response.status_code,
                    payload=payload,
                )
            )
        return records
