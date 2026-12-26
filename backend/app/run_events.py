"""Process events outside a request.

python -m app.run_events --once   cron: retry due events, clean up and exit
python -m app.run_events          worker: wait for events and process them
"""

import logging
import os
import signal
import sys
import threading

import psycopg

from app.infrastructure import errors
from app.migrate import run as migrate
from app.services.events import CHANNEL, clean_up, drain

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger("events")

# Retries become due without a notification, so look at least this often. It
# also bounds how long a stop signal waits (containers get 30 seconds).
POLL_SECONDS = 5


def once(stop):
    count = drain(stop=stop.is_set)
    clean_up()
    logger.info("events.retry_finished processed=%d", count)


def forever(stop):
    while not stop.is_set():
        try:
            # LISTEN needs a session, so use the direct URL, not the pooled one.
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, connect_timeout=5) as db:
                db.execute(f"LISTEN {CHANNEL}")
                logger.info("events.worker_ready")
                while not stop.is_set():
                    drain(stop=stop.is_set)
                    if stop.is_set():
                        break
                    for _ in db.notifies(timeout=POLL_SECONDS, stop_after=1):
                        pass
        except psycopg.OperationalError as error:
            logger.warning("events.database_unavailable error=%s", type(error).__name__)
            stop.wait(POLL_SECONDS)


def main(arguments):
    # Payloads are customer data, and exceptions often quote what they choke on.
    errors.configure(hide_messages=True)
    # Finish the current event on a stop signal instead of losing it.
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    if not os.getenv("DATABASE_URL"):
        logger.warning("events.disabled DATABASE_URL is not set")
        if "--once" not in arguments:
            stop.wait()
        return
    migrate()
    if "--once" in arguments:
        once(stop)
    else:
        forever(stop)


if __name__ == "__main__":
    main(sys.argv[1:])
