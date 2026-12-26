"""Delivery guarantees, against a real PostgreSQL in TEST_DATABASE_URL."""

import json
import os
import threading
import time

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import run_events
from app.infrastructure.database import session
from app.migrate import run as migrate
from app.services import event_handlers, events  # noqa: F401
from app.webhooks import app
from tests.test_webhook_signatures import github_headers

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(autouse=True)
def database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("DATABASE_POOLED_URL", raising=False)
    monkeypatch.setenv("WEBHOOK_SECRET_GITHUB", "secret")
    monkeypatch.setattr(events, "_handlers", dict(events._handlers))
    migrate()
    with session() as db:
        db.execute("TRUNCATE events")
        db.execute("DROP TABLE IF EXISTS effects")
        db.execute("CREATE TABLE effects (event_id bigint)")


def add(event_type="test", payload=None, **options):
    with session() as db:
        return events.emit(db, event_type, payload or {}, **options)


def rows(query="SELECT * FROM events ORDER BY id"):
    with session() as db:
        return db.execute(query).fetchall()


def change(assignment):
    with session() as db:
        db.execute(f"UPDATE events SET {assignment}")


def test_webhook_is_stored_once_and_handled():
    seen = []
    events.on("github.push")(lambda event: seen.append(event.payload))
    body = json.dumps({"ref": "refs/heads/main"}).encode()
    with TestClient(app) as client:
        for _ in range(2):
            response = client.post("/hooks/github", content=body, headers=github_headers(body))
            assert response.status_code == 202
    assert seen == [{"ref": "refs/heads/main"}]
    assert [(r["type"], r["status"]) for r in rows()] == [("github.push", "done")]


def test_webhook_with_unstorable_text_is_refused():
    body = b'{"text": "\\u0000"}'
    with TestClient(app) as client:
        response = client.post("/hooks/github", content=body, headers=github_headers(body))
    assert response.status_code == 400


def test_webhook_is_accepted_when_its_handler_fails():
    @events.on("github.push")
    def fail(event):
        raise RuntimeError("down")

    with TestClient(app) as client:
        body = b"{}"
        assert client.post("/hooks/github", content=body, headers=github_headers(body)).status_code == 202
    assert rows()[0]["status"] == "pending"


def test_event_follows_the_transaction_that_emits_it():
    with pytest.raises(RuntimeError):
        with session() as db:
            events.emit(db, "test", {})
            raise RuntimeError
    assert rows() == []


def test_dedupe_keys_are_per_source():
    assert add(source="a", dedupe_key="1")
    assert add(source="a", dedupe_key="1") is None
    assert add(source="b", dedupe_key="1")
    assert add() and add()


def test_failure_is_retried_later_and_finally_kept():
    calls = []

    @events.on("test")
    def fail(event):
        calls.append(event.attempts)
        raise RuntimeError("bad \x00 text")

    add()
    assert events.drain() == 1
    row = rows("SELECT *, available_at - now() AS wait FROM events")[0]
    assert (row["status"], row["attempts"]) == ("pending", 1)
    assert 50 < row["wait"].total_seconds() <= 60
    assert row["last_error"] == "RuntimeError: bad  text"
    assert events.drain() == 0  # not due yet

    for _ in range(events.MAX_ATTEMPTS):
        change("available_at = now()")
        events.drain()
    assert calls == list(range(1, events.MAX_ATTEMPTS + 1))
    assert rows()[0]["status"] == "failed"


def test_transaction_commits_effect_and_completion_together():
    @events.on("test")
    def handle(event):
        with event.transaction() as db:
            db.execute("INSERT INTO effects VALUES (%s)", (event.id,))
            if event.attempts == 1:
                raise RuntimeError

    add()
    events.drain()
    assert rows("SELECT * FROM effects") == []
    change("available_at = now()")
    events.drain()
    assert len(rows("SELECT * FROM effects")) == 1
    assert rows()[0]["status"] == "done"


def test_event_of_a_stopped_process_is_taken_over_and_its_late_result_discarded():
    events.on("test")(lambda event: None)
    add()
    slow = events._claim()
    assert events.drain() == 0  # leased
    change("available_at = now()")
    assert events.drain() == 1
    with pytest.raises(events.LeaseLost):
        with slow.transaction() as db:
            db.execute("INSERT INTO effects VALUES (1)")
    assert rows("SELECT * FROM effects") == []
    events._fail(slow, RuntimeError())
    assert rows()[0]["status"] == "done"


def test_event_that_kills_its_process_does_not_run_forever():
    events.on("test")(lambda event: None)
    add()
    change(f"status = 'processing', attempts = {events.MAX_ATTEMPTS}, available_at = now()")
    assert events.drain() == 0
    assert rows()[0]["status"] == "failed"


def test_parallel_drains_run_each_event_once():
    seen = []

    @events.on("test")
    def handle(event):
        seen.append(event.id)
        time.sleep(0.01)

    ids = [add() for _ in range(40)]
    threads = [threading.Thread(target=events.drain) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(seen) == ids


def test_unknown_types_wait_for_a_release_that_handles_them():
    add("from.the.next.release")
    assert events.drain() == 0
    events.clean_up()
    assert rows()[0]["status"] == "pending"


def test_clean_up_removes_only_old_finished_events():
    events.on("test")(lambda event: None)
    add()
    events.drain()
    events.clean_up()
    assert len(rows()) == 1
    change("finished_at = now() - interval '31 days'")
    add()
    events.clean_up()
    assert [r["status"] for r in rows()] == ["pending"]


def test_process_soon_picks_up_an_event_added_during_a_drain(monkeypatch):
    # The event arrives after the drain's last look, before the drain ends.
    seen = []
    events.on("test")(lambda event: seen.append(event.id))
    drain = events.drain

    def late(**options):
        count = drain(**options)
        if not seen:
            add()
            events.process_soon()  # returns at once: a drain is running
        return count

    monkeypatch.setattr(events, "drain", late)
    events.process_soon()
    assert len(seen) == 1
    assert events._draining is False


def test_process_soon_recovers_after_an_error(monkeypatch):
    def broken():
        raise psycopg.OperationalError

    monkeypatch.setattr(events, "drain", broken)
    events.process_soon()
    assert events._draining is False


def test_worker_reacts_to_a_notification(monkeypatch):
    monkeypatch.setattr(run_events, "POLL_SECONDS", 20)
    handled, stop = threading.Event(), threading.Event()

    @events.on("test")
    def handle(event):
        stop.set()
        handled.set()

    worker = threading.Thread(target=run_events.forever, args=(stop,), daemon=True)
    worker.start()
    time.sleep(1)
    add()
    assert handled.wait(5)  # well before the next poll
    worker.join(5)
    assert not worker.is_alive()
