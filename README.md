# Rolevani

Say what you want. See every opening we can find, newest first. Apply with your details ready.

**Live: https://rolevani.vercel.app** (no sign-in needed to search)

![A voice search: "remote software internships" is spoken, becomes filters, and shows results](docs/voice-search.gif)

Rolevani searches internships and jobs for students and freshers in India. It reads several public job sources, puts them in one list and says plainly what an advert leaves out.

## The problem

Openings are spread over hundreds of company job boards. Many adverts do not say what they pay, and lists mix those with paid ones. Old openings stay visible after they close. And each application asks for the same details again.

## What it does

- **Search by voice or text.** "paid AI internships near Ahmedabad" becomes filters that you can see and change. "only remote ones" then changes the same search. Spelling mistakes and some Hindi are understood.
- **Honest results.** Newest first. Pay is quoted from the advert. Openings that do not state something you asked for are in a second list, never mixed with the first.
- **Fresh.** Sources are read every 30 minutes, and the most relevant ones again while you look. Repeats are merged and removed openings close.
- **Nearby.** Distances from 5 to 500 km around a city, or around you.
- **Match score.** Fixed points for skills, experience, place and pay, with the reason for each.
- **Drafts you can check.** Each claim shows the profile entry it comes from. A claim without one is rejected.
- **Three ways to apply.** By email from your own Gmail, on Greenhouse, Lever and Ashby forms with a browser extension, or on the employer's site with copy buttons. Nothing is sent or submitted without you.
- **A tracker**, warnings about signs of a scam, and export and deletion of your data.

| Search | Details | Phone |
|---|---|---|
| ![Search results in columns](docs/images/search.png) | ![One opening with its pay and warnings](docs/images/details.png) | ![Search on a phone](docs/images/phone.png) |

## How it works

```mermaid
flowchart LR
  S[Public job sources] --> C[Collector<br>GitHub Actions, every 30 min]
  C --> D[(Postgres)]
  B[Browser] --> W[Website<br>Next.js]
  B --> A[API<br>FastAPI]
  A --> D
  A -. live check .-> S
  A -. words the rules do not know,<br>drafts, speech .-> M[Gemini and Groq]
  A -. approved email .-> G[Gmail]
  X[Browser extension] -. fills .-> F[Application form]
```

```mermaid
flowchart LR
  T[Spoken or typed sentence] --> R[Rules]
  R -->|all understood| F[Filters]
  R -->|words left over| L[Language model] --> V[Checked against the same filters] --> F
  F --> Q[One database query] --> Y[Says it fits]
  Q --> U[May fit, does not say]
```

| Part | Choice | Why |
|---|---|---|
| Website | Next.js, React, TypeScript, Astryx | The first results come with the page, so it is quick on a phone |
| API and collector | Python, FastAPI | Good at text, places and PDFs. Both use the same code |
| Database | Postgres on Neon | Text search, filters and distance in one query |
| Sign-in | Better Auth with Google | Sessions stay in our own database |
| Models | Gemini and Groq, free tiers | Helpers only. Search works without them |
| Hosting | Vercel and GitHub Actions | Free, and nothing here can bill |

More: [architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md), [design](docs/DESIGN.md).

## Sources

Greenhouse, Lever, Ashby, SmartRecruiters, Himalayas and Remotive, through their public feeds and within their terms. Recruitee is read too, but its one company has nothing for India at the moment. Workable can be read, but no company from it is on the list yet. Permissions, limits and the sources left out are in [SOURCES.md](docs/SOURCES.md).

LinkedIn, Internshala, Naukri, Unstop, Wellfound, Indeed and Glassdoor are **not** collected from. The app only links to their own search pages.

## How well it works

| Test, on 2026-12-23 | Result |
|---|---|
| Requests read fully right, 55 test sentences | 51 (92.7%), or 49 (89.1%) without a model |
| Pay read right, 60 test adverts | 60. The first score was 56; the four were then fixed |
| Results that fit, top ten of 32 searches | 253 of 289 (87.5%) |
| Same filters from a spoken sentence, 40 synthetic clips | 32 (80%) |
| Form fields, 21 local copies | 103 filled right, 48 rightly left blank, none wrong |
| Shown as open but gone at the source | 0 of 2,371 |
| From a sentence to results, on the public site | 451 ms at p50, 880 ms at p95 |
| Lighthouse on a phone | 97 speed, 100 accessibility |

At that time the site had 5,321 openings: 225 internships, 260 jobs for freshers, and others that ask for experience or do not say. Around Ahmedabad there were 96, with 1 internship.

**The expected answers were drafted by an AI assistant and not yet checked by a person, and the voice clips are synthetic.** [EVALUATION.md](docs/EVALUATION.md) has every score, how each was measured and seventeen real failures.

## Security

Every private query names its owner, and a test tries each route as a guest, two users and an admin. Listings, resumes and model output are treated as untrusted. Google tokens are encrypted, and secrets are kept out of git by a hook and by GitHub.

gitleaks, CodeQL, Semgrep, npm audit, pip-audit, OSV-Scanner and OWASP ZAP found no open critical or high problem on 2026-12-23. No outside person has tested it. [SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) says what was checked and what was accepted. To report a problem, see [SECURITY.md](SECURITY.md).

## Folders

```
web/         website, sign-in and browser tests (web/e2e)
api/         API, collector, migrations and tests
extension/   browser extension that fills application forms
eval/        evaluation sets and the scripts that score them
config/      company job boards
scripts/     backup, speed, live check and build helpers
docs/        everything written down
```

New to the code? Start with [LEARN.md](docs/LEARN.md).

## Run it yourself

You need Node 22, Python 3.12, [uv](https://docs.astral.sh/uv/) and an empty Postgres database.

1. Copy `.env.example` to `.env.local` and fill in the values it explains.
2. Create the tables, from `api/`: `MIGRATION_DATABASE_URL=... uv run python migrate.py`
3. Load openings, from `api/`: `DATABASE_URL=... uv run python -m rolevani.collect`
4. Install the website, from `web/`: `npm ci`
5. Start both, from the root: `npx vercel dev`

## Tests

```bash
cd api && uv run pytest && uv run ruff check . && uv run mypy .
cd web && npm run lint && npm run typecheck && npm run build && npm run test:e2e
```

The tests need `TEST_DATABASE_URL` and `TEST_MIGRATION_DATABASE_URL`, for a database that they may empty. [`ci.yml`](.github/workflows/ci.yml) shows the full setup.

## Known problems

- Few openings are local. Small employers rarely publish an open job feed.
- Few internships state their pay.
- While Google has not verified the app, only invited test users can send from it, and they must connect Gmail again every 7 days.
- Indian place names are often misheard, and small towns are missing.
- GitHub can start a scheduled refresh late.

The full list is in [PROGRESS.md](docs/PROGRESS.md).

## Next

People checking the evaluation labels, real voice recordings, more local sources with permission, alerts for new matches, and search in Hindi and Gujarati.

## Rights

All rights reserved. You may read this code on GitHub, but no licence to use it is given. Built by its owner with an AI coding assistant.
