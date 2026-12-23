-- Added early for a search idea that was not needed.
DROP EXTENSION IF EXISTS vector;

-- Sign-in tables, in the shape Better Auth expects.
CREATE TABLE "user" (
    id text PRIMARY KEY,
    name text NOT NULL,
    email text NOT NULL UNIQUE,
    "emailVerified" boolean NOT NULL DEFAULT false,
    image text,
    "createdAt" timestamptz NOT NULL DEFAULT now(),
    "updatedAt" timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE session (
    id text PRIMARY KEY,
    token text NOT NULL UNIQUE,
    "userId" text NOT NULL REFERENCES "user" ON DELETE CASCADE,
    "expiresAt" timestamptz NOT NULL,
    "ipAddress" text,
    "userAgent" text,
    "createdAt" timestamptz NOT NULL DEFAULT now(),
    "updatedAt" timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX session_by_user ON session ("userId");
CREATE TABLE account (
    id text PRIMARY KEY,
    "userId" text NOT NULL REFERENCES "user" ON DELETE CASCADE,
    "accountId" text NOT NULL,
    "providerId" text NOT NULL,
    "accessToken" text,
    "refreshToken" text,
    "idToken" text,
    "accessTokenExpiresAt" timestamptz,
    "refreshTokenExpiresAt" timestamptz,
    scope text,
    password text,
    "createdAt" timestamptz NOT NULL DEFAULT now(),
    "updatedAt" timestamptz NOT NULL DEFAULT now(),
    UNIQUE ("providerId", "accountId")
);
CREATE INDEX account_by_user ON account ("userId");
CREATE TABLE verification (
    id text PRIMARY KEY,
    identifier text NOT NULL,
    value text NOT NULL,
    "expiresAt" timestamptz NOT NULL,
    "createdAt" timestamptz NOT NULL DEFAULT now(),
    "updatedAt" timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX verification_identifier ON verification (identifier);

-- What a signed-in user keeps. Everything goes when the user is deleted.
CREATE TABLE profiles (
    user_id text PRIMARY KEY REFERENCES "user" ON DELETE CASCADE,
    facts jsonb NOT NULL,
    confirmed_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE resumes (
    user_id text PRIMARY KEY REFERENCES "user" ON DELETE CASCADE,
    filename text NOT NULL,
    content bytea NOT NULL CHECK (length(content) <= 2097152),
    sha256 text NOT NULL,
    consented_at timestamptz NOT NULL,
    uploaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE applications (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id text NOT NULL REFERENCES "user" ON DELETE CASCADE,
    listing_id bigint REFERENCES listings ON DELETE SET NULL,
    -- A copy of the listing, so that it stays readable after the source removes it.
    snapshot jsonb NOT NULL,
    status text NOT NULL DEFAULT 'interested'
        CHECK (status IN ('interested', 'prepared', 'applied', 'interview', 'offer', 'closed')),
    subject text NOT NULL DEFAULT '',
    note text NOT NULL DEFAULT '',
    answers jsonb NOT NULL DEFAULT '[]',
    claims jsonb NOT NULL DEFAULT '[]',
    drafted_by text,
    private_notes text NOT NULL DEFAULT '',
    -- Set before the message goes to Gmail and never cleared after a possible send, so nothing is sent twice.
    send_started_at timestamptz,
    sent_at timestamptz,
    sent jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, listing_id)
);
CREATE INDEX applications_listing ON applications (listing_id);
CREATE TABLE application_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id bigint NOT NULL REFERENCES applications ON DELETE CASCADE,
    what text NOT NULL,
    at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX application_events_application ON application_events (application_id);

-- Limits, switches and the admin record. Guests are counted by a keyed hash of their address, never the address.
CREATE TABLE usage_counts (
    who text NOT NULL,
    action text NOT NULL,
    window_start timestamptz NOT NULL,
    used integer NOT NULL DEFAULT 1,
    PRIMARY KEY (who, action, window_start)
);
CREATE TABLE settings (
    name text PRIMARY KEY,
    value jsonb NOT NULL
);
INSERT INTO settings (name, value) VALUES ('ai_enabled', 'true'), ('sending_enabled', 'true');
CREATE TABLE audit_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    admin_id text NOT NULL,
    what text NOT NULL,
    detail jsonb NOT NULL DEFAULT '{}',
    at timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON "user", session, account, verification, profiles, resumes,
    applications, application_events, usage_counts TO rolevani_app;
GRANT SELECT, UPDATE ON settings TO rolevani_app;
-- The app may add to the admin record but never change or remove it.
GRANT SELECT, INSERT ON audit_log TO rolevani_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO rolevani_app;
