"""Navigation layer: calls the tools in order.

    python run.py                 start the web UI on http://127.0.0.1:8765
    python run.py KAN-5           create a plan from the command line
"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools import config, fetch_jira, generate_plan, render_plan
from tools.net import ToolError

PORT = 8765
UI_FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript")}
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"


def extract_key(prompt):
    """A ticket key from free text or a Jira link. A link wins over plain text."""
    link = re.search(r"/browse/([A-Za-z][A-Za-z0-9_]+-\d+)", prompt)
    plain = re.search(r"(?<![\w-])([A-Za-z][A-Za-z0-9_]+-\d+)(?![\w-])", prompt)
    match = link or plain
    if not match:
        raise ToolError("Include the Jira ID in your message, for example KAN-5.")
    return match.group(1).upper()


def create_plan(prompt):
    key = extract_key(prompt)
    cfg = config.load()
    config.require(cfg, "JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "GROQ_API_KEY")
    ticket = fetch_jira.fetch(cfg, key)
    plan, warnings = generate_plan.generate(cfg, ticket, prompt)
    markdown = render_plan.to_markdown(plan, ticket, warnings, cfg["GROQ_MODEL"])
    path = render_plan.save(key, markdown)
    return {"key": key, "url": ticket["url"], "plan": plan, "warnings": warnings,
            "markdown": markdown, "file": str(path)}


def handle_api(path, data):
    if path == "/api/settings":
        return config.public(config.save(data))
    if path == "/api/test/jira":
        return {"message": fetch_jira.check_connection(config.merge(data))}
    if path == "/api/test/groq":
        return {"message": generate_plan.check_connection(config.merge(data))}
    if path == "/api/generate":
        return create_plan(str(data.get("prompt") or ""))
    return None


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _local(self):
        """Block other websites and DNS rebinding from driving this server."""
        port = self.server.server_address[1]
        hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin in tuple(f"http://{h}" for h in hosts))

    def do_GET(self):
        if not self._local():
            return self._send(403, {"error": "Forbidden"})
        if self.path == "/api/settings":
            return self._send(200, config.public(config.load()))
        if self.path in UI_FILES:
            name, content_type = UI_FILES[self.path]
            return self._send(200, (config.ROOT / "ui" / name).read_bytes(), content_type)
        self._send(404, {"error": "Not found"})

    def do_POST(self):
        if not self._local() or self.headers.get_content_type() != "application/json":
            return self._send(403, {"error": "Forbidden"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 65536:
                return self._send(413, {"error": "Request too large"})
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError
            result = handle_api(self.path, data)
        except ToolError as err:
            return self._send(400, {"error": str(err)})
        except ValueError:
            return self._send(400, {"error": "Invalid request or reply"})
        except Exception as err:  # keep the server up; details go to the terminal only
            self.log_error("%r", err)
            return self._send(500, {"error": "Unexpected error. See the terminal."})
        if result is None:
            return self._send(404, {"error": "Not found"})
        self._send(200, result)


def main():
    if len(sys.argv) > 1:
        try:
            print(create_plan(" ".join(sys.argv[1:]))["file"])
        except ToolError as err:
            sys.exit(f"Error: {err}")
        return
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Test Plan Creator running at http://127.0.0.1:{PORT}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
