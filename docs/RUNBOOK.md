# Runbook

Commands run from the repository root unless a line says otherwise. Secrets are in `.env.local`, which git ignores.

## Is it working?

- Site: https://rolevani.vercel.app/api/py/health answers `{"status":"ok"}`, which also proves the database answers.
- Listings: the "Sources searched" line on the search page says when each source was last read.
- Refresh runs: `gh run list --workflow refresh.yml`

## Deploy

1. Merge to `main` once its checks are green.
2. If `api/migrations/` has a new file, apply it first, from `api/`: `MIGRATION_DATABASE_URL=... uv run python migrate.py`
3. `npx vercel deploy --prod --yes` from a clean checkout of `main`.

## Undo a deploy

`npx vercel rollback <address of an earlier deployment> --yes`

`npx vercel ls rolevani --prod` lists earlier ones. A rollback changes the site only, not the database, so migrations must keep working with the version before them. After a rollback, new deploys do not go live until you run `npx vercel promote <address>`.

## Refresh listings by hand

`gh workflow run refresh.yml`

A source that fails 12 times in a row is turned off and its openings close. Turn it on again on the admin page.

## Turn things off

The admin page has two switches: one stops every use of a model, and one stops sending email. Searching and drafting still work without models, by rules and a template.

## Save and restore the data

From `api/`, with the owner's database address:

```
MIGRATION_DATABASE_URL=... uv run python ../scripts/backup.py save rolevani.backup
MIGRATION_DATABASE_URL=... uv run python ../scripts/backup.py restore rolevani.backup
```

Restore only into an empty database that has the same migrations. The file holds personal data: keep it out of git and delete it after use. Neon can also go back to an earlier moment within its short history window.

## If a secret leaks

1. Revoke it where it was made: Neon, Google Cloud, Google AI Studio or Groq.
2. Make a new one and put it in `.env.local`, in Vercel (`npx vercel env`) and, for the database, in the GitHub secret `DATABASE_URL`.
3. Deploy again. A new `BETTER_AUTH_SECRET` signs everyone out. A new `TOKEN_ENCRYPTION_KEY` means that everyone must connect Gmail again.

## When a free limit is reached

| Service | What happens | What to do |
|---|---|---|
| Neon | The site shows an error until the next month | Refresh less often in `refresh.yml` |
| Vercel | The site is paused | Wait for the next month |
| Groq or Gemini | The other one is used, then rules and a template | Nothing |
| GitHub schedule | A refresh starts late or is skipped | Run it by hand |
