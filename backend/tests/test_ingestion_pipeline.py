from app.collectors.base import BaseCollector, CollectedRecord, CollectorError
from app.services.ingestion_service import IngestionService
from app.storage.repository import InMemoryDemoRepository


class StaticCollector(BaseCollector):
    def __init__(self, slug: str, records: list[CollectedRecord]) -> None:
        self.provider_slug = slug
        self._records = records

    def collect(self, targets=None):
        return list(self._records)


class FailingCollector(BaseCollector):
    def __init__(self, slug: str, message: str) -> None:
        self.provider_slug = slug
        self._message = message

    def collect(self, targets=None):
        raise CollectorError(self.provider_slug, self._message, status_code=503)


def test_ingestion_completes_all_three_providers_and_deduplicates_retries():
    repo = InMemoryDemoRepository()
    initial_count = len(repo.list_processed_metrics())

    gh_rec = CollectedRecord.from_payload("github", "/search", "org/a", 200, {"full_name": "org/a", "stargazers_count": 250})
    hf_rec = CollectedRecord.from_payload("huggingface", "/models", "org/m", 200, {"id": "org/m", "downloads": 9000})
    se_rec = CollectedRecord.from_payload("stackexchange", "/questions", "question:1", 200, {"question_id": 1, "title": "Q1", "score": 8})

    service = IngestionService(
        repo=repo,
        collectors={
            "github": StaticCollector("github", [gh_rec]),
            "huggingface": StaticCollector("huggingface", [hf_rec]),
            "stackexchange": StaticCollector("stackexchange", [se_rec]),
        },
    )

    first_run = service.run_ingestion(organisation_id="11111111-1111-1111-1111-111111111111")
    assert first_run.status == "completed"
    assert first_run.records_collected == 3
    assert first_run.records_processed == 3
    assert len(repo.list_processed_metrics()) == initial_count + 3

    # Retry with exact same payloads -> raw_data & processed_data dedup must prevent duplicates
    second_run = service.run_ingestion(organisation_id="11111111-1111-1111-1111-111111111111")
    assert second_run.status == "completed"
    assert second_run.records_processed == 0
    assert len(repo.list_processed_metrics()) == initial_count + 3


def test_provider_failure_does_not_block_other_providers():
    repo = InMemoryDemoRepository()
    hf_rec = CollectedRecord.from_payload("huggingface", "/models", "org/m2", 200, {"id": "org/m2", "downloads": 1500})
    se_rec = CollectedRecord.from_payload("stackexchange", "/questions", "question:2", 200, {"question_id": 2, "title": "Q2", "score": 4})

    service = IngestionService(
        repo=repo,
        collectors={
            "github": FailingCollector("github", "GitHub unavailable"),
            "huggingface": StaticCollector("huggingface", [hf_rec]),
            "stackexchange": StaticCollector("stackexchange", [se_rec]),
        },
    )

    run = service.run_ingestion(organisation_id="11111111-1111-1111-1111-111111111111")
    assert run.status == "partial"
    assert run.records_collected == 2
    assert run.records_processed == 2
    assert run.provider_results["github"]["status"] == "failed"
    assert run.provider_results["huggingface"]["status"] == "completed"
    assert run.provider_results["stackexchange"]["status"] == "completed"

    statuses = {p.slug: p.status for p in repo.list_provider_statuses()}
    assert statuses["github"] == "error"
    assert statuses["huggingface"] == "healthy"


def test_partial_normalization_failure_retains_raw_data_with_error():
    repo = InMemoryDemoRepository()
    good_gh = CollectedRecord.from_payload("github", "/search", "org/good", 200, {"full_name": "org/good", "stargazers_count": 300})
    bad_gh = CollectedRecord.from_payload("github", "/search", "org/bad", 200, {"full_name": "org/bad", "stargazers_count": "NaN-bad"})

    service = IngestionService(
        repo=repo,
        collectors={"github": StaticCollector("github", [good_gh, bad_gh])},
    )

    run = service.run_ingestion(
        organisation_id="11111111-1111-1111-1111-111111111111",
        provider_filter="github",
    )
    assert run.status == "partial"
    assert run.records_collected == 2
    assert run.records_processed == 1
    assert run.provider_results["github"]["normalization_errors"] == 1

    # Verify raw_data retained both records and recorded the error on the failed one
    failed_raw = [r for r in repo._raw_records.values() if r["processing_status"] == "failed"]
    assert len(failed_raw) == 1
    assert "non-numeric" in failed_raw[0]["processing_error"]


