# Architecture

One Vercel project serves a Next.js app and a FastAPI app. A scheduled GitHub Actions job collects listings and writes them to Neon Postgres.

| Part | Job |
|---|---|
| `web` pages (Next.js, Astryx) | Search, Interested, Apply, Tracker, Profile |
| Better Auth route (Next.js) | Google sign-in and sessions, stored in Postgres |
| FastAPI | Search, profile, drafting, sending, tracking, admin. Checks the session itself on every protected request |
| Collector (Python, GitHub Actions) | Fetches feeds, cleans listings, merges duplicates, closes removed ones |
| Extension (Manifest V3) | Fills employer forms from the confirmed profile |

## Collecting

fetch, validate, convert to one schema, clean text, classify, extract pay and duration, locate, merge, store.

The collector keeps a hash of each feed and of each listing. An unchanged feed causes no listing writes. A listing is closed when its source returns a complete, successful response without it. A failed fetch closes nothing.

## Searching

text, rule-based parser, filter schema, SQL, ranking. A model is called only when the rules leave words unexplained, and its output is checked against the same schema. Filters run in the database.

## Trust boundaries

1. Listing text, resumes and pasted text are data. They are never placed where a model would read them as instructions, and models have no tools.
2. The collector fetches only from a fixed list of API hosts.
3. The recipient of an application email is read from the stored listing on the server, never from the request or a model.
4. The app's database role cannot change the schema. Migrations use another role.

## Free-limit budget

Planned use must stay below 70% of each limit.

| Resource | Limit a month | Estimate | Share |
|---|---|---|---|
| Neon compute | 100 CU-hours | 48 refreshes a day at 8 minutes awake (3 working, 5 before sleep) x 30 days x 0.25 CU = 48, plus 2 hours of visits a day x 0.25 CU = 15. Total 63 | 63% |
| Neon storage | 1 GB | 15,000 listings x 12 KB with indexes = 180 MB | 18% |
| Neon transfer | 5 GB | Refresh reads hashes only: 15,000 x 100 bytes x 1,440 runs = 2.2 GB. Searches: 10,000 x 60 KB = 0.6 GB. Total 2.8 GB | 56% |
| Vercel CPU | 4 hours | 20,000 calls x 150 ms = 0.8 hours | 21% |
| Vercel calls | 1M | 100,000 | 10% |
| Vercel transfer | 100 GB | 10,000 visits x 1 MB = 10 GB | 10% |

Compute is the tightest limit, so each run checks only the feeds that are due, and the collector reads the hashes for those feeds alone. The admin page compares real use with this table.
