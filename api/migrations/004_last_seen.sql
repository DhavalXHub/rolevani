-- Lets the refresh delete accounts that nobody has used for 12 months.
ALTER TABLE "user" ADD COLUMN last_seen_at timestamptz NOT NULL DEFAULT now();
