"""AI orchestration service: quotas, admin kill switch, safety redaction, and honest fallbacks."""

from __future__ import annotations

import logging
from typing import Any

from models.permissions import Permission, require_permission
from models.schemas import (
    AIStatus,
    EvaluationResult,
    GeneratedPracticeDraft,
    Lesson,
    Locale,
    TutorReply,
    UserContext,
)
from providers.base import BaseAIProvider, ProviderError, build_provider
from providers.disabled_adapter import DisabledAIProvider
from repositories.attempts import AttemptsRepository
from repositories.supabase_client import AppConfig, load_config
from services.safety import redact_pii, sanitize_learner_input

logger = logging.getLogger("ustaad_ai.ai_service")


class AIService:
    def __init__(
        self,
        attempts_repo: AttemptsRepository,
        config: AppConfig | None = None,
        provider: BaseAIProvider | None = None,
    ) -> None:
        self._attempts_repo = attempts_repo
        self._config = config or load_config()
        self._provider: BaseAIProvider = provider or build_provider(self._config)
        self._kill_switch_disabled: bool = False
        self._daily_user_quota: int = self._config.ai_daily_user_quota
        self._daily_global_quota: int = self._config.ai_daily_global_quota

    def set_kill_switch(self, actor: UserContext, disabled: bool) -> None:
        require_permission(actor.role, Permission.CONFIGURE_AI_BUDGET)
        self._kill_switch_disabled = disabled

    def update_quotas(
        self, actor: UserContext, daily_user_quota: int, daily_global_quota: int
    ) -> None:
        require_permission(actor.role, Permission.CONFIGURE_AI_BUDGET)
        self._daily_user_quota = max(0, int(daily_user_quota))
        self._daily_global_quota = max(0, int(daily_global_quota))

    def update_model(
        self, actor: UserContext, model_name: str, failover_model_name: str | None = None
    ) -> None:
        require_permission(actor.role, Permission.CONFIGURE_AI_BUDGET)
        cleaned = model_name.strip()
        if cleaned and not isinstance(self._provider, DisabledAIProvider):
            self._provider.model_name = cleaned
        if failover_model_name is not None and not isinstance(
            self._provider, DisabledAIProvider
        ):
            setattr(self._provider, "failover_model_name", failover_model_name.strip())

    def test_model(self, actor: UserContext, model_name: str) -> tuple[bool, str]:
        require_permission(actor.role, Permission.CONFIGURE_AI_BUDGET)
        if isinstance(self._provider, DisabledAIProvider):
            return False, "AI provider is currently disabled."
        tester = getattr(self._provider, "test_model", None)
        if callable(tester):
            return tester(model_name)
        return False, f"Live model test is not implemented for '{self._provider.provider_name}'."

    def get_status(self, actor: UserContext) -> AIStatus:
        uid = actor.user_id or "guest"
        user_used, global_used = self._attempts_repo.get_ai_usage_counts(uid)
        user_rem = max(0, self._daily_user_quota - user_used)
        global_rem = max(0, self._daily_global_quota - global_used)

        if self._kill_switch_disabled:
            return AIStatus(
                enabled=False,
                provider="disabled",
                model="none",
                reason="AI temporarily paused by administrator kill switch.",
                user_remaining_today=user_rem,
                global_remaining_today=global_rem,
            )
        if isinstance(self._provider, DisabledAIProvider):
            return AIStatus(
                enabled=False,
                provider="disabled",
                model="none",
                reason="AI provider is not enabled or API key is not configured. Core lessons and scoring remain fully available.",
                user_remaining_today=user_rem,
                global_remaining_today=global_rem,
            )
        if actor.is_guest:
            return AIStatus(
                enabled=False,
                provider=self._provider.provider_name,
                model=self._provider.model_name,
                reason="Sign in as a student to use bounded AI Tutor and advisory feedback.",
                user_remaining_today=0,
                global_remaining_today=global_rem,
            )
        if user_rem <= 0:
            return AIStatus(
                enabled=False,
                provider=self._provider.provider_name,
                model=self._provider.model_name,
                reason="Daily personal AI quota reached. Original lessons and worked examples remain available.",
                user_remaining_today=0,
                global_remaining_today=global_rem,
            )
        if global_rem <= 0:
            return AIStatus(
                enabled=False,
                provider=self._provider.provider_name,
                model=self._provider.model_name,
                reason="Daily platform AI budget reached. Original lessons and worked examples remain available.",
                user_remaining_today=user_rem,
                global_remaining_today=0,
            )
        return AIStatus(
            enabled=True,
            provider=self._provider.provider_name,
            model=self._provider.model_name,
            reason="AI Tutor available (advisory help within daily quota).",
            user_remaining_today=user_rem,
            global_remaining_today=global_rem,
        )

    def _worked_example_fallback(
        self, lesson: Lesson | None, locale: Locale, reason: str
    ) -> TutorReply:
        if lesson is not None:
            we = lesson.worked_example
            steps_text = "\n".join(
                f"{idx + 1}. {step.get(locale)}" for idx, step in enumerate(we.steps)
            )
            if locale == Locale.UR:
                return TutorReply(
                    answer=f"AI استاد فی الحال دستیاب نہیں ({reason})۔ یہ اس سبق کی حل شدہ مثال ہے:\n\n**مسئلہ:** {we.problem.get(locale)}\n\n{steps_text}\n\n**حل:** {we.solution.get(locale)}",
                    hints=[t.get(locale) for t in lesson.key_takeaways[:3]],
                    safety_flags=[],
                    is_fallback=True,
                    provider="disabled",
                    disclaimer="AI دستیاب نہ ہونے پر بھی تمام اسباق اور مشقیں مکمل طور پر کام کرتی ہیں۔",
                )
            return TutorReply(
                answer=f"AI Tutor is currently unavailable ({reason}). Here is the lesson's worked example:\n\n**Problem:** {we.problem.get(locale)}\n\n{steps_text}\n\n**Solution:** {we.solution.get(locale)}",
                hints=[t.get(locale) for t in lesson.key_takeaways[:3]],
                safety_flags=[],
                is_fallback=True,
                provider="disabled",
                disclaimer="Core lessons, worked examples, and objective scoring remain available without AI.",
            )
        return DisabledAIProvider().generate_tutor_reply("", "", locale, "beginner")

    def ask_tutor(
        self,
        actor: UserContext,
        question: str,
        locale: Locale,
        lesson: Lesson | None = None,
    ) -> TutorReply:
        cleaned_q, input_flags = sanitize_learner_input(question)
        if "safeguarding_alert" in input_flags:
            msg = (
                "آپ کی حفاظت سب سے اہم ہے۔ براہِ کرم ذاتی معلومات شیئر نہ کریں اور کسی قابلِ اعتماد بڑے یا سرپرست سے بات کریں۔"
                if locale == Locale.UR
                else "Your safety comes first. Please do not share personal details here, and talk to a trusted adult or guardian if you need help."
            )
            return TutorReply(
                answer=msg,
                hints=[],
                safety_flags=input_flags,
                is_fallback=True,
                provider="safety_guard",
                disclaimer="Automated child-safety safeguard response.",
            )

        status = self.get_status(actor)
        if not status.enabled:
            return self._worked_example_fallback(lesson, locale, status.reason)

        require_permission(actor.role, Permission.USE_BOUNDED_AI)
        context_text = (
            f"Lesson: {lesson.title.get(locale)}\nObjective: {lesson.objective.get(locale)}\nSummary: {lesson.summary.get(locale)}"
            if lesson
            else "General foundational learning (Math, English, Urdu)."
        )
        level = lesson.level_slug if lesson else "beginner"

        try:
            reply = self._provider.generate_tutor_reply(
                context=context_text,
                question=cleaned_q,
                locale=locale,
                level=level,
            )
            reply.safety_flags = sorted(set(reply.safety_flags + input_flags))
            self._attempts_repo.record_ai_usage(
                actor, self._provider.provider_name, "tutor", status="ok"
            )
            logger.info(
                "ai_tutor_ok provider=%s locale=%s q=%s",
                self._provider.provider_name,
                locale.value,
                redact_pii(cleaned_q[:60]),
            )
            return reply
        except ProviderError as exc:
            self._attempts_repo.record_ai_usage(
                actor, self._provider.provider_name, "tutor", status="error"
            )
            logger.warning("ai_tutor_error provider=%s err=%s", self._provider.provider_name, exc)
            return self._worked_example_fallback(
                lesson, locale, str(exc)
            )

    def evaluate_open_response(
        self,
        actor: UserContext,
        rubric: str,
        prompt: str,
        answer: str,
        locale: Locale,
    ) -> EvaluationResult:
        cleaned_ans, input_flags = sanitize_learner_input(answer)
        status = self.get_status(actor)
        if not status.enabled:
            res = DisabledAIProvider().evaluate_response(rubric, prompt, cleaned_ans, locale)
            res.disclaimer = f"{res.disclaimer} ({status.reason})"
            return res

        require_permission(actor.role, Permission.USE_BOUNDED_AI)
        try:
            result = self._provider.evaluate_response(
                rubric=rubric,
                prompt=prompt,
                answer=cleaned_ans,
                locale=locale,
            )
            result.safety_flags = sorted(set(result.safety_flags + input_flags))
            self._attempts_repo.record_ai_usage(
                actor, self._provider.provider_name, "evaluation", status="ok"
            )
            return result
        except ProviderError as exc:
            self._attempts_repo.record_ai_usage(
                actor, self._provider.provider_name, "evaluation", status="error"
            )
            logger.warning("ai_eval_error provider=%s err=%s", self._provider.provider_name, exc)
            res = DisabledAIProvider().evaluate_response(rubric, prompt, cleaned_ans, locale)
            res.disclaimer = (
                f"AI جائزہ فی الحال دستیاب نہیں ہو سکا ({exc})۔ کوئی جعلی اسکور نہیں بنایا گیا۔"
                if locale == Locale.UR
                else f"AI evaluation failed ({exc}). No fake estimate was generated."
            )
            return res

    def generate_draft_practice(
        self,
        actor: UserContext,
        objectives: str,
        level: str,
        locale: Locale,
    ) -> GeneratedPracticeDraft:
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        status = self.get_status(actor)
        if not status.enabled:
            return DisabledAIProvider().generate_practice(objectives, level, locale)
        try:
            draft = self._provider.generate_practice(objectives, level, locale)
            self._attempts_repo.record_ai_usage(
                actor,
                self._provider.provider_name,
                "practice_generation",
                status="ok",
            )
            return draft
        except ProviderError:
            self._attempts_repo.record_ai_usage(
                actor,
                self._provider.provider_name,
                "practice_generation",
                status="error",
            )
            return DisabledAIProvider().generate_practice(objectives, level, locale)

    def get_budget_snapshot(self, actor: UserContext) -> dict[str, Any]:
        require_permission(actor.role, Permission.CONFIGURE_AI_BUDGET)
        _, global_used = self._attempts_repo.get_ai_usage_counts(actor.user_id or "admin")
        return {
            "provider": self._provider.provider_name,
            "model": self._provider.model_name,
            "failover_model": getattr(self._provider, "failover_model_name", ""),
            "kill_switch_disabled": self._kill_switch_disabled,
            "daily_user_quota": self._daily_user_quota,
            "daily_global_quota": self._daily_global_quota,
            "global_used_today": global_used,
        }
