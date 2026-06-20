-- db/schema.sql
-- Postgres + pgvector schema for the viral reference bank.
-- Run once:  psql "$VRC_DB_URL" -f db/schema.sql
-- (Embedding dimension must match config.EMBED_DIM — 768 for nomic-embed-text.)

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS bank_entries (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_url     TEXT UNIQUE NOT NULL,
    play_count     BIGINT      NOT NULL,
    posted_at      TIMESTAMPTZ,
    niche          TEXT        NOT NULL,

    hook_text      TEXT,
    hook_embedding VECTOR(768),          -- nomic-embed-text
    script         TEXT,                  -- full transcript
    caption        TEXT,
    overlay_text   JSONB DEFAULT '[]',    -- list of on-screen text strings
    shot_list      JSONB DEFAULT '[]',

    -- categories: {hook_type, format, length_bucket, payoff_type, perf_tier}
    categories     JSONB DEFAULT '{}',

    media_path     TEXT,                  -- local path / object key to the file
    ingested_at    TIMESTAMPTZ DEFAULT now()
);

-- Approximate-NN index for cosine similarity (build after some rows exist).
CREATE INDEX IF NOT EXISTS bank_hook_embedding_idx
    ON bank_entries USING hnsw (hook_embedding vector_cosine_ops);

-- Helpful filter indexes.
CREATE INDEX IF NOT EXISTS bank_niche_idx ON bank_entries (niche);
CREATE INDEX IF NOT EXISTS bank_categories_idx ON bank_entries USING gin (categories);
