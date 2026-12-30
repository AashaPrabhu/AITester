"""Runs without Jira or Groq: python -m unittest discover -s tests"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run  # noqa: E402
from tools import config, fetch_jira, generate_plan, net, render_plan  # noqa: E402
from tools.net import ToolError  # noqa: E402

ISSUE = {
    "names": {"customfield_1": "Acceptance Criteria"},
    "fields": {
        "summary": "Login with email",
        "description": "Users log in with email. [Feature Name]",
        "customfield_1": "* A valid user reaches the dashboard",
        "issuetype": {"name": "Story"},
    },
}
PLAN = {
    "title": "Login", "objective": "Login works", "in_scope": ["login"], "out_of_scope": [],
    "acceptance_criteria": [{"id": "AC-1", "text": "A valid user reaches the dashboard"}],
    "gaps": [{"id": "GAP-1", "area": "errors", "severity": "missing",
              "finding": "No error path", "question": "What on a wrong password?"}],
    "scenarios": [{"id": "TS-1", "priority": "P0", "type": "positive",
                   "scenario": "Valid login | <b>x</b>", "maps_to": ["AC-1"]}],
    "test_data": [], "environments": [], "risks": [], "assumptions": [],
    "entry_criteria": [], "exit_criteria": [],
}
SETTINGS = {"JIRA_BASE_URL": "https://demo.atlassian.net", "JIRA_EMAIL": "a@b.co",
            "JIRA_API_TOKEN": "jira-secret", "GROQ_API_KEY": "groq-secret"}


def groq_reply(content, finish="stop"):
    return 200, {}, json.dumps({"choices": [{"finish_reason": finish, "message": {"content": content}}]})


def fake_request(method, url, headers, body=None, timeout=60):
    if "/rest/api/2/issue/" in url:
        return 200, {}, json.dumps(ISSUE)
    if url.endswith("/chat/completions"):
        return groq_reply(json.dumps(PLAN))
    raise AssertionError(url)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(config, "ROOT", Path(tmp.name))
        patch.start()
        self.addCleanup(patch.stop)

    def fake(self, side_effect):
        patch = mock.patch.object(net, "request", side_effect=side_effect)
        self.addCleanup(patch.stop)
        return patch.start()


class PipelineTests(Base):
    def test_key_from_prompt_and_link(self):
        self.assertEqual(run.extract_key("fetch kan-5 and create a test plan"), "KAN-5")
        self.assertEqual(run.extract_key("ABC-1 https://x.atlassian.net/browse/KAN-7"), "KAN-7")
        with self.assertRaises(ToolError):
            run.extract_key("create a test plan")

    def test_end_to_end(self):
        config.save(SETTINGS)
        self.fake(fake_request)
        result = run.create_plan("Fetch KAN-5 and create a test plan")
        saved = Path(result["file"]).read_text(encoding="utf-8")
        self.assertIn("DRAFT", saved)
        self.assertIn("Valid login \\| &lt;b>x&lt;/b>", saved)
        self.assertIn("placeholders", " ".join(result["warnings"]))

    def test_custom_acceptance_field_is_read(self):
        ticket = fetch_jira.clean(SETTINGS, "KAN-5", ISSUE)
        self.assertIn("dashboard", ticket["acceptance_criteria_field"])

    def test_validation_catches_bad_traceability_and_invented_ac(self):
        bad = json.loads(json.dumps(PLAN))
        bad["scenarios"][0]["maps_to"] = ["AC-9"]
        bad["acceptance_criteria"][0]["text"] = "Invented rule"
        _, errors, unquoted = generate_plan.validate(bad, "A valid user reaches the dashboard")
        self.assertTrue(errors)
        self.assertEqual(unquoted, ["AC-1"])

    def test_invalid_reply_twice_stops(self):
        ticket = fetch_jira.clean(SETTINGS, "KAN-5", ISSUE)
        request = self.fake([groq_reply("not json"), groq_reply("{}")])
        with self.assertRaises(ToolError):
            generate_plan.generate(config.merge(SETTINGS), ticket)
        self.assertEqual(request.call_count, 2)

    def test_rate_limit_waits_then_retries(self):
        ticket = fetch_jira.clean(SETTINGS, "KAN-5", ISSUE)
        self.fake([(429, {"Retry-After": "7"}, ""), groq_reply(json.dumps(PLAN))])
        with mock.patch.object(net, "sleep") as sleep:
            generate_plan.generate(config.merge(SETTINGS), ticket)
        sleep.assert_called_once_with(7.0)

    def test_valid_plan_survives_a_failed_second_try(self):
        ticket = fetch_jira.clean(SETTINGS, "KAN-5", ISSUE)
        flagged = json.loads(json.dumps(PLAN))
        flagged["acceptance_criteria"][0]["text"] = "Invented rule"
        self.fake([groq_reply(json.dumps(flagged)), (429, {"Retry-After": "900"}, "")])
        _, warnings = generate_plan.generate(config.merge(SETTINGS), ticket)
        self.assertIn("AC-1", " ".join(warnings))

    def test_site_down_is_not_reported_as_missing_ticket(self):
        self.fake(lambda *a, **k: (404, {}, '{"errorMessage": "Site temporarily unavailable"}'))
        with self.assertRaisesRegex(ToolError, "unavailable"):
            fetch_jira.fetch(config.merge(SETTINGS), "KAN-5")


class SettingsTests(Base):
    def test_secrets_are_never_returned(self):
        shown = json.dumps(config.public(config.save(SETTINGS)))
        self.assertNotIn("secret", shown)

    def test_blank_secret_keeps_saved_one(self):
        config.save(SETTINGS)
        self.assertEqual(config.save({"JIRA_EMAIL": "c@d.co"})["JIRA_API_TOKEN"], "jira-secret")

    def test_new_url_needs_the_token_again(self):
        config.save(SETTINGS)
        with self.assertRaisesRegex(ToolError, "token again"):
            config.merge({"JIRA_BASE_URL": "https://other.atlassian.net"})

    def test_only_atlassian_https_urls(self):
        for url in ("http://demo.atlassian.net", "https://evil.example.com",
                    "https://demo.atlassian.net@evil.com", "https://demo.atlassian.net:8443"):
            with self.subTest(url=url), self.assertRaises(ToolError):
                config.clean_jira_url(url)
        self.assertEqual(config.clean_jira_url("https://demo.atlassian.net/jira/x"),
                         "https://demo.atlassian.net")

    def test_no_newline_injection(self):
        with self.assertRaises(ToolError):
            config.save({"JIRA_EMAIL": "a@b.co\nGROQ_API_KEY=x"})


class ServerTests(Base):
    def setUp(self):
        super().setUp()
        server = run.ThreadingHTTPServer(("127.0.0.1", 0), run.Handler)
        server.RequestHandlerClass.log_message = lambda *a: None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_address[1]}"

    def call(self, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json", **(headers or {})}
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data, headers)) as res:
                return res.status, res.read().decode()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()

    def test_save_and_read_settings(self):
        self.assertEqual(self.call("/api/settings", SETTINGS)[0], 200)
        status, text = self.call("/api/settings")
        self.assertEqual(status, 200)
        self.assertNotIn("secret", text)

    def test_other_origins_and_hosts_are_blocked(self):
        self.assertEqual(self.call("/api/settings", SETTINGS, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/settings", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("/api/settings", SETTINGS, {"Content-Type": "text/plain"})[0], 403)

    def test_env_file_is_not_served(self):
        config.save(SETTINGS)
        for path in ("/.env", "/../.env"):
            self.assertNotIn("secret", self.call(path)[1])


if __name__ == "__main__":
    unittest.main()
