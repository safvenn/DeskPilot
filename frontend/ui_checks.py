import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest


class FrontendTests(unittest.TestCase):
    def setUp(self):
        self.role = "employee"
        self.calls = []
        self.library = {"files": [], "documents": [], "total_files": 0}
        self.result = {"answer": "Done", "citations": {"tools": ["profile"], "sources": []}}
        mock = patch("httpx.request", side_effect=self.respond)
        mock.start()
        self.addCleanup(mock.stop)
        self.app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=10).run()
        self.assertFalse(self.app.exception)

    def respond(self, method, url, headers, **kwargs):
        path = httpx.URL(url).path
        self.calls.append((path, headers, kwargs))
        if path == "/auth/login":
            return httpx.Response(200, json={"access_token": "session-test"})
        self.assertEqual(headers["Authorization"], "Bearer session-test")
        if self.role is None:
            return httpx.Response(401, json={})
        if path == "/agent/pending":
            return httpx.Response(200, content=b"null")
        return httpx.Response(200, json={
            "/auth/me": {"role": self.role}, "/agent/chat": self.result,
            "/agent/resume": self.result, "/voice/chat": self.result,
            "/file/show": self.library,
            "/auth/register": {"role": "employee"},
        }[path])

    def click(self, label):
        next(b for b in self.app.button if b.label == label).click().run()
        self.assertFalse(self.app.exception)

    def login(self):
        self.app.text_input[0].input("test@example.org")
        self.app.text_input[1].input("example-password")
        self.click("Sign in")

    def test_employee_and_expiry(self):
        self.login()
        self.assertEqual(len(self.app.get("page_link")), 2)
        self.role = None
        self.app.run()
        self.assertNotIn("token", self.app.session_state)
        self.assertNotIn("messages", self.app.session_state)
        self.assertTrue(self.app.warning)

    def test_bad_credentials(self):
        with patch("httpx.request", return_value=httpx.Response(401, json={"detail": "private"})):
            self.login()
        self.assertNotIn("token", self.app.session_state)
        self.assertEqual(self.app.error[0].value, "Incorrect email or password.")

    def test_voice_rerun(self):
        self.login()
        recording = BytesIO(b"wav")
        recording.size = 3
        self.result = {"answer": "Done", "audio": "bXAz", "audio_type": "audio/mpeg"}
        with patch("streamlit.audio_input", return_value=recording):
            self.app.run()
            self.click("Send recording")
            self.app.run()
        self.assertEqual(sum(path == "/voice/chat" for path, _, _ in self.calls), 1)
        self.assertEqual(len(self.app.get("audio")), 1)

    def test_admin_pages_and_logout(self):
        self.role = "hr_admin"
        self.login()
        self.assertEqual(len(self.app.get("page_link")), 4)
        for view in ("rag_management", "register_employee"):
            self.app.switch_page(f"views/{view}.py").run()
            self.assertFalse(self.app.exception)
        self.assertFalse(any(w.label == "Role" for w in self.app.text_input))
        self.click("Logout")
        self.assertNotIn("token", self.app.session_state)

    def test_document_metadata(self):
        self.role = "hr_admin"
        self.login()
        self.library = {"files": ["policy.pdf"], "total_files": 1, "documents": [
            {"id": 7, "title": "Travel policy", "filename": "policy.pdf",
             "created_at": "2026-12-25T00:00:00Z", "uploaded_user": None}
        ]}
        self.app.switch_page("views/rag_management.py").run()
        self.assertFalse(self.app.exception)
        self.assertIn("Travel policy", self.app.selectbox[0].options[0])
        self.assertTrue(any("Unknown" in item.value for item in self.app.text))
        self.assertFalse(any(path == "/file/delete" for path, _, _ in self.calls))

    def test_demotion_and_registration(self):
        self.role = "hr_admin"
        self.login()
        self.app.switch_page("views/register_employee.py").run()
        for widget, value in zip(self.app.text_input, [
            "Example User", "Engineer", "ff3a14ad-1995-47a4-b25f-c23ecc4db2fc", "E001",
            "", "user@example.org", "test-password",
        ]):
            widget.input(value)
        from datetime import date
        self.app.date_input[0].set_value(date.today())
        self.click("Register employee")
        self.assertTrue(self.app.success)
        self.assertNotIn("role", self.calls[-1][2]["json"])
        self.role = "employee"
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.date_input)

    def test_unknown_role_denied(self):
        self.role = "other"
        self.login()
        self.assertNotIn("token", self.app.session_state)
        self.assertFalse(self.app.get("page_link"))

    def test_it_admin_and_manager_get_employee_pages(self):
        for role in ("it_admin", "manager"):
            self.role = role
            self.login()
            self.assertEqual(len(self.app.get("page_link")), 2)
            self.assertFalse(any(link.label == "RAG Management" for link in self.app.get("page_link")))
            self.click("Logout")

    def test_approval_requires_click_and_preserves_thread(self):
        self.login()
        self.assertFalse(any(b.label == "New conversation" for b in self.app.button))
        self.result = {"type": "approval_required", "approval_id": "one",
                       "actions": [{"tool": "create_ticket", "arguments": {"title": "VPN"}}]}
        self.app.chat_input[0].set_value("VPN ticket").run()
        self.app.run()
        self.assertFalse(any(p == "/agent/resume" for p, _, _ in self.calls))
        self.result = {"answer": "Cancelled"}
        self.click("Reject")
        self.app.run()
        calls = [(h, k["json"]) for p, h, k in self.calls
                 if p in ("/agent/chat", "/agent/resume")]
        self.assertEqual(len(calls), 2)
        for headers, _ in calls:
            self.assertNotIn("X-Conversation-ID", headers)
        self.assertEqual(calls[1][1], {"approval_id": "one", "decision": "reject"})
        self.app.switch_page("views/history.py").run()
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.get("chat_message")), 2)
