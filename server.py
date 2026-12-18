#!/usr/bin/env python3
"""Dependency-free HTTP server and API for JitunBD."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import urllib.request
import urllib.parse
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "4173"))
ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", ROOT / "jitunbd.sqlite3"))
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SESSION_SECRET = os.getenv("SESSION_SECRET", secrets.token_hex(32))
SMS_WEBHOOK_URL = os.getenv("SMS_WEBHOOK_URL", "")
SMS_PROVIDER = os.getenv("SMS_PROVIDER", "").strip().lower()
SMS_API_URL = os.getenv("SMS_API_URL", "")
SMS_API_KEY = os.getenv("SMS_API_KEY", "")
SMS_SENDER_ID = os.getenv("SMS_SENDER_ID", "")
SECURE_COOKIES = os.getenv("SECURE_COOKIES", "").lower() in {"1", "true", "yes"}
sessions = {}
verified_phones = {}
otp_request_times = {}
admin_login_times = {}
otp_request_lock = threading.Lock()
admin_login_lock = threading.Lock()
otp_verify_times = {}


def utcnow():
    return datetime.now(timezone.utc)


def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign TEXT NOT NULL,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                phone_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                code_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            );
        """)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


class JitunBDHandler(BaseHTTPRequestHandler):
    server_version = "JitunBD/1.0"

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")

    def client_key(self):
        forwarded = self.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",", 1)[0].strip()
        return self.client_address[0]

    def send_json(self, status, value):
        body = json_bytes(value)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
        }.get(path.suffix, "application/octet-stream")
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 100_000:
            raise ValueError("Request too large")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8")) if raw else {}

    def session_id(self):
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "jitunbd_session":
                return value
        return None

    def authenticated(self):
        session_id = self.session_id()
        session = sessions.get(session_id)
        expires = session["expires"] if session else None
        if expires and expires > utcnow():
            return True
        if session_id:
            sessions.pop(session_id, None)
        return False

    def csrf_valid(self):
        session_id = self.session_id()
        session = sessions.get(session_id)
        if not session:
            return False
        supplied = self.headers.get("X-CSRF-Token", "")
        return hmac.compare_digest(supplied, session["csrf"])

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            self.send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if path == "/api/admin/entries":
            if not self.authenticated():
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "লগইন প্রয়োজন"})
                return
            with db() as connection:
                rows = connection.execute(
                    "SELECT id,campaign,name,phone,phone_verified,created_at "
                    "FROM entries ORDER BY id DESC"
                ).fetchall()
            self.send_json(HTTPStatus.OK, {"entries": [dict(row) for row in rows]})
            return

        if path == "/api/admin/me":
            self.send_json(
                HTTPStatus.OK if self.authenticated() else HTTPStatus.UNAUTHORIZED,
                {"authenticated": self.authenticated()},
            )
            return

        relative = path.lstrip("/") or "index.html"
        target = (ROOT / relative).resolve()
        if ROOT not in target.parents and target != ROOT:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        self.send_file(target)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self.read_json()
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return

        if path == "/api/otp/request":
            phone = str(body.get("phone", "")).strip()
            if not re.fullmatch(r"01[3-9][0-9]{8}", phone):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "সঠিক মোবাইল নম্বর দিন"})
                return
            with otp_request_lock:
                now = time.monotonic()
                timestamps = [
                    timestamp for timestamp in otp_request_times.get(phone, [])
                    if now - timestamp < 60
                ]
                if len(timestamps) >= 3:
                    self.send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "আবার চেষ্টা করার আগে অপেক্ষা করুন"})
                    return
                timestamps.append(now)
                otp_request_times[phone] = timestamps
            code = f"{secrets.randbelow(900000) + 100000}"
            code_hash = hashlib.sha256(code.encode()).hexdigest()
            expires_at = (utcnow() + timedelta(minutes=5)).isoformat()
            with db() as connection:
                connection.execute(
                    "UPDATE otp_codes SET used=1 WHERE phone=?",
                    (phone,),
                )
                connection.execute(
                    "INSERT INTO otp_codes(phone,code_hash,expires_at) VALUES(?,?,?)",
                    (phone, code_hash, expires_at),
                )

            if SMS_WEBHOOK_URL:
                try:
                    payload = json_bytes({"phone": phone, "code": code})
                    request = urllib.request.Request(
                        SMS_WEBHOOK_URL,
                        data=payload,
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(request, timeout=8).read()
                except Exception as error:
                    print(f"SMS webhook failed: {error}")
                    self.send_json(HTTPStatus.BAD_GATEWAY, {"error": "SMS পাঠানো যায়নি"})
                    return
            elif SMS_PROVIDER == "bulksmsbd":
                if not SMS_API_KEY or not SMS_API_URL:
                    self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "SMS provider configuration বাকি"})
                    return
                try:
                    params = urllib.parse.urlencode({
                        "api_key": SMS_API_KEY,
                        "senderid": SMS_SENDER_ID,
                        "number": phone,
                        "message": f"JitunBD OTP: {code}",
                    }).encode("utf-8")
                    request = urllib.request.Request(
                        SMS_API_URL,
                        data=params,
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                        method="POST",
                    )
                    response = urllib.request.urlopen(request, timeout=10)
                    response_body = response.read().decode("utf-8", "replace")
                    if response.status < 200 or response.status >= 300:
                        raise RuntimeError(f"SMS provider status {response.status}")
                    print(f"[SMS] BulksmsBD submitted for {phone}: {response_body[:200]}")
                except Exception as error:
                    print(f"SMS provider failed: {error}")
                    self.send_json(HTTPStatus.BAD_GATEWAY, {"error": "SMS পাঠানো যায়নি"})
                    return
            else:
                print(f"[DEV OTP] {phone}: {code}")

            self.send_json(HTTPStatus.OK, {"sent": True})
            return

        if path == "/api/otp/verify":
            phone = str(body.get("phone", "")).strip()
            code = str(body.get("code", "")).strip()
            with admin_login_lock:
                key = f"otp:{phone}:{self.client_key()}"
                now = time.monotonic()
                attempts = [
                    timestamp for timestamp in otp_verify_times.get(key, [])
                    if now - timestamp < 300
                ]
                if len(attempts) >= 10:
                    self.send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "OTP-এর অনেক ভুল চেষ্টা হয়েছে"})
                    return
                attempts.append(now)
                otp_verify_times[key] = attempts
            code_hash = hashlib.sha256(code.encode()).hexdigest()
            with db() as connection:
                row = connection.execute(
                    "SELECT id,expires_at FROM otp_codes "
                    "WHERE phone=? AND code_hash=? AND used=0 "
                    "ORDER BY id DESC LIMIT 1",
                    (phone, code_hash),
                ).fetchone()
                if not row:
                    self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "ভুল OTP"})
                    return
                if datetime.fromisoformat(row["expires_at"]) < utcnow():
                    self.send_json(HTTPStatus.GONE, {"error": "OTP-এর সময় শেষ"})
                    return
                connection.execute(
                    "UPDATE otp_codes SET used=1 WHERE id=?",
                    (row["id"],),
                )
            verified_phones[phone] = utcnow() + timedelta(minutes=15)
            self.send_json(HTTPStatus.OK, {"verified": True})
            return

        if path == "/api/entries":
            campaign = str(body.get("campaign", "")).strip()[:120]
            name = str(body.get("name", "")).strip()[:80]
            phone = str(body.get("phone", "")).strip()
            otp_verified = body.get("otp_verified") is True
            if not campaign or len(name) < 2:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "সব তথ্য পূরণ করুন"})
                return
            if not re.fullmatch(r"01[3-9][0-9]{8}", phone):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "সঠিক মোবাইল নম্বর দিন"})
                return
            verification_expires = verified_phones.get(phone)
            if not otp_verified or not verification_expires or verification_expires < utcnow():
                self.send_json(HTTPStatus.PRECONDITION_REQUIRED, {"error": "OTP verification প্রয়োজন"})
                return
            verified_phones.pop(phone, None)
            with db() as connection:
                connection.execute(
                    "INSERT INTO entries(campaign,name,phone,phone_verified,created_at) "
                    "VALUES(?,?,?,?,?)",
                    (campaign, name, phone, 1, utcnow().isoformat()),
                )
            self.send_json(HTTPStatus.CREATED, {"accepted": True})
            return

        if path == "/api/admin/login":
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
            if not ADMIN_PASSWORD:
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "ADMIN_PASSWORD সেট করুন"})
                return
            with admin_login_lock:
                key = self.client_key()
                now = time.monotonic()
                attempts = [
                    timestamp for timestamp in admin_login_times.get(key, [])
                    if now - timestamp < 300
                ]
                if len(attempts) >= 5:
                    self.send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "অনেকবার চেষ্টা হয়েছে, ৫ মিনিট পরে আবার চেষ্টা করুন"})
                    return
                attempts.append(now)
                admin_login_times[key] = attempts
            if not hmac.compare_digest(username, ADMIN_USERNAME):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "ভুল লগইন"})
                return
            salt = ""
            if not hmac.compare_digest(password, ADMIN_PASSWORD):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "ভুল লগইন"})
                return
            session_id = secrets.token_urlsafe(32)
            csrf_token = secrets.token_urlsafe(32)
            sessions[session_id] = {
                "expires": utcnow() + timedelta(hours=8),
                "csrf": csrf_token,
            }
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Set-Cookie",
                f"jitunbd_session={session_id}; HttpOnly; Path=/; SameSite=Strict; "
                f"Max-Age=28800{'; Secure' if SECURE_COOKIES else ''}",
            )
            self.end_headers()
            self.wfile.write(json_bytes({"authenticated": True, "csrf": csrf_token}))
            return

        if path == "/api/admin/logout":
            if not self.authenticated() or not self.csrf_valid():
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "Invalid session"})
                return
            session_id = self.session_id()
            sessions.pop(session_id, None)
            self.send_response(HTTPStatus.OK)
            self.send_header("Set-Cookie", "jitunbd_session=; HttpOnly; Path=/; Max-Age=0")
            self.end_headers()
            self.wfile.write(json_bytes({"authenticated": False}))
            return

        if path == "/api/admin/draw":
            if not self.authenticated():
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "লগইন প্রয়োজন"})
                return
            if not self.csrf_valid():
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "Invalid session"})
                return
            campaign = str(body.get("campaign", "")).strip()[:120]
            try:
                count = max(1, min(100, int(body.get("count", 1))))
            except (TypeError, ValueError):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "বিজয়ীর সংখ্যা সঠিক নয়"})
                return
            with db() as connection:
                rows = connection.execute(
                    "SELECT id,campaign,name,phone,created_at FROM entries "
                    "WHERE campaign=? ORDER BY RANDOM() LIMIT ?",
                    (campaign, count),
                ).fetchall()
            self.send_json(HTTPStatus.OK, {"winners": [dict(row) for row in rows]})
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint পাওয়া যায়নি"})


def main():
    init_db()
    print(f"JitunBD server: http://{HOST}:{PORT}")
    print(f"Database: {DB_PATH}")
    ThreadingHTTPServer((HOST, PORT), JitunBDHandler).serve_forever()


if __name__ == "__main__":
    main()
