# Portfolio notes

Every number below was measured by a script in this repository. The evaluation labels were written by an AI assistant and not yet checked by a person. Describe the work as AI-assisted.

## Three resume bullets

- Built and deployed Rolevani, an AI-assisted project that searches internships and jobs in India by voice or text, with Next.js, FastAPI and Postgres. It gathers about 5,300 openings from 6 public sources and runs within free limits.
- Combined rule-based reading with a language model as a helper: 92.7% of 55 test requests in English and mixed Hindi gave exactly the right filters, against 85.5% with rules alone.
- Designed applications that are safe by default: each drafted claim is checked against the user's confirmed profile, no email leaves without approval of the exact message, and a test tries every private route in each role.

## LinkedIn post

> Many internship adverts do not say what they pay. Most job sites leave you to find that out.
>
> I built Rolevani for students and freshers in India. You say "paid AI internships near Ahmedabad", and it searches public job sources, newest first. If an advert does not state the pay, Rolevani says so, and never lists it as paid.
>
> What I learned:
> - Rules first, model second. Simple rules read 85.5% of my test sentences correctly. A language model helps only with the rest, which brings it to 92.7%.
> - Real data finds real bugs. My second live refresh failed for 344 of 475 feeds because "nothing changed" was treated as an error.
> - Honest gaps matter. There are still few openings around Ahmedabad, and the app tells you that.
>
> I built it with an AI coding assistant. The labels behind those scores were also drafted by AI and still need checking by people.
>
> Try it: https://rolevani.vercel.app
> Code: https://github.com/DhavalXHub/rolevani

## Two-minute demo

| Time | Do | Say |
|---|---|---|
| 0:00 | Open the site, signed out | "No account needed. Newest first, and each line says where it came from and when it was last checked." |
| 0:15 | Press the microphone and say "remote software internships" | "My sentence becomes filters that I can see and change." |
| 0:35 | Type "only paid ones" | "A follow-up changes the same search. These say they pay. Below are the ones that do not say." |
| 0:55 | Search "legal internships in Kochi paying at least 90000" | "When nothing matches, it offers changes, with the number of results for each." |
| 1:10 | Open an opening | "The pay is quoted from the advert, so I can check it." |
| 1:20 | Show Apply with a prepared email | "The draft uses only my confirmed profile, and shows where each claim comes from. Nothing is sent until I approve this exact message." |
| 1:45 | Open `docs/EVALUATION.md` | "Here is how well it works, and a list of what still goes wrong." |
