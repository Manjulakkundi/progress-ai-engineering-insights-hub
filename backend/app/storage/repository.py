from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Optional
import uuid

from pydantic import BaseModel, Field

from app.auth.models import AuthenticatedUser, Role
from app.collectors.base import CollectedRecord
from app.core.config import Settings, get_settings
from app.processing.normalizer import ProcessedMetric


class OrganisationRecord(BaseModel):
    id: str
    name: str
    slug: str


class TeamRecord(BaseModel):
    id: str
    organisation_id: str
    name: str
    slug: str
    focus_area: str


class ProviderStatusRecord(BaseModel):
    slug: str
    display_name: str
    status: str
    last_refresh_at: Optional[datetime] = None
    records_tracked: int = 0
    description: str = ""


class IngestionRunRecord(BaseModel):
    id: str
    batch_id: Optional[str] = None
    provider_slug: Optional[str] = None
    organisation_id: str
    team_id: Optional[str] = None
    triggered_by: Optional[str] = None
    trigger_type: str
    status: str
    records_collected: int = 0
    records_processed: int = 0
    error_message: Optional[str] = None
    provider_results: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: Optional[datetime] = None


class SavedRawResult(BaseModel):
    raw_data_id: str
    inserted: bool


class DashboardSummaryRecord(BaseModel):
    repositories_collected: int = 0
    models_collected: int = 0
    questions_collected: int = 0
    total_processed_records: int = 0
    total_raw_records: int = 0
    active_providers: int = 0
    last_refresh_at: Optional[datetime] = None
    contains_demo_seed: bool = False


class ProviderStatRecord(BaseModel):
    provider_slug: str
    provider_name: str
    status: str
    processed_count: int = 0
    raw_count: int = 0
    total_metric_value: float = 0.0
    avg_metric_value: float = 0.0
    last_refresh_at: Optional[datetime] = None


class TrendBucketRecord(BaseModel):
    bucket_date: str
    provider_slug: str
    record_count: int
    total_value: float


class PaginatedRecordsResult(BaseModel):
    items: list[ProcessedMetric]
    total: int
    page: int
    page_size: int
    total_pages: int


