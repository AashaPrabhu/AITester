"""Settings stored in .env in the project folder."""
from pathlib import Path
from urllib.parse import urlsplit

from tools.net import ToolError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = "openai/gpt-oss-120b"
KEYS = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "GROQ_API_KEY", "GROQ_MODEL")
SECRETS = ("JIRA_API_TOKEN", "GROQ_API_KEY")


def load():
    cfg = dict.fromkeys(KEYS, "")
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() in cfg:
                cfg[name.strip()] = value.strip().strip("\"'")
    cfg["GROQ_MODEL"] = cfg["GROQ_MODEL"] or DEFAULT_MODEL
    return cfg


def clean_jira_url(url):
    """Only Atlassian Cloud over https, because the token is sent to this address."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or parts.netloc.lower() != host:
        raise ToolError("Jira URL must look like https://yoursite.atlassian.net")
    if host == "api.atlassian.com" and parts.path.startswith("/ex/jira/"):
        return f"https://{host}{parts.path.rstrip('/')}"
    if host.endswith(".atlassian.net"):
        return f"https://{host}"
    raise ToolError("Jira URL must end in .atlassian.net")


def merge(updates):
    """Saved settings with the form values on top. A blank secret keeps the saved one."""
    old = load()
    new = dict(old)
    for name in KEYS:
        value = str(updates.get(name) or "").strip()
        if "\n" in value or "\r" in value:
            raise ToolError(f"{name} must be a single line")
        if value:
            new[name] = value
    if new["JIRA_BASE_URL"]:
        new["JIRA_BASE_URL"] = clean_jira_url(new["JIRA_BASE_URL"])
    changed_url = old["JIRA_BASE_URL"] and new["JIRA_BASE_URL"] != old["JIRA_BASE_URL"].rstrip("/")
    if changed_url and old["JIRA_API_TOKEN"] and not str(updates.get("JIRA_API_TOKEN") or "").strip():
        raise ToolError("The Jira URL changed, so enter the API token again")
    return new


def save(updates):
    cfg = merge(updates)
    lines = "".join(f"{name}={cfg[name]}\n" for name in KEYS)
    (ROOT / ".env").write_text(lines, encoding="utf-8")
    return cfg


def public(cfg):
    """What the browser may see: secrets are reduced to set / not set."""
    return {name: bool(cfg[name]) if name in SECRETS else cfg[name] for name in KEYS}


def require(cfg, *names):
    missing = [name for name in names if not cfg.get(name)]
    if missing:
        raise ToolError(f"Missing in Settings: {', '.join(missing)}")
