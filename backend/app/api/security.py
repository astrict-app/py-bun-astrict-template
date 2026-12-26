from uuid import UUID
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from app.domain.identity import Identity
from app.infrastructure import errors
from app.services import access


def current_user(request: Request) -> Identity:
    # The app must only be reachable through Astrict's private gateway.
    if request.headers.get("x-astrict-auth-type") != "session":
        raise HTTPException(401, "Sign in through Astrict")
    try:
        user_id = UUID(request.headers.get("x-astrict-user-id", ""))
    except ValueError:
        raise HTTPException(401, "Invalid Astrict identity") from None
    errors.identify(user_id)
    return Identity(user_id, request.headers.get("x-astrict-user-assertion"))


def require(permission: str):
    async def dependency(user: Identity = Depends(current_user)) -> Identity:
        await access.check(user, permission)
        return user
    return dependency


def same_origin(request: Request):
    # Browser cross-site writes must not use the gateway's session cookie.
    origin = request.headers.get("origin")
    host = request.headers.get("host", "")
    if request.headers.get("sec-fetch-site") == "cross-site" or (origin and urlsplit(origin).netloc.lower() != host.lower()):
        raise HTTPException(403, "Cross-origin request denied")
