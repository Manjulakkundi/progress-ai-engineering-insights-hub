from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status

from app.api.v1.schemas import (
    DashboardSummaryOut,
    IngestionRunOut,
    IngestionTriggerRequest,
    MetricItemOut,
    PaginatedRecordsOut,
    ProviderStatOut,
    TrendBucketOut,
)
from app.auth.dependencies import (
    get_current_user,
    get_repo_dep,
    require_roles,
    resolve_effective_scope,
)
from app.auth.models import AuthenticatedUser, Role
from app.core.config import Settings, get_settings
from app.services.ingestion_service import IngestionService
from app.storage.repository import DataRepository

router = APIRouter(prefix="/api", tags=["dashboard", "ingestion"])


def _validate_date_range(date_from: Optional[datetime], date_to: Optional[datetime]) -> None:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="'date_from' must be earlier than or equal to 'date_to'.",
        )


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> DashboardSummaryOut:
    _validate_date_range(date_from, date_to)
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    summary = repo.get_dashboard_summary(
        organisation_id=effective_org,
        team_id=effective_team,
        provider_slug=provider,
        date_from=date_from,
        date_to=date_to,
    )
    notice = (
        "Development demo seed records active (public API schema — not internal Progress data)."
        if summary.contains_demo_seed
        else "Live public API metrics from GitHub, Hugging Face, and Stack Exchange (not internal Progress data)."
    )
    return DashboardSummaryOut(**summary.model_dump(), data_notice=notice)


@router.get("/dashboard/provider-stats", response_model=list[ProviderStatOut])
def dashboard_provider_stats(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> list[ProviderStatOut]:
    _validate_date_range(date_from, date_to)
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    rows = repo.get_provider_stats(
        organisation_id=effective_org,
        team_id=effective_team,
        date_from=date_from,
        date_to=date_to,
    )
    return [ProviderStatOut(**r.model_dump()) for r in rows]


@router.get("/dashboard/trends", response_model=list[TrendBucketOut])
def dashboard_trends(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> list[TrendBucketOut]:
    _validate_date_range(date_from, date_to)
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    rows = repo.get_activity_trends(
        organisation_id=effective_org,
        team_id=effective_team,
        provider_slug=provider,
        date_from=date_from,
        date_to=date_to,
    )
    return [TrendBucketOut(**r.model_dump()) for r in rows]


@router.get("/dashboard/recent-records", response_model=list[MetricItemOut])
def dashboard_recent_records(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    limit: int = Query(default=10, ge=1, le=50),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> list[MetricItemOut]:
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    page_result = repo.list_records_paginated(
        organisation_id=effective_org,
        team_id=effective_team,
        provider_slug=provider,
        page=1,
        page_size=limit,
    )
    return [MetricItemOut(**m.model_dump()) for m in page_result.items]


@router.get("/records", response_model=PaginatedRecordsOut)
def list_records(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    search: Optional[str] = Query(default=None, max_length=120),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1, le=1000),
    page_size: int = Query(default=10, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> PaginatedRecordsOut:
    _validate_date_range(date_from, date_to)
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    result = repo.list_records_paginated(
        organisation_id=effective_org,
        team_id=effective_team,
        provider_slug=provider,
        search=search,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return PaginatedRecordsOut(
        items=[MetricItemOut(**m.model_dump()) for m in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
    )


@router.get("/ingestion/runs", response_model=list[IngestionRunOut])
def list_ingestion_runs(
    organisation_id: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
    user: AuthenticatedUser = Depends(require_roles(Role.ADMIN, Role.MANAGER)),
    repo: DataRepository = Depends(get_repo_dep),
) -> list[IngestionRunOut]:
    effective_org, effective_team = resolve_effective_scope(user, organisation_id, team_id)
    runs = repo.list_ingestion_runs(organisation_id=effective_org, team_id=effective_team, limit=limit)
    return [IngestionRunOut(**r.model_dump()) for r in runs]


def get_ingestion_service(
    repo: DataRepository = Depends(get_repo_dep),
    settings: Settings = Depends(get_settings),
) -> IngestionService:
    return IngestionService.from_settings(repo=repo, settings=settings)


@router.post("/ingestion/trigger", response_model=IngestionRunOut)
def trigger_ingestion(
    payload: Optional[IngestionTriggerRequest] = Body(default=None),
    provider: Optional[str] = Query(default=None, pattern="^(github|huggingface|stackexchange)$"),
    user: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repo_dep),
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestionRunOut:
    """Admin-only protected endpoint to run multi-provider collection and normalization."""
    selected_provider = payload.provider if payload and payload.provider else provider
    target_org = (
        (payload.organisation_id if payload and payload.organisation_id else None)
        or user.organisation_id
        or settings.default_organisation_id
    )
    target_team = payload.team_id if payload and payload.team_id else None

    if not repo.list_organisations(organisation_id=target_org):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Organisation '{target_org}' does not exist or is inactive.",
        )

    if target_team:
        matching_teams = repo.list_teams(organisation_id=target_org, team_id=target_team)
        if not matching_teams:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Team '{target_team}' does not belong to organisation '{target_org}'.",
            )

    run = service.run_ingestion(
        organisation_id=target_org,
        triggered_by=user.user_id,
        team_id=target_team,
        trigger_type="manual",
        provider_filter=selected_provider,
    )
    return IngestionRunOut(**run.model_dump())
