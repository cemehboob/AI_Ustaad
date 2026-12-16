# Deployment Guide (GitHub + Streamlit Community Cloud + Supabase)

## 1. Prepare Supabase
1. Create a Supabase project in your nearest region (e.g. `ap-south-1` / Mumbai or `ap-southeast-1` / Singapore for low latency to Pakistan).
2. In **SQL Editor**, run:
   - `migrations/001_schema.sql`
   - `migrations/002_rls.sql`
   - `migrations/003_seed.sql`
3. In **Authentication → URL Configuration**, add your Streamlit Community Cloud URL as the Site URL and Redirect URL.
4. Copy **Project URL** and **anon public key** from **Project Settings → API**. Do **not** put the `service_role` key into Streamlit secrets.

## 2. Push to GitHub
```bash
git init
git add .
git commit -m "Initial Ustaad AI vertical slice"
git branch -M main
git remote add origin https://github.com/<your-org>/<your-repo>.git
git push -u origin main
```
Verify `.gitignore` excludes `.env`, `.streamlit/secrets.toml`, and `.venv/`.

## 3. Deploy on Streamlit Community Cloud
1. Sign in to [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. Click **New app** → select your repository, branch `main`, and main file path `ustaad-ai/app.py` (or `app.py` if repo root is `ustaad-ai`).
3. Under **Advanced settings**:
   - Select **Python 3.12**.
   - Paste your secrets in TOML format (matching `.streamlit/secrets.toml.example`).
4. Click **Deploy** and wait for the build to finish.

## 4. Post-Deployment Verification
1. Open the public URL on a 320px–390px mobile viewport and desktop browser.
2. Toggle English ↔ Urdu and confirm RTL layout and preserved lesson state.
3. Complete the 9-question diagnostic as a Guest.
4. Create a Student account, submit a practice quiz, refresh the page, and confirm progress persists in Supabase.
5. Confirm AI gracefully shows "Unavailable" when `AI_ENABLED = "false"` and core learning works normally.

## 5. Swapping or Disabling AI Providers
In Streamlit Community Cloud **App Settings → Secrets**:
- **Disable AI completely:** set `AI_ENABLED = "false"` and `AI_PROVIDER = "disabled"`.
- **Use Groq:** set `AI_ENABLED = "true"`, `AI_PROVIDER = "groq"`, `GROQ_API_KEY = "..."`, `GROQ_MODEL = "llama-3.1-8b-instant"`.
- **Use Gemini:** set `AI_ENABLED = "true"`, `AI_PROVIDER = "gemini"`, `GEMINI_API_KEY = "..."`, `GEMINI_MODEL = "gemini-2.0-flash"`.

## 6. Quota & Free-Tier Notice
Streamlit Community Cloud, Supabase, Groq, and Gemini free tiers are subject to provider quota and pricing changes and are not guaranteed to remain free indefinitely. Keep `AI_DAILY_USER_QUOTA` and `AI_DAILY_GLOBAL_QUOTA` conservative.
