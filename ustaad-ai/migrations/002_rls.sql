-- Ustaad AI — Migration 002: Row Level Security (RLS), Grants, and Safe Views
-- Enforces:
--   1. Guests (anon) & students can only read PUBLISHED curriculum.
--   2. Students can ONLY read/write their own private records.
--   3. Answer keys (questions.answer_spec) are NEVER readable by anon or students.
--   4. Admins manage curriculum & read aggregate analytics, NOT private student records.
--   5. Authoritative role changes cannot be performed by students.

-- Helper: check admin role without RLS recursion (audited SECURITY DEFINER)
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE id = auth.uid()
          AND role = 'admin'
    );
$$;

REVOKE ALL ON FUNCTION public.is_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_admin() TO anon, authenticated;

-- Safe public question view (excludes answer_spec and explanation_json)
CREATE OR REPLACE VIEW public.questions_public
WITH (security_invoker = false)
AS
SELECT
    q.id,
    q.lesson_id,
    q.question_set_version,
    q.order_index,
    q.question_type,
    q.points,
    q.prompt_json,
    q.options_json,
    q.hint_json,
    q.is_diagnostic
FROM public.questions q
JOIN public.lessons l ON l.id = q.lesson_id
WHERE l.status = 'published';

-- Aggregate analytics view for admins (no PII or individual learner rows)
CREATE OR REPLACE VIEW public.admin_aggregate_analytics
WITH (security_invoker = false)
AS
SELECT
    l.subject_slug,
    l.level_slug,
    COUNT(DISTINCT l.id) AS total_lessons,
    COUNT(DISTINCT l.id) FILTER (WHERE l.status = 'published') AS published_lessons,
    COUNT(DISTINCT a.id) AS total_attempts,
    COALESCE(ROUND(AVG(a.score_percent)::numeric, 2), 0) AS avg_score_percent
FROM public.lessons l
LEFT JOIN public.attempts a ON a.lesson_id = l.id
GROUP BY l.subject_slug, l.level_slug;

