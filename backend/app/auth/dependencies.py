from functools import lru_cache
import logging
from typing import Optional

import jwt
from jwt import PyJWKClient
from fastapi import Depends, Header, HTTPException, status

from app.auth.models import AuthenticatedUser, Role
from app.core.config import Settings, get_settings
from app.storage.repository import DataRepository, get_repository_from_settings

logger = logging.getLogger(__name__)


def get_repo_dep(settings: Settings = Depends(get_settings)) -> DataRepository:
    try:
        return get_repository_from_settings(settings)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url)


def _decode_supabase_jwt(token: str, settings: Settings) -> dict:
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg")
    except jwt.PyJWTError as exc:
        logger.warning("Malformed JWT header", extra={"ctx": {"error": type(exc).__name__}})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    if alg not in ("HS256", "ES256", "RS256"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported JWT signing algorithm.",
        )

    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="SUPABASE_JWT_SECRET is required to verify HS256 tokens.",
                )
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )

        if not settings.supabase_url:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SUPABASE_URL is required to verify asymmetric Supabase tokens.",
            )
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        jwk_client = _get_jwk_client(jwks_url)
        signing_key = jwk_client.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            audience="authenticated",
        )
    except jwt.PyJWTError as exc:
        logger.warning("JWT validation failed", extra={"ctx": {"error": type(exc).__name__}})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    x_demo_persona: Optional[str] = Header(default=None, alias="X-Demo-Persona"),
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repo_dep),
) -> AuthenticatedUser:
    """Resolve the caller's verified identity, role, and org/team scope.

    Security rules:
    - Never trust client-supplied role or organisation headers in production.
    - When a Bearer JWT is sent, verify signature/audience and fetch authoritative
      profile + role from the database.
    - Demo persona switching is ONLY active when `app_env == 'development'` AND
      `enable_demo_seed_fallback=True` AND no Bearer token is provided.
    """
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        claims = _decode_supabase_jwt(token, settings)
        user_id = claims.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing subject claim.",
            )
        user = repo.get_user_by_id(str(user_id))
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
