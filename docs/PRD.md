# Requirements

Rolevani helps students and freshers in India find internships and jobs from many public sources in one list, newest first, and apply with their details ready.

Someone new must be able to search within 10 seconds, without signing in.

## Must-haves and how each is accepted

| # | Feature | Acceptance test |
|---|---|---|
| 1 | Voice or typed search | A recorded clip and the same typed sentence give the same filters. Text appears while speaking and can be corrected |
| 2 | Understands the request | "paid AI internships near Ahmedebad" gives internship, AI, paid, Ahmedabad, 50 km. "only remote ones" then changes only the place filter |
| 3 | Nearby search | Ahmedabad at 50 km includes Gandhinagar and excludes Surat |
| 4 | Clear results | Each of the five sort orders returns the correct order on fixed data |
| 5 | Honest dates and pay | A listing without pay never appears under confirmed paid. One without a date says so and sorts last |
| 6 | No repeats, no dead listings | The same opening from two feeds shows once with both links. A removed one disappears after a refresh |
| 7 | Profile and resume | Uploaded details stay unusable until confirmed. A corrupt file gives a clear error |
| 8 | Match score | The same profile and listing always give the same score, and its parts add up to the total |
| 9 | Interested list | Several saved listings can be prepared together |
| 10 | Smart apply | Each label follows its rule. No email is sent without approval of that exact message, and none is sent twice |
| 11 | Tailored answers | Every claim points to a confirmed profile entry; a draft with an unsupported claim is rejected |
| 12 | Tracker | A form becomes "applied" only after the user confirms |
| 13 | Scam warnings | Each rule fires on its example and stays quiet on a clean listing |
| 14 | Sign-in and roles | Guest, user A, user B and admin are tested against every endpoint. Export and deletion are complete |

## Later

Voice mock interview, search alerts, Hindi and Gujarati voice search.

## Not planned

Payments, employer accounts, scraping, sending without approval, a mobile app, model training.
