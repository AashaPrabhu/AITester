# Findings

Last updated: 2026-12-30. Each item says whether I **tested** it or it is **unverified**
(from my knowledge or earlier work, not checked today).

## 1. Blocker: the Jira site is unavailable (tested)

| Check | Result |
|---|---|
| Atlassian connector, get `KAN-5` | 404 `Issue "KAN-5" not found` |
| Atlassian connector, search `project = KAN` | 404 `Site temporarily unavailable` |
| Anonymous `GET /rest/api/3/serverInfo` | 404 `{"errorMessage": "Site temporarily unavailable"}` |
| Connector, list accessible sites | The site is still listed for your account |

**What it means:** the site itself is not serving requests. It is not a token problem, because a request
with no token fails the same way.
**Likely cause (unverified):** free Atlassian sites get deactivated after a long period without use.
**What to do:** open `https://myfirstaiproject.atlassian.net` in a browser, or check `admin.atlassian.com`
and your email from Atlassian, and reactivate it.

**Design lesson:** the same 404 can mean "no such ticket", "no permission", "bad login" or "site down".
The tool has to check the site and login first, then fetch the ticket.

## 2. Your machine (tested)

| Tool | Version |
|---|---|
| Python | 3.14.7 |
| uv | 0.12.13 |
| curl | 8.21.0 |
| jq | **not installed** |

So the tools should be Python. A `curl | jq` script would not run here.

## 3. How to fetch a ticket from Jira (unverified today, site is down)

### Credentials, in `.env` in this folder

```
JIRA_BASE_URL=https://myfirstaiproject.atlassian.net
JIRA_EMAIL=you@example.com
JIRA_API_TOKEN=<token from id.atlassian.com, Security, API tokens>
```

Use exactly the name `JIRA_API_TOKEN` everywhere.

### Requests (Git Bash)

```bash
set -a; . ./.env; set +a

# 1. Is the site up?  (no login needed)
curl -sS -i "$JIRA_BASE_URL/rest/api/2/serverInfo"

# 2. Does the login work?  200 = yes, 401 = wrong email or token
curl -sS -i -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "Accept: application/json" \
  "$JIRA_BASE_URL/rest/api/2/myself"

# 3. Fetch one ticket with only the fields we need
curl -sS -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "Accept: application/json" \
  "$JIRA_BASE_URL/rest/api/2/issue/KAN-5?fields=summary,description,issuetype,priority,status,components,labels,fixVersions,issuelinks,attachment,comment"

# 4. Find custom field IDs, for example an "Acceptance Criteria" field
curl -sS -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "Accept: application/json" \
  "$JIRA_BASE_URL/rest/api/2/field"
```

In PowerShell, type `curl.exe`, because `curl` is an alias for another command there.

### The same fetch in Python

```python
import os, requests

r = requests.get(
    f"{os.environ['JIRA_BASE_URL']}/rest/api/2/issue/{key}",
    params={"fields": "summary,description,issuetype,priority,status,components,labels,comment"},
    auth=(os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"]),
    timeout=30,
)
r.raise_for_status()
```

### Why REST v2 and not v3

v3 returns `description` and comments as Atlassian Document Format, a nested JSON tree that needs its own
parser. v2 returns them as plain text with wiki markup, which an LLM can read directly.

### Errors the tool should handle

| Response | Meaning | Action |
|---|---|---|
| 401 | Wrong email or token | Stop, say which `.env` values to check |
| 403 | No permission | Stop, say so |
| 404 `Site temporarily unavailable` | Site down or deactivated | Stop, say so |
| 404 on a ticket | Wrong ID or no access | Stop, **never generate from nothing** |
| 429 | Rate limited | Wait for `Retry-After`, retry a few times |
| 5xx or timeout | Temporary fault | Retry with a delay, then stop |

If your token is a **scoped** API token, the base URL is different:
`https://api.atlassian.com/ex/jira/d28d7b71-2931-4440-91ba-5a8d2ee00165` (the site ID was returned by the connector).

### Other way: the Atlassian connector (MCP)

It works inside Claude Code chat, but a standalone script cannot use it. So the project uses REST.
The connector is still useful for checking the script's output.

## 4. Things learned from earlier work in this repo (not re-checked today)

- The `test-plan-generator` skill already does this inside Claude Code. This project is different: it runs
  on its own, without Claude Code.
- Its `fetch_jira.sh` checks for `JIRA_TOKEN` but sends `JIRA_API_TOKEN`, so it stops if only one is set.
  I have not changed it.
- The last plan for `KAN-5` (2026-10-14) found the ticket body was still an unfilled template.
  The tool must detect placeholders like `[Feature Name]` and report them as gaps.

## 5. LLM provider: Groq

| Fact | Source / status |
|---|---|
| Base URL `https://api.groq.com/openai/v1` | Tested: answers 401 without a key |
| Model `openai/gpt-oss-120b` (you chose it) | [Groq model page](https://console.groq.com/docs/model/openai/gpt-oss-120b), from web search |
| Free plan: 8,000 tokens per minute for this model | [Groq rate limits](https://console.groq.com/docs/rate-limits), check your console |
| JSON object mode works; schema mode may be ignored by this model | [Groq community](https://community.groq.com/t/structured-outputs-ignored-by-openai-gpt-oss-120b/687) |

**Decisions from this:** use JSON object mode and validate the schema in code; cut ticket text to
8,000 characters and cap the reply at 4,500 tokens; wait and retry once on a 429.

```bash
curl -sS -H "Authorization: Bearer $GROQ_API_KEY" https://api.groq.com/openai/v1/models
```

Ticket text is sent to Groq. Do not use it on confidential tickets unless that is allowed.

## 6. Research: similar tools (2026-12-30, web search, not tried)

- [n8n template: test plans from "Ready for QA" issues](https://n8n.io/workflows/23473): asks for JSON and
  marks the ticket for a human when no valid plan comes out. Same idea as our validation step.
- [jira-test-script-generator](https://github.com/Devashish1806/jira-test-script-generator): writes test
  scripts, not plans. Not reused.
- Several paid Jira Marketplace apps generate test cases. Not open source.

Nothing found that was worth copying, so the code is written here.

## 7. Open item

- [ ] Whether your tickets keep acceptance criteria in the description or a custom field. The code reads both.

## 8. Found while building (2026-12-30)

| Finding | Status |
|---|---|
| Jira site now shows an Atlassian "Page Unavailable" page (404). The app reports it as site unavailable | Tested live |
| Groq rejects a wrong key with 401, and the request gets through its CDN with a custom User-Agent | Tested live |
| Python's default HTTP client forwards the login header on redirects, so redirects are turned off | Design decision |
| A saved token must not follow a changed Jira URL, so the app asks for it again | Tested |
| On Groq's free plan a second call within a minute may be rate limited; the app waits up to 65 s | Tested with fakes |
