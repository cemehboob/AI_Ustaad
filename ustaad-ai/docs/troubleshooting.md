# Troubleshooting

## 1. "Local demo auth mode active" Banner
- **Cause:** `SUPABASE_URL` or `SUPABASE_ANON_KEY` is missing or still uses placeholder values.
- **Fix:** Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and enter your real Supabase Project URL and anon key, then restart Streamlit.

## 2. AI Helper Shows "Unavailable"
- **Cause:** `AI_ENABLED` is `"false"`, `AI_PROVIDER` is `"disabled"`, the provider API key is missing, daily quota is exhausted, or the Admin Kill Switch is enabled.
- **Fix:** Core lessons, worked examples, and deterministic scoring continue working normally. To enable AI, set `AI_ENABLED = "true"`, `AI_PROVIDER = "groq"` (or `"gemini"`), and add the corresponding API key in secrets.

## 3. Supabase RLS Permission Denied on `questions`
- **Cause:** A student/anon client queried `public.questions` directly instead of `public.questions_public`.
- **Fix:** This is intentional security behavior! Students must read from `public.questions_public` so `answer_spec` is never exposed.

## 4. Cannot Elevate User to Admin from UI
- **Cause:** Role self-elevation is intentionally blocked in both Python and PostgreSQL (`trg_prevent_role_self_update`).
- **Fix:** Provision admins manually in the Supabase SQL Editor:
  ```sql
  UPDATE public.profiles SET role = 'admin' WHERE id = '<user-uuid>';
  ```

## 5. ModuleNotFoundError When Running `pytest` or `streamlit run`
- **Fix:** Ensure your virtual environment is activated and run commands from inside the `ustaad-ai/` directory:
  ```bash
  cd ustaad-ai
  source .venv/bin/activate
  pytest -v
  streamlit run app.py
  ```
