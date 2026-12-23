-- When an opening starts, and which graduation years it is for. Both stay empty when the listing does not say.
ALTER TABLE listings ADD COLUMN start_at date, ADD COLUMN graduation_years smallint[];
