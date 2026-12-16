"""Authentication and per-session identity verification service.

Enforces:
- Role defaults strictly to 'student' on signup and cannot be self-assigned.
- Admin role is provisioned manually via trusted SQL, never from UI signup/profile forms.
- Every authenticated call uses a fresh per-user client; no global shared session.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

from models.permissions import Role
from models.schemas import AccessibilityPrefs, Locale, UserContext
from repositories.profiles import ProfileRepository
from repositories.supabase_client import (
    AppConfig,
    create_anon_client,
    create_user_client,
    load_config,
)


@dataclass
class AuthResult:
    ok: bool
    message: str
    user: UserContext | None = None


class AuthService:
    def __init__(
        self,
        profile_repo: ProfileRepository,
        config: AppConfig | None = None,
    ) -> None:
        self._profile_repo = profile_repo
        self._config = config or load_config()
        # Local in-memory auth store ONLY used when Supabase is unconfigured (for local demo/tests)
        self._local_users: dict[str, dict[str, Any]] = {}

    @property
    def is_live_supabase(self) -> bool:
        return self._config.is_supabase_configured

    def guest_context(self, locale: Locale = Locale.EN) -> UserContext:
        return UserContext(
            user_id=None,
            email=None,
            display_name="Guest Learner" if locale == Locale.EN else "مہمان طالب علم",
            role=Role.GUEST,
            locale=locale,
            is_authenticated=False,
        )

    def sign_up(
        self,
        email: str,
        password: str,
        display_name: str,
        locale: Locale = Locale.EN,
    ) -> AuthResult:
        email_clean = email.strip().lower()
        name_clean = display_name.strip() or "Learner"
        if not email_clean or "@" not in email_clean:
            return AuthResult(False, "Please enter a valid email address.")
        if len(password) < 8:
            return AuthResult(False, "Password must be at least 8 characters long.")

        if self.is_live_supabase:
            client = create_anon_client(self._config)
            if client is None:
                return AuthResult(False, "Authentication service is unavailable.")
            try:
                resp = client.auth.sign_up(
                    {
                        "email": email_clean,
                        "password": password,
                        "options": {
                            "data": {
                                "display_name": name_clean,
                                "locale": locale.value,
                            }
                        },
                    }
                )
                if not resp.user:
                    return AuthResult(False, "Could not create account. Please try again.")
                session = resp.session
                user_ctx = UserContext(
                    user_id=str(resp.user.id),
                    email=email_clean,
                    display_name=name_clean,
                    role=Role.STUDENT,  # Always student on signup
                    locale=locale,
                    is_authenticated=session is not None,
                    access_token=session.access_token if session else None,
                    refresh_token=session.refresh_token if session else None,
                )
                if session is None:
                    return AuthResult(
                        True,
                        "Account created! Please verify your email, then sign in.",
                        user=None,
                    )
                return AuthResult(True, "Account created and signed in.", user=user_ctx)
            except Exception as exc:
                return AuthResult(False, f"Sign-up failed: {exc}")

        # Local fallback mode (explicitly labeled as local demo auth when Supabase is not configured)
        if email_clean in self._local_users:
            return AuthResult(False, "An account with this email already exists locally.")
        uid = str(uuid.uuid4())
        pw_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        self._local_users[email_clean] = {
            "id": uid,
            "email": email_clean,
            "password_hash": pw_hash,
            "display_name": name_clean,
            "locale": locale.value,
            "role": Role.STUDENT.value,
        }
        self._profile_repo.ensure_local_profile(
            uid, display_name=name_clean, locale=locale, role=Role.STUDENT
        )
        user_ctx = UserContext(
            user_id=uid,
            email=email_clean,
            display_name=name_clean,
            role=Role.STUDENT,
            locale=locale,
            is_authenticated=True,
        )
        return AuthResult(
            True,
            "Account created in local demo mode (configure Supabase secrets for persistent cloud auth).",
            user=user_ctx,
        )

    def sign_in(self, email: str, password: str) -> AuthResult:
        email_clean = email.strip().lower()
        if not email_clean or not password:
            return AuthResult(False, "Email and password are required.")

        if self.is_live_supabase:
            client = create_anon_client(self._config)
            if client is None:
                return AuthResult(False, "Authentication service is unavailable.")
            try:
                resp = client.auth.sign_in_with_password(
                    {"email": email_clean, "password": password}
                )
            except Exception as exc:
                err_msg = str(exc)
                if "email not confirmed" in err_msg.lower():
                    return AuthResult(
                        False,
                        "Your email is not confirmed yet. Check your inbox/spam for the verification link, or disable 'Confirm email' in Supabase Auth → Providers → Email.",
                    )
                return AuthResult(
                    False,
                    f"Sign-in failed: {err_msg}",
                )

            if not resp.user or not resp.session:
                return AuthResult(False, "Invalid email or password.")

            uid = str(resp.user.id)
            access_token = resp.session.access_token
            refresh_token = resp.session.refresh_token
            user_meta = getattr(resp.user, "user_metadata", None) or {}
            role = Role.STUDENT
            display_name = str(user_meta.get("display_name") or "Learner")
            locale = Locale.UR if user_meta.get("locale") == "ur" else Locale.EN
            accessibility = AccessibilityPrefs()

            try:
                user_client = create_user_client(access_token, refresh_token, self._config)
                if user_client is not None:
                    prof = (
                        user_client.table("profiles")
                        .select("display_name,locale,role,accessibility")
                        .eq("id", uid)
                        .maybe_single()
                        .execute()
                    )
                    if prof and prof.data:
                        display_name = str(prof.data.get("display_name", display_name))
                        locale = (
                            Locale.UR if prof.data.get("locale") == "ur" else Locale.EN
                        )
                        role_raw = str(prof.data.get("role", "student"))
                        role = Role.ADMIN if role_raw == "admin" else Role.STUDENT
                        if isinstance(prof.data.get("accessibility"), dict):
                            accessibility = AccessibilityPrefs.model_validate(
                                prof.data["accessibility"]
                            )
            except Exception:
                # Profile read failure should not block an authenticated student session
                pass

            user_ctx = UserContext(
                user_id=uid,
                email=email_clean,
                display_name=display_name,
                role=role,
                locale=locale,
                is_authenticated=True,
                access_token=access_token,
                refresh_token=refresh_token,
                accessibility=accessibility,
            )
            return AuthResult(True, "Signed in successfully.", user=user_ctx)

        record = self._local_users.get(email_clean)
        pw_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        if not record or record["password_hash"] != pw_hash:
            return AuthResult(False, "Invalid email or password.")
        profile = self._profile_repo.ensure_local_profile(
            record["id"],
            display_name=record["display_name"],
            locale=Locale(record["locale"]),
            role=Role(record["role"]),
        )
        user_ctx = UserContext(
            user_id=record["id"],
            email=email_clean,
            display_name=profile["display_name"],
            role=Role(profile["role"]),
            locale=Locale(profile["locale"]),
            is_authenticated=True,
            accessibility=AccessibilityPrefs.model_validate(
                profile.get("accessibility", {})
            ),
        )
        return AuthResult(True, "Signed in (local demo mode).", user=user_ctx)

    def sign_out(self, actor: UserContext) -> UserContext:
        if self.is_live_supabase and actor.access_token:
            client = create_user_client(
                actor.access_token, actor.refresh_token, self._config
            )
            if client is not None:
                try:
                    client.auth.sign_out()
                except Exception:
                    pass
        return self.guest_context(locale=actor.locale)

    def request_password_reset(self, email: str) -> AuthResult:
        email_clean = email.strip().lower()
        if not email_clean or "@" not in email_clean:
            return AuthResult(False, "Please enter a valid email address.")
        if self.is_live_supabase:
            client = create_anon_client(self._config)
            if client is None:
                return AuthResult(False, "Authentication service is unavailable.")
            try:
                client.auth.reset_password_email(email_clean)
                return AuthResult(
                    True,
                    "If an account exists for that email, a password reset link has been sent.",
                )
            except Exception:
                return AuthResult(
                    False,
                    "Unable to send reset email right now. Please try again later.",
                )
        return AuthResult(
            True,
            "Password reset requires live Supabase Auth configuration. In local demo mode, no email is sent.",
        )

    def verify_session(self, actor: UserContext) -> UserContext:
        """Server-side identity check; downgrades invalid/expired tokens to guest."""
        if not actor.is_authenticated or not actor.user_id:
            return self.guest_context(locale=actor.locale)
        if not self.is_live_supabase:
            return actor
        if not actor.access_token:
            return self.guest_context(locale=actor.locale)
        client = create_user_client(
            actor.access_token, actor.refresh_token, self._config
        )
        if client is None:
            return self.guest_context(locale=actor.locale)
        try:
            resp = client.auth.get_user(actor.access_token)
            if not resp or not resp.user or str(resp.user.id) != actor.user_id:
                return self.guest_context(locale=actor.locale)
            return actor
        except Exception:
            return self.guest_context(locale=actor.locale)

    def provision_local_admin_for_testing(
        self, email: str, password: str, display_name: str = "Curriculum Admin"
    ) -> UserContext:
        """Trusted server-side helper for local tests ONLY (never exposed in UI)."""
        email_clean = email.strip().lower()
        uid = str(uuid.uuid4())
        self._local_users[email_clean] = {
            "id": uid,
            "email": email_clean,
            "password_hash": hashlib.sha256(password.encode("utf-8")).hexdigest(),
            "display_name": display_name,
            "locale": Locale.EN.value,
            "role": Role.ADMIN.value,
        }
        self._profile_repo.ensure_local_profile(
            uid, display_name=display_name, locale=Locale.EN, role=Role.ADMIN
        )
        return UserContext(
            user_id=uid,
            email=email_clean,
            display_name=display_name,
            role=Role.ADMIN,
            locale=Locale.EN,
            is_authenticated=True,
        )
