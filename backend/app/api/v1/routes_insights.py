from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.api.v1.schemas import (
    KpiSummary,
    MetricItemOut,
    OverviewResponse,
    ProviderStatusOut,
    ProviderTrendPoint,
)
from app.auth.dependencies import get_current_user, require_roles, resolve_effective_scope
from app.auth.models import AuthenticatedUser, Role
from app.storage.repository import DataRepository, OrganisationRecord, TeamRecord, get_repository

router = APIRouter(prefix="/api/v1", tags=["insights"])

PROVIDER_LABELS = {
    "github": "GitHub API",
    "huggingface": "Hugging Face API",
    "stackexchange": "Stack Exchange API",
}


@router.get("/me", response_model=AuthenticatedUser)
def get_me(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Return the authenticated caller's server-verified profile, role, and tenant scope."""
    return user


@router.get("/organisations", response_model=list[OrganisationRecord])
def list_organisations(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[OrganisationRecord]:
    org_filter = None if user.role == Role.ADMIN else user.organisation_id
    return repo.list_organisations(organisation_id=org_filter)


@router.get("/teams", response_model=list[TeamRecord])
def list_teams(
    organisation_id: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[TeamRecord]:
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, None)
    team_filter = effective_team if user.role == Role.MEMBER else None
    return repo.list_teams(organisation_id=effective_org, team_id=team_filter)


@router.get("/insights/overview", response_model=OverviewResponse)
def get_overview(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> OverviewResponse:
    """Return role- and tenant-scoped KPIs, provider breakdowns, and processed metrics."""
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)

    metrics = repo.list_processed_metrics(
        organisation_id=effective_org,
        team_id=effective_team,
        provider_slug=provider,
    )
    providers = repo.list_provider_statuses()

    repos_count = sum(1 for m in metrics if m.provider_slug == "github")
    models_count = sum(1 for m in metrics if m.provider_slug == "huggingface")
    threads_count = sum(1 for m in metrics if m.provider_slug == "stackexchange")
    healthy_providers = sum(1 for p in providers if p.status == "healthy")

    breakdown_map: dict[str, ProviderTrendPoint] = {}
    for slug, display_name in PROVIDER_LABELS.items():
        breakdown_map[slug] = ProviderTrendPoint(
            provider_slug=slug,
            provider_name=display_name,
            metric_count=0,
            total_value=0.0,
        )

    for item in metrics:
        bucket = breakdown_map[item.provider_slug]
        bucket.metric_count += 1
        bucket.total_value += item.metric_value

    latest_refresh = max((p.last_refresh_at for p in providers), default=None)

    return OverviewResponse(
        data_notice="Public API demonstration seed data (not internal Progress Software data).",
        last_refresh_at=latest_refresh,
        kpis=KpiSummary(
            repositories_tracked=repos_count,
            models_indexed=models_count,
            community_threads=threads_count,
            active_providers=healthy_providers,
        ),
        provider_breakdown=list(breakdown_map.values()),
        metrics=[MetricItemOut(**m.model_dump()) for m in metrics],
        providers=[ProviderStatusOut(**p.model_dump()) for p in providers],
    )


@router.post("/ingestion/trigger")
def trigger_team_refresh(
    provider: str = Query(..., pattern="^(github|huggingface|stackexchange)$"),
    user: AuthenticatedUser = Depends(require_roles(Role.ADMIN, Role.MANAGER)),
) -> dict[str, str]:
    """Starter endpoint demonstrating Manager/Admin-only ingestion trigger guard."""
    return {
        "status": "accepted_starter_stub",
        "provider": provider,
        "triggered_by": user.email,
        "role": user.role.value,
        "note": "Live provider ingestion runs in Milestone 2.",
    }
