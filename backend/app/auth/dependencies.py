import logging
from typing import Optional

import jwt
from fastapi import Depends, Header, HTTPException, status

from app.auth.models import AuthenticatedUser, Role
from app.core.config import Settings, get_settings
from app.storage.repository import DataRepository, get_repository

logger = logging.getLogger(__name__)


def _decode_supabase_jwt(token: str, jwt_secret: str) -> dict:
    try:
        return jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except jwt.PyJWTError as exc:
        logger.warning("JWT validation failed", extra={"ctx": {"error": str(exc)}})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    x_demo_persona: Optional[str] = Header(default=None, alias="X-Demo-Persona"),
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> AuthenticatedUser:
    """Resolve the caller's verified identity, role, and org/team scope.

    Security rule:
    - Never trust a client-supplied role or tenant header in production.
    - When a Bearer token is provided, validate the Supabase JWT and look up
      the user's authoritative role in the repository.
    - Only when `app_env == 'development'` AND `enable_demo_seed_fallback=True`
      do we allow switching among the 3 clearly-labelled demo seed personas.
    """
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if not settings.supabase_jwt_secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication verification is not configured on the server.",
            )
        claims = _decode_supabase_jwt(token, settings.supabase_jwt_secret)
        user_id = claims.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing subject claim.",
            )
        user = repo.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Authenticated user has no provisioned profile or role.",
            )
        return user

    if settings.app_env == "development" and settings.enable_demo_seed_fallback:
        persona_key = (x_demo_persona or "member").strip().lower()
        demo_user = repo.get_demo_user_by_role(persona_key)
        if not demo_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unknown demo persona. Use admin, manager, or member.",
            )
        return demo_user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Sign in with Google via Supabase Auth.",
    )


def require_roles(*allowed_roles: Role):
    """Dependency factory enforcing backend RBAC independently of the UI."""

    def _checker(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            logger.warning(
                "RBAC authorization denied",
                extra={"ctx": {"user_id": user.user_id, "role": user.role.value}},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not authorized for this action.",
            )
        return user

    return _checker


def resolve_effective_scope(
    user: AuthenticatedUser,
    requested_org_id: Optional[str],
    requested_team_id: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    """Enforce organisation-level and team-level isolation on read queries."""
    if user.role == Role.ADMIN:
        return requested_org_id, requested_team_id

    if requested_org_id and requested_org_id != user.organisation_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-organisation access is restricted to Admin users.",
        )

    if requested_team_id and user.team_id and requested_team_id != user.team_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-team access is restricted for your role.",
        )

    return user.organisation_id, requested_team_id or user.team_id
