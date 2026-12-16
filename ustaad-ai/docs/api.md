# API, Architecture, and Schema Reference

## 1. Architectural Boundaries
- **Presentation (`app.py`, `pages/*.py`, `components/*.py`):** Streamlit UI, bilingual RTL rendering, accessible forms. No raw SQL or vendor API calls.
- **Services (`services/*.py`):** Auth, RBAC-enforced content management, deterministic scoring, adaptation heuristics, progress, AI orchestration, child safety, and aggregate analytics.
- **Providers (`providers/*.py`):** `AIProviderProtocol` / `BaseAIProvider` with `GroqAIProvider`, `GeminiAIProvider`, and `DisabledAIProvider`.
- **Repositories (`repositories/*.py`):** Per-user Supabase JWT client factory (`create_user_client`) + local bilingual JSON seed store.

## 2. Entity Relationships
- `auth.users` (1:1) → `public.profiles` (`role` default `'student'`)
- `subjects` (1:N) → `levels` (1:N) → `topics` (1:N) → `lessons` (1:N) → `questions`
- `profiles` (1:N) → `learning_paths`, `attempts`, `mastery`, `bookmarks`, `ai_usage`, `safety_reports`
- `attempts` (1:N) → `attempt_answers`
- `profiles` (admin) → `content_audit`

## 3. External APIs Used
1. **Supabase Auth & PostgREST** (`SUPABASE_URL`, `SUPABASE_ANON_KEY`) — per-user JWT authentication and RLS-protected tables/views.
2. **Groq Chat Completions API** (`https://api.groq.com/openai/v1/chat/completions`) — optional JSON-structured AI Tutor / Evaluation / Draft Practice.
3. **Google Gemini REST API** (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) — optional JSON-structured AI Tutor / Evaluation / Draft Practice.

## 4. Configurable Heuristics (Not Validated Pedagogy)
- **Diagnostic Placement:** `0–39%` Beginner, `40–74%` Developing, `75–100%` Advancing (capped at Developing if any core subject is `< 40%`).
- **Mastery (Latest 3 Attempts):** `< 60%` Remediate, `60–79%` Reinforce, `>= 80%` Advance (when prerequisites are satisfied).
