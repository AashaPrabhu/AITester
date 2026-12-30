# Task Plan: Test Plan Creator from a Jira ID

**Protocol:** B.L.A.S.T. (see [BLAST.md](BLAST.md))
**Current step:** Built and running locally. Live Jira and Groq test pending
**Status:** Waiting for your keys and for the Jira site to come back.

## Goal

Give a Jira ID (for example `KAN-5`), get back a draft test plan that a human reviews and approves.

## Success criteria

"Checked" means tested with fake Jira and Groq replies unless it says live.

- [x] One command takes a Jira ID and produces a test plan file
- [x] Ticket content comes only from Jira. Invented acceptance criteria are flagged
- [x] Missing or vague requirements are listed as questions (prompt rule; quality not yet judged on a real ticket)
- [x] Every test scenario traces to an acceptance criterion or a gap
- [x] The plan is marked DRAFT until a human approves it
- [x] Bad token and site down give clear errors (checked live); bad ID and empty ticket (code and fakes)
- [x] No secrets in git
- [ ] A plan created from a real ticket with the real model

## How I am thinking about it

The work splits into two kinds. Fetching, checking and formatting must behave the same way every time,
so they are plain Python. Reading a ticket and proposing scenarios needs judgement, so only that part
uses an LLM, and its output is checked against a schema before anyone sees it. I want the Jira link
proven before any generation logic, because a plan built on a wrong or partial ticket looks
convincing and is useless.

## Discovery answers (2026-12-30)

| # | Question | Answer |
|---|----------|--------|
| 1 | North Star | A simple UI: type "fetch this Jira and create a test plan", get the plan |
| 2 | Integrations | Jira and Groq (`openai/gpt-oss-120b`). Keys entered on a Settings screen with test buttons |
| 3 | Source of Truth | Jira |
| 4 | Delivery Payload | Shown in the UI, saved as Markdown in `output/` (my default) |
| 5 | Behavioral Rules | Never invent requirements, never mark final, never write to Jira (my default) |

You asked for all phases in one go, which I take as approval of the blueprint and schemas.

## Phases

### Protocol 0: Initialization
- [x] Create `task_plan.md`
- [x] Create `findings.md`
- [x] Create `progress.md`
- [x] Create `LLM.md` (project constitution; BLAST calls it `gemini.md`)
- [x] Discovery questions answered
- [x] Data schema in `LLM.md` approved
- [x] Blueprint in this file approved

### Phase 1: B, Blueprint
- [x] Record discovery answers
- [x] Freeze input and output JSON schemas
- [x] Choose the test plan template (sections and order)
- [x] Search GitHub for similar tools and note what to reuse
- [x] Get approval

### Phase 2: L, Link
- [ ] Jira site is reachable again (**blocked**, see `findings.md`)
- [x] `.env.example` created, `.env` confirmed ignored by git
- [x] `tools/check_jira.py` written
- [x] `tools/check_llm.py` written
- [ ] Jira login returns 200 and one real ticket is fetched (needs your token and the site)
- [ ] Groq key works and the model is listed (needs your key)

### Phase 3: A, Architect
- [x] `architecture/01_fetch_ticket.md`, `tools/fetch_jira.py`
- [x] `architecture/02_generate_plan.md`, `tools/generate_plan.py`
- [x] `architecture/03_render_plan.md`, `tools/render_plan.py`
- [x] `architecture/04_settings_and_security.md`, `tools/config.py`
- [x] Schema validation on the model's reply
- [x] 16 tests that run without Jira or Groq

### Phase 4: S, Stylize
- [x] Simple UI: prompt box, plan view, Markdown download
- [x] Settings screen with Test Jira and Test Groq buttons
- [ ] Your review of a plan for a real ticket
- [ ] Optional later: post to Jira or Confluence, PDF export

### Phase 5: T, Trigger
- [x] Web UI (`python run.py`) and command line (`python run.py KAN-5`)
- [x] `README.md`

## Flow

```
Prompt
  -> run.py             finds the Jira ID
  -> fetch_jira.py      reads the ticket, saves .tmp/KAN-5.ticket.json
  -> generate_plan.py   Groq returns JSON, checked against the schema
  -> render_plan.py     writes output/KAN-5_Test_Plan.md
  -> you                review, edit, approve
```

## One departure from BLAST

BLAST says not to build the logic while the Link is broken. You asked for every phase in one go, so I
built against fake replies. The Link must still be proven with your keys before the output is trusted.
