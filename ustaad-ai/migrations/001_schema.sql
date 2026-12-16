-- Ustaad AI — Migration 001: Core Relational Schema
-- Target: Supabase PostgreSQL 15+
-- Run in order: 001_schema.sql -> 002_rls.sql -> 003_seed.sql

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Profiles (1:1 with Supabase auth.users)
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL DEFAULT 'Learner' CHECK (char_length(display_name) BETWEEN 1 AND 80),
    locale TEXT NOT NULL DEFAULT 'en' CHECK (locale IN ('en', 'ur')),
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
    accessibility JSONB NOT NULL DEFAULT '{"large_text": false, "high_contrast": false, "reduced_motion": false}'::jsonb,
    deletion_requested_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Curriculum hierarchy: subjects -> levels -> topics -> lessons -> questions
CREATE TABLE IF NOT EXISTS public.subjects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    title_json JSONB NOT NULL,
    description_json JSONB NOT NULL,
    sort_order INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.levels (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_id UUID NOT NULL REFERENCES public.subjects(id) ON DELETE CASCADE,
    slug TEXT NOT NULL,
    title_json JSONB NOT NULL,
    level_order INT NOT NULL CHECK (level_order >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (subject_id, slug)
);

CREATE TABLE IF NOT EXISTS public.topics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    level_id UUID NOT NULL REFERENCES public.levels(id) ON DELETE CASCADE,
    slug TEXT NOT NULL,
    title_json JSONB NOT NULL,
    sort_order INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (level_id, slug)
);

CREATE TABLE IF NOT EXISTS public.lessons (
    id TEXT PRIMARY KEY,
    topic_id UUID NOT NULL REFERENCES public.topics(id) ON DELETE CASCADE,
    subject_slug TEXT NOT NULL,
    level_slug TEXT NOT NULL,
    level_order INT NOT NULL DEFAULT 1,
    topic_slug TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    version INT NOT NULL DEFAULT 1 CHECK (version >= 1),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'archived')),
    prerequisites TEXT[] NOT NULL DEFAULT '{}',
    content_json JSONB NOT NULL,
    estimated_minutes INT NOT NULL DEFAULT 10 CHECK (estimated_minutes BETWEEN 1 AND 120),
    created_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.questions (
    id TEXT PRIMARY KEY,
    lesson_id TEXT NOT NULL REFERENCES public.lessons(id) ON DELETE CASCADE,
    question_set_version INT NOT NULL DEFAULT 1 CHECK (question_set_version >= 1),
    order_index INT NOT NULL DEFAULT 1,
    question_type TEXT NOT NULL CHECK (question_type IN ('mcq', 'true_false', 'numeric', 'short_text')),
    points INT NOT NULL DEFAULT 1 CHECK (points >= 1),
    prompt_json JSONB NOT NULL,
    options_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    hint_json JSONB,
    answer_spec JSONB NOT NULL,
    explanation_json JSONB NOT NULL,
    is_diagnostic BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Learner state: learning_paths, attempts, attempt_answers, mastery, bookmarks
CREATE TABLE IF NOT EXISTS public.learning_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    subject_slug TEXT NOT NULL,
    suggested_placement TEXT NOT NULL CHECK (suggested_placement IN ('beginner', 'developing', 'advancing')),
    diagnostic_score NUMERIC(5,2) NOT NULL CHECK (diagnostic_score BETWEEN 0 AND 100),
    current_lesson_id TEXT REFERENCES public.lessons(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, subject_slug)
);

