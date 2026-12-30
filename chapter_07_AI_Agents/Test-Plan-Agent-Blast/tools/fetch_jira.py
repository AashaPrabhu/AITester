"""SOP: architecture/01_fetch_ticket.md. Read-only access to Jira."""
import base64
import json
from datetime import datetime, timezone

from tools import config, net
from tools.net import ToolError


def _get(cfg, path):
    config.require(cfg, "JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")
    auth = base64.b64encode(f"{cfg['JIRA_EMAIL']}:{cfg['JIRA_API_TOKEN']}".encode()).decode()
    url = config.clean_jira_url(cfg["JIRA_BASE_URL"]) + path
    for wait in (2, 5, None):
        status, headers, text = net.request("GET", url, {"Authorization": f"Basic {auth}"}, timeout=30)
        if wait is None or (status != 429 and status < 500):
            return status, text
        net.sleep(min(net.retry_after(headers, wait), 30))


def _explain(status, text):
    if "temporarily unavailable" in text.lower() or "page unavailable" in text.lower():
        return ("The Jira site is unavailable. It may be deactivated. Open it in a browser "
                "or check admin.atlassian.com.")
    if status == 401:
        return "Jira rejected the login. Check the email and API token."
    if status == 403:
        return "Jira says this account has no permission."
    if status == 404:
        return "Jira returned 404. Check the Jira URL."
    if status == 429:
        return "Jira is rate limiting. Try again in a minute."
    return f"Jira returned HTTP {status}."


def _json(status, text):
    if status != 200:
        raise ToolError(_explain(status, text))
    try:
        return json.loads(text)
    except ValueError:
        raise ToolError("Jira sent a reply that is not JSON. Check the Jira URL.") from None


def check_connection(cfg):
    me = _json(*_get(cfg, "/rest/api/2/myself"))
    return f"Connected to Jira as {me.get('displayName') or me.get('emailAddress') or 'unknown user'}"


def _names(items):
    return [i.get("name", "") for i in items or []]


def clean(cfg, key, issue):
    """Jira issue JSON to the input schema in LLM.md."""
    fields = issue.get("fields") or {}
    extra = [
        str(fields[fid]) for fid, label in (issue.get("names") or {}).items()
        if "acceptance" in label.lower() and fields.get(fid)
    ]
    links = []
    for link in fields.get("issuelinks") or []:
        other = link.get("outwardIssue") or link.get("inwardIssue") or {}
        links.append({"type": (link.get("type") or {}).get("name", ""), "key": other.get("key", "")})
    comments = [
        {"author": (c.get("author") or {}).get("displayName", ""), "body": c.get("body") or ""}
        for c in ((fields.get("comment") or {}).get("comments") or [])[-10:]
    ]
    return {
        "key": key,
        "url": f"{cfg['JIRA_BASE_URL'].rstrip('/')}/browse/{key}",
        "summary": fields.get("summary") or "",
        "description": fields.get("description") or "",
        "acceptance_criteria_field": "\n".join(extra),
        "issue_type": (fields.get("issuetype") or {}).get("name", ""),
        "priority": (fields.get("priority") or {}).get("name"),
        "status": (fields.get("status") or {}).get("name", ""),
        "components": _names(fields.get("components")),
        "labels": fields.get("labels") or [],
        "fix_versions": _names(fields.get("fixVersions")),
        "links": links,
        "attachments": [a.get("filename", "") for a in fields.get("attachment") or []],
        "comments": comments,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def fetch(cfg, key):
    status, text = _get(cfg, f"/rest/api/2/issue/{key}?fields=*all&expand=names")
    if status == 404:
        check_connection(cfg)  # raises if the real problem is the login or the site
        raise ToolError(f"{key} was not found, or this account cannot see it.")
    ticket = clean(cfg, key, _json(status, text))
    path = config.ROOT / ".tmp" / f"{key}.ticket.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(ticket, indent=2), encoding="utf-8")
    return ticket
