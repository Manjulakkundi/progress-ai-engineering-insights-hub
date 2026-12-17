from enum import Enum
from typing import Optional
from pydantic import BaseModel


class Role(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    MEMBER = "member"


class AuthenticatedUser(BaseModel):
    """Server-verified identity and tenant/role scope for the current request."""

    user_id: str
    email: str
    full_name: str
    role: Role
    organisation_id: str
    team_id: Optional[str] = None
    auth_source: str = "supabase_jwt"
