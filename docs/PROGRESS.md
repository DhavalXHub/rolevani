# Progress

**Done:** setup, public repository, tool review, source and service terms, threat model, plan.
**Next:** prove the hosting layout, then the first feed to search results.
**Blocked:** nothing.

## Known problems

- Sources cover companies that publish open job feeds. Small local employers often do not, so local coverage is thinner than on large job sites.
- While the Google app is unverified, only approved test users can send email from the app, and they must reconnect Gmail every 7 days.

## Definition of done

- [ ] A guest can search internships and jobs by voice and typing on the public URL, with no login.
- [ ] Background refresh has run successfully on schedule at least three times, and live checks work.
- [ ] The find-and-fix loop in Phase 6 met its exit rule.
- [ ] Results are sorted correctly, and unknown pay and dates are labelled.
- [ ] Each apply method works and nothing is sent without approval.
- [ ] Every source in use has recorded permission.
- [ ] The interface meets the design standard, shown by final screenshots.
- [ ] No critical or high security finding is open, and access tests pass for every role.
- [ ] `main` is protected, one person has write access, and the README is complete.
- [ ] CI is green, gitleaks is clean, and no service has billing enabled.
- [ ] This file lists every known problem.
