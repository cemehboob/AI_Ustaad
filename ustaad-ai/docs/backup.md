# Backup, Restore, Rollback & Secret Rotation

## 1. Supabase Database Backup & Restore
- **Logical backup (pg_dump):**
  ```bash
  pg_dump "$SUPABASE_DB_URL" --schema=public --no-owner --no-acl -f ustaad_backup_$(date +%Y%m%d).sql
  ```
- **Restore to a staging project:**
  ```bash
  psql "$STAGING_DB_URL" -f ustaad_backup_YYYYMMDD.sql
  ```
- **Automated backups:** Enable Supabase daily backups (Pro tier) or schedule encrypted `pg_dump` exports to private object storage before public launch.

## 2. Migration Rollback Strategy
- Always test new migrations on a staging Supabase project first.
- Keep migrations additive where possible (add nullable columns/tables before removing old ones).
- To roll back curriculum seed data without touching learner records:
  - Revert lesson status to `draft` or `archived` in Admin Studio (preserving foreign-key integrity with `attempts`).
  - Never `TRUNCATE public.lessons` in production because `attempts` references `lessons(id) ON DELETE RESTRICT`.

## 3. Secret Rotation
1. Rotate `GROQ_API_KEY` or `GEMINI_API_KEY` in the provider console.
2. Update the key in Streamlit Community Cloud **App Settings → Secrets** (or local `.streamlit/secrets.toml`).
3. Reboot the Streamlit app and verify AI status on the Dashboard.
4. Revoke the old key immediately after verifying the new key works.
5. If `SUPABASE_ANON_KEY` is rotated in Supabase, update `SUPABASE_ANON_KEY` in secrets and redeploy.

## 4. Adding New Original Questions & Lessons
1. Add bilingual content to `data/en/<subject>.json` and `data/ur/<subject>.json` with matching `id` fields and update `data/seed_manifest.json`.
2. Or create a Draft lesson in **Admin Studio**, review the bilingual preview, and click **Publish** (automatically logged in `content_audit`).
3. Never copy copyrighted question banks or IELTS materials.
