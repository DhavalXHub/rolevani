# Evaluation

**Every label here is `ai_drafted`.** An AI assistant wrote the expected answers, and nobody has checked them yet. Read the scores as a careful self-check, not as an independent result.

## Results

<!-- scores -->
| Test | Result |
|---|---|
| Requests, all filters right: tuning set | 131 of 132 (99.2%) rules only; 129 of 132 (97.7%) with a model |
| Requests, all filters right: **test set** | 49 of 55 (89.1%) rules only; **51 of 55 (92.7%) with a model** |
| Voice: word error rate | 10.1% |
| Voice: same filters as the typed sentence | 32 of 40 (80.0%) |
| Voice: time to text | 0.54 s in the middle, 0.72 s at the slow end |
| Listings, pay: tuning set / **test set** | 119 of 120 (99.2%) / **60 of 60 (100.0%)** |
| Listings, city: tuning set / **test set** | 117 of 120 (97.5%) / **60 of 60 (100.0%)** |
| Listings, date: tuning set / **test set** | 119 of 119 (100.0%) / **60 of 60 (100.0%)** |
| Duplicates, first run | 112 of 120 (93.3%); precision 82.2%, recall 100.0% |
| Duplicates, latest | 95 of 99 (96.0%); precision 96.8%, recall 90.9%; 1 merged wrongly, 3 missed |
| Search, top ten results that fit: first run / latest | 189 of 248 (76.2%) / 253 of 289 (87.5%), from 32 searches |
| Form filling | 21 forms, 151 fields: 103 filled correctly, 48 rightly left blank, 0 wrong, 0 blank though known |
| Freshness: shown as open but gone at the source | 0 of 2371 openings (0.0%), in 81 feeds |
| Freshness: at the source but not shown yet | 1 of 2347 |
| Freshness: from posting to appearing | smartrecruiters 14 minutes in the middle, 48 at the slow end (9 openings); greenhouse 31 minutes in the middle, 57 at the slow end (2 openings) |
| Refresh runs finished | 7 |
| Speed on the public site, sentence to results | 451 ms in the middle, 880 ms at the slow end, 30 searches |

Openings on the site at 2026-12-23 16:33 UTC:

| Where | Internships | Fresher jobs | All openings |
|---|---|---|---|
| Ahmedabad, Gandhinagar and Sanand | 1 | 4 | 96 |
| smartrecruiters | 5 | 48 | 1834 |
| greenhouse | 21 | 25 | 1291 |
| himalayas | 183 | 157 | 1188 |
| ashby | 2 | 10 | 518 |
| lever | 14 | 20 | 484 |
| remotive | 0 | 0 | 6 |

| City | Internships | All openings |
|---|---|---|
| Bengaluru | 21 | 1747 |
| Gurugram | 3 | 322 |
| Mumbai | 5 | 248 |
| Hyderabad | 0 | 216 |
| Pune | 0 | 184 |
| Noida | 5 | 116 |
| Chennai | 0 | 114 |
| New Delhi | 0 | 81 |
| Coimbatore | 0 | 56 |
| Ahmedabad | 0 | 52 |
| Hosur | 0 | 40 |
| Sanand | 0 | 27 |
| Thiruvananthapuram | 0 | 25 |
| Faridabad | 3 | 23 |
| Gandhinagar | 1 | 18 |
<!-- end -->

"Middle" is the 50th percentile and "slow end" the 95th.

## How to rerun

From `api/`, one command scores every saved set and rewrites the tables above. It needs no key and no network:

```bash
PYTHONPATH=.:../eval uv run python ../eval/run.py
```

On Windows, write `PYTHONPATH=.;../eval`. Scores for requests and listings are also tested on every pull request, in `api/tests/test_evaluation.py`, so a change that lowers them fails.

The saved answers come from these scripts, which do need a key or the network:

