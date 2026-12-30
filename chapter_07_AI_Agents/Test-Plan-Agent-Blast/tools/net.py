"""One small HTTP helper for the Jira and Groq tools."""
import json
import time
import urllib.error
import urllib.request


class ToolError(Exception):
    """A failure with a message that is safe to show to the user."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # urllib would resend the Authorization header to the redirect target
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def request(method, url, headers, body=None, timeout=60):
    """Return (status, headers, text). HTTP error statuses are returned, not raised."""
    data = json.dumps(body).encode() if body is not None else None
    # Groq's CDN blocks the default Python-urllib user agent
    headers = {"User-Agent": "test-plan-agent/1.0", "Accept": "application/json", **headers}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _opener.open(req, timeout=timeout) as res:
            return res.status, res.headers, res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as err:
        host = url.split("/")[2]
        raise ToolError(f"Could not reach {host}: {getattr(err, 'reason', err)}") from None


def retry_after(headers, default):
    try:
        return float(headers.get("Retry-After", default))
    except (TypeError, ValueError):
        return default


def sleep(seconds):
    time.sleep(seconds)
