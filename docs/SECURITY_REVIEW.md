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

## Checklists

Every item in the OWASP Top 10 and the OWASP Top 10 for LLM Applications is recorded here in Phase 5 as pass, fixed or accepted risk, with evidence.
