# Ustaad AI (استاد AI)

Bilingual **English / Urdu (RTL)** foundational self-learning platform built for out-of-school and financially underserved learners in Pakistan.

> **Scope & Transparency Note:** This is a hackathon-first vertical slice with complete executable code, original bilingual curriculum (3 subjects × 3 levels = 9 lessons, 45 scored questions), deterministic scoring, Supabase PostgreSQL + RLS migrations, and optional AI adapters. Before public deployment to minors, complete a formal legal, privacy, and child safeguarding review.

## Key Capabilities (P0)
- **Bilingual English & Urdu (RTL):** Live language switching preserves active lesson identity and learner progress; proper `dir="rtl"` layout and mixed-script inputs.
- **Guest & Student Modes:** Guests can browse all published lessons, take the 9-question diagnostic, and practice with instant deterministic scoring. Signed-in students persist progress, mastery, bookmarks, and use bounded AI help.
- **Deterministic Objective Scoring:** MCQ (stable option IDs), True/False (booleans), Numeric (`Decimal` + tolerance + Urdu digits `۰-۹`), and Short Text (Unicode NFC + accepted alternatives). LLMs are **never** used to decide objective correctness.
- **Optional AI Tutor & Advisory Evaluation:** Configurable Groq / Gemini / Disabled adapters behind a Python `Protocol`/`ABC`, with daily per-user and global quotas, admin kill switch, PII redaction, and honest worked-example fallbacks when AI is disabled or unavailable.
- **Role-Based Access Control (RBAC) & Supabase RLS:** Enforced in both Python service functions and PostgreSQL RLS policies. Students cannot self-elevate to admin, read unpublished drafts, read answer keys (`questions_public` view), or access another student's data.

## Quickstart (Local Development)

### 1. Prerequisites
- Python 3.12+ (recommended: Python 3.12; tested on 3.12 / 3.13 / 3.14)
- A free [Supabase](https://supabase.com) project (optional for local guest/demo testing; required for persistent cloud auth & database)

### 2. Create Virtual Environment & Install Dependencies
```bash
cd ustaad-ai
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure Secrets (Optional for Local Demo, Required for Cloud Persistence)
```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
cp .env.example .env
```
Edit `.streamlit/secrets.toml` with your `SUPABASE_URL` and `SUPABASE_ANON_KEY`. Leave `AI_PROVIDER = "disabled"` and `AI_ENABLED = "false"` to run 100% without AI keys, or set `groq` / `gemini` with your API key. **Never commit `.streamlit/secrets.toml` or `.env`.**

### 4. Apply Supabase Migrations & Seed Content
Open your Supabase Dashboard → **SQL Editor** and run in exact order:
1. `migrations/001_schema.sql`
2. `migrations/002_rls.sql`
3. `migrations/003_seed.sql`

To provision your first administrator manually (trusted SQL only):
```sql
UPDATE public.profiles
SET role = 'admin'
WHERE id = (SELECT id FROM auth.users WHERE email = 'your-admin@example.com');
```

### 5. Run the Application
```bash
streamlit run app.py
```

### 6. Run Automated Tests
```bash
pytest -v
```

## Deploying to Streamlit Community Cloud
See [docs/deployment.md](docs/deployment.md) for step-by-step GitHub + Streamlit Community Cloud deployment, secrets configuration, and post-deploy verification.

> **Cost & Free-Tier Disclaimer:** Streamlit Community Cloud, Supabase, Groq, and Gemini free tiers and rate limits can change at any time and are **not** guaranteed perpetually free. Paid AI usage is never enabled without deliberate administrator configuration.

## Documentation Index
- [Deployment Guide](docs/deployment.md)
- [Security & Child Safeguarding](docs/security.md)
- [API, Providers & Schema Reference](docs/api.md)
- [Backup, Restore & Rollback](docs/backup.md)
- [Testing & Manual QA Matrix](docs/testing.md)
- [Troubleshooting](docs/troubleshooting.md)
