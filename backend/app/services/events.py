"""Durable events in PostgreSQL: store, process, retry.

``emit`` stores an event in the caller's transaction, so the event exists if
and only if the change it describes was committed. ``drain`` claims due events
and runs the handler registered with ``on``. Any number of processes may drain
at once; ``FOR UPDATE SKIP LOCKED`` gives each event to one of them.

Delivery is at least once and unordered: a handler can run again after a crash,
so it must be safe to repeat.
"""

import logging
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field

from psycopg.types.json import Jsonb

from app.infrastructure import errors
from app.infrastructure.database import session

logger = logging.getLogger("events")

CHANNEL = "events"
MAX_ATTEMPTS = 8
# A claimed event that is not finished in this time is given to another
# process. Handlers must be faster; split longer work into several events.
LEASE_SECONDS = 600
KEEP_DONE_DAYS = 30

_handlers = {}


class LeaseLost(Exception):
    """The event was taken over by another process; this result is discarded."""


@dataclass
class Event:
    id: int
    type: str
    source: str
    payload: dict
    attempts: int
    finished: bool = field(default=False, repr=False)

    @contextmanager
    def transaction(self):
        """Commit the handler's writes and "this event is done" together.

        Use it for the last step of a handler, after slow calls: managed
        PostgreSQL ends transactions that are idle for a minute.
        """

        with session() as db:
            yield db
            _finish(db, self)
        self.finished = True


def on(event_type):
    """Register the handler of an event type. To fan out, emit more events."""

    def register(handler):
        if event_type in _handlers:
            raise ValueError(f"{event_type} already has a handler")
        _handlers[event_type] = handler
        return handler

    return register


def emit(db, event_type, payload, *, source="app", dedupe_key=None):
    """Store an event in ``db``'s transaction. Returns its id, or None if an
    event with this source and dedupe key is already stored."""

    row = db.execute(
        "INSERT INTO events (type, source, dedupe_key, payload) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT (source, dedupe_key) DO NOTHING RETURNING id",
        (event_type, source, dedupe_key, Jsonb(payload)),
    ).fetchone()
    if row is None:
        return None
    # Delivered on commit. Only an always-on worker listens.
    db.execute("SELECT pg_notify(%s, '')", (CHANNEL,))
    return row["id"]


def drain(*, seconds=240, stop=lambda: False):
    """Process due events until none are left, time is up or ``stop()``."""

    # Imported here so that every process that drains knows all handlers.
    from app.services import event_handlers  # noqa: F401

    deadline = time.monotonic() + seconds
    count = 0
    while time.monotonic() < deadline and not stop():
        event = _claim()
        if event is None:
            break
        _run(event)
        count += 1
    return count


def clean_up():
    """Delete old finished events. Failed ones stay until someone looks."""

    with session() as db:
        db.execute(
            "DELETE FROM events WHERE status = 'done'"
            " AND finished_at < now() - make_interval(days => %s)",
            (KEEP_DONE_DAYS,),
        )
        unhandled = db.execute(
            "SELECT type, count(*) AS count FROM events"
            " WHERE status = 'pending' AND NOT type = ANY(%s) GROUP BY type",
            (list(_handlers),),
        ).fetchall()
    for row in unhandled:
        logger.warning("event.no_handler type=%s count=%d", row["type"], row["count"])


def _claim():
    types = list(_handlers)
    with session() as db:
        # The process died during the last attempt, so nothing recorded it.
        abandoned = db.execute(
            "UPDATE events SET status = 'failed', finished_at = now(),"
            " last_error = 'Process stopped or lease expired during the last attempt'"
            " WHERE status = 'processing' AND available_at <= now() AND attempts >= %s",
            (MAX_ATTEMPTS,),
        ).rowcount
        if abandoned:
            logger.error("event.abandoned count=%d", abandoned)
        # Only types this release handles: during a rolling update the old
        # release must leave new event types for the new one.
        row = db.execute(
            "UPDATE events SET status = 'processing', attempts = attempts + 1,"
            " available_at = now() + make_interval(secs => %s)"
            " WHERE id = (SELECT id FROM events"
            " WHERE status IN ('pending', 'processing') AND available_at <= now()"
            " AND type = ANY(%s) ORDER BY available_at, id"
            " LIMIT 1 FOR UPDATE SKIP LOCKED)"
            " RETURNING id, type, source, payload, attempts",
            (LEASE_SECONDS, types),
        ).fetchone()
    return Event(**row) if row else None


def _run(event):
    start = time.monotonic()
    try:
        _handlers[event.type](event)
        if not event.finished:
            with session() as db:
                _finish(db, event)
    except LeaseLost:
        logger.warning("event.lease_lost id=%s type=%s", event.id, event.type)
    except Exception as error:
        # The message may hold customer data: keep it in the table, not in logs.
        # Most failures pass at the next attempt, so only the last is reported.
        last = event.attempts >= MAX_ATTEMPTS
        if last:
            errors.report(error)
        logger.log(
            logging.ERROR if last else logging.WARNING,
            "event.failed id=%s type=%s attempt=%d error=%s",
            event.id, event.type, event.attempts, type(error).__name__,
            extra={"reported": True},
        )
        _fail(event, error)
    else:
        logger.info(
            "event.done id=%s type=%s attempt=%d duration_ms=%d",
            event.id, event.type, event.attempts, (time.monotonic() - start) * 1000,
        )


def _finish(db, event):
    # attempts identifies this claim: another process's claim raised it.
    updated = db.execute(
        "UPDATE events SET status = 'done', finished_at = now(), last_error = NULL"
        " WHERE id = %s AND status = 'processing' AND attempts = %s",
        (event.id, event.attempts),
    )
    if updated.rowcount != 1:
        raise LeaseLost(event.id)


def _fail(event, error):
    last = event.attempts >= MAX_ATTEMPTS
    delay = 30 * 2**event.attempts  # 1 minute, 2, 4 ... about 2 hours in total
    message = f"{type(error).__name__}: {error}".replace("\x00", "")[:2000]
    with session() as db:
        db.execute(
            "UPDATE events SET status = %s, last_error = %s,"
            " available_at = now() + make_interval(secs => %s),"
            " finished_at = CASE WHEN %s THEN now() END"
            " WHERE id = %s AND status = 'processing' AND attempts = %s",
            ("failed" if last else "pending", message, delay, last, event.id, event.attempts),
        )


_state = threading.Lock()
_draining = False
_again = False


def process_soon():
    """Drain after a response, as a FastAPI background task.

    One drain runs per process. A call during a drain makes it look once more,
    so an event committed just as the drain ends is not left for the cron job.
    """

    global _draining, _again
    with _state:
        if _draining:
            _again = True
            return
        _draining = True
    while True:
        try:
            drain()
        except Exception:
            # The event is stored; the retry job picks it up.
            logger.exception("events.drain_failed")
        with _state:
            if not _again:
                _draining = False
                return
            _again = False
