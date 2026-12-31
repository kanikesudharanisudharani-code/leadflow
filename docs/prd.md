# Mini PRD
**Problem.** Enquiries are read and copied by hand. This is slow, inconsistent and loses hot leads.
**Users.** Salesperson (takes handovers), business owner (tracks pipeline), lead (wants a fast answer).

| Automated | Human |
|---|---|
| Capture, de-duplication, extraction, scoring | Complaints, legal threats, abuse, requests for a person |
| Clarifying questions, follow-up, nurture | Low confidence, suspected injection, system failures |
| Offering approved slots and confirming | The consultation, pricing, commitments |

**Success metrics (targets, to be validated).** Speed-to-lead under 1 minute; hot-lead recall at least 90%;
handover acceptance at least 80%; zero messages to opted-out leads; booked meetings per hot lead.

**Scope.** In: two sources, one CRM, simulated delivery. Out: real Meta and calendar APIs, pricing quotes.

| Risk | Mitigation |
|---|---|
| Hot lead scored low | Code rubric, recall tracked, human review on doubt |
| Prompt injection | Model only extracts; code acts; templates only |
| Wrong merge of two people | Exact-match keys only; history kept |
| LLM outage or rate limit | Retries, error queue, human handover |
| Personal data exposure | Masked logs, minimal fields, synthetic test data |
