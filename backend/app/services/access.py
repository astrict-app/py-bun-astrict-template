"""Astrict workload API; never send workload tokens or assertions to the browser."""
import os

import httpx
from fastapi import HTTPException
from app.domain.identity import Identity


def config():
    base = os.getenv("ASTRICT_API_URL", "").rstrip("/")
    token = os.getenv("ASTRICT_WORKLOAD_TOKEN", "")
    if not base or not token:
        raise HTTPException(503, "Authorization is unavailable")
    return base, token


async def check(identity: Identity, permission: str):
    base, token = config()
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(f"{base}/permission-checks",
                headers={"Authorization": f"Bearer {token}"},
                json={"user_id": str(identity.user_id), "permissions": [permission]})
            response.raise_for_status()
            allowed = response.json()["allowed"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Authorization is unavailable") from None
    if allowed is not True:
        raise HTTPException(403, "Permission required")


async def assign_role(identity: Identity, user_id: str, role: str):
    base, token = config()
    if not identity.assertion:
        raise HTTPException(403, "Astrict user assertion required")
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(f"{base}/role-assignments",
                headers={"Authorization": f"Bearer {token}", "X-Astrict-Acting-User": identity.assertion},
                json={"user_id": user_id, "role": role})
        if response.status_code in (400, 403, 404, 409, 422):
            raise HTTPException(response.status_code, "Role assignment was rejected")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Role assignment is unavailable") from None
