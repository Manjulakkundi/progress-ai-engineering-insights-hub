from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Optional

from pydantic import BaseModel

from app.auth.models import AuthenticatedUser, Role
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
    last_refresh_at: datetime
    records_tracked: int
    description: str


class DataRepository(ABC):
    """Storage abstraction separating database access from API and processing layers."""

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
    """Milestone 1 starter repository backed by clearly labelled demo seed records.

    Mirrors the exact relational structure of `database/seed/001_demo_seed.sql` so
    the FastAPI starter runs cleanly locally before Supabase credentials are wired.
    """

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

        self._providers = [
            ProviderStatusRecord(
                slug="github",
                display_name="GitHub API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=45),
                records_tracked=3,
                description="Public repository stars, forks, and open issues",
            ),
            ProviderStatusRecord(
                slug="huggingface",
                display_name="Hugging Face API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=50),
                records_tracked=3,
                description="Public AI model downloads, likes, and pipeline tags",
            ),
            ProviderStatusRecord(
                slug="stackexchange",
                display_name="Stack Exchange API",
                status="healthy",
                last_refresh_at=now - timedelta(minutes=55),
                records_tracked=3,
                description="Public AI & backend developer Q&A activity",
            ),
        ]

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
                dimensions={"language": "Python", "open_issues": 640, "weekly_commits": 142},
                is_demo_seed=True,
                recorded_at=now - timedelta(minutes=45),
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
                dimensions={"language": "Python", "open_issues": 185, "weekly_commits": 48},
                is_demo_seed=True,
                recorded_at=now - timedelta(minutes=45),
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
                dimensions={"language": "Python", "open_issues": 920, "weekly_commits": 195},
                is_demo_seed=True,
                recorded_at=now - timedelta(minutes=40),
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
                recorded_at=now - timedelta(minutes=50),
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
                recorded_at=now - timedelta(minutes=50),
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
                recorded_at=now - timedelta(minutes=50),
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
                recorded_at=now - timedelta(minutes=55),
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
                recorded_at=now - timedelta(minutes=55),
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
                recorded_at=now - timedelta(minutes=55),
            ),
        ]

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
        return list(self._providers)

    def list_processed_metrics(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
    ) -> list[ProcessedMetric]:
        results = self._processed_metrics
        if organisation_id:
            results = [m for m in results if m.organisation_id == organisation_id]
        if team_id:
            results = [m for m in results if m.team_id == team_id or m.team_id is None]
        if provider_slug:
            results = [m for m in results if m.provider_slug == provider_slug]
        return list(results)

    def get_raw_sample_count(self) -> int:
        return len(self._processed_metrics)


@lru_cache
def get_repository() -> DataRepository:
    return InMemoryDemoRepository()
