# Security, Authorization & Child Safeguarding

## 1. Permission Matrix

| Capability | Guest | Student | Admin |
| :--- | :---: | :---: | :---: |
| Browse published subjects & lessons | Yes | Yes | Yes |
| Take diagnostic & practice (transient) | Yes | Yes | Yes |
| Persist attempts, mastery & bookmarks (own) | No | Yes | Yes |
| Read/update own profile (excluding `role`) | No | Yes | Yes |
| Read another user's private records | No | No | **No** |
| Use bounded AI Tutor / Advisory Eval | No | Yes | Yes |
| Read unpublished drafts or `answer_spec` | No | No | Yes |
| Create/edit/publish/archive curriculum | No | No | Yes |
| View aggregate analytics & `content_audit` | No | No | Yes |
| Configure AI kill switch & daily quotas | No | No | Yes |

## 2. Defense-in-Depth Controls
- **No Global Authenticated Client:** `repositories/supabase_client.py` instantiates a fresh `create_user_client(access_token)` per call; `@st.cache_resource` never stores user sessions.
- **No Service-Role Bypass:** Ordinary app operations never use a Supabase `service_role` key.
- **Role Self-Elevation Blocked Twice:** Rejected in Python (`reject_role_self_elevation`) AND in PostgreSQL (`trg_prevent_role_self_update` trigger + column-level `GRANT UPDATE`).
- **Answer Key Protection:** Raw `public.questions` is restricted to admins via RLS (`questions_admin_only`). Students/guests read only `public.questions_public` (view excluding `answer_spec` and `explanation_json`).
- **SECURITY DEFINER Audit:** `handle_new_user()`, `is_admin()`, and `get_admin_aggregate_analytics()` explicitly set `SET search_path = public` and check `is_admin()` where required.
- **Prompt Injection & PII Redaction:** Prompt templates separate trusted system rules from `<LEARNER_INPUT>` / `<LEARNER_ANSWER>`. Emails, CNICs, and Pakistani phone numbers are redacted before AI calls and logs.

## 3. Child Safeguarding Notice
- Ustaad AI collects **minimal data** (no age, home address, school name, CNIC, or unconsented audio/video recording).
- No peer-to-peer chat with strangers or external contact solicitation.
- Built-in **Safety Report** form and **Account Deletion Request** on the Profile page.
- **Important:** Before deploying publicly to children, operators MUST complete an independent legal, privacy, and child safeguarding review.
