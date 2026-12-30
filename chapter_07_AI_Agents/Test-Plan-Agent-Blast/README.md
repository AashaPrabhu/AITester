# Test Plan Creator

Type "Fetch KAN-5 and create a test plan". The app reads the ticket from Jira, asks Groq
(`openai/gpt-oss-120b`) for an analysis, checks it, and shows a **draft** test plan for you to review.

Needs Python 3.10 or newer. Nothing to install.

## Run

```bash
python run.py              # web UI at http://127.0.0.1:8765
python run.py KAN-5        # command line, writes output/KAN-5_Test_Plan.md
```

## First use

1. Open **Settings**.
2. Jira: your site URL (`https://yoursite.atlassian.net`), email, and an API token from
   id.atlassian.com, Security, API tokens. Press **Test Jira connection**.
3. Groq: an API key from console.groq.com. Press **Test Groq connection**.
4. **Save settings**, then go to **Test plan**.

## Good to know

- Keys are stored in `.env` in this folder, which git ignores.
- Ticket text is sent to Groq.
- Jira is only read, never changed.
- On Groq's free plan, plans made close together may wait about a minute.
- The app has no login and listens only on this computer. Do not expose it to a network.

## Test

```bash
python -m unittest discover -s tests      # no Jira or Groq needed
python -m tools.check_jira                # live checks, after saving settings
python -m tools.check_llm
```

Design: `LLM.md`, `architecture/`. Project notes: `task_plan.md`, `findings.md`, `progress.md`.
