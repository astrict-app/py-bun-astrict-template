"""What each process reports when something breaks, and what it keeps to itself.

Every case runs in its own Python process against a small receiver, so the real
start-up, SDK and shutdown are tested.
"""

import gzip
import json
import os
import subprocess
import sys
import textwrap
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest

URL = os.getenv("TEST_DATABASE_URL")
needs_database = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")
CUSTOMER = "Anna Jansen"


@pytest.fixture
def run():
    """Runs code with SENTRY_DSN set and returns the reports it sent."""

    received = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if self.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            lines = [json.loads(line) for line in body.splitlines() if line]
            received.extend(
                event for header, event in zip(lines[1:], lines[2:]) if header.get("type") == "event"
            )
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Receiver)
    Thread(target=server.serve_forever, daemon=True).start()

    def start(code, dsn=True, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SENTRY_", "DATABASE_"))}
        if dsn:
            clean["SENTRY_DSN"] = f"http://{'a' * 32}@127.0.0.1:{server.server_port}/errors/1"
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(code)],
            cwd=Path(__file__).parents[1],
            env=clean | env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return received, result

    yield start
    server.shutdown()


CRASHING_API = f"""
    from fastapi.testclient import TestClient
    from app.main import app

    @app.post("/api/orders/{{number}}")
    def order(number: int):
        raise ValueError("no stock\\nDETAIL: Key (name)=({CUSTOMER})")

    client = TestClient(app, raise_server_exceptions=False)
    answer = client.post(
        "/api/orders/17?search={CUSTOMER}", json={{"name": "{CUSTOMER}"}},
        headers={{"Cookie": "session={CUSTOMER}", "X-Name": "{CUSTOMER}"}},
    )
    assert answer.status_code == 500
"""


def test_a_crashing_request_is_reported_once_without_its_data(run):
    reports, result = run(CRASHING_API)
    assert result.returncode == 0, result.stderr
    (report,) = reports
    # Starlette's middleware wraps it in a group; the error itself comes last.
    raised = report["exception"]["values"][-1]
    assert (raised["type"], raised["value"]) == ("ValueError", "no stock")
    assert raised["stacktrace"]["frames"][-1]["function"] == "order"
    assert report["request"].keys() == {"method", "url"}
    assert CUSTOMER not in json.dumps(report).replace(json.dumps(CRASHING_API)[1:-1], "")


def test_without_a_dsn_nothing_is_sent(run):
    reports, result = run(CRASHING_API, dsn=False)
    assert result.returncode == 0, result.stderr
    assert reports == []


def test_a_browser_error_is_passed_on(run):
    reports, result = run(
        """
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)
        body = {"name": "TypeError", "message": "x is undefined", "path": "/orders",
                "stack": [{"filename": "/assets/index.js", "function": "open", "lineno": 3}]}
        assert client.post("/api/errors", json=body).status_code == 401
        user = {"X-Astrict-Auth-Type": "session",
                "X-Astrict-User-Id": "0b5d4a3e-1111-4222-8333-444455556666"}
        other = user | {"Origin": "https://elsewhere.example"}
        assert client.post("/api/errors", json=body, headers=other).status_code == 403
        query = body | {"path": "/orders?name=Anna"}
        assert client.post("/api/errors", json=query, headers=user).status_code == 422
        assert client.post("/api/errors", json=body, headers=user).status_code == 204
        """
    )
    assert result.returncode == 0, result.stderr
    (report,) = reports
    assert report["platform"] == "javascript" and report["transaction"] == "/orders"
    assert report["exception"]["values"][0]["type"] == "TypeError"
    assert report["user"] == {"id": "0b5d4a3e-1111-4222-8333-444455556666"}


@needs_database
def test_a_webhook_whose_event_keeps_failing_is_reported_at_the_last_attempt(run):
    reports, result = run(
        f"""
        import hashlib, hmac, json
        from fastapi.testclient import TestClient
        from app.infrastructure.database import session
        from app.services import event_handlers, events
        from app.webhooks import app

        def order(event):
            raise KeyError(event.payload["name"])

        events._handlers["github.order"] = order
        body = json.dumps({{"name": "{CUSTOMER}"}}).encode()
        headers = {{
            "X-Hub-Signature-256": "sha256=" + hmac.new(b"secret", body, hashlib.sha256).hexdigest(),
            "X-GitHub-Event": "order", "X-GitHub-Delivery": "errors-1",
        }}
        with TestClient(app) as client:
            with session() as db:
                db.execute("TRUNCATE events")
            assert client.post("/hooks/github", content=body, headers=headers).status_code == 202
            for attempt in range(events.MAX_ATTEMPTS + 1):
                with session() as db:
                    db.execute("UPDATE events SET available_at = now() WHERE status = 'pending'")
                events.drain()
            with session() as db:
                row = db.execute("SELECT status, last_error FROM events").fetchone()
            assert row["status"] == "failed" and "{CUSTOMER}" in row["last_error"]
        """,
        DATABASE_URL=URL or "",
        WEBHOOK_SECRET_GITHUB="secret",
    )
    assert result.returncode == 0, result.stderr
    (report,) = reports
    (raised,) = report["exception"]["values"]
    assert raised["type"] == "KeyError"
    assert raised["stacktrace"]["frames"][-1]["function"] == "order"
    assert "Jansen" not in raised["value"]


@needs_database
@pytest.mark.parametrize("arguments", [["--once"], []], ids=["cron", "worker"])
def test_a_crashing_event_process_is_reported_before_it_exits(run, arguments):
    reports, result = run(
        f"""
        from app import run_events

        def crash(**_):
            raise RuntimeError("payload of {CUSTOMER}")

        run_events.drain = crash
        run_events.main({arguments!r})
        """,
        DATABASE_URL=URL or "",
    )
    assert result.returncode == 1
    (report,) = reports
    (raised,) = report["exception"]["values"]
    assert raised["type"] == "RuntimeError" and "Jansen" not in raised["value"]
