# SOP 1: Fetch the ticket (`tools/fetch_jira.py`)

**Goal:** turn a Jira key into the clean input JSON in `LLM.md`.
**Input:** key such as `KAN-5`, plus Jira settings. **Output:** `.tmp/<KEY>.ticket.json`.

1. `GET /rest/api/2/issue/<KEY>?fields=*all&expand=names` (read only).
2. Copy only the fields in the input schema. Any custom field whose name contains "acceptance" is
   added as `acceptance_criteria_field`. Keep the last 10 comments.

**Edge cases**
- 404 on the ticket: call `/myself`. If that fails, report the login or site problem, not "ticket missing".
- "Site temporarily unavailable" or "Page unavailable": the site is down or deactivated.
- 429 and 5xx: wait and retry twice.
- Redirects are never followed, so the token cannot be sent to another host.
