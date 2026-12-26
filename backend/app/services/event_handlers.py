"""What the app does when an event happens. Replace the examples.

Handlers can run more than once for the same event, so make them repeatable:
use upserts, and pass ``event.id`` as the idempotency key to other APIs.
Raise to retry later.
"""

import logging

from app.services.events import on

logger = logging.getLogger("events")


@on("github.ping")
def github_ping(event):
    """GitHub sends this when you create a webhook."""

    logger.info("github.webhook_connected hook_id=%s", event.payload.get("hook_id"))


@on("example.created")
def example_created(event):
    # 1. Do slow work, such as calling another API, outside a transaction.
    # 2. Write the result and mark the event done in one transaction.
    with event.transaction() as db:
        db.execute("SELECT 1")  # Your INSERT ... ON CONFLICT or UPDATE.
