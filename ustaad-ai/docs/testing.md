# Testing & Manual QA Matrix

## 1. Automated Pytest Suites
Run all suites from `ustaad-ai/`:
```bash
pytest -v
```
- `tests/unit/test_scoring_and_adaptation.py` — Deterministic MCQ, True/False, Decimal+tolerance, Urdu digits, Unicode NFC Urdu short text, zero denominator, placement & mastery heuristics.
- `tests/unit/test_ai_providers_and_fallback.py` — Disabled adapter, Groq & Gemini mock transports, provider 503 error fallback, daily quotas, admin kill switch, PII redaction, safeguarding flags.
- `tests/integration/test_learning_flow.py` — Seed manifest parity (9 lessons, 45 questions, 9 diagnostic items), guest diagnostic, student practice + idempotency + progress reload + bookmarks, auth logout/reset, admin draft → publish → audit log.
- `tests/security/test_rbac_and_isolation.py` — Cross-user isolation, admin blocked from private learner browsing, role self-elevation denial, unpublished draft & answer key hiding, SQL RLS static audit.

## 2. Manual QA Matrix

| # | Scenario | Expected Result |
| :-: | :--- | :--- |
| 1 | Open Welcome on 320px mobile width | No horizontal overflow, touch targets ≥44px, readable contrast |
| 2 | Switch English ↔ Urdu on a Lesson page | `dir="rtl"` activates, same lesson stays open, progress preserved |
| 3 | Complete Diagnostic as Guest | Shows Beginner/Developing/Advancing + non-grade disclaimer |
| 4 | Submit Practice twice rapidly | Idempotency key prevents duplicate persisted attempt |
| 5 | Ask Ustaad with AI disabled | Shows clear unavailable notice + lesson Worked Example fallback |
| 6 | Sign up as new user | Assigned `student` role; Admin Studio is inaccessible |
| 7 | Keyboard-only navigation (Tab / Enter / Space) | Visible focus outline on all buttons, radios, and inputs |
| 8 | Live Supabase RLS test (2 accounts) | Account B gets empty/403 querying Account A's `attempts` or `profiles` |
