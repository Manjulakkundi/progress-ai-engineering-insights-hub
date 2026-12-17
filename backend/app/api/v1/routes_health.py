from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user, require_roles
from app.auth.models import AuthenticatedUser, Role
from app.storage.repository import DataRepository, ProviderStatusRecord, get_repository

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Unauthenticated liveness probe for Azure App Service."""
    return {
        "status": "ok",
        "service": "ai-engineering-insights-hub",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/api/v1/providers/status", response_model=list[ProviderStatusRecord])
def provider_status(
    _user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[ProviderStatusRecord]:
    """Return latest status and refresh timestamp for all configured providers."""
    return repo.list_provider_statuses()


@router.get("/api/v1/admin/raw-audit-summary")
def admin_raw_audit_summary(
    user: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, object]:
    """Admin-only diagnostic summary demonstrating backend RBAC enforcement."""
    return {
        "requested_by": user.email,
        "role": user.role.value,
        "raw_records_count": repo.get_raw_sample_count(),
        "data_notice": "Demonstration seed audit summary (public API schema)",
    }
