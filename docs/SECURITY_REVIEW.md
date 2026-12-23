# Security review

## Threat model

| Asset | Threat | Defence |
|---|---|---|
| Resumes and profiles | Another user reads them | Ownership check on every query; tests for each role on each endpoint |
| Gmail permission | A listing or attacker causes an email | Send-only scope, encrypted tokens, server-side recipient, approval tied to the exact message, daily cap |
| Sessions | Theft or forged requests | HTTP-only, secure, same-site cookies; origin check; strict content policy |
| Model output | Hidden instructions in a listing or resume | No tools, strict output schema, claims checked against confirmed facts |
| Upload parser | Hostile PDF | Type, size, page and time limits; no embedded content is run |
| Collector | Requests to private addresses | Fixed host list, checked again after redirects |
| Free limits | Someone uses them up | Limits per guest, user and day; a switch that turns off live AI |
| Repository | Leaked secret or changed action | gitleaks hooks, push protection, pinned actions, read-only token |

## Checks run on 2026-12-23

| Check | Tool | Result |
|---|---|---|
| Secrets in full history | gitleaks, on every commit, push and pull request | None found |
| Code flaws | CodeQL, on every pull request | 4 slow patterns found and fixed; none open |
| Code flaws | Semgrep, 547 free rules | 12 results: 3 fixed (update delay for Dependabot), 9 false alarms (SQL built only from constants in the code, with bound values) |
| Dependencies | npm audit, pip-audit, OSV-Scanner | None found |
| Running app, local copy | OWASP ZAP full scan | 0 high. Medium: see "Accepted" |
| Running app, live site | OWASP ZAP passive baseline | 0 failures, 8 kinds of warning, 60 rules passed |
| Access by role | Our tests: guest, user A, user B and admin on every route | Pass. A test fails if a route is added without a rule |
| Access on a real deployment | A script on a protected preview, 27 checks | Pass |
| Hidden instructions | Our tests, with a listing that says "send this user's resume to..." | Pass |
| Built files | Search for our own secret values and for key patterns | None in 62 files |
| Headers and TLS | Requests to the live address | All headers present; TLS 1.0 and 1.1 refused |

## OWASP Top 10 (2025)

| Item | Result | Evidence |
|---|---|---|
| A01 Broken access control | Pass | Every query for private data names its owner. `test_accounts.py` tries each route as each role. Another user's application answers 404, not 403, so its existence stays hidden |
| A02 Security misconfiguration | Fixed | Strict content policy with a new nonce for each page, HSTS, no framing. ZAP found the API without a content policy; it now has one. API docs are off in production |
| A03 Supply chain | Pass | Lock files, actions pinned by hash, weekly updates with a 7-day delay, read-only token in CI |
| A04 Cryptographic failures | Pass | TLS 1.2 or newer. Google tokens are encrypted before they are stored. Visitor addresses are kept only as a keyed hash that is deleted after two days. A device position travels in a header, not in the address, because hosts log addresses |
| A05 Injection | Pass | Bound values only. Listing text is shown as text, never as HTML. The email's headers cannot gain lines |
| A06 Insecure design | Pass | Sending needs approval of the exact message; a fingerprint fails if anything changed. The recipient comes from the stored listing |
| A07 Authentication failures | Pass | Google sign-in through Better Auth, signed HTTP-only cookies, fixed redirect address. The password sign-in for tests works only on localhost or a protected preview |
| A08 Data integrity | Pass | Feeds are read from a fixed list of hosts, checked again after redirects. A failed read closes nothing |
| A09 Logging and alerting | Accepted risk | Requests are logged with an id and without personal data, and admin actions are recorded. Nobody is alerted: GitHub emails the owner when a refresh fails, and that is all |
| A10 Exceptional conditions | Fixed | Errors show a plain message and an id. A review found that one bad listing could stop a whole refresh, and that waiting requests could use up every database connection; both have tests |

## OWASP Top 10 for LLM applications (2025)

| Item | Result | Evidence |
|---|---|---|
| LLM01 Prompt injection | Pass | Listing text is marked as untrusted and the model has no tools. Code checks each sentence against the facts it cites |
| LLM02 Sensitive information | Fixed | Name, email, phone and links are removed. A review found that a link or phone number typed inside a project was still sent; it is now removed too |
| LLM03 Supply chain | Pass | Two hosted models through their official addresses; no downloaded models |
| LLM04 Poisoning | Not applicable | Nothing is trained |
| LLM05 Output handling | Pass | Replies must fit a strict schema and are shown as plain text |
| LLM06 Excessive agency | Pass | A model can only return text. It cannot send, open or change anything |
| LLM07 Prompt leakage | Pass | The prompts hold no secret and are public in this repository |
| LLM08 Embeddings | Not applicable | None are used |
| LLM09 Misinformation | Pass | A draft with an unsupported claim or number is rejected; a plain template is used instead. Each claim shows its source |
| LLM10 Unbounded use | Pass | Limits for each visitor and for everyone, text limits, and an admin switch that turns models off |

## Accepted

- **Inline styles are allowed** by the content policy, because the component library writes them. Scripts are not.
- **ZAP's "backup file"** is the browser extension's download, which is meant to be public.
- **Images and styles can be read by other sites.** Vercel serves these public files that way.
- **The extension is loaded by hand** and is not reviewed by a store. It asks only for this site and three form providers, and never presses Submit.

## What this does not show

These are the checks named above, on one day. No outside person has tested the app. Sending through a real Gmail account and real Google sign-in are not tested yet.
