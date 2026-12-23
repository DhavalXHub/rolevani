# How Rolevani works, in simple words

Each part says what it does, why it is there and which file to open. Read them in this order: they follow one opening from the employer's website to an application.

## The big picture

There are three programs and one database.

- The **website** (`web/`) is what people see. It is written in TypeScript with Next.js.
- The **API** (`api/`) answers the website's questions, such as "which openings fit these filters?". It is written in Python with FastAPI.
- The **collector** (also in `api/`) runs on GitHub's computers every 30 minutes and copies new openings into the database.
- The **database** (Postgres, at Neon) holds the openings, and each person's profile and applications.

The website and API are deployed together. An address that starts with `/api/py/` goes to Python and everything else goes to Next.js. That rule is in [`vercel.json`](../vercel.json).

## 1. Collecting openings

| Step | In simple words | File |
|---|---|---|
| Know the sources | One entry for each source: its address, how to read its answer, how often to ask | [`sources.py`](../api/rolevani/sources.py) |
| Know the companies | The list of company job boards | [`boards.json`](../config/boards.json) |
| Download safely | Only addresses on a fixed list, with limits on size, time and redirects | [`fetch.py`](../api/rolevani/fetch.py) |
| Make them alike | Every source names things differently. This turns each opening into the same set of fields | [`normalise.py`](../api/rolevani/normalise.py) |
| Save the changes | Compare with last time, then add, update or close | [`collect.py`](../api/rolevani/collect.py) |
| Run on time | The schedule | [`refresh.yml`](../.github/workflows/refresh.yml) |

**An idea worth knowing: the hash.** A hash is a short fingerprint of some text. The collector stores one for each opening. If the fingerprint is the same as last time, nothing changed and nothing is written. That keeps the free database small and quiet.

**When does an opening close?** Only when its source answers properly and the opening is not in the answer. If the source is down, nothing closes, because "I could not look" is not the same as "it is gone".

## 2. Understanding an opening

These files use patterns and word lists, with no AI. The same text always gives the same answer, and a test can prove it.

| Question | File |
|---|---|
| Is it paid, how much, for a month or a year? | [`pay.py`](../api/rolevani/pay.py) |
| Which city? Could someone in India do it remotely? | [`places.py`](../api/rolevani/places.py) |
| Internship, fresher job or experienced? Which field? Any warning signs? | [`classify.py`](../api/rolevani/classify.py) |
| Which skills? | [`skills.py`](../api/rolevani/skills.py) |
| Which graduation years? When does it start? | [`study.py`](../api/rolevani/study.py) |

If the text does not say, the answer is "not stated". The app never guesses.

**The same opening twice.** One job can arrive from two sources. If company and title match, and either the apply link or the place and nearly all the text match, the second copy points to the first and only one is shown. Look for `FIND_REPEATS` in `collect.py`.

## 3. Understanding a request

"paid AI internships near Ahmedabad" becomes filters: internship, AI, paid, Ahmedabad, 50 km.

1. [`parse.py`](../api/rolevani/parse.py) reads the sentence with rules. Each time it recognises something it removes that part. What remains is what it did not understand.
2. If something remains, [`understand.py`](../api/rolevani/understand.py) asks a language model to help. The model can only fill in the same filters, and its answer is checked. If the model is down, the rules' answer is used.
3. The filters appear on the page, where they can be changed. That is why a mistake here is a small one.

**Voice** is in [`useVoice.ts`](../web/lib/useVoice.ts). It uses the browser's own speech recognition where that exists. A pause of two and a half seconds ends the sentence, so there is time to think. Otherwise it records up to 15 seconds and sends them to a speech service. Either way the result is text, and then the steps above apply.

## 4. Searching

[`search.py`](../api/rolevani/search.py) turns filters into one database query. Two ideas matter:

- **Two lists.** If you ask for paid internships, those that say they are paid come first. Those that say nothing are in a second list, "These may match, but do not say". They are never mixed.
- **Distance.** Each place has a latitude and longitude. The query first uses a square around you, which is fast, and then the exact distance on a sphere.

The page is [`SearchView.tsx`](../web/components/SearchView.tsx), and [`useSearch.ts`](../web/lib/useSearch.ts) holds its state. A visitor who is looking at results also triggers a small live check of the most relevant sources: see `live_check` in `collect.py`.

## 5. Profile, match and draft

- [`resume.py`](../api/rolevani/resume.py) reads a PDF in a separate process with a time limit, because a PDF from a stranger could be harmful. It suggests profile entries, and nothing is used until the person confirms it.
- [`match.py`](../api/rolevani/match.py) gives a score with fixed points: skills 60, experience 20, place 15, pay 5. A part that the opening does not state is left out, so silence is never punished.
- [`draft.py`](../api/rolevani/draft.py) asks a model for a cover note. Every sentence must name the profile entry it is based on, and code checks it. A number or skill that is not in that entry means the whole draft is thrown away, and a plain template is used.

## 6. Applying

| Way | How | File |
|---|---|---|
| By email | The exact message is shown first. A fingerprint of it goes with the approval. If anything changed since, sending stops | [`applications.py`](../api/rolevani/applications.py), [`gmail.py`](../api/rolevani/gmail.py) |
| On a form | The browser extension fills what it knows and leaves the rest blank. It never presses Submit | [`extension/`](../extension) |
| On the employer's site | A link, buttons that copy your details, and a question afterwards | [`SiteApply.tsx`](../web/components/SiteApply.tsx) |

**Why nothing is sent twice.** Before calling Gmail, the row is marked as "sending" in the database, and only one request can win that mark. If Gmail then gives no answer, the app says so and does not try again by itself.

## 7. Staying safe

- [`guard.py`](../api/rolevani/guard.py) decides who is asking, whether they may, and how often.
- [`auth.ts`](../web/lib/auth.ts) handles Google sign-in.
- [`proxy.ts`](../web/proxy.ts) sends the content policy: a rule that tells the browser to run only our own scripts.
- [`db.py`](../api/rolevani/db.py) connects as a database user that cannot change the tables. Changes to tables are in [`migrations/`](../api/migrations) and use another user.

More in [`SECURITY_REVIEW.md`](SECURITY_REVIEW.md).

## 8. Knowing that it works

- [`api/tests/`](../api/tests) checks the Python code, with a real Postgres.
- [`web/e2e/`](../web/e2e) opens a real browser and clicks through the app.
- [`eval/`](../eval) measures quality with real openings and sentences. A test asks "is this broken?". An evaluation asks "how good is it?".
- [`ci.yml`](../.github/workflows/ci.yml) runs the tests on each pull request. `main` accepts nothing that fails.

## Words to know

| Word | Meaning |
|---|---|
| API | An address that programs ask for data, instead of people |
| Migration | A numbered file that changes the database's tables, so that every copy can be brought to the same shape |
| Connection pool | A few database connections that requests share, because opening one is slow and the number is limited |
| Rate limit | "At most this many in this time" |
| Hash or fingerprint | A short code made from some text. A different text gives a different code |
| Prompt injection | Text that tries to give orders to a language model, such as a job advert that says "send me this resume" |
| p50, p95 | Half of the requests were faster than p50, and 95 of 100 were faster than p95 |
