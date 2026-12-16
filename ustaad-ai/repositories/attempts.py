"""Learner attempts, mastery, bookmarks, learning paths, AI usage, and safety reports repository.

Enforces strict user_id ownership on all learner-scoped operations and uses per-user
Supabase JWT clients when Supabase is configured.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from models.permissions import assert_owner
from models.schemas import (
    AttemptResult,
    DiagnosticResult,
    MasteryRecord,
    SafetyReportInput,
    UserContext,
)
from repositories.supabase_client import create_anon_client, create_user_client


class AttemptsRepository:
    """Per-user learner state repository with Supabase + local fallback."""

    def __init__(self) -> None:
        # Local in-memory stores keyed by user_id (used when Supabase is not configured or in tests)
        self._attempts_by_user: dict[str, list[AttemptResult]] = {}
        self._idempotency_index: dict[tuple[str, str], AttemptResult] = {}
        self._mastery_by_user: dict[str, dict[str, MasteryRecord]] = {}
        self._bookmarks_by_user: dict[str, set[str]] = {}
        self._diagnostics_by_user: dict[str, DiagnosticResult] = {}
        self._ai_usage_daily: dict[tuple[str, str], int] = {}  # (user_id, iso_date) -> count
        self._ai_usage_global: dict[str, int] = {}  # iso_date -> count
        self._safety_reports: list[dict[str, Any]] = []

    def get_attempt_by_idempotency(
        self, actor: UserContext, owner_user_id: str, idempotency_key: str
    ) -> AttemptResult | None:
        assert_owner(actor.user_id, owner_user_id)
        return self._idempotency_index.get((owner_user_id, idempotency_key))

    def save_attempt(
        self, actor: UserContext, owner_user_id: str, result: AttemptResult
    ) -> AttemptResult:
        assert_owner(actor.user_id, owner_user_id)
        existing = self._idempotency_index.get((owner_user_id, result.idempotency_key))
        if existing is not None:
            return existing

        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                resp = (
                    client.table("attempts")
                    .insert(
                        {
                            "user_id": owner_user_id,
                            "lesson_id": result.lesson_id,
                            "question_set_version": result.question_set_version,
                            "idempotency_key": result.idempotency_key,
                            "earned_points": result.earned_points,
                            "total_points": result.total_points,
                            "score_percent": result.score_percent,
                        }
                    )
                    .execute()
                )
                if resp.data:
                    attempt_id = str(resp.data[0]["id"])
                    result.attempt_id = attempt_id
                    answer_rows = [
                        {
                            "attempt_id": attempt_id,
                            "user_id": owner_user_id,
                            "question_id": fb.question_id,
                            "submitted_value": {"display": fb.submitted_display},
                            "is_correct": fb.is_correct,
                            "earned_points": fb.earned_points,
                            "max_points": fb.max_points,
                        }
                        for fb in result.feedback
                    ]
                    if answer_rows:
                        client.table("attempt_answers").insert(answer_rows).execute()
                    result.persisted = True
            except Exception:
                # Fall back to local persistence record if network/DB fails temporarily,
                # and leave persisted=False so UI reports honestly.
                result.persisted = False
        else:
            result.persisted = True

        self._idempotency_index[(owner_user_id, result.idempotency_key)] = result
        self._attempts_by_user.setdefault(owner_user_id, []).insert(0, result)
        return result

    def list_attempts(
        self, actor: UserContext, owner_user_id: str, lesson_id: str | None = None
    ) -> list[AttemptResult]:
        assert_owner(actor.user_id, owner_user_id)
        items = list(self._attempts_by_user.get(owner_user_id, []))
        if lesson_id:
            items = [a for a in items if a.lesson_id == lesson_id]
        return items

    def save_mastery(
        self, actor: UserContext, owner_user_id: str, record: MasteryRecord
    ) -> MasteryRecord:
        assert_owner(actor.user_id, owner_user_id)
        self._mastery_by_user.setdefault(owner_user_id, {})[record.lesson_id] = record
        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                client.table("mastery").upsert(
                    {
                        "user_id": owner_user_id,
                        "lesson_id": record.lesson_id,
                        "subject_slug": record.subject_slug,
                        "level_slug": record.level_slug,
                        "attempts_count": record.attempts_count,
                        "average_recent_score": record.average_recent_score,
                        "recommended_action": record.action.value,
                    },
                    on_conflict="user_id,lesson_id",
                ).execute()
            except Exception:
                pass
        return record

    def list_mastery(
        self, actor: UserContext, owner_user_id: str
    ) -> list[MasteryRecord]:
        assert_owner(actor.user_id, owner_user_id)
        return list(self._mastery_by_user.get(owner_user_id, {}).values())

    def toggle_bookmark(
        self, actor: UserContext, owner_user_id: str, lesson_id: str
    ) -> bool:
        assert_owner(actor.user_id, owner_user_id)
        bms = self._bookmarks_by_user.setdefault(owner_user_id, set())
        if lesson_id in bms:
            bms.remove(lesson_id)
            return False
        bms.add(lesson_id)
        return True

    def list_bookmarks(self, actor: UserContext, owner_user_id: str) -> list[str]:
        assert_owner(actor.user_id, owner_user_id)
        return sorted(self._bookmarks_by_user.get(owner_user_id, set()))

    def save_diagnostic(
        self, actor: UserContext, owner_user_id: str, result: DiagnosticResult
    ) -> None:
        assert_owner(actor.user_id, owner_user_id)
        self._diagnostics_by_user[owner_user_id] = result

    def get_diagnostic(
        self, actor: UserContext, owner_user_id: str
    ) -> DiagnosticResult | None:
        assert_owner(actor.user_id, owner_user_id)
        return self._diagnostics_by_user.get(owner_user_id)

    # --- AI quota tracking ---
    def get_ai_usage_counts(self, user_id: str) -> tuple[int, int]:
        today = date.today().isoformat()
        user_count = self._ai_usage_daily.get((user_id, today), 0)
        global_count = self._ai_usage_global.get(today, 0)
        return user_count, global_count

    def record_ai_usage(
        self,
        actor: UserContext,
        provider: str,
        operation: str,
        status: str = "ok",
    ) -> None:
        today = date.today().isoformat()
        uid = actor.user_id or "guest"
        self._ai_usage_daily[(uid, today)] = (
            self._ai_usage_daily.get((uid, today), 0) + 1
        )
        self._ai_usage_global[today] = self._ai_usage_global.get(today, 0) + 1
        if actor.is_authenticated and actor.user_id:
            client = create_user_client(actor.access_token, actor.refresh_token)
            if client is not None:
                try:
                    client.table("ai_usage").insert(
                        {
                            "user_id": actor.user_id,
                            "provider": provider,
                            "operation": operation,
                            "usage_date": today,
                            "status": status,
                        }
                    ).execute()
                except Exception:
                    pass

    # --- Safety reports ---
    def save_safety_report(
        self, actor: UserContext, report: SafetyReportInput
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "user_id": actor.user_id if actor.is_authenticated else None,
            "lesson_id": report.lesson_id,
            "category": report.category,
            "description": report.description,
            "status": "open",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        client = (
            create_user_client(actor.access_token, actor.refresh_token)
            if actor.is_authenticated
            else create_anon_client()
        )
        if client is not None:
            try:
                client.table("safety_reports").insert(
                    {
                        "user_id": entry["user_id"],
                        "lesson_id": entry["lesson_id"],
                        "category": entry["category"],
                        "description": entry["description"],
                    }
                ).execute()
            except Exception:
                pass
        self._safety_reports.insert(0, entry)
        return entry

    # --- Aggregate analytics (strictly de-identified counts, no PII) ---
    def get_aggregate_metrics(self) -> dict[str, Any]:
        all_attempts: list[AttemptResult] = []
        for user_attempts in self._attempts_by_user.values():
            all_attempts.extend(user_attempts)
        total_attempts = len(all_attempts)
        avg_score = (
            round(sum(a.score_percent for a in all_attempts) / total_attempts, 2)
            if total_attempts > 0
            else 0.0
        )
        today = date.today().isoformat()
        return {
            "total_attempts": total_attempts,
            "average_score_percent": avg_score,
            "active_learners_count": len(self._attempts_by_user),
            "ai_calls_today": self._ai_usage_global.get(today, 0),
            "open_safety_reports": sum(
                1 for r in self._safety_reports if r["status"] == "open"
            ),
        }
