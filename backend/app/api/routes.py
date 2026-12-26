from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.api.security import current_user, require, same_origin
from app.domain.identity import Identity
from app.infrastructure import errors
from app.services.access import assign_role
from app.services.current_user import CurrentUser, get_current_user
from app.services import membership
from app.services.access import check

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/me", response_model=CurrentUser)
async def me(response: Response, user: Identity = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return await get_current_user(user)


class BrowserFrame(BaseModel):
    filename: str = Field(max_length=200)
    function: str = Field(max_length=200)
    lineno: int = Field(ge=0)


class BrowserError(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    message: str = Field(max_length=500)
    stack: list[BrowserFrame] = Field(max_length=30)
    path: str = Field(max_length=200, pattern=r"^/[^?#]*$")


@router.post("/errors", status_code=204, dependencies=[Depends(same_origin), Depends(current_user)])
def browser_error(body: BrowserError):
    """Errors in the frontend, from frontend/src/lib/errors.ts."""

    stack = [frame.model_dump() for frame in body.stack]
    errors.report_browser(body.name, body.message, stack, body.path)


class RoleAssignment(BaseModel):
    user_id: UUID
    role: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")


@router.post("/users/roles", dependencies=[Depends(same_origin)])
async def add_user_role(
    body: RoleAssignment, user: Identity = Depends(require("app.users.manage"))
):
    return await assign_role(user, str(body.user_id), body.role)


@router.get("/users/capabilities")
async def membership_capabilities(
    response: Response, user: Identity = Depends(current_user)
):
    response.headers["Cache-Control"] = "no-store"
    try:
        await check(user, "app.users.manage")
        result, _ = await membership.request(user, "GET", "membership-capabilities")
        return result
    except HTTPException as error:
        if error.status_code != 403:
            raise
        return {
            "can_manage_project_members": False,
            "can_invite_organization_members": False,
        }


class MemberRecipient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID | None = None
    email: str | None = Field(default=None, min_length=3, max_length=320)

    @model_validator(mode="after")
    def one_recipient(self):
        if (self.user_id is None) == (self.email is None):
            raise ValueError("Supply exactly one of user_id or email")
        return self


class InternalRecipient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)


@router.post("/users/members", dependencies=[Depends(same_origin)])
async def add_member(
    body: MemberRecipient,
    response: Response,
    idempotency_key: str = Header(min_length=1, max_length=128),
    user: Identity = Depends(require("app.users.manage")),
):
    result, response.status_code = await membership.request(
        user,
        "POST",
        "members",
        body=body.model_dump(mode="json", exclude_none=True),
        key=idempotency_key,
    )
    response.headers["Cache-Control"] = "no-store"
    # Link your own business records only for added/already_member outcomes.
    # For invited recipients, retain invitation_id and wait for active membership.
    return result


@router.post("/users/organization-invitations", dependencies=[Depends(same_origin)])
async def invite_internal_member(
    body: InternalRecipient,
    response: Response,
    idempotency_key: str = Header(min_length=1, max_length=128),
    user: Identity = Depends(require("app.users.manage")),
):
    result, response.status_code = await membership.request(
        user,
        "POST",
        "organization-invitations",
        body=body.model_dump(),
        key=idempotency_key,
    )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/users/invitations")
async def pending_invitations(
    response: Response,
    organization: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    user: Identity = Depends(require("app.users.manage")),
):
    path = "organization-invitations" if organization else "invitations"
    result, _ = await membership.request(
        user, "GET", f"{path}?offset={offset}&limit={limit}"
    )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.delete(
    "/users/invitations/{invitation_id}", dependencies=[Depends(same_origin)]
)
async def cancel_invitation(
    invitation_id: UUID,
    response: Response,
    organization: bool = False,
    user: Identity = Depends(require("app.users.manage")),
):
    path = "organization-invitations" if organization else "invitations"
    result, _ = await membership.request(user, "DELETE", f"{path}/{invitation_id}")
    response.headers["Cache-Control"] = "no-store"
    return result
