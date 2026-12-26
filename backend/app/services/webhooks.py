"""Verify webhook deliveries.

The sender is not signed in to Astrict: its signature is the only proof of who
sent a request. Verify the raw bytes, before parsing them.

To add a sender, write a function that returns a Delivery or raises Rejected,
and add it to SOURCES. Its secret is WEBHOOK_SECRET_<SOURCE>.
"""

import base64
import binascii
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

# Old signed requests are refused, so a captured one cannot be sent again.
TOLERANCE_SECONDS = 300


class Rejected(Exception):
    """The signature is missing, wrong or too old."""


class Malformed(Exception):
    """The request is signed correctly but is not a usable event."""


@dataclass
class Delivery:
    type: str
    key: str  # The sender's ID for this event; the same ID is stored once.
    payload: dict


def github(secret, headers, body):
    """https://docs.github.com/webhooks (choose content type application/json)"""

    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    _match([headers.get("x-hub-signature-256", "")], f"sha256={digest}")
    return _delivery(
        headers.get("x-github-event"), headers.get("x-github-delivery"), _parse(body)
    )


def stripe(secret, headers, body):
    """https://docs.stripe.com/webhooks#verify-manually"""

    parts = [
        part.strip().partition("=")[::2]
        for part in headers.get("stripe-signature", "").split(",")
    ]
    timestamp = next((value for name, value in parts if name == "t"), "")
    _recent(timestamp)
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    _match([value for name, value in parts if name == "v1"], digest.hexdigest())
    payload = _parse(body)
    return _delivery(payload.get("type"), payload.get("id"), payload)


def standard(secret, headers, body):
    """https://www.standardwebhooks.com, used by many senders and simple to
    sign in your own systems. The secret is base64, with or without whsec_."""

    message_id = headers.get("webhook-id", "")
    timestamp = headers.get("webhook-timestamp", "")
    _recent(timestamp)
    try:
        key = base64.b64decode(secret.removeprefix("whsec_"), validate=True)
    except binascii.Error:
        raise Rejected("the configured secret is not base64") from None
    signed = f"{message_id}.{timestamp}.".encode() + body
    digest = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    _match(headers.get("webhook-signature", "").split(), f"v1,{digest}")
    payload = _parse(body)
    return _delivery(payload.get("type"), message_id, payload)


SOURCES = {"github": github, "stripe": stripe, "standard": standard}


def _match(received, expected):
    # Bytes, because compare_digest refuses text that is not ASCII.
    if not any(hmac.compare_digest(r.encode(), expected.encode()) for r in received):
        raise Rejected("signature does not match")


def _recent(timestamp):
    if not (timestamp.isascii() and timestamp.isdigit() and len(timestamp) <= 12):
        raise Rejected("timestamp is missing")
    if abs(time.time() - int(timestamp)) > TOLERANCE_SECONDS:
        raise Rejected("timestamp is too old")


def _parse(body):
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        raise Malformed("body is not JSON") from None
    if not isinstance(payload, dict):
        raise Malformed("body is not a JSON object")
    return payload


def _delivery(event_type, key, payload):
    for value in (event_type, key):
        if not isinstance(value, str) or not 0 < len(value) <= 255:
            raise Malformed("event type or ID is missing")
    return Delivery(event_type, key, payload)
