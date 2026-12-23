# Decisions

- **Name.** Rolevox was replaced by Rolevani because an interview practice app already uses RoleVox.
- **Sources.** Six public feeds. Adzuna, Careerjet, Jooble and JSearch are left out; reasons are in `SOURCES.md`.
- **Design tools.** Only the written guides of Impeccable and Hallmark are used. Impeccable's launcher downloads a binary and Hallmark's image tool needs a paid key.
- **Reviewers.** The ECC reviewer files are used directly, without the ECC installer or hooks.
- **Commit email.** Commits use GitHub's no-reply address to keep a personal email out of public history.
- **Gemini and personal data.** The free tier may use content to improve Google's products, so contact details are removed before any call.
- **Hosting layout.** `web/` and `api/` are two Vercel Services in one project, with `/api/py/*` sent to FastAPI. Services is in beta, so Phase 1 starts by proving it on a real deployment.
- **Internships.** Company feeds alone gave 30 internships in India. Adding Himalayas raised that to 213, so an aggregator that permits reuse was worth its slower pace.
- **Promises are not pay.** "A paid internship after 3 months" and "potential for a stipend" count as pay not stated.
- **Linting.** Biome checks the web code, because it needs no plugins and supports the current TypeScript.
