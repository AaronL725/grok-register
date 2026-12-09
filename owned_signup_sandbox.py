"""Ephemeral, loopback-only signup sandbox; no third-party accounts are created."""
from contextlib import contextmanager
from dataclasses import dataclass
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import randbelow, token_urlsafe
from threading import Condition, Thread
from time import monotonic
from urllib.parse import parse_qs, quote, urlsplit
import re


_TEST_EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@example\.test\Z")


class SandboxState:
    """In-memory verification state. Never sends mail or persists accounts."""

    def __init__(self):
        self._condition = Condition()
        self._requests = {}
        self._post_counts = {"/signup": 0, "/verify": 0}

    def record_post(self, path):
        with self._condition:
            if path in self._post_counts:
                self._post_counts[path] += 1
                self._condition.notify_all()

    def post_counts(self):
        with self._condition:
            return self._post_counts["/signup"], self._post_counts["/verify"]

    def wait_for_post(self, path, timeout=10):
        deadline = monotonic() + timeout
        with self._condition:
            while self._post_counts.get(path, 0) < 1:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    return False
                self._condition.wait(remaining)
            return True

    def create(self, email):
        if not _TEST_EMAIL.fullmatch(email):
            raise ValueError("sandbox_email_required")
        identifier = token_urlsafe(18)
        with self._condition:
            self._requests[identifier] = {
                "email": email, "code": f"{randbelow(1000000):06d}", "completed": False,
            }
        return identifier

    def verification_code(self, identifier):
        with self._condition:
            return self._requests[identifier]["code"]

    def finish(self, identifier, code):
        if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
            return False
        with self._condition:
            item = self._requests.get(identifier)
            if item is None or item["completed"] or not compare_digest(item["code"], code):
                return False
            item["completed"] = True
            return True

    def completed(self, identifier):
        with self._condition:
            return bool(self._requests.get(identifier, {}).get("completed"))


@dataclass(frozen=True)
class Sandbox:
    signup_url: str
    state: SandboxState


@contextmanager
def signup_sandbox():
    """Start an isolated HTTP fixture on 127.0.0.1 and tear it down on exit."""
    state = SandboxState()
    secret = token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass  # Never log local verification codes or form values.

        def reply(self, status, body):
            data = ("<!doctype html><meta charset='utf-8'>" + body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; form-action 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, location):
            self.send_response(303)
            self.send_header("Location", location)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()

        @staticmethod
        def value(fields, key):
            values = fields.get(key, [])
            return values[0] if len(values) == 1 else ""

        def authorized(self, fields):
            token = self.value(fields, "token")
            return bool(token) and token.isascii() and compare_digest(token, secret)

        def do_GET(self):
            parsed = urlsplit(self.path)
            fields = parse_qs(parsed.query)
            if not self.authorized(fields):
                return self.reply(404, "<h1>Not found</h1>")
            if parsed.path == "/signup":
                return self.reply(200,
                    "<h1>Owned signup sandbox</h1>"
                    "<form method='post' action='/signup'>"
                    f"<input type='hidden' name='token' value='{secret}'>"
                    "<input type='email' name='email' required>"
                    "<button id='submit-registration'>Register</button></form>")
            if parsed.path == "/verify":
                identifier = self.value(fields, "id")
                try:
                    state.verification_code(identifier)
                except KeyError:
                    return self.reply(404, "<h1>Not found</h1>")
                return self.reply(200,
                    "<h1>Sandbox email verification</h1>"
                    "<form method='post' action='/verify'>"
                    f"<input type='hidden' name='token' value='{secret}'>"
                    f"<input type='hidden' name='id' value='{quote(identifier)}'>"
                    "<input name='code' required>"
                    "<button id='confirm-registration'>Verify</button></form>")
            return self.reply(404, "<h1>Not found</h1>")

        def do_POST(self):
            state.record_post(self.path)
            size = self.headers.get("Content-Length", "")
            if not size.isdigit() or int(size) > 2048:
                return self.reply(413, "<h1>Invalid request</h1>")
            try:
                fields = parse_qs(self.rfile.read(int(size)).decode("utf-8"))
            except UnicodeError:
                return self.reply(400, "<h1>Invalid request</h1>")
            if not self.authorized(fields):
                return self.reply(404, "<h1>Not found</h1>")
            if self.path == "/signup":
                try:
                    identifier = state.create(self.value(fields, "email"))
                except ValueError:
                    return self.reply(422, "<h1 id='signup-rejected'>Invalid sandbox email</h1>")
                return self.redirect(f"/verify?token={secret}&id={quote(identifier)}")
            if self.path == "/verify":
                if not state.finish(self.value(fields, "id"), self.value(fields, "code")):
                    return self.reply(422, "<h1 id='signup-rejected'>Invalid code</h1>")
                return self.reply(200, "<h1 id='signup-complete'>Sandbox registration complete</h1>")
            return self.reply(404, "<h1>Not found</h1>")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    worker = Thread(target=server.serve_forever, name="owned-signup-sandbox", daemon=True)
    worker.start()
    try:
        yield Sandbox(
            f"http://127.0.0.1:{server.server_port}/signup?token={secret}",
            state,
        )
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
