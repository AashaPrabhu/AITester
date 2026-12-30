# SOP 4: Settings and security (`tools/config.py`, `run.py`)

- Settings are stored in `.env` in this folder (ignored by git). Tokens are never sent back to the browser.
- The server listens on 127.0.0.1 only and rejects other `Host` and `Origin` values.
- The Jira URL must be `https://<site>.atlassian.net` or `https://api.atlassian.com/ex/jira/<id>`.
- Changing the Jira URL requires typing the token again, so a saved token is never sent to a new address.
- "Test connection" uses what is in the form and saves nothing.
- The UI writes ticket and LLM text with `textContent` only, never as HTML.
- There is no login: anyone using this computer account can use the app.
