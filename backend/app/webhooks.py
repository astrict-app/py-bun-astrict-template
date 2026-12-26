"""The public webhook service: verify, store, answer, then process.

It is a separate app from app.main because its route is public. Never include
the private API's router here: without Astrict's private gateway in front,
X-Astrict-* identity headers prove nothing.
"""

import logging
import os
import sys
from contextlib import asynccontextmanager

import psycopg
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.infrastructure import errors
from app.infrastructure.database import session
from app.migrate import run as migrate
from app.services.events import emit, process_soon
from app.services.webhooks import SOURCES, Malformed, Rejected

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger("webhooks")
# Payloads are customer data, and exceptions often quote what they choke on.
errors.configure(hide_messages=True)

MAX_BODY_BYTES = 5 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    logger.info("webhooks.ready")
    yield


app = FastAPI(title="Webhooks", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/hooks/health")
def health():
    return {"ok": True}


@app.post("/hooks/{source}", status_code=202)
async def receive(source: str, request: Request, background: BackgroundTasks):
    verify = SOURCES.get(source)
    if verify is None:
        raise HTTPException(404, "Unknown webhook source")
    secret = os.getenv(f"WEBHOOK_SECRET_{source.upper()}")
    if not secret:
        logger.error("webhook.secret_missing source=%s", source)
        raise HTTPException(503, "Webhook source is not configured")
    body = await _read(request)
    try:
        delivery = verify(secret, request.headers, body)
    except Rejected as error:
        logger.warning("webhook.rejected source=%s reason=%s", source, error)
        raise HTTPException(401, "Invalid signature") from None
    except Malformed as error:
        logger.warning("webhook.malformed source=%s reason=%s", source, error)
        raise HTTPException(400, str(error)) from None
    try:
        event_id = await run_in_threadpool(_store, source, delivery)
    except psycopg.DataError:
        # For example \u0000 in a string, which PostgreSQL cannot store.
        logger.warning("webhook.malformed source=%s reason=unstorable", source)
        raise HTTPException(400, "Payload cannot be stored") from None
    logger.info("webhook.received source=%s event_id=%s duplicate=%s", source, event_id, event_id is None)
    # Runs after the response. If this process stops first, the retry job takes over.
    background.add_task(process_soon)
    return {"received": True}


def _store(source, delivery):
    with session() as db:
        return emit(
            db, f"{source}.{delivery.type}", delivery.payload,
            source=source, dedupe_key=delivery.key,
        )


async def _read(request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "Payload is too large")
    return bytes(body)
