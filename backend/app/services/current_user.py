"""Resolve the gateway-verified user against Astrict's project member directory."""
import asyncio
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.domain.identity import Identity
from app.services.access import config


class CurrentUser(BaseModel):
    user_id: str
    name: str | None = None
    avatar_ink: str | None = None
    avatar_subject: str | None = None
    profile_status: Literal['available', 'not_found', 'unavailable']


class Member(BaseModel):
    user_id: str
    name: str
    avatar_ink: str
    avatar_subject: str


class MemberPage(BaseModel):
    members: list[Member]
    next_offset: int | None


async def get_current_user(identity: Identity) -> CurrentUser:
    """Return only the signed-in member; directory credentials remain server-side.

    Astrict currently exposes a paginated member roster, not a single-user
    profile endpoint. Bound the lookup so a large project or slow workload API
    cannot hold the request indefinitely. Entry via an inherited organization
    role may not correspond to an explicit project-member record.
    """
    user_id = str(identity.user_id)
    fallback = CurrentUser(user_id=user_id, profile_status='unavailable')
    try:
        base, token = config()
        async with asyncio.timeout(5), httpx.AsyncClient(timeout=4) as client:
            offset = 0
            for _ in range(20):
                response = await client.get(
                    f'{base}/members',
                    headers={'Authorization': f'Bearer {token}'},
                    params={'offset': offset, 'limit': 100},
                )
                response.raise_for_status()
                page = MemberPage.model_validate(response.json())
                for member in page.members:
                    if member.user_id == user_id:
                        return CurrentUser(**member.model_dump(), profile_status='available')
                if page.next_offset is None:
                    return CurrentUser(user_id=user_id, profile_status='not_found')
                if page.next_offset <= offset:
                    return fallback
                offset = page.next_offset
    except (HTTPException, httpx.HTTPError, TimeoutError, ValueError, ValidationError):
        return fallback
    return fallback
