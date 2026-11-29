"""Delegated membership operations; the platform enforces internal admin status."""

import httpx
from fastapi import HTTPException

from app.domain.identity import Identity
from app.services.access import config


async def request(
    identity: Identity, method: str, path: str, *, body=None, key: str | None = None
):
    base, token = config()
    headers = {"Authorization": f"Bearer {token}"}
    if identity.assertion:
        headers["X-Astrict-Acting-User"] = identity.assertion
    # Connected Development may use a workload credential bound to the CLI
    # user's live session. Astrict verifies that fallback, never a browser ID.
    if key:
        headers["Idempotency-Key"] = key
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.request(
                method, f"{base}/{path}", headers=headers, json=body
            )
        messages = {
            400: "Check the recipient details",
            401: "Sign in through Astrict again",
            403: "An internal Astrict administrator with the required permission must perform this action",
            404: "This person or invitation is unavailable",
            409: "The person is already invited, the invitation has changed, or this retry key was already used",
            422: "Check the recipient details and retry key",
        }
        if response.status_code in messages:
            raise HTTPException(response.status_code, messages[response.status_code])
        response.raise_for_status()
        return response.json(), response.status_code
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            503, "Astrict membership management is unavailable. Try again later"
        ) from None
