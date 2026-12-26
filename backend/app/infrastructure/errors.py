"""Report errors to Astrict: they show up in the project's Logs tab.

Astrict sets SENTRY_DSN in every deployed service. Without it, for example on
your own computer, nothing is sent. Reported are requests and jobs that crash
and everything logged with ``logger.error`` or ``logger.exception``.

Customer data stays out: no request bodies, headers, cookies, query strings or
variable values are sent. Astrict also removes passwords, tokens and email
addresses, but it cannot recognize a name inside your own error message.
"""

import logging
import os

import sentry_sdk
from sentry_sdk.integrations.atexit import AtexitIntegration
from sentry_sdk.integrations.dedupe import DedupeIntegration
from sentry_sdk.integrations.excepthook import ExcepthookIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.integrations.threading import ThreadingIntegration

HIDDEN = "Message hidden: it may hold customer data"


def configure(*, hide_messages=False):
    """Call this first in every process that starts.

    ``hide_messages`` keeps the text of exceptions out of reports. Use it where
    the code works on data from outside, such as webhooks and events.
    """

    if not os.getenv("SENTRY_DSN"):
        return
    sentry_sdk.init(
        # Only these: the automatic ones also read SQL, arguments and requests
        # to other services.
        default_integrations=False,
        auto_enabling_integrations=False,
        integrations=[
            # Answers of 500 and up that the code chose itself are not crashes.
            StarletteIntegration(failed_request_status_codes=set()),
            FastApiIntegration(failed_request_status_codes=set()),
            LoggingIntegration(level=None, event_level=logging.ERROR),
            ExcepthookIntegration(),
            ThreadingIntegration(),
            DedupeIntegration(),
            AtexitIntegration(callback=lambda pending, timeout: None),
        ],
        before_send=lambda event, hint: _clean(event, hint, hide_messages),
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        max_breadcrumbs=0,
    )


def report(error):
    """Report an exception that the code handles itself."""

    sentry_sdk.capture_exception(error)


def identify(user_id):
    """Count how many people an error affects. Astrict stores a pseudonym."""

    sentry_sdk.set_user({"id": str(user_id)})


def report_browser(name, message, stack, path):
    """Pass on an error from the frontend (app/api/routes.py)."""

    sentry_sdk.capture_event(
        {
            "platform": "javascript",
            "level": "error",
            "transaction": path,
            "tags": {"source": "browser"},
            "exception": {
                "values": [
                    {
                        "type": name,
                        "value": message,
                        "mechanism": {"type": "browser", "handled": False},
                        "stacktrace": {"frames": stack},
                    }
                ]
            },
        }
    )


def _clean(event, hint, hide_messages):
    if getattr(hint.get("log_record"), "reported", False):
        return None  # The exception behind this line was already reported.
    request = event.get("request", {})
    event["request"] = {key: request[key] for key in ("method", "url") if key in request}
    for value in event.get("exception", {}).get("values", []):
        if hide_messages:
            value["value"] = HIDDEN
        elif value.get("value"):
            # PostgreSQL puts the row's own values on the lines after the first.
            value["value"] = value["value"].split("\n", 1)[0]
    return event