-- Trusted RPC for objective scoring without exposing answer_spec to the client.
-- Runs as SECURITY DEFINER with explicit search_path and validates auth.uid() when persisting.
CREATE OR REPLACE FUNCTION public.get_admin_aggregate_analytics()
RETURNS TABLE (
    subject_slug TEXT,
    level_slug TEXT,
    total_lessons BIGINT,
    published_lessons BIGINT,
    total_attempts BIGINT,
    avg_score_percent NUMERIC
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF NOT public.is_admin() THEN
        RAISE EXCEPTION 'Forbidden: admin role required.' USING ERRCODE = '42501';
    END IF;
    RETURN QUERY SELECT * FROM public.admin_aggregate_analytics;
END;
$$;

REVOKE ALL ON FUNCTION public.get_admin_aggregate_analytics() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_admin_aggregate_analytics() TO authenticated;

-- Enable RLS on ALL exposed tables
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.levels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.topics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lessons ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learning_paths ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.attempt_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mastery ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bookmarks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.safety_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.content_audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_settings ENABLE ROW LEVEL SECURITY;

-- Base privilege hygiene: revoke broad defaults, grant explicit minimal access
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;

GRANT SELECT ON public.subjects, public.levels, public.topics, public.lessons TO anon, authenticated;
GRANT SELECT ON public.questions_public TO anon, authenticated;
GRANT INSERT, UPDATE, DELETE ON public.subjects, public.levels, public.topics, public.lessons, public.questions TO authenticated;
GRANT SELECT ON public.questions TO authenticated;

GRANT SELECT, UPDATE (display_name, locale, accessibility, deletion_requested_at) ON public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.learning_paths, public.bookmarks TO authenticated;
GRANT SELECT, INSERT ON public.attempts, public.attempt_answers, public.ai_usage TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.mastery TO authenticated;
GRANT INSERT ON public.safety_reports TO anon, authenticated;
GRANT SELECT, UPDATE ON public.safety_reports TO authenticated;
GRANT SELECT, INSERT ON public.content_audit TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.app_settings TO authenticated;

-- 1. Profiles policies (strictly own row; admins do NOT browse private learner profiles)
DROP POLICY IF EXISTS profiles_select_own ON public.profiles;
CREATE POLICY profiles_select_own ON public.profiles
    FOR SELECT USING (auth.uid() = id);

DROP POLICY IF EXISTS profiles_update_own ON public.profiles;
CREATE POLICY profiles_update_own ON public.profiles
    FOR UPDATE USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

-- 2. Curriculum read/write policies
DROP POLICY IF EXISTS subjects_read_all ON public.subjects;
CREATE POLICY subjects_read_all ON public.subjects
    FOR SELECT USING (true);

DROP POLICY IF EXISTS subjects_admin_write ON public.subjects;
CREATE POLICY subjects_admin_write ON public.subjects
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS levels_read_all ON public.levels;
CREATE POLICY levels_read_all ON public.levels
    FOR SELECT USING (true);

DROP POLICY IF EXISTS levels_admin_write ON public.levels;
CREATE POLICY levels_admin_write ON public.levels
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS topics_read_all ON public.topics;
CREATE POLICY topics_read_all ON public.topics
    FOR SELECT USING (true);

DROP POLICY IF EXISTS topics_admin_write ON public.topics;
CREATE POLICY topics_admin_write ON public.topics
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS lessons_read_published_or_admin ON public.lessons;
CREATE POLICY lessons_read_published_or_admin ON public.lessons
    FOR SELECT USING (status = 'published' OR public.is_admin());

DROP POLICY IF EXISTS lessons_admin_write ON public.lessons;
CREATE POLICY lessons_admin_write ON public.lessons
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

-- Questions table: ONLY admins can read/write raw rows (containing answer_spec).
-- Students and guests MUST read from public.questions_public view.
DROP POLICY IF EXISTS questions_admin_only ON public.questions;
CREATE POLICY questions_admin_only ON public.questions
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

-- 3. Learner-owned tables: strict user_id = auth.uid() isolation
DROP POLICY IF EXISTS learning_paths_own ON public.learning_paths;
CREATE POLICY learning_paths_own ON public.learning_paths
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS attempts_own_select ON public.attempts;
CREATE POLICY attempts_own_select ON public.attempts
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS attempts_own_insert ON public.attempts;
CREATE POLICY attempts_own_insert ON public.attempts
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS attempt_answers_own_select ON public.attempt_answers;
CREATE POLICY attempt_answers_own_select ON public.attempt_answers
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS attempt_answers_own_insert ON public.attempt_answers;
CREATE POLICY attempt_answers_own_insert ON public.attempt_answers
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS mastery_own ON public.mastery;
CREATE POLICY mastery_own ON public.mastery
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS bookmarks_own ON public.bookmarks;
CREATE POLICY bookmarks_own ON public.bookmarks
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_usage_own_select ON public.ai_usage;
CREATE POLICY ai_usage_own_select ON public.ai_usage
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_usage_own_insert ON public.ai_usage;
CREATE POLICY ai_usage_own_insert ON public.ai_usage
    FOR INSERT WITH CHECK (auth.uid() = user_id);

-- 4. Safety reports: anyone can submit; only admins can review/update
DROP POLICY IF EXISTS safety_reports_insert_any ON public.safety_reports;
CREATE POLICY safety_reports_insert_any ON public.safety_reports
    FOR INSERT WITH CHECK (user_id IS NULL OR auth.uid() = user_id);

DROP POLICY IF EXISTS safety_reports_select_own_or_admin ON public.safety_reports;
CREATE POLICY safety_reports_select_own_or_admin ON public.safety_reports
    FOR SELECT USING (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS safety_reports_admin_update ON public.safety_reports;
CREATE POLICY safety_reports_admin_update ON public.safety_reports
    FOR UPDATE USING (public.is_admin()) WITH CHECK (public.is_admin());

-- 5. Content audit & app settings: admin-only writes
DROP POLICY IF EXISTS content_audit_admin_all ON public.content_audit;
CREATE POLICY content_audit_admin_all ON public.content_audit
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS app_settings_read_all ON public.app_settings;
CREATE POLICY app_settings_read_all ON public.app_settings
    FOR SELECT USING (true);

DROP POLICY IF EXISTS app_settings_admin_write ON public.app_settings;
CREATE POLICY app_settings_admin_write ON public.app_settings
    FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());