def test_team_scoped_ingestion_uses_team_queries_and_preserves_isolation():
    from app.collectors.base import BaseCollector, CollectedRecord

    repo = InMemoryDemoRepository()
    observed_options: dict[str, dict | None] = {}

    class OptionTrackingCollector(BaseCollector):
        def __init__(self, slug: str) -> None:
            self.provider_slug = slug

        def collect(self, targets=None):
            return []

        def collect_with_options(self, targets=None, options=None):
            observed_options[self.provider_slug] = options
            payloads = {
                "github": {"full_name": "tiangolo/fastapi-dev-platform", "stargazers_count": 75000},
                "huggingface": {"id": "Qwen/Qwen2.5-Coder-32B", "downloads": 950000},
                "stackexchange": {"question_id": 88801, "title": "PostgreSQL + FastAPI pool", "score": 11},
            }
            return [
                CollectedRecord.from_payload(
                    provider_slug=self.provider_slug,
                    source_endpoint="/team-test",
                    external_entity_id=f"{self.provider_slug}:dev-platform-item",
                    http_status=200,
                    payload=payloads[self.provider_slug],
                )
            ]

    service = IngestionService(
        repo=repo,
        collectors={
            "github": OptionTrackingCollector("github"),
            "huggingface": OptionTrackingCollector("huggingface"),
            "stackexchange": OptionTrackingCollector("stackexchange"),
        },
    )

    org_id = "11111111-1111-1111-1111-111111111111"
    dev_platform_id = "aaaa2222-2222-2222-2222-222222222222"
    applied_ml_id = "aaaa1111-1111-1111-1111-111111111111"

    run = service.run_ingestion(
        organisation_id=org_id,
        triggered_by="90000000-0000-0000-0000-000000000001",
        team_id=dev_platform_id,
        trigger_type="manual",
    )

    assert run.status == "completed"
    assert run.organisation_id == org_id
    assert run.team_id == dev_platform_id
    assert run.records_collected == 3
    assert run.records_processed == 3

    # Verify Developer Platform query profile uses valid GitHub qualifier (no OR between topic: qualifiers)
    gh_query = observed_options["github"]["search_query"]
    assert gh_query == "topic:fastapi"
    assert " OR " not in gh_query
    assert observed_options["huggingface"]["search"] == "coder"
    assert "postgresql" in observed_options["stackexchange"]["tagged"]

    # Verify raw_data and processed_data both carry Developer Platform team_id
    dev_raw = [r for r in repo._raw_records.values() if r["team_id"] == dev_platform_id]
    assert len(dev_raw) == 3

    dev_metrics = repo.list_processed_metrics(organisation_id=org_id, team_id=dev_platform_id)
    assert any(m.entity_key == "tiangolo/fastapi-dev-platform" and m.team_id == dev_platform_id for m in dev_metrics)

    # Verify isolation: Applied ML & LLMs query must NOT see Developer Platform records
    ml_metrics = repo.list_processed_metrics(organisation_id=org_id, team_id=applied_ml_id)
    assert all(m.team_id != dev_platform_id for m in ml_metrics)

    # Re-running same team ingestion is idempotent (0 duplicate processed rows inserted)
    retry_run = service.run_ingestion(
        organisation_id=org_id,
        triggered_by="90000000-0000-0000-0000-000000000001",
        team_id=dev_platform_id,
        trigger_type="manual",
    )
    assert retry_run.status == "completed"
    assert retry_run.records_processed == 0
