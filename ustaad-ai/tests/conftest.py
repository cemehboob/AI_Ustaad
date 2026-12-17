"""Pytest fixtures for isolated, deterministic testing of Ustaad AI."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from models.schemas import Locale, UserContext
from repositories.attempts import AttemptsRepository
from repositories.lessons import LessonRepository, LocalCurriculumStore
from repositories.profiles import ProfileRepository
from repositories.supabase_client import AppConfig
from services.ai_service import AIService
from services.analytics import AnalyticsService
from services.assessment import AssessmentService
from services.auth import AuthService
from services.content import ContentService
from services.learning_path import LearningPathService
from services.progress import ProgressService
from services.safety import SafetyService


@pytest.fixture
def test_config() -> AppConfig:
    return AppConfig(
        supabase_url="",
        supabase_anon_key="",
        ai_provider="disabled",
        ai_enabled=False,
        groq_api_key="",
        groq_model="openai/gpt-oss-20b",
        groq_failover_model="",
        gemini_api_key="",
        gemini_model="gemini-2.0-flash",
        ai_daily_user_quota=3,
        ai_daily_global_quota=5,
        ai_timeout_seconds=5.0,
        ai_max_retries=1,
    )


@pytest.fixture
def env(test_config: AppConfig) -> dict[str, object]:
    store = LocalCurriculumStore()
    lesson_repo = LessonRepository(local_store=store)
    attempts_repo = AttemptsRepository()
    profile_repo = ProfileRepository()
    auth = AuthService(profile_repo=profile_repo, config=test_config)
    content = ContentService(lesson_repo=lesson_repo)
    learning_path = LearningPathService(
        lesson_repo=lesson_repo, attempts_repo=attempts_repo
    )
    assessment = AssessmentService(
        lesson_repo=lesson_repo,
        attempts_repo=attempts_repo,
        learning_path_service=learning_path,
    )
    progress = ProgressService(
        lesson_repo=lesson_repo,
        attempts_repo=attempts_repo,
        learning_path_service=learning_path,
    )
    ai = AIService(attempts_repo=attempts_repo, config=test_config)
    safety = SafetyService(attempts_repo=attempts_repo)
    analytics = AnalyticsService(lesson_repo=lesson_repo, attempts_repo=attempts_repo)

    guest = auth.guest_context(Locale.EN)
    s1 = auth.sign_up("student1@example.com", "StrongPass123", "Amina", Locale.EN).user
    s2 = auth.sign_up("student2@example.com", "StrongPass123", "Bilal", Locale.UR).user
    admin = auth.provision_local_admin_for_testing("admin@example.com", "AdminPass123!")

    assert isinstance(s1, UserContext)
    assert isinstance(s2, UserContext)

    return {
        "config": test_config,
        "lesson_repo": lesson_repo,
        "attempts_repo": attempts_repo,
        "profile_repo": profile_repo,
        "auth": auth,
        "content": content,
        "learning_path": learning_path,
        "assessment": assessment,
        "progress": progress,
        "ai": ai,
        "safety": safety,
        "analytics": analytics,
        "guest": guest,
        "student1": s1,
        "student2": s2,
        "admin": admin,
    }
