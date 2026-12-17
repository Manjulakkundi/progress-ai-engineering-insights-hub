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
