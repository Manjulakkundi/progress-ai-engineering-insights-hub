from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user, get_repo_dep, require_roles
from app.auth.models import AuthenticatedUser, Role
from app.storage.repository import DataRepository, ProviderStatusRecord

router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/api/health")
def health_check(repo: DataRepository = Depends(get_repo_dep)) -> dict[str, object]:
    """Liveness and database connectivity probe."""
    db_health = repo.check_health()
    overall = "ok" if db_health.get("connected") else "degraded"
    return {
        "status": overall,
        "service": "ai-engineering-insights-hub",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **db_health,
    }


@router.get("/api/providers/status", response_model=list[ProviderStatusRecord])
@router.get("/api/v1/providers/status", response_model=list[ProviderStatusRecord])
def provider_status(
    _user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repo_dep),
) -> list[ProviderStatusRecord]:
    """Return latest status and refresh timestamp for all configured providers."""
    return repo.list_provider_statuses()


@router.get("/api/v1/admin/raw-audit-summary")
def admin_raw_audit_summary(
    user: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    repo: DataRepository = Depends(get_repo_dep),
) -> dict[str, object]:
    """Admin-only diagnostic summary enforcing backend RBAC."""
    return {
        "requested_by": user.email,
        "role": user.role.value,
        "raw_records_count": repo.get_raw_sample_count(),
        "data_notice": "Raw audit summary (public ecosystem data)",
    }
