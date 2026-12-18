from datetime import datetime, timezone
import logging
from typing import Optional
import uuid

from app.collectors.base import BaseCollector, CollectorError
from app.collectors.github_collector import GitHubCollector
from app.collectors.huggingface_collector import HuggingFaceCollector
from app.collectors.stackexchange_collector import StackExchangeCollector
from app.core.config import Settings
from app.processing.normalizer import NormalizationError, normalize_collected_record
from app.storage.repository import DataRepository, IngestionRunRecord

logger = logging.getLogger(__name__)

# Team-specific public API query profiles so each team ingests distinct,
# domain-relevant public ecosystem records rather than identical duplicates.
# Note: GitHub /search/repositories returns HTTP 422 when qualifiers (topic:)
# are joined with logical OR/AND without plain text terms.
TEAM_PROVIDER_OPTIONS: dict[str, dict[str, dict[str, str]]] = {
    "applied-ml": {
        "github": {"search_query": "topic:llm"},
        "huggingface": {"sort": "downloads"},
        "stackexchange": {"tagged": "langchain;llm;pytorch"},
    },
    "dev-platform": {
        "github": {"search_query": "topic:fastapi"},
        "huggingface": {"search": "coder", "sort": "downloads"},
        "stackexchange": {"tagged": "fastapi;postgresql;python"},
    },
}


class IngestionService:
    """Orchestrates multi-provider ingestion with fault isolation and idempotent persistence."""

    def __init__(
        self,
        repo: DataRepository,
        collectors: Optional[dict[str, BaseCollector]] = None,
    ) -> None:
        self.repo = repo
        self.collectors = collectors or {}

    @classmethod
    def from_settings(cls, repo: DataRepository, settings: Settings) -> "IngestionService":
        collectors: dict[str, BaseCollector] = {
            "github": GitHubCollector(token=settings.github_token or None),
            "huggingface": HuggingFaceCollector(token=settings.huggingface_token or None),
            "stackexchange": StackExchangeCollector(api_key=settings.stackexchange_key or None),
        }
        return cls(repo=repo, collectors=collectors)

    def run_ingestion(
        self,
        organisation_id: str,
        triggered_by: Optional[str] = None,
        team_id: Optional[str] = None,
        trigger_type: str = "manual",
        provider_filter: Optional[str] = None,
    ) -> IngestionRunRecord:
        """Execute collection -> raw save -> normalization -> processed save independently per provider."""
        selected_slugs = [provider_filter] if provider_filter else list(self.collectors.keys())
        batch_id = str(uuid.uuid4())

        team_slug: Optional[str] = None
        if team_id:
            matching_teams = self.repo.list_teams(organisation_id=organisation_id, team_id=team_id)
            if matching_teams:
                team_slug = matching_teams[0].slug

        team_options_map = TEAM_PROVIDER_OPTIONS.get(team_slug or "", {})

        run = self.repo.create_ingestion_run(
            organisation_id=organisation_id,
            trigger_type=trigger_type,
            triggered_by=triggered_by,
            team_id=team_id,
            provider_slug=provider_filter,
            batch_id=batch_id,
        )

        total_collected = 0
        total_processed = 0
        provider_results: dict[str, dict[str, object]] = {}
        failures: list[str] = []

        for slug in selected_slugs:
            collector = self.collectors.get(slug)
            if not collector:
                msg = f"No collector registered for '{slug}'"
                failures.append(msg)
                provider_results[slug] = {"status": "failed", "error": msg, "collected": 0, "processed": 0}
                continue

            prov_collected = 0
            prov_processed = 0
            prov_norm_errors = 0
            now = datetime.now(timezone.utc)

            try:
                provider_options = team_options_map.get(slug)
                raw_records = collector.collect_with_options(options=provider_options)
                prov_collected = len(raw_records)
                total_collected += prov_collected

                for raw_record in raw_records:
                    saved_raw = self.repo.save_raw_record(
                        ingestion_run_id=run.id,
                        organisation_id=organisation_id,
                        record=raw_record,
                        team_id=team_id,
                        is_demo_seed=False,
                    )
                    try:
                        metric = normalize_collected_record(
                            raw_record,
                            organisation_id=organisation_id,
                            team_id=team_id,
                            is_demo_seed=False,
                        )
                        inserted_count = self.repo.save_processed_metrics(saved_raw.raw_data_id, [metric])
                        prov_processed += inserted_count
                        total_processed += inserted_count
                        self.repo.mark_raw_processing_status(saved_raw.raw_data_id, "processed")
                    except NormalizationError as norm_exc:
                        prov_norm_errors += 1
                        logger.warning(
                            "Normalization failed; raw record retained",
                            extra={
                                "ctx": {
                                    "provider": slug,
                                    "raw_data_id": saved_raw.raw_data_id,
                                    "error": str(norm_exc),
                                }
                            },
                        )
                        self.repo.mark_raw_processing_status(
                            saved_raw.raw_data_id,
                            "failed",
                            processing_error=str(norm_exc),
                        )

                prov_status = "degraded" if prov_norm_errors > 0 else "healthy"
                self.repo.update_provider_status(slug, prov_status, last_refresh_at=now)
                provider_results[slug] = {
                    "status": "partial" if prov_norm_errors > 0 else "completed",
                    "collected": prov_collected,
                    "processed": prov_processed,
                    "normalization_errors": prov_norm_errors,
                }
            except CollectorError as col_exc:
                logger.error(
                    "Provider collection failed; continuing remaining providers",
                    extra={"ctx": {"provider": slug, "error": str(col_exc)}},
                )
                failures.append(str(col_exc))
                self.repo.update_provider_status(slug, "error")
                provider_results[slug] = {
                    "status": "failed",
                    "collected": 0,
                    "processed": 0,
                    "error": str(col_exc),
                }
            except Exception as exc:
                logger.exception(
                    "Unexpected ingestion error for provider",
                    extra={"ctx": {"provider": slug}},
                )
                failures.append(f"[{slug}] Unexpected error: {exc}")
                self.repo.update_provider_status(slug, "error")
                provider_results[slug] = {
                    "status": "failed",
                    "collected": 0,
                    "processed": 0,
                    "error": str(exc),
                }

        if len(failures) == len(selected_slugs) and selected_slugs:
            final_status = "failed"
        elif failures or any(res.get("normalization_errors", 0) for res in provider_results.values()):
            final_status = "partial"
        else:
            final_status = "completed"

        updated_run = self.repo.update_ingestion_run(
            run_id=run.id,
            status=final_status,
            records_collected=total_collected,
            records_processed=total_processed,
            error_message="; ".join(failures) if failures else None,
            provider_results=provider_results,
        )
        logger.info(
            "Ingestion run finished",
            extra={
                "ctx": {
                    "run_id": updated_run.id,
                    "status": final_status,
                    "collected": total_collected,
                    "processed": total_processed,
                }
            },
        )
        return updated_run
