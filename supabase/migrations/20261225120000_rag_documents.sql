-- Apply in one transaction. Roll back the application first and retain this
-- table for recovery. Dropping it would irreversibly remove upload metadata.
SET LOCAL lock_timeout = '5s';

CREATE TABLE public.documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL CHECK (btrim(title) <> ''),
    uploaded_user uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    filename text NOT NULL UNIQUE CHECK (btrim(filename) <> '')
);

COMMENT ON COLUMN public.documents.uploaded_user IS
    'Verified Supabase user ID. NULL for legacy imports or deleted accounts.';
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.documents FROM PUBLIC, anon, authenticated;
REVOKE ALL ON SEQUENCE public.documents_id_seq FROM PUBLIC, anon, authenticated;
