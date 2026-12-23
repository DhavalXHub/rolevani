# Progress

**Done:** every must-have feature, the evaluation, hardening, six find-and-fix rounds, and a deployment that was checked on its public address.
**Waiting for the owner:** two checks that need a Google login. The steps are at the end.

## Definition of done

Proof was collected on 2026-12-23. Times are UTC.

- [x] **A guest can search internships and jobs by voice and typing on the public URL, with no login.** `node ../scripts/check_live.mjs https://rolevani.vercel.app <folder>`, run at 16:21 from `web/`:

```
ok   openings show without signing in
ok   phone: search and no sideways scroll
ok   the page asks sources for changes (live check requested)
ok   typed search (38 openings)
ok   results are newest first, and missing dates come last
ok   sorting by pay puts the highest first
ok   paid search never shows unstated pay as a match (50 paid, 166 do not say)
ok   voice search gives filters and results (Remote software internships.)
ok   a follow-up changes the search
ok   nearby search around Ahmedabad (95 openings)
ok   a filter can be removed
ok   no results offers changes with counts (Look at remote openings (4))
ok   links open the original pages (jobs.smartrecruiters.com 200)
ok   someone who is not signed in reaches no private data
14 passed, 0 failed
```

- [ ] **Background refresh has run successfully on schedule at least three times, and live checks work.** Live checks work: see above. Seven refreshes finished without an error on 2026-12-23, but all were started by hand. GitHub had not yet started one by its schedule, which has been in the repository since 13:22. [Scheduled runs](https://github.com/DhavalXHub/rolevani/actions/workflows/refresh.yml?query=event%3Aschedule).
- [x] **The find-and-fix loop met its exit rule, by its limit.** The rule is two clean rounds in a row, or a stop after six. Six rounds ran. The last three found nothing critical or high, but one, one and two medium problems, so there were never two clean rounds. All were fixed. See [AUDIT.md](AUDIT.md).
- [x] **Results are sorted correctly, and unknown pay and dates are labelled.** The live check above, and the browser test "sorting by pay and by oldest, with missing dates last". Of 26 live adverts compared with their sources, 25 matched in full. The advert page of the other one refused the script, but its feed matched.
- [x] **Each apply method works, and nothing is sent without approval.** Tested with stand-ins, never a real employer: `test_email_goes_out_once_and_only_as_approved`, the browser tests for email, form and on-site applications, and 21 local copies of forms with 0 fields wrong and none submitted. Sending through a real Gmail account is one of the owner's two checks.
- [x] **Every source in use has recorded permission.** See [SOURCES.md](SOURCES.md).
- [x] **The interface meets the design standard.** Final screenshots: [search](images/search.png), [details](images/details.png), [phone](images/phone.png), and with a test user on a local copy [apply](images/apply.png), [apply, dark](images/apply-dark.png), [profile](images/profile.png), [interested](images/interested.png), [tracker](images/tracker.png). Lighthouse on the live site: 97 speed and 100 accessibility on a phone, 100 and 100 on a desktop.
- [x] **No critical or high security finding is open, and access tests pass for every role.** [ZAP on a local copy and on the live site](https://github.com/DhavalXHub/rolevani/actions/runs/51378831302): 0 failures. CodeQL, Dependabot and secret alerts: 0 open. Routes are tried as a guest, two users and an admin. See [SECURITY_REVIEW.md](SECURITY_REVIEW.md).
- [x] **`main` is protected, one person has write access, and the README is complete.** The rule "Protect main" needs a pull request and ten green checks, and nobody can bypass it. The only collaborator is the owner; there are no invitations or deploy keys.
- [x] **CI is green, gitleaks is clean, and no service has billing enabled.** [CI runs on `main`](https://github.com/DhavalXHub/rolevani/actions/workflows/ci.yml?query=branch%3Amain). `gitleaks git`: "no leaks found". Vercel answers plan `hobby` with no payment method, and Neon answers plan `free`.
- [x] **This file lists every known problem that we found.** Below.

## Known problems

**Needs the owner**

- Google sign-in does not work until `https://rolevani.vercel.app/api/auth/callback/google` is an authorised redirect address in Google Cloud. Real sign-in and one real application email are therefore not tested.
- The merge commits on `main` show the owner's personal email address as author, because GitHub signs merges with the account's address. "Keep my email addresses private" in GitHub's email settings stops this for new merges. Removing it from old ones means rewriting the protected history, which is the owner's decision.

**Openings**

- Few are local. Around Ahmedabad there are 96, with 1 internship. Small employers rarely publish an open feed.
- Few state their pay: 50 of 225 internships do.
- Most internships come from one source, Himalayas. If it stops, about four in five disappear.
- A quiet company is read again only every six hours. An open search checks the most relevant ones sooner.
- Remotive's openings arrive a day late, by its own rules.

**Reading and searching**

- Indian city names are often misheard: 32 of 40 synthetic clips gave the right filters. No real voices were tested.
- The browser's own speech recognition on Android was changed after a review, but not tried on a real phone.
- Towns under 40,000 people, such as Mundra, are not known.
- "Second year" assumes a course of four years.
- "Data analyst" also shows data engineers, and "content writing" shows video editors.
- The labels behind all scores were drafted by an AI assistant and not checked by a person.

**The review rounds**

- The goal of two rounds in a row without a medium problem was not met in six rounds. Details are in `AUDIT.md`. Everything found was fixed, but more unusual wording will be misread.

**Applying**

- Until Google verifies the app, only invited test users can send from it, at most 100, and they connect Gmail again every 7 days. Everyone else gets a filled-in Gmail window.
- The extension is loaded by hand and was tested on local copies of forms, not on real employers' pages. Some real forms will be filled only in part.

**Running it**

- GitHub starts scheduled jobs late, and sometimes skips them.
- Free limits: 100 database hours a month, and 100 spoken searches a day on the speech service, of which the app uses at most 80. When one is reached, the runbook says what happens.
- The first search after a quiet time takes a few seconds, because the free database sleeps.
- Hosting two programs in one Vercel project is a beta feature.
- Nobody is alerted to a problem, apart from GitHub's email when a job fails.
- No outside person has tested the security.

**Not built**

- The three later features: mock interview, saved searches with alerts, and voice search in Hindi and Gujarati. The last one also needs real recordings.

## The two checks that need a Google login

1. In Google Cloud, open **APIs & Services → Credentials**, choose the web client, and add `https://rolevani.vercel.app/api/auth/callback/google` under **Authorised redirect URIs**. Under **Audience**, add your address as a test user.
2. **Sign-in:** open https://rolevani.vercel.app, press **Sign in** and choose your account. Then fill in **Profile** and confirm it.
3. **One email, to yourself:** open **Interested**, press **Paste a listing**, and paste a made-up advert that says "To apply, send your resume to" and your own address. Prepare it, write a draft, press **Review the email**, then **Connect Gmail to send from here**. Come back, check that **To** shows your own address, and press **Send**.
