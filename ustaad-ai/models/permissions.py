"""Role-based access control (RBAC) and ownership authorization helpers.

Authorization MUST be enforced in Python service functions AND Supabase RLS,
never only by hiding Streamlit UI controls.
"""

from __future__ import annotations

from enum import Enum
from typing import FrozenSet


class Role(str, Enum):
    GUEST = "guest"
    STUDENT = "student"
    ADMIN = "admin"


class Permission(str, Enum):
    READ_PUBLISHED_CONTENT = "read_published_content"
    PRACTICE_TRANSIENT = "practice_transient"
    READ_OWN_PROFILE = "read_own_profile"
    UPDATE_OWN_PROFILE = "update_own_profile"
    PERSIST_ATTEMPTS = "persist_attempts"
    READ_OWN_PROGRESS = "read_own_progress"
    USE_BOUNDED_AI = "use_bounded_ai"
    SUBMIT_SAFETY_REPORT = "submit_safety_report"
    MANAGE_CURRICULUM = "manage_curriculum"
    PUBLISH_CURRICULUM = "publish_curriculum"
    READ_ANSWER_KEYS = "read_answer_keys"
    READ_AGGREGATE_ANALYTICS = "read_aggregate_analytics"
    CONFIGURE_AI_BUDGET = "configure_ai_budget"
    READ_CONTENT_AUDIT = "read_content_audit"


class AuthorizationError(PermissionError):
    """Raised when an actor lacks permission or violates record ownership."""


ROLE_PERMISSIONS: dict[Role, FrozenSet[Permission]] = {
    Role.GUEST: frozenset(
        {
            Permission.READ_PUBLISHED_CONTENT,
            Permission.PRACTICE_TRANSIENT,
            Permission.SUBMIT_SAFETY_REPORT,
        }
    ),
    Role.STUDENT: frozenset(
        {
            Permission.READ_PUBLISHED_CONTENT,
            Permission.PRACTICE_TRANSIENT,
            Permission.READ_OWN_PROFILE,
            Permission.UPDATE_OWN_PROFILE,
            Permission.PERSIST_ATTEMPTS,
            Permission.READ_OWN_PROGRESS,
            Permission.USE_BOUNDED_AI,
            Permission.SUBMIT_SAFETY_REPORT,
        }
    ),
    Role.ADMIN: frozenset(
        {
            Permission.READ_PUBLISHED_CONTENT,
            Permission.PRACTICE_TRANSIENT,
            Permission.READ_OWN_PROFILE,
            Permission.UPDATE_OWN_PROFILE,
            Permission.PERSIST_ATTEMPTS,
            Permission.READ_OWN_PROGRESS,
            Permission.USE_BOUNDED_AI,
            Permission.SUBMIT_SAFETY_REPORT,
            Permission.MANAGE_CURRICULUM,
            Permission.PUBLISH_CURRICULUM,
            Permission.READ_ANSWER_KEYS,
            Permission.READ_AGGREGATE_ANALYTICS,
            Permission.CONFIGURE_AI_BUDGET,
            Permission.READ_CONTENT_AUDIT,
        }
    ),
}

# Explicitly disallowed: admins do NOT get default unrestricted browsing of
# private student profiles, attempts, or chat logs.
SELF_ASSIGNABLE_ROLES: FrozenSet[Role] = frozenset()


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def require_permission(role: Role, permission: Permission) -> None:
    if not has_permission(role, permission):
        raise AuthorizationError(
            f"Role '{role.value}' is not authorized for '{permission.value}'."
        )


def require_role(role: Role, allowed_roles: tuple[Role, ...]) -> None:
    if role not in allowed_roles:
        allowed_str = ", ".join(r.value for r in allowed_roles)
        raise AuthorizationError(
            f"Role '{role.value}' is not in allowed roles: {allowed_str}."
        )


def assert_owner(actor_user_id: str | None, owner_user_id: str) -> None:
    """Enforce strict record ownership for private learner data."""
    if not actor_user_id or actor_user_id != owner_user_id:
        raise AuthorizationError(
            "Access denied: cannot read or modify another learner's private record."
        )


def reject_role_self_elevation(requested_fields: dict[str, object]) -> None:
    """Reject any attempt to self-assign or self-update a user's role."""
    if "role" in requested_fields:
        raise AuthorizationError(
            "Role cannot be self-assigned or self-updated. Admin provisioning requires a trusted database operation."
        )
