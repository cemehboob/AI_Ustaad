"""Administrator Studio: curriculum publishing, preview, safe question bank, AI budgets, audit history.

Security invariant:
- Enforces server-side RBAC (Role.ADMIN) on entry AND inside every service call.
- Provides aggregate analytics ONLY — no unrestricted browsing of private learner records.
"""

from __future__ import annotations

import streamlit as st

from components.feedback import render_error_state, render_success_state
from components.language import t
from components.navigation import render_shell
from models.permissions import AuthorizationError, Permission, require_permission
from models.schemas import (
    BilingualText,
    ContentStatus,
    Lesson,
    Locale,
    WorkedExample,
)


def render() -> None:
    services, user, locale = render_shell("admin")

    # Server-side RBAC gate (never rely only on hiding the sidebar button)
    try:
        require_permission(user.role, Permission.MANAGE_CURRICULUM)
    except AuthorizationError as exc:
        render_error_state(f"Access Denied: {exc}")
        return

    st.title(t("nav_admin", locale))
    st.caption(
        "Curriculum publishing, safe question bank, AI budget guardrails, and de-identified aggregate analytics."
    )

    tab_list, tab_editor, tab_ai, tab_analytics, tab_audit = st.tabs(
        [
            "Curriculum & Publishing",
            "Create / Edit Lesson",
            "AI Budget & Kill Switch",
            "Aggregate Analytics",
            "Audit History",
        ]
    )

    with tab_list:
        all_lessons = services.content.list_lessons(user, include_unpublished=True)
        for lesson in all_lessons:
            with st.container(border=True):
                c1, c2 = st.columns([3, 2])
                with c1:
                    st.markdown(
                        f"**{lesson.title.en}** / {lesson.title.ur}\n\n"
                        f"`{lesson.id}` • `{lesson.subject_slug}` • `{lesson.level_slug}` • "
                        f"v{lesson.version} • Status: **{lesson.status.value.upper()}**"
                    )
                with c2:
                    b1, b2, b3 = st.columns(3)
                    if lesson.status != ContentStatus.PUBLISHED:
                        if b1.button("Publish", key=f"adm_pub_{lesson.id}", icon=":material/publish:"):
                            services.content.set_lesson_status(
                                user, lesson.id, ContentStatus.PUBLISHED
                            )
                            render_success_state(f"Published {lesson.id}")
                            st.rerun()
                    else:
                        if b1.button("Unpublish", key=f"adm_unpub_{lesson.id}", icon=":material/unpublished:"):
                            services.content.set_lesson_status(
                                user, lesson.id, ContentStatus.DRAFT
                            )
                            render_success_state(f"Moved {lesson.id} to draft")
                            st.rerun()
                    if b2.button("Archive", key=f"adm_arch_{lesson.id}", icon=":material/archive:"):
                        services.content.set_lesson_status(
                            user, lesson.id, ContentStatus.ARCHIVED
                        )
                        render_success_state(f"Archived {lesson.id}")
                        st.rerun()
                    with b3:
                        qs = services.content.list_admin_questions(user, lesson.id)
                        st.caption(f"{len(qs)} Qs")

    with tab_editor:
        st.subheader("Create New Bilingual Lesson Draft")
        all_subjects = services.content.list_subjects(user)
        subject_slug_options = [s["slug"] for s in all_subjects] or ["math", "english", "urdu"]
        with st.form("admin_create_lesson_form"):
            lesson_id = st.text_input("Lesson ID (e.g. science-l1-energy)")
            subject_slug = st.selectbox("Subject", subject_slug_options)
            level_slug = st.selectbox("Level", ["beginner", "developing", "advancing"])
            title_en = st.text_input("Title (English)")
            title_ur = st.text_input("Title (Urdu)")
            obj_en = st.text_input("Objective (English)")
            obj_ur = st.text_input("Objective (Urdu)")
            expl_en = st.text_area("Explanation paragraph (English)")
            expl_ur = st.text_area("Explanation paragraph (Urdu)")
            prob_en = st.text_input("Worked Example Problem (English)")
            prob_ur = st.text_input("Worked Example Problem (Urdu)")
            sol_en = st.text_input("Worked Example Solution (English)")
            sol_ur = st.text_input("Worked Example Solution (Urdu)")
            save_draft = st.form_submit_button("Save as Draft", type="primary", icon=":material/save:")
            if save_draft:
                if not lesson_id.strip() or not title_en.strip() or not title_ur.strip():
                    render_error_state("Lesson ID, English title, and Urdu title are required.")
                else:
                    level_order_map = {"beginner": 1, "developing": 2, "advancing": 3}
                    new_lesson = Lesson(
                        id=lesson_id.strip(),
                        subject_slug=subject_slug,
                        level_slug=level_slug,
                        level_order=level_order_map[level_slug],
                        topic_slug=lesson_id.strip(),
                        slug=lesson_id.strip(),
                        version=1,
                        status=ContentStatus.DRAFT,
                        title=BilingualText(en=title_en.strip(), ur=title_ur.strip()),
                        objective=BilingualText(
                            en=obj_en.strip() or title_en.strip(),
                            ur=obj_ur.strip() or title_ur.strip(),
                        ),
                        summary=BilingualText(
                            en=obj_en.strip() or title_en.strip(),
                            ur=obj_ur.strip() or title_ur.strip(),
                        ),
                        explanation=[
                            BilingualText(
                                en=expl_en.strip() or "Lesson explanation.",
                                ur=expl_ur.strip() or "سبق کی وضاحت۔",
                            )
                        ],
                        worked_example=WorkedExample(
                            problem=BilingualText(
                                en=prob_en.strip() or "Example problem.",
                                ur=prob_ur.strip() or "مثال کا سوال۔",
                            ),
                            steps=[
                                BilingualText(
                                    en="Follow the lesson steps carefully.",
                                    ur="سبق کے مراحل غور سے دیکھیں۔",
                                )
                            ],
                            solution=BilingualText(
                                en=sol_en.strip() or "Example solution.",
                                ur=sol_ur.strip() or "مثال کا حل۔",
                            ),
                        ),
                    )
                    services.content.save_lesson_draft(
                        user, new_lesson, summary="Created new draft lesson in Admin Studio"
                    )
                    render_success_state(
                        f"Draft '{new_lesson.id}' saved. Review and publish it from the Curriculum tab."
                    )

    with tab_ai:
        snapshot = services.ai.get_budget_snapshot(user)
        st.json(snapshot)
        with st.form("admin_ai_budget_form"):
            kill_switch = st.checkbox(
                "Emergency AI Kill Switch (Pause all AI calls immediately)",
                value=snapshot["kill_switch_disabled"],
            )
            user_quota = st.number_input(
                "Daily Per-User AI Quota",
                min_value=0,
                max_value=500,
                value=int(snapshot["daily_user_quota"]),
            )
            global_quota = st.number_input(
                "Daily Global AI Quota",
                min_value=0,
                max_value=50000,
                value=int(snapshot["daily_global_quota"]),
            )
            default_sim_mode = st.selectbox(
                "Default Simulation Visual Mode (Admin Controlled)",
                options=["2D", "2.5D", "3D"],
                index=["2D", "2.5D", "3D"].index(
                    st.session_state.get("admin_sim_default_mode", "2.5D")
                ),
            )
            if st.form_submit_button("Update AI & Studio Settings", type="primary", icon=":material/tune:"):
                services.ai.set_kill_switch(user, kill_switch)
                services.ai.update_quotas(user, int(user_quota), int(global_quota))
                st.session_state["admin_sim_default_mode"] = default_sim_mode
                render_success_state("AI guardrails and Simulation Studio defaults updated.")
                st.rerun()

    with tab_analytics:
        overview = services.analytics.get_aggregate_overview(user)
        st.info("De-identified aggregate metrics only. Individual learner PII is not exposed here.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Published Lessons", overview["published_lessons"])
        m2.metric("Draft Lessons", overview["draft_lessons"])
        m3.metric("Total Attempts", overview["total_attempts"])
        m4.metric("Avg Score (%)", f"{overview['average_score_percent']:.1f}%")
        st.metric("AI Calls Today", overview["ai_calls_today"])
        st.metric("Open Safety Reports", overview["open_safety_reports"])

    with tab_audit:
        entries = services.content.list_audit_log(user, limit=50)
        if not entries:
            st.info("No curriculum edits recorded in this session yet.")
        else:
            for e in entries:
                st.markdown(
                    f"- `{e.created_at.strftime('%Y-%m-%d %H:%M UTC')}` • **{e.action.upper()}** "
                    f"`{e.lesson_id}` (v{e.version}) by `{e.actor_user_id}` — {e.summary}"
                )


if __name__ == "__main__":
    render()
