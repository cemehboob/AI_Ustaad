"""User profile repository enforcing strict ownership and blocking role self-elevation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from models.permissions import (
    Role,
    assert_owner,
    reject_role_self_elevation,
)
from models.schemas import AccessibilityPrefs, Locale, ProfileUpdate, UserContext
from repositories.supabase_client import create_user_client


class ProfileRepository:
    """Read/update own profile; never allows self-updating role."""

    def __init__(self) -> None:
        self._profiles: dict[str, dict[str, Any]] = {}

    def ensure_local_profile(
        self,
        user_id: str,
        display_name: str = "Learner",
        locale: Locale = Locale.EN,
        role: Role = Role.STUDENT,
    ) -> dict[str, Any]:
        if user_id not in self._profiles:
            self._profiles[user_id] = {
                "id": user_id,
                "display_name": display_name,
                "locale": locale.value,
                "role": role.value,
                "accessibility": AccessibilityPrefs().model_dump(),
                "deletion_requested_at": None,
            }
        return self._profiles[user_id]

    def get_own_profile(
        self, actor: UserContext, target_user_id: str
    ) -> dict[str, Any]:
        assert_owner(actor.user_id, target_user_id)
        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                resp = (
                    client.table("profiles")
                    .select("id,display_name,locale,role,accessibility,deletion_requested_at")
                    .eq("id", target_user_id)
                    .single()
                    .execute()
                )
                if resp.data:
                    self._profiles[target_user_id] = resp.data
                    return resp.data
            except Exception:
                pass
        return self.ensure_local_profile(
            target_user_id,
            display_name=actor.display_name,
            locale=actor.locale,
            role=actor.role,
        )

    def update_own_profile(
        self,
        actor: UserContext,
        target_user_id: str,
        raw_update: dict[str, Any],
    ) -> dict[str, Any]:
        assert_owner(actor.user_id, target_user_id)
        reject_role_self_elevation(raw_update)

        validated = ProfileUpdate.model_validate(raw_update)
        patch: dict[str, Any] = {}
        if validated.display_name is not None:
            patch["display_name"] = validated.display_name.strip()
        if validated.locale is not None:
            patch["locale"] = validated.locale.value
        if validated.accessibility is not None:
            patch["accessibility"] = validated.accessibility.model_dump()

        profile = self.ensure_local_profile(
            target_user_id,
            display_name=actor.display_name,
            locale=actor.locale,
            role=actor.role,
        )
        profile.update(patch)

        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None and patch:
            try:
                client.table("profiles").update(patch).eq("id", target_user_id).execute()
            except Exception:
                pass
        return profile

    def request_account_deletion(
        self, actor: UserContext, target_user_id: str
    ) -> dict[str, Any]:
        assert_owner(actor.user_id, target_user_id)
        ts = datetime.now(timezone.utc).isoformat()
        profile = self.ensure_local_profile(
            target_user_id,
            display_name=actor.display_name,
            locale=actor.locale,
            role=actor.role,
        )
        profile["deletion_requested_at"] = ts
        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                client.table("profiles").update({"deletion_requested_at": ts}).eq(
                    "id", target_user_id
                ).execute()
            except Exception:
                pass
        return profile
