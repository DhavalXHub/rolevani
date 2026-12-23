# Audit

What the find-and-fix rounds found, with severity and what was done. "Test" means a test now guards it.

Each round: all tests, types, lint and security checks; the app used as a guest on a phone, a signed-in student, an impatient user and an attacker; every main screen looked at against the design guides; the full code read by a reviewer who had not seen it being written.

## Before the rounds

| Severity | Found | Done |
|---|---|---|
| Medium | Two quick searches could show the first answer last | Fixed, test |
| Medium | Three text patterns became very slow on hostile input (CodeQL) | Fixed |
| Medium | "Remote / Rapid City" was counted as India | Fixed, test |
| Medium | Phone speed score was 83 | The first openings now come with the page; score 98 |
| Medium | The start page led with jobs for experienced people | It now opens on internships and fresher jobs |

## Round 1

| Severity | Found | Done |
|---|---|---|
| Critical | Six visitors at once used up all database connections, and the live site stopped answering | No connection is held while waiting for others; rerun with six visitors passed |
| High | An unchanged feed was treated as a redirect, so 344 of 475 feeds failed in one refresh | Fixed, test. The next refreshes had no failures |
| High | One listing that could not be stored stopped the whole refresh | Fixed, test |
| High | One visitor could use up the AI allowance shared by everyone | Fixed, test |
| High | Openings of a company whose feed disappeared stayed open | They close after 12 failures in a row, test |
| High | Some pay was given the wrong period | Fixed, test |
| High | Some long words made reading a resume or listing very slow | Fixed, test |
| High | Adding a resume erased what had been typed in the profile | Fixed, test |
| High | A sent application vanished from the screen | Fixed |
| High | The microphone could stay on after leaving the page | Fixed, test |
| High | A late "Show more" mixed old results into a new search | Fixed, test |
| Medium and low | 18 more, such as lost keyboard focus, wrong study years and missing API headers | Fixed |

## Round 2

| Severity | Found | Done |
|---|---|---|
| High | Connecting Gmail never asked Google for a lasting permission, so sending could not have worked | Fixed, test. The real Google step still needs the owner |
| Medium | A link or phone number typed inside a project was sent to the model | Fixed, test |
| Medium | Sign-in stored an address, browser details and photo that the privacy page did not name | No longer stored, test. Nobody had signed in yet |
| Medium | Weekly and daily stipends were shown as monthly | Quoted instead, test |
| Medium | "1 lakh per month" was divided by twelve | Fixed, test |
| Medium | "0 years experience" was read as experienced | Fixed, test |
| Medium | Opening another application lost an unsaved note | Fixed, test |
| Medium | "Prepare application" could replace a note the user had written | Fixed |
| Medium | "Remove" was cut short on phones | Fixed, test |
| Medium | A refresh every 15 minutes could use up the month's free database hours | Every 30 minutes |
| Low | 3 more: the Connect button after a permission ends, a dropped connection, repeated city names | Fixed |

## Round 3

| Severity | Found | Done |
|---|---|---|
| High | "Internship above 10000" ignored the amount without saying so | Fixed, test |
| Medium | "Remote software internships" after another search kept parts of that search | Fixed, test |
| Medium | "Stipend: 15000 per month", without a rupee sign, was read as not stated | Fixed, test |
| Medium | "₹10,000 per month plus travel allowance" was read as not stated | Fixed, test |
| Medium | "We have 25 years of experience" made a fresher job experienced | Fixed, test |
| Medium | The place filter refused "Bangalore" and "Delhi" | Fixed, test |
| Medium | A state such as Gujarat could not be searched | Fixed, test |
| Medium | "Node js" missed listings that say "Node.js" | Fixed, test |
| Medium | The fix for missing rupee signs read some dollar salaries as rupees. The evaluation caught it before it was merged | Fixed, test; the scores are now part of the tests |
| Low | 6 more: Back lost a search, a batch range, a "Show more" that did nothing, unclear profile errors, a blank panel while details load, words wrongly called "not used" | Fixed |

## Round 4

Nothing critical or high.

| Severity | Found | Done |
|---|---|---|
| Medium | "B.Com" and "2023 - 2024" were removed from drafts as if they were a web address and a phone number | Fixed, test |
| Low | 9 more: "near me" and a second city were ignored without a word, Hindi "karna" became Karnal, a bare "Remote" beside another country counted as open to India, a company's boast lowered a match score, removing an education entry showed the wrong year, a note was lost when leaving the page, "Show more" failed after 1,025 results, and on Android the level meter could keep the microphone from the browser's recogniser | Fixed; tests for six. The Android fix is not tried on a real phone |

## Round 5

Nothing critical or high.

| Severity | Found | Done |
|---|---|---|
| Medium | "In office" hid every opening that does not say where the work is done, which is most of them | They are now offered under "may match, but do not say", test |
| Low | 10 more: "unpaid" kept a paid filter, "cloud developer" was read as software, a stipend beside "PPO" was read as not stated, a draft replaced a typed subject, weekly visitors were signed out, the application lists sent whole job texts, "Preferred first name" was left blank, "I sent it" confirmed nothing, internships with "experienced" found nothing, "bina experience" searched in the town of Bina | Fixed; tests for nine |

## Round 6

Nothing critical or high.

| Severity | Found | Done |
|---|---|---|
| Medium | "Pay: ₹15,000 per month", and a stipend followed by "with a possibility of a PPO", were shown as not stated | Fixed, test |
| Medium | A refused profile showed its reason at the top of a long page, out of sight of the button, and did not say what was wrong | Fixed, test |
| Low | 7 more: "IT jobs" lost the word IT, "chemical engineering" was read as software, "3-5 LPA" asked for 5, "Salem, Oregon" was placed in Tamil Nadu, edited SmartRecruiters texts were never read again, an expired original hid an open copy, and the device position was part of the request address | Fixed; tests for six |

CodeQL then stopped the pull request with these fixes: one new pattern could be made slow by long text. It was replaced by a plain split before the merge.

## Result

Six rounds is the limit that was set. The goal was two rounds in a row without anything critical, high or medium, and **that was not reached**: rounds 4, 5 and 6 found nothing critical or high, but one, one and two medium problems. All are fixed. Each review read the whole code afresh and still found something, so more such problems should be expected, mostly unusual wording in adverts and requests.

## After the release

Found on 2026-12-23 by the owner's first real search, and by looking into a browser test that failed now and then.

| Severity | Found | Done |
|---|---|---|
| High | "Ahmedabad or remote" was searched as remote only, without saying so | Both are kept, test |
| High | A short pause in speech could end the sentence, so half of it was searched | It waits for 2.5 seconds of silence, tests |
| Medium | Polite words in long requests, such as "either" and "must", were searched for when no model answered | Ignored, tests |
| Medium | Choosing a place with Enter reopened the panel in about 4 of 100 tries | Fixed; 300 repeats pass |
| Low | A place chosen before the list of places had loaded gave an error | It waits for the list, test |

The six rounds missed all of these. The reviewers and the test sentences used short requests with one place, spoken without a pause.
