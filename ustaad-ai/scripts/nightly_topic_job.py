"""Nightly 00:00 PKT automatic topic generator runner for GitHub Actions.

Reads admin-configured 'topic_generator_config' from Supabase public.app_settings:
- If mode == 'manual', exits cleanly with 0 without adding topics.
- If mode == 'automatic', generates `topics_per_subject` original bilingual lessons
  (each with 5 scored objective questions) for each selected subject, respecting
  each subject's `approval_required_by_subject` flag ('draft' vs 'published'),
  and writes them to Supabase.

Required GitHub Actions Secrets:
- SUPABASE_URL
- SUPABASE_SERVICE_ROLE_KEY (used ONLY in this trusted CI job, NEVER in Streamlit app)
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.schemas import ContentStatus
from services.topic_generator import (
    TOPIC_BANK,
    TopicGeneratorConfig,
    build_generated_lesson_and_questions,
)


def run_nightly_job() -> int:
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not supabase_url or not service_key:
        print("SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY not set — skipping live DB sync.")
        return 0

    from supabase import create_client

    client = create_client(supabase_url, service_key)

    # 1. Read admin configuration from app_settings
    resp = (
        client.table("app_settings")
        .select("value_json")
        .eq("key", "topic_generator_config")
        .maybe_single()
        .execute()
    )
    if resp and resp.data and isinstance(resp.data.get("value_json"), dict):
        cfg = TopicGeneratorConfig.model_validate(resp.data["value_json"])
    else:
        cfg = TopicGeneratorConfig()

    if cfg.mode != "automatic":
        print(f"Topic generator mode is '{cfg.mode}' — skipping automatic 00:00 PKT run.")
        return 0

    created_total = 0
    published_total = 0
    draft_total = 0

    for subj in cfg.target_subjects:
        bank = TOPIC_BANK.get(subj)
        if not bank:
            continue
        needs_approval = cfg.approval_required_by_subject.get(subj, True)
        target_status = ContentStatus.DRAFT if needs_approval else ContentStatus.PUBLISHED

        # Count existing lessons for this subject to cycle through unique topics
        existing = (
            client.table("lessons")
            .select("id", count="exact")
            .eq("subject_slug", subj)
            .execute()
        )
        base_idx = int(existing.count or 0)

        # Look up subject + level IDs in Supabase
        subj_row = (
            client.table("subjects")
            .select("id")
            .eq("slug", subj)
            .maybe_single()
            .execute()
        )
        if not subj_row or not subj_row.data:
            print(f"Subject '{subj}' not seeded in Supabase yet — skipping.")
            continue
        subject_id = subj_row.data["id"]

        for i in range(cfg.topics_per_subject):
            t_en, t_ur, lvl = bank[(base_idx + i) % len(bank)]
            cycle = (base_idx + i) // len(bank)
            suffix = f" (Part {cycle + 1})" if cycle > 0 else ""
            suffix_ur = f" (حصہ {cycle + 1})" if cycle > 0 else ""

            lesson, qs = build_generated_lesson_and_questions(
                subject_slug=subj,
                title_en=f"{t_en}{suffix}",
                title_ur=f"{t_ur}{suffix_ur}",
                level_slug=lvl,
                status=target_status,
                sequence_num=base_idx + i + 1,
            )

            lvl_row = (
                client.table("levels")
                .select("id")
                .eq("subject_id", subject_id)
                .eq("slug", lvl)
                .maybe_single()
                .execute()
            )
            if not lvl_row or not lvl_row.data:
                continue
            level_id = lvl_row.data["id"]

            topic_resp = (
                client.table("topics")
                .insert(
                    {
                        "level_id": level_id,
                        "slug": lesson.topic_slug,
                        "title_json": {"en": lesson.title.en, "ur": lesson.title.ur},
                        "sort_order": base_idx + i + 1,
                    }
                )
                .execute()
            )
            if not topic_resp.data:
                continue
            topic_id = topic_resp.data[0]["id"]

            content_json = {
                "title": {"en": lesson.title.en, "ur": lesson.title.ur},
                "objective": {"en": lesson.objective.en, "ur": lesson.objective.ur},
                "summary": {"en": lesson.summary.en, "ur": lesson.summary.ur},
                "explanation": [{"en": p.en, "ur": p.ur} for p in lesson.explanation],
                "worked_example": {
                    "problem": {
                        "en": lesson.worked_example.problem.en,
                        "ur": lesson.worked_example.problem.ur,
                    },
                    "steps": [
                        {"en": s.en, "ur": s.ur} for s in lesson.worked_example.steps
                    ],
                    "solution": {
                        "en": lesson.worked_example.solution.en,
                        "ur": lesson.worked_example.solution.ur,
                    },
                },
                "key_takeaways": [
                    {"en": k.en, "ur": k.ur} for k in lesson.key_takeaways
                ],
                "audio_note": {
                    "en": lesson.audio_note.en if lesson.audio_note else "",
                    "ur": lesson.audio_note.ur if lesson.audio_note else "",
                },
            }

            client.table("lessons").insert(
                {
                    "id": lesson.id,
                    "topic_id": topic_id,
                    "subject_slug": lesson.subject_slug,
                    "level_slug": lesson.level_slug,
                    "level_order": lesson.level_order,
                    "topic_slug": lesson.topic_slug,
                    "slug": lesson.slug,
                    "version": 1,
                    "status": target_status.value,
                    "prerequisites": [],
                    "content_json": content_json,
                    "estimated_minutes": lesson.estimated_minutes,
                }
            ).execute()

            q_rows = [
                {
                    "id": q.id,
                    "lesson_id": lesson.id,
                    "question_set_version": 1,
                    "order_index": q.order_index,
                    "question_type": q.question_type.value,
                    "points": q.points,
                    "prompt_json": {"en": q.prompt.en, "ur": q.prompt.ur},
                    "options_json": [
                        {"id": o.id, "text": {"en": o.text.en, "ur": o.text.ur}}
                        for o in q.options
                    ],
                    "hint_json": (
                        {"en": q.hint.en, "ur": q.hint.ur} if q.hint else None
                    ),
                    "answer_spec": q.answer_spec.model_dump(mode="json"),
                    "explanation_json": {
                        "en": q.explanation.en,
                        "ur": q.explanation.ur,
                    },
                    "is_diagnostic": False,
                }
                for q in qs
            ]
            if q_rows:
                client.table("questions").insert(q_rows).execute()

            created_total += 1
            if target_status == ContentStatus.PUBLISHED:
                published_total += 1
            else:
                draft_total += 1

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary = (
        f"Nightly 00:00 PKT run created {created_total} topics "
        f"({published_total} published, {draft_total} drafts awaiting approval)."
    )
    cfg.last_run_at = now_iso
    cfg.last_run_summary = summary
    client.table("app_settings").upsert(
        {"key": "topic_generator_config", "value_json": cfg.model_dump()},
        on_conflict="key",
    ).execute()
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_nightly_job())