class DataRepository(ABC):
    """Storage abstraction separating PostgreSQL/Supabase access from API and processing."""

    @abstractmethod
    def check_health(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> Optional[AuthenticatedUser]:
        ...

    @abstractmethod
    def get_demo_user_by_role(self, role_name: str) -> Optional[AuthenticatedUser]:
        ...

    @abstractmethod
    def list_organisations(self, organisation_id: Optional[str] = None) -> list[OrganisationRecord]:
        ...

    @abstractmethod
    def list_teams(self, organisation_id: Optional[str] = None, team_id: Optional[str] = None) -> list[TeamRecord]:
        ...

    @abstractmethod
    def list_provider_statuses(self) -> list[ProviderStatusRecord]:
        ...

    @abstractmethod
    def update_provider_status(
        self,
        provider_slug: str,
        status: str,
        last_refresh_at: Optional[datetime] = None,
    ) -> None:
        ...

    @abstractmethod
    def create_ingestion_run(
        self,
        organisation_id: str,
        trigger_type: str,
        triggered_by: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        batch_id: Optional[str] = None,
    ) -> IngestionRunRecord:
        ...

    @abstractmethod
    def update_ingestion_run(
        self,
        run_id: str,
        status: str,
        records_collected: int,
        records_processed: int,
        error_message: Optional[str] = None,
        provider_results: Optional[dict[str, Any]] = None,
    ) -> IngestionRunRecord:
        ...

    @abstractmethod
    def list_ingestion_runs(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        limit: int = 20,
    ) -> list[IngestionRunRecord]:
        ...

    @abstractmethod
    def save_raw_record(
        self,
        ingestion_run_id: str,
        organisation_id: str,
        record: CollectedRecord,
        team_id: Optional[str] = None,
        is_demo_seed: bool = False,
    ) -> SavedRawResult:
        ...

    @abstractmethod
    def mark_raw_processing_status(
        self,
        raw_data_id: str,
        processing_status: str,
        processing_error: Optional[str] = None,
    ) -> None:
        ...

    @abstractmethod
    def save_processed_metrics(
        self,
        raw_data_id: str,
        metrics: list[ProcessedMetric],
    ) -> int:
        ...

    @abstractmethod
    def get_dashboard_summary(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> DashboardSummaryRecord:
        ...

    @abstractmethod
    def get_provider_stats(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[ProviderStatRecord]:
        ...

    @abstractmethod
    def get_activity_trends(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[TrendBucketRecord]:
        ...

    @abstractmethod
    def list_records_paginated(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedRecordsResult:
        ...

    @abstractmethod
    def list_processed_metrics(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
    ) -> list[ProcessedMetric]:
        ...

    @abstractmethod
    def get_raw_sample_count(self) -> int:
        ...


class InMemoryDemoRepository(DataRepository):
    """Development & unit-test repository backed by clearly labelled demo seed data."""

    def __init__(self) -> None:
        now = datetime.now(timezone.utc)

        self._organisations = [
            OrganisationRecord(
                id="11111111-1111-1111-1111-111111111111",
                name="Progress AI Lab (Demo)",
                slug="progress-ai-lab-demo",
            ),
            OrganisationRecord(
                id="22222222-2222-2222-2222-222222222222",
                name="Partner OSS Sandbox (Demo)",
                slug="partner-oss-sandbox-demo",
            ),
        ]

        self._teams = [
            TeamRecord(
                id="aaaa1111-1111-1111-1111-111111111111",
                organisation_id="11111111-1111-1111-1111-111111111111",
                name="Applied ML & LLMs",
                slug="applied-ml",
                focus_area="Open-weight LLMs, RAG frameworks, and model benchmarks",
            ),
            TeamRecord(
                id="aaaa2222-2222-2222-2222-222222222222",
                organisation_id="11111111-1111-1111-1111-111111111111",
                name="Developer Platform",
                slug="dev-platform",
                focus_area="Python APIs, FastAPI tooling, and developer Q&A trends",
            ),
            TeamRecord(
                id="bbbb1111-1111-1111-1111-111111111111",
                organisation_id="22222222-2222-2222-2222-222222222222",
                name="Ecosystem Research",
                slug="ecosystem-research",
                focus_area="Cross-org tenant isolation benchmark team",
            ),
        ]

        self._users = {
            "90000000-0000-0000-0000-000000000001": AuthenticatedUser(
                user_id="90000000-0000-0000-0000-000000000001",
                email="demo-admin@example.com",
                full_name="Alex Admin (Demo)",
                role=Role.ADMIN,
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id=None,
                auth_source="demo_seed",
            ),
            "90000000-0000-0000-0000-000000000002": AuthenticatedUser(
                user_id="90000000-0000-0000-0000-000000000002",
                email="demo-manager@example.com",
                full_name="Morgan Manager (Demo)",
                role=Role.MANAGER,
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa1111-1111-1111-1111-111111111111",
                auth_source="demo_seed",
            ),
            "90000000-0000-0000-0000-000000000003": AuthenticatedUser(
                user_id="90000000-0000-0000-0000-000000000003",
                email="demo-member@example.com",
                full_name="Sam Member (Demo)",
                role=Role.MEMBER,
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa2222-2222-2222-2222-222222222222",
                auth_source="demo_seed",
            ),
        }

        self._providers = {
            "github": ProviderStatusRecord(
                slug="github",
                display_name="GitHub API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=45),
                records_tracked=3,
                description="Public repository stars, forks, open issues, and activity",
            ),
            "huggingface": ProviderStatusRecord(
                slug="huggingface",
                display_name="Hugging Face API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=50),
                records_tracked=3,
                description="Public AI model downloads, likes, and pipeline tasks",
            ),
            "stackexchange": ProviderStatusRecord(
                slug="stackexchange",
                display_name="Stack Exchange API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=55),
                records_tracked=3,
                description="Public AI & developer Q&A questions, scores, and answers",
            ),
        }

        self._runs: dict[str, IngestionRunRecord] = {
            "f1111111-1111-1111-1111-111111111111": IngestionRunRecord(
                id="f1111111-1111-1111-1111-111111111111",
                provider_slug=None,
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id=None,
                triggered_by="90000000-0000-0000-0000-000000000001",
                trigger_type="seed",
                status="completed",
                records_collected=9,
                records_processed=9,
                provider_results={
                    "github": {"status": "completed", "collected": 3, "processed": 3},
                    "huggingface": {"status": "completed", "collected": 3, "processed": 3},
                    "stackexchange": {"status": "completed", "collected": 3, "processed": 3},
                },
                started_at=now - timedelta(minutes=56),
                completed_at=now - timedelta(minutes=45),
            )
        }

        self._raw_records: dict[str, dict[str, Any]] = {}
        self._raw_dedup_index: dict[tuple[str, str, str, str], str] = {}
        self._processed_dedup_index: set[tuple[str, str, str]] = set()

        self._processed_metrics: list[ProcessedMetric] = [
            ProcessedMetric(
                provider_slug="github",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa1111-1111-1111-1111-111111111111",
                metric_category="repository_activity",
                metric_name="stargazers_count",
                entity_key="langchain-ai/langchain",
                entity_name="LangChain",
                metric_value=102400,
                unit="stars",
                dimensions={"language": "Python", "open_issues": 640, "forks": 16800},
                is_demo_seed=True,
                recorded_at=now - timedelta(days=2),
            ),
            ProcessedMetric(
                provider_slug="github",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa2222-2222-2222-2222-222222222222",
                metric_category="repository_activity",
                metric_name="stargazers_count",
                entity_key="fastapi/fastapi",
                entity_name="FastAPI",
                metric_value=82500,
                unit="stars",
                dimensions={"language": "Python", "open_issues": 185, "forks": 7100},
                is_demo_seed=True,
                recorded_at=now - timedelta(days=1),
            ),
            ProcessedMetric(
                provider_slug="github",
                organisation_id="22222222-2222-2222-2222-222222222222",
                team_id="bbbb1111-1111-1111-1111-111111111111",
                metric_category="repository_activity",
                metric_name="stargazers_count",
                entity_key="vllm-project/vllm",
                entity_name="vLLM",
                metric_value=44300,
                unit="stars",
                dimensions={"language": "Python", "open_issues": 920, "forks": 6500},
                is_demo_seed=True,
                recorded_at=now - timedelta(hours=12),
            ),
            ProcessedMetric(
                provider_slug="huggingface",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa1111-1111-1111-1111-111111111111",
                metric_category="model_adoption",
                metric_name="monthly_downloads",
                entity_key="BAAI/bge-large-en-v1.5",
                entity_name="BGE Large EN v1.5",
                metric_value=4120000,
                unit="downloads",
                dimensions={"pipeline_tag": "feature-extraction", "likes": 1480},
                is_demo_seed=True,
                recorded_at=now - timedelta(days=2),
            ),
            ProcessedMetric(
                provider_slug="huggingface",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa1111-1111-1111-1111-111111111111",
                metric_category="model_adoption",
                metric_name="monthly_downloads",
                entity_key="sentence-transformers/all-MiniLM-L6-v2",
                entity_name="all-MiniLM-L6-v2",
                metric_value=28500000,
                unit="downloads",
                dimensions={"pipeline_tag": "sentence-similarity", "likes": 3120},
                is_demo_seed=True,
                recorded_at=now - timedelta(days=1),
            ),
            ProcessedMetric(
                provider_slug="huggingface",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa2222-2222-2222-2222-222222222222",
                metric_category="model_adoption",
                metric_name="monthly_downloads",
                entity_key="Qwen/Qwen2.5-Coder-7B-Instruct",
                entity_name="Qwen2.5-Coder-7B",
                metric_value=1950000,
                unit="downloads",
                dimensions={"pipeline_tag": "text-generation", "likes": 910},
                is_demo_seed=True,
                recorded_at=now - timedelta(hours=6),
            ),
            ProcessedMetric(
                provider_slug="stackexchange",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa2222-2222-2222-2222-222222222222",
                metric_category="community_qa",
                metric_name="question_count",
                entity_key="tag:fastapi",
                entity_name="FastAPI Q&A",
                metric_value=14820,
                unit="questions",
                dimensions={"tag": "fastapi", "answered_rate": 0.78},
                is_demo_seed=True,
                recorded_at=now - timedelta(days=1),
            ),
            ProcessedMetric(
                provider_slug="stackexchange",
                organisation_id="11111111-1111-1111-1111-111111111111",
                team_id="aaaa1111-1111-1111-1111-111111111111",
                metric_category="community_qa",
                metric_name="question_count",
                entity_key="tag:langchain",
                entity_name="LangChain Q&A",
                metric_value=4690,
                unit="questions",
                dimensions={"tag": "langchain", "answered_rate": 0.64},
                is_demo_seed=True,
                recorded_at=now - timedelta(hours=8),
            ),
            ProcessedMetric(
                provider_slug="stackexchange",
                organisation_id="22222222-2222-2222-2222-222222222222",
                team_id="bbbb1111-1111-1111-1111-111111111111",
                metric_category="community_qa",
                metric_name="question_count",
                entity_key="tag:pytorch",
                entity_name="PyTorch Q&A",
                metric_value=52400,
                unit="questions",
                dimensions={"tag": "pytorch", "answered_rate": 0.71},
                is_demo_seed=True,
                recorded_at=now - timedelta(hours=4),
            ),
        ]

    def check_health(self) -> dict[str, Any]:
        return {"database": "in_memory_demo", "connected": True}

    def get_user_by_id(self, user_id: str) -> Optional[AuthenticatedUser]:
        return self._users.get(user_id)

    def get_demo_user_by_role(self, role_name: str) -> Optional[AuthenticatedUser]:
        for user in self._users.values():
            if user.role.value == role_name:
                return user
        return None

    def list_organisations(self, organisation_id: Optional[str] = None) -> list[OrganisationRecord]:
        if organisation_id:
            return [org for org in self._organisations if org.id == organisation_id]
        return list(self._organisations)

    def list_teams(self, organisation_id: Optional[str] = None, team_id: Optional[str] = None) -> list[TeamRecord]:
        teams = self._teams
        if organisation_id:
            teams = [t for t in teams if t.organisation_id == organisation_id]
        if team_id:
            teams = [t for t in teams if t.id == team_id]
        return list(teams)

    def list_provider_statuses(self) -> list[ProviderStatusRecord]:
        counts = {slug: 0 for slug in self._providers}
        for m in self._processed_metrics:
            if m.provider_slug in counts:
                counts[m.provider_slug] += 1
        out = []
        for slug, prov in self._providers.items():
            out.append(prov.model_copy(update={"records_tracked": counts[slug]}))
        return out

    def update_provider_status(
        self,
        provider_slug: str,
        status: str,
        last_refresh_at: Optional[datetime] = None,
    ) -> None:
        if provider_slug in self._providers:
            prov = self._providers[provider_slug]
            self._providers[provider_slug] = prov.model_copy(
                update={
                    "status": status,
                    "last_refresh_at": last_refresh_at or prov.last_refresh_at,
                }
            )

    def create_ingestion_run(
        self,
        organisation_id: str,
        trigger_type: str,
        triggered_by: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        batch_id: Optional[str] = None,
    ) -> IngestionRunRecord:
        run_id = str(uuid.uuid4())
        run = IngestionRunRecord(
            id=run_id,
            batch_id=batch_id,
            provider_slug=provider_slug,
            organisation_id=organisation_id,
            team_id=team_id,
            triggered_by=triggered_by,
            trigger_type=trigger_type,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self._runs[run_id] = run
        return run

    def update_ingestion_run(
        self,
        run_id: str,
        status: str,
        records_collected: int,
        records_processed: int,
        error_message: Optional[str] = None,
        provider_results: Optional[dict[str, Any]] = None,
    ) -> IngestionRunRecord:
        existing = self._runs[run_id]
        updated = existing.model_copy(
            update={
                "status": status,
                "records_collected": records_collected,
                "records_processed": records_processed,
                "error_message": error_message,
                "provider_results": provider_results or {},
                "completed_at": datetime.now(timezone.utc),
            }
        )
        self._runs[run_id] = updated
        return updated

    def list_ingestion_runs(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        limit: int = 20,
    ) -> list[IngestionRunRecord]:
        runs = list(self._runs.values())
        if organisation_id:
            runs = [r for r in runs if r.organisation_id == organisation_id]
        if team_id:
            runs = [r for r in runs if r.team_id == team_id or r.team_id is None]
        runs.sort(key=lambda r: r.started_at, reverse=True)
        return runs[:limit]

    def save_raw_record(
        self,
        ingestion_run_id: str,
        organisation_id: str,
        record: CollectedRecord,
        team_id: Optional[str] = None,
        is_demo_seed: bool = False,
    ) -> SavedRawResult:
        dedup_key = (
            record.provider_slug,
            organisation_id,
            team_id or "",
            record.payload_hash,
        )
        if dedup_key in self._raw_dedup_index:
            return SavedRawResult(raw_data_id=self._raw_dedup_index[dedup_key], inserted=False)

        raw_id = str(uuid.uuid4())
        self._raw_dedup_index[dedup_key] = raw_id
        self._raw_records[raw_id] = {
            "id": raw_id,
            "ingestion_run_id": ingestion_run_id,
            "provider_slug": record.provider_slug,
            "organisation_id": organisation_id,
            "team_id": team_id,
            "payload": record.payload,
            "processing_status": "pending",
            "processing_error": None,
            "is_demo_seed": is_demo_seed,
            "fetched_at": record.fetched_at,
        }
        return SavedRawResult(raw_data_id=raw_id, inserted=True)

    def mark_raw_processing_status(
        self,
        raw_data_id: str,
        processing_status: str,
        processing_error: Optional[str] = None,
    ) -> None:
        if raw_data_id in self._raw_records:
            self._raw_records[raw_data_id]["processing_status"] = processing_status
            self._raw_records[raw_data_id]["processing_error"] = processing_error

    def save_processed_metrics(
        self,
        raw_data_id: str,
        metrics: list[ProcessedMetric],
    ) -> int:
        inserted = 0
        for m in metrics:
            dedup_key = (raw_data_id, m.metric_name, m.entity_key)
            if dedup_key in self._processed_dedup_index:
                continue
            self._processed_dedup_index.add(dedup_key)
            self._processed_metrics.append(m)
            inserted += 1
        return inserted

    def _filter_metrics(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[ProcessedMetric]:
        results = self._processed_metrics
        if organisation_id:
            results = [m for m in results if m.organisation_id == organisation_id]
        if team_id:
            results = [m for m in results if m.team_id == team_id or m.team_id is None]
        if provider_slug:
            results = [m for m in results if m.provider_slug == provider_slug]
        if search:
            q = search.strip().lower()
            results = [
                m
                for m in results
                if q in m.entity_name.lower()
                or q in m.entity_key.lower()
                or q in m.metric_name.lower()
                or q in m.metric_category.lower()
            ]
        if date_from:
            results = [m for m in results if m.recorded_at >= date_from]
        if date_to:
            results = [m for m in results if m.recorded_at <= date_to]
        return sorted(results, key=lambda m: m.recorded_at, reverse=True)

    def get_dashboard_summary(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> DashboardSummaryRecord:
        metrics = self._filter_metrics(organisation_id, team_id, provider_slug, None, date_from, date_to)
        providers = self.list_provider_statuses()
        latest = max((p.last_refresh_at for p in providers if p.last_refresh_at), default=None)
        return DashboardSummaryRecord(
            repositories_collected=len({m.entity_key for m in metrics if m.provider_slug == "github"}),
            models_collected=len({m.entity_key for m in metrics if m.provider_slug == "huggingface"}),
            questions_collected=len({m.entity_key for m in metrics if m.provider_slug == "stackexchange"}),
            total_processed_records=len(metrics),
            total_raw_records=max(len(self._raw_records), len(metrics)),
            active_providers=sum(1 for p in providers if p.status == "healthy"),
            last_refresh_at=latest,
            contains_demo_seed=any(m.is_demo_seed for m in metrics),
        )

    def get_provider_stats(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[ProviderStatRecord]:
        metrics = self._filter_metrics(organisation_id, team_id, None, None, date_from, date_to)
        stats: list[ProviderStatRecord] = []
        for prov in self.list_provider_statuses():
            items = [m for m in metrics if m.provider_slug == prov.slug]
            total_val = sum(m.metric_value for m in items)
            avg_val = (total_val / len(items)) if items else 0.0
            stats.append(
                ProviderStatRecord(
                    provider_slug=prov.slug,
                    provider_name=prov.display_name,
                    status=prov.status,
                    processed_count=len(items),
                    raw_count=len(items),
                    total_metric_value=round(total_val, 2),
                    avg_metric_value=round(avg_val, 2),
                    last_refresh_at=prov.last_refresh_at,
                )
            )
        return stats

    def get_activity_trends(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[TrendBucketRecord]:
        metrics = self._filter_metrics(organisation_id, team_id, provider_slug, None, date_from, date_to)
        buckets: dict[tuple[str, str], TrendBucketRecord] = {}
        for m in metrics:
            day = m.recorded_at.astimezone(timezone.utc).strftime("%Y-%m-%d")
            key = (day, m.provider_slug)
            if key not in buckets:
                buckets[key] = TrendBucketRecord(
                    bucket_date=day,
                    provider_slug=m.provider_slug,
                    record_count=0,
                    total_value=0.0,
                )
            buckets[key].record_count += 1
            buckets[key].total_value += m.metric_value
        return sorted(buckets.values(), key=lambda b: (b.bucket_date, b.provider_slug))

    def list_records_paginated(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedRecordsResult:
        filtered = self._filter_metrics(organisation_id, team_id, provider_slug, search, date_from, date_to)
        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        offset = (page - 1) * page_size
        return PaginatedRecordsResult(
            items=filtered[offset : offset + page_size],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def list_processed_metrics(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
    ) -> list[ProcessedMetric]:
        return self._filter_metrics(organisation_id, team_id, provider_slug)

    def get_raw_sample_count(self) -> int:
        return max(len(self._raw_records), len(self._processed_metrics))


@lru_cache
def _get_cached_demo_repo() -> InMemoryDemoRepository:
    return InMemoryDemoRepository()


@lru_cache
def _get_cached_postgres_repo(
    dsn: str,
    connect_timeout: int,
    statement_timeout_ms: int,
    min_size: int,
    max_size: int,
) -> DataRepository:
    from app.storage.database import DatabasePoolManager
    from app.storage.postgres_repository import PostgresRepository

    pool_manager = DatabasePoolManager(
        dsn=dsn,
        connect_timeout_seconds=connect_timeout,
        statement_timeout_ms=statement_timeout_ms,
        min_size=min_size,
        max_size=max_size,
    )
    return PostgresRepository(pool_manager)


def get_repository_from_settings(settings: Settings) -> DataRepository:
    if settings.database_url:
        return _get_cached_postgres_repo(
            dsn=settings.database_url,
            connect_timeout=settings.db_connect_timeout_seconds,
            statement_timeout_ms=settings.db_statement_timeout_ms,
            min_size=settings.db_pool_min_size,
            max_size=settings.db_pool_max_size,
        )

    if settings.app_env == "development" and settings.enable_demo_seed_fallback:
        return _get_cached_demo_repo()

    raise RuntimeError("DATABASE_URL is required when not running in development demo fallback mode.")


def get_repository() -> DataRepository:
    return get_repository_from_settings(get_settings())
