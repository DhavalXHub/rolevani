-- A claim of its own, so that a live check and the background refresh never read the same feed at once.
ALTER TABLE feeds ADD COLUMN claimed_until timestamptz;
