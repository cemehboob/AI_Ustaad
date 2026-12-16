"""Profile, Accessibility Settings, Safety Reporting, and Account Data Controls."""

from __future__ import annotations

import streamlit as st

from components.feedback import render_error_state, render_privacy_banner, render_success_state
from components.language import set_locale, t
from components.navigation import render_shell, set_current_user
from models.schemas import AccessibilityPrefs, Locale, SafetyReportInput


def render() -> None:
    services, user, locale = render_shell("profile")

    st.title(t("nav_profile", locale))
    render_privacy_banner(locale)

    st.subheader(
        "ترجیحات اور رسائی (Accessibility)"
        if locale == Locale.UR
        else "Language & Accessibility Settings"
    )
    with st.form("profile_settings_form"):
        display_name = st.text_input(
            "Display Name / نام",
            value=user.display_name,
            disabled=user.is_guest,
            key="prof_display_name",
        )
        chosen_loc = st.selectbox(
            "Preferred Language / ترجیحی زبان",
            options=[Locale.EN.value, Locale.UR.value],
            index=0 if locale == Locale.EN else 1,
            format_func=lambda c: "English" if c == "en" else "اردو (Urdu)",
            key="prof_locale",
        )
        large_text = st.checkbox(
            "Large text / بڑا فونٹ", value=user.accessibility.large_text
        )
        high_contrast = st.checkbox(
            "High contrast / زیادہ کنٹراسٹ", value=user.accessibility.high_contrast
        )
        reduced_motion = st.checkbox(
            "Reduced motion / کم حرکت", value=user.accessibility.reduced_motion
        )
        save_btn = st.form_submit_button(
            "ترتیبات محفوظ کریں" if locale == Locale.UR else "Save Preferences",
            type="primary",
            icon=":material/save:",
            use_container_width=True,
        )
        if save_btn:
            new_loc = Locale.UR if chosen_loc == "ur" else Locale.EN
            new_prefs = AccessibilityPrefs(
                large_text=large_text,
                high_contrast=high_contrast,
                reduced_motion=reduced_motion,
            )
            user.accessibility = new_prefs
            set_locale(new_loc)
            if user.is_authenticated and user.user_id:
                try:
                    updated = services.profile_repo.update_own_profile(
                        user,
                        user.user_id,
                        {
                            "display_name": display_name,
                            "locale": new_loc,
                            "accessibility": new_prefs,
                        },
                    )
                    user.display_name = str(updated["display_name"])
                    set_current_user(user)
                    render_success_state("Profile preferences saved.")
                except Exception as exc:
                    render_error_state(str(exc))
            else:
                set_current_user(user)
                render_success_state("Session accessibility preferences updated.")
            st.rerun()

    st.divider()
    st.subheader(
        "حفاظتی یا مواد کی شکایت درج کریں"
        if locale == Locale.UR
        else "Report a Safety or Content Issue"
    )
    with st.form("safety_report_form"):
        category = st.selectbox(
            "Category / زمرہ",
            options=[
                "content_error",
                "unsafe_ai_reply",
                "privacy_concern",
                "harassment_or_abuse",
                "other",
            ],
        )
        description = st.text_area(
            "Describe the issue (do not include personal contact info) / مسئلہ بیان کریں",
            max_chars=1000,
        )
        send_report = st.form_submit_button(
            "رپورٹ بھیجیں" if locale == Locale.UR else "Submit Safety Report",
            icon=":material/flag:",
            use_container_width=True,
        )
        if send_report:
            try:
                payload = SafetyReportInput(
                    category=category,  # type: ignore[arg-type]
                    description=description,
                    lesson_id=st.session_state.get("active_lesson_id"),
                )
                services.safety.submit_report(user, payload)
                render_success_state(
                    "Thank you. Your report has been logged for review."
                )
            except Exception as exc:
                render_error_state(f"Could not submit report: {exc}")

    if user.is_authenticated and user.user_id:
        st.divider()
        st.subheader(
            "اکاؤنٹ ڈیٹا کنٹرول" if locale == Locale.UR else "Account Data Controls"
        )
        st.caption(
            "You can request deletion of your account and learning records at any time."
        )
        if st.button(
            "Request Account Deletion",
            key="prof_delete_request_btn",
            icon=":material/delete_forever:",
            use_container_width=True,
        ):
            services.profile_repo.request_account_deletion(user, user.user_id)
            render_success_state(
                "Deletion request recorded. An administrator will complete account removal in Supabase Auth."
            )


if __name__ == "__main__":
    render()
