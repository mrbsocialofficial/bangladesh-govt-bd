import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.client import HTTPConnection

import server


class JitunBDServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tempdir = tempfile.TemporaryDirectory()
        server.DB_PATH = Path(cls.tempdir.name) / "test.sqlite3"
        server.ADMIN_USERNAME = "admin"
        server.ADMIN_PASSWORD = "Test-Admin-Password-2026!"
        server.SESSION_SECRET = "test-session-secret"
        server.SMS_WEBHOOK_URL = ""
        server.init_db()
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.JitunBDHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tempdir.cleanup()

    def request(self, method, path, body=None, cookies=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if cookies:
            headers["Cookie"] = cookies
        connection.request(
            method,
            path,
            body=json.dumps(body).encode("utf-8") if body is not None else None,
            headers=headers,
        )
        response = connection.getresponse()
        raw = response.read()
        connection.close()
        parsed = json.loads(raw) if raw else {}
        return response.status, parsed, response.getheader("Set-Cookie")

    def test_health(self):
        status, body, _ = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_admin_requires_login(self):
        status, body, _ = self.request("GET", "/api/admin/entries")
        self.assertEqual(status, 401)
        self.assertIn("লগইন", body["error"])

    def test_admin_login(self):
        status, body, cookie = self.request(
            "POST",
            "/api/admin/login",
            {"username": "admin", "password": "Test-Admin-Password-2026!"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["authenticated"])
        self.assertIsNotNone(cookie)
        self.assertIn("csrf", body)

    def test_admin_logout_requires_csrf(self):
        _, _, cookie = self.request(
            "POST",
            "/api/admin/login",
            {"username": "admin", "password": "Test-Admin-Password-2026!"},
        )
        cookie_header = cookie.split(";", 1)[0] if cookie else None
        status, _, _ = self.request(
            "POST",
            "/api/admin/logout",
            {},
            cookies=cookie_header,
        )
        self.assertEqual(status, 403)

    def test_invalid_phone_rejected(self):
        status, body, _ = self.request(
            "POST",
            "/api/otp/request",
            {"phone": "12345"},
        )
        self.assertEqual(status, 400)
        self.assertIn("মোবাইল", body["error"])

    def test_admin_login_limit(self):
        for _ in range(5):
            status, _, _ = self.request(
                "POST",
                "/api/admin/login",
                {"username": "admin", "password": "wrong"},
            )
            self.assertIn(status, (401, 429))
        status, body, _ = self.request(
            "POST",
            "/api/admin/login",
            {"username": "admin", "password": "wrong"},
        )
        self.assertEqual(status, 429)

    def test_entry_requires_otp_verification(self):
        status, body, _ = self.request(
            "POST",
            "/api/entries",
            {
                "campaign": "টেস্ট",
                "name": "পরীক্ষা",
                "phone": "01712345678",
                "otp_verified": True,
            },
        )
        self.assertEqual(status, 428)
        self.assertIn("OTP", body["error"])


if __name__ == "__main__":
    unittest.main()
