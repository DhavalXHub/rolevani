CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE feeds (
    id serial PRIMARY KEY,
    source text NOT NULL,
    slug text NOT NULL,
    company text,
    enabled boolean NOT NULL DEFAULT true,
    etag text,
    content_hash text,
    check_every interval NOT NULL DEFAULT '1 hour',
    next_check_at timestamptz NOT NULL DEFAULT now(),
    last_checked_at timestamptz,
    last_changed_at timestamptz,
    failures integer NOT NULL DEFAULT 0,
    last_error text,
    UNIQUE (source, slug)
);

CREATE TABLE listings (
    id bigserial PRIMARY KEY,
    feed_id integer NOT NULL REFERENCES feeds (id) ON DELETE CASCADE,
    external_id text NOT NULL,
    content_hash text NOT NULL,
    same_as bigint REFERENCES listings (id) ON DELETE SET NULL,
    company text NOT NULL,
    title text NOT NULL,
    description text NOT NULL,
    listing_url text NOT NULL,
    apply_url text NOT NULL,
    apply_email text,
    level text CHECK (level IN ('internship', 'fresher', 'experienced')),
    topics text[] NOT NULL DEFAULT '{}',
    location_text text NOT NULL DEFAULT '',
    cities text[] NOT NULL DEFAULT '{}',
    in_india boolean NOT NULL,
    workplace text CHECK (workplace IN ('remote', 'hybrid', 'office')),
    pay_status text NOT NULL CHECK (pay_status IN ('paid', 'unpaid', 'unstated')),
    pay_min integer,
    pay_max integer,
    pay_period text CHECK (pay_period IN ('month', 'year')),
    pay_quote text,
    duration_months numeric(4, 1),
    warnings jsonb NOT NULL DEFAULT '[]',
    posted_at timestamptz,
    deadline_at timestamptz,
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    closed_at timestamptz,
    search tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', title), 'A')
        || setweight(to_tsvector('simple', company), 'B')
        || setweight(to_tsvector('english', left(description, 8000)), 'D')
    ) STORED,
    UNIQUE (feed_id, external_id)
);

CREATE TABLE listing_places (
    listing_id bigint NOT NULL REFERENCES listings (id) ON DELETE CASCADE,
    city text NOT NULL,
    state text NOT NULL,
    lat double precision NOT NULL,
    lon double precision NOT NULL,
    PRIMARY KEY (listing_id, city, state)
);

CREATE TABLE collector_runs (
    id bigserial PRIMARY KEY,
    trigger text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    feeds_checked integer NOT NULL DEFAULT 0,
    feeds_failed integer NOT NULL DEFAULT 0,
    added integer NOT NULL DEFAULT 0,
    changed integer NOT NULL DEFAULT 0,
    closed integer NOT NULL DEFAULT 0
);

CREATE INDEX listings_open_by_date ON listings (posted_at DESC NULLS LAST, id DESC)
    WHERE closed_at IS NULL AND same_as IS NULL;
CREATE INDEX listings_search ON listings USING gin (search);
CREATE INDEX listings_topics ON listings USING gin (topics);
CREATE INDEX listings_same_as ON listings (same_as) WHERE same_as IS NOT NULL;
CREATE INDEX listings_match ON listings (lower(company), lower(title)) WHERE closed_at IS NULL;
CREATE INDEX listing_places_position ON listing_places (lat, lon);
CREATE INDEX feeds_due ON feeds (next_check_at) WHERE enabled;

GRANT USAGE ON SCHEMA public TO rolevani_app;
GRANT SELECT, INSERT, UPDATE ON feeds, listings, collector_runs TO rolevani_app;
GRANT SELECT, INSERT, DELETE ON listing_places TO rolevani_app;
GRANT DELETE ON listings TO rolevani_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO rolevani_app;
