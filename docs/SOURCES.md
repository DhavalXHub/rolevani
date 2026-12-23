# Sources

Checked on 2026-12-23 against each provider's own pages. "Not stated" means the pages were read and did not say.

## In use

| Source | Permission | Limit | Attribution | Storage | Reference |
|---|---|---|---|---|---|
| Greenhouse job board API | Public read endpoint, no key. Built for showing a company's jobs elsewhere | Not stated; may be rate limited | Not required. We link to the employer's page | Not stated | https://docs.greenhouse.io/job-board.html |
| Lever postings API | Public read endpoint, no key. The docs say published postings "may be scraped by third parties" | Not stated for reads | Not required. We link to the employer's page | Not stated | https://github.com/lever/postings-api |
| Ashby posting API | Public read endpoint, no key. Listings with `isListed: false` must be reached by direct link only, so we skip them | Not stated | Not required. We link to the employer's page | Not stated | https://developers.ashbyhq.com/docs/public-job-posting-api |
| SmartRecruiters posting API | Public. The docs do not say plainly whether reads need a key; reads without one returned HTTP 200 | Not stated | Not required. We link to the employer's page | Not stated | https://developers.smartrecruiters.com/docs/posting-api |
| Recruitee offers API | Public read endpoint, no security declared | Not stated; we saw HTTP 429 at 12 parallel requests, so we use 2 | Not required. We link to the employer's page | Not stated | https://docs.recruitee.com/reference/offers |
| Remotive API | Public, no key. Must not be passed on to other job sites or used to collect sign-ups | About 4 requests a day advised; more than 2 a minute is blocked | Name Remotive and link to the Remotive URL | Not stated. Listings arrive 24 hours late | https://github.com/remotive-com/remote-jobs-api |
| Workable account feed (built, no company listed yet) | Documented public endpoint for one company's jobs, no key | Not stated; we use 2 connections and a pause | Not required. We link to the employer's page | Not stated | https://help.workable.com/hc/en-us/articles/115012771647 |
| Himalayas API | Terms, clause 113: may be shown "on your own job board" without asking. Must not be passed on to other job boards or published as JobPosting data | No key needed; the keyless limit is not published, so we read one page at a time with a pause, every 3 hours | A visible Himalayas link, and its apply link unchanged | Caching expected; remove jobs once they expire | https://himalayas.app/terms |

Remotive listings stay visible to guests, because hiding them behind sign-up would break its terms.

## Not in use

| Source | Reason |
|---|---|
| Adzuna | Its terms describe a free key, but sign-up on 2026-12-23 offered 25 test calls and then asked for a card and a paid plan |
| Careerjet | Its terms forbid building an independent job database, and it does not support hosts without a fixed IP address |
| Jobicy | Its terms allow this use, but about 40 of 1,535 listings suited India on 2026-12-23, so it was not worth another source |
| Arbeitnow | European jobs |
| The Muse | Its API pages refused to load, so its terms could not be checked |
| Jooble | No API terms found that allow reuse, and the site terms forbid republishing without written permission |
| JSearch | Its data comes from LinkedIn, Indeed and Glassdoor, which this project does not collect from |
| LinkedIn, Internshala, Naukri, Unstop, Wellfound, Indeed, Glassdoor | No open API for this use. The app only links to their search pages |

## Services

| Service | Free limit used for planning | At the limit |
|---|---|---|
| Vercel Hobby | 1M function calls, 4 CPU-hours, 360 GB-hours memory, 100 GB transfer a month | Paused, never billed |
| Neon Free | 100 compute hours, 1 GB storage, 5 GB transfer a month | Suspended until the next month, never billed |
| Gemini free tier | Varies by model; shown only inside AI Studio. Google may use the content to improve its products | HTTP 429 |
| Groq free plan | The docs list 100 requests a day for Whisper and for each text model, without clearly naming the plan | HTTP 429 |
| Gmail API | Unverified app: 100 test users, and access expires after 7 days | Sign-in must be repeated |
| GitHub Actions | Free for public repositories | Schedules can be delayed |

Links: [Vercel](https://vercel.com/docs/plans/hobby), [Neon](https://neon.com/docs/introduction/plans), [Gemini](https://ai.google.dev/gemini-api/docs/pricing), [Groq](https://console.groq.com/docs/rate-limits), [Google app audience](https://support.google.com/cloud/answer/15549945).