CREATE TABLE IF NOT EXISTS public.attempts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    lesson_id TEXT NOT NULL REFERENCES public.lessons(id) ON DELETE RESTRICT,
    question_set_version INT NOT NULL DEFAULT 1,
    idempotency_key TEXT NOT NULL,
    earned_points INT NOT NULL CHECK (earned_points >= 0),
    total_points INT NOT NULL CHECK (total_points >= 0),
    score_percent NUMERIC(5,2) NOT NULL CHECK (score_percent BETWEEN 0 AND 100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS public.attempt_answers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    attempt_id UUID NOT NULL REFERENCES public.attempts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL REFERENCES public.questions(id) ON DELETE RESTRICT,
    submitted_value JSONB NOT NULL,
    is_correct BOOLEAN NOT NULL,
    earned_points INT NOT NULL CHECK (earned_points >= 0),
    max_points INT NOT NULL CHECK (max_points >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.mastery (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    lesson_id TEXT NOT NULL REFERENCES public.lessons(id) ON DELETE CASCADE,
    subject_slug TEXT NOT NULL,
    level_slug TEXT NOT NULL,
    attempts_count INT NOT NULL DEFAULT 0 CHECK (attempts_count >= 0),
    average_recent_score NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (average_recent_score BETWEEN 0 AND 100),
    recommended_action TEXT NOT NULL DEFAULT 'reinforce' CHECK (recommended_action IN ('remediate', 'reinforce', 'advance')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS public.bookmarks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    lesson_id TEXT NOT NULL REFERENCES public.lessons(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, lesson_id)
);

-- 4. AI governance, safety reporting, and admin audit
CREATE TABLE IF NOT EXISTS public.ai_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('tutor', 'evaluation', 'practice_generation')),
    usage_date DATE NOT NULL DEFAULT CURRENT_DATE,
    tokens_estimated INT NOT NULL DEFAULT 0 CHECK (tokens_estimated >= 0),
    status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'fallback', 'error', 'blocked')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.safety_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    lesson_id TEXT REFERENCES public.lessons(id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK (category IN ('unsafe_ai_reply', 'content_error', 'privacy_concern', 'harassment_or_abuse', 'other')),
    description TEXT NOT NULL CHECK (char_length(description) BETWEEN 5 AND 1000),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reviewed', 'resolved')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.content_audit (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_id TEXT NOT NULL REFERENCES public.lessons(id) ON DELETE CASCADE,
    actor_user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    action TEXT NOT NULL CHECK (action IN ('create', 'update', 'publish', 'unpublish', 'archive')),
    version INT NOT NULL CHECK (version >= 1),
    summary TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.app_settings (
    key TEXT PRIMARY KEY,
    value_json JSONB NOT NULL,
    updated_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 5. Indexes on foreign keys and hot query paths
CREATE INDEX IF NOT EXISTS idx_levels_subject_id ON public.levels(subject_id);
CREATE INDEX IF NOT EXISTS idx_topics_level_id ON public.topics(level_id);
CREATE INDEX IF NOT EXISTS idx_lessons_topic_id ON public.lessons(topic_id);
CREATE INDEX IF NOT EXISTS idx_lessons_status_subject ON public.lessons(status, subject_slug, level_order);
CREATE INDEX IF NOT EXISTS idx_questions_lesson_id ON public.questions(lesson_id, order_index);
CREATE INDEX IF NOT EXISTS idx_questions_diagnostic ON public.questions(is_diagnostic) WHERE is_diagnostic = TRUE;
CREATE INDEX IF NOT EXISTS idx_learning_paths_user_id ON public.learning_paths(user_id);
CREATE INDEX IF NOT EXISTS idx_attempts_user_lesson ON public.attempts(user_id, lesson_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_attempt_answers_attempt_id ON public.attempt_answers(attempt_id);
CREATE INDEX IF NOT EXISTS idx_attempt_answers_user_id ON public.attempt_answers(user_id);
CREATE INDEX IF NOT EXISTS idx_mastery_user_id ON public.mastery(user_id);
CREATE INDEX IF NOT EXISTS idx_bookmarks_user_id ON public.bookmarks(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_usage_user_date ON public.ai_usage(user_id, usage_date);
CREATE INDEX IF NOT EXISTS idx_ai_usage_date ON public.ai_usage(usage_date);
CREATE INDEX IF NOT EXISTS idx_safety_reports_status ON public.safety_reports(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_content_audit_lesson ON public.content_audit(lesson_id, created_at DESC);

-- 6. Automatic updated_at trigger
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_lessons_updated_at ON public.lessons;
CREATE TRIGGER trg_lessons_updated_at
    BEFORE UPDATE ON public.lessons
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_questions_updated_at ON public.questions;
CREATE TRIGGER trg_questions_updated_at
    BEFORE UPDATE ON public.questions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_learning_paths_updated_at ON public.learning_paths;
CREATE TRIGGER trg_learning_paths_updated_at
    BEFORE UPDATE ON public.learning_paths
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_mastery_updated_at ON public.mastery;
CREATE TRIGGER trg_mastery_updated_at
    BEFORE UPDATE ON public.mastery
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7. Auto-create student profile when a Supabase Auth user signs up
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, display_name, locale, role)
    VALUES (
        NEW.id,
        COALESCE(NULLIF(trim(NEW.raw_user_meta_data->>'display_name'), ''), 'Learner'),
        CASE WHEN NEW.raw_user_meta_data->>'locale' = 'ur' THEN 'ur' ELSE 'en' END,
        'student'
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 8. Block self-elevation of profiles.role from non-privileged sessions
CREATE OR REPLACE FUNCTION public.prevent_role_self_update()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF NEW.role IS DISTINCT FROM OLD.role THEN
        IF current_user NOT IN ('postgres', 'supabase_admin')
           AND COALESCE(current_setting('request.jwt.claim.role', true), '') <> 'service_role' THEN
            RAISE EXCEPTION 'Role cannot be self-updated; provision admins via trusted SQL.'
                USING ERRCODE = '42501';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_prevent_role_self_update ON public.profiles;
CREATE TRIGGER trg_prevent_role_self_update
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.prevent_role_self_update();
