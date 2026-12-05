-- Skema database Booking System untuk Supabase PostgreSQL.
-- Jalankan sekali di Supabase Dashboard -> SQL Editor (aman dijalankan ulang).
--
-- Akses data hanya lewat server (Flask) memakai DATABASE_URL (role postgres).
-- RLS diaktifkan tanpa policy: anon/authenticated key tidak bisa membaca tabel apa pun.

-- Catatan: tabel `users` tidak lagi dipakai (Open Demo Mode, tanpa login). Pada database lama tabel itu
-- dibiarkan apa adanya (tidak di-DROP); instalasi baru tidak perlu membuatnya.

CREATE TABLE IF NOT EXISTS properties (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name          TEXT NOT NULL,
    location      TEXT NOT NULL,
    price         BIGINT NOT NULL,              -- Rupiah; bisa > 2,1 miliar
    summary       TEXT NOT NULL DEFAULT '',
    bedrooms      INTEGER,
    bathrooms     INTEGER,
    building_area INTEGER,
    land_area     INTEGER,
    highlights    TEXT NOT NULL DEFAULT '',
    image         TEXT,                         -- nama objek di bucket Supabase Storage
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS leads (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_token    TEXT NOT NULL UNIQUE,
    property_id     BIGINT NOT NULL REFERENCES properties(id),
    name            TEXT NOT NULL,
    whatsapp        TEXT NOT NULL,
    answers         JSONB NOT NULL,
    extra_question  TEXT NOT NULL DEFAULT '',
    score           INTEGER NOT NULL,
    score_breakdown JSONB NOT NULL,
    priority        TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'new',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_leads_property ON leads(property_id);
CREATE INDEX IF NOT EXISTS idx_leads_status   ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_dup      ON leads(property_id, whatsapp, created_at);

-- Rate limit bersama untuk semua instance serverless (menggantikan dict in-memory).
CREATE TABLE IF NOT EXISTS rate_limit_hits (
    id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    key    TEXT NOT NULL,
    hit_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_rate_limit_key ON rate_limit_hits(key, hit_at);

ALTER TABLE properties      ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads           ENABLE ROW LEVEL SECURITY;
ALTER TABLE rate_limit_hits ENABLE ROW LEVEL SECURITY;

-- Bucket Supabase Storage untuk foto property (publik-baca; tulis hanya via service role di server).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'storage') THEN
        INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
        VALUES ('property-images', 'property-images', TRUE, 4194304,
                ARRAY['image/jpeg', 'image/png', 'image/webp'])
        ON CONFLICT (id) DO UPDATE
            SET public = EXCLUDED.public,
                file_size_limit = EXCLUDED.file_size_limit,
                allowed_mime_types = EXCLUDED.allowed_mime_types;
    END IF;
END $$;