| Script | Makes |
|---|---|
| `eval/make_voice_clips.py`, `eval/transcribe_voice.py` | The clips, and what the speech service heard |
| `eval/measure_live.py` | Freshness and counts, from the live database and the official feeds |
| `scripts/measure_speed.py` | Speed on the public site |
| `SAVE_FORM_SCORE=1 npx playwright test extension --project=chromium --workers=1` in `web/` | Form filling |

## What each set is

- **Requests:** 186 sentences with spelling mistakes and mixed Hindi and English. The test set was written before the rules were tuned. Its first scores were 42 of 55 with rules only and 49 of 55 with a model. Some later fixes came from reviews, not from this set, but it is no longer fully unseen.
- **Voice:** 40 **synthetic** clips with Indian English voices. No real person was recorded. Real voices in noisy rooms will do worse.
- **Listings:** 120 real listings for tuning and 60 others for testing. The first pay score on the test set was 56 of 60; those four were then fixed, so 60 of 60 is not a fresh result.
- **Duplicates:** 120 real pairs, chosen from openings of one company with the same or a similar title. By the latest run 21 pairs had closed, so 99 are scored.
- **Search:** 31 searches on real openings. Each of the top ten results was judged by title and text.
- **Forms:** local copies that follow the layouts of Greenhouse, Lever and Ashby. We built them, so a full score shows that the rules work as meant, not that every real form will.
- **Freshness:** up to 20 random feeds of each source, read again and compared with what the site shows. Delay counts only openings posted after their feed was first loaded. The slow end of the speed test includes waking the free database, which sleeps when nobody uses the site. A feed is checked every 30 minutes to 6 hours, depending on how often it changes, so quiet companies take longer.

## Real failures

Still wrong:

1. **"logistics jobs in Mundra"** gives all of India. The city list starts at 40,000 people and Mundra is smaller, so it is searched for as a word.
2. **"python" said after "internships in delhi"** starts a new search. The expected answer keeps the internships and the city.
3. **"internships starting next month"** is not turned into a start month.
4. **"second year btech internships"** keeps "btech" as a word that must appear. With a model, it wrongly adds "fresher".
5. **"cloud jobs in Pune"**, spoken, was heard as "Cloud jobs and puns". Rajkot became "Rochcote" and Kochi "Kaqi". City names cause five of the eight wrong voice searches.
6. **"software jobs in Chennai for freshers"**, spoken, was heard as "for pressures", and "pressures" became a word to search for.
7. **"data analyst jobs"** shows data engineers: 5 of the top 10 did not fit. The field "data" covers both.
8. **"content writing jobs from home"** shows video editors: 6 of the top 10 did not fit.
9. **Two teams at Okta** posted "Staff Software Engineer" in Bengaluru with nearly the same text. They were merged, so one is hidden behind the other.
10. **H&M** wrote one shop's address in two ways, so the same opening is shown twice.
11. **"Affiliate Psychologist - Hinganghat"** has no city on the site, because a small town is not trusted without the word India or its state.

Found and fixed:

12. **US salaries became rupees.** A new rule for amounts without a sign read dollar salaries as rupees, and the test set fell from 60 to 54 of 60. Nobody noticed at first, because the scoring script had crashed on something else. Both scores are tests now.
13. **344 of 475 feeds failed in one refresh**, because "nothing changed" was treated as a redirect.
14. **"bina experience wali job ahmedabad mein"** searched in Bina, a town. "Bina" is also Hindi for "without". This sentence is in the test set, so its fix makes that score slightly less independent.
15. **"Fortune 100 brand"** put software internships under marketing, because "brand" alone meant marketing.
16. **Eight pairs were merged wrongly** in the first run, mostly shops of one chain in one city.
17. **"Can you find me the internship that is paid and looking for AI role and it should be at Ahmedabad or remote?"**, spoken by the owner on the live site, gave irrelevant results. Two faults were found. The browser's recogniser could stop at the first short pause and search for half a sentence, which is the likely cause but was not observed. And "Ahmedabad or remote" became remote only. Every clip and sentence in these sets was short and had one place, so none of them showed it. Both are fixed, and this sentence is now in the tuning set. The same fix ignores more small talk, which also raised the rules-only test score from 47 to 49.
