from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from app.api.security import current_user, require, same_origin
from app.domain.identity import Identity
from app.services.access import assign_role
from app.services.current_user import CurrentUser, get_current_user

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/me", response_model=CurrentUser)
async def me(response: Response, user: Identity = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return await get_current_user(user)


class RoleAssignment(BaseModel):
    user_id: UUID
    role: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")


@router.post("/users/roles", dependencies=[Depends(same_origin)])
async def add_user_role(body: RoleAssignment, user: Identity = Depends(require("app.users.manage"))):
    return await assign_role(user, str(body.user_id), body.role)
