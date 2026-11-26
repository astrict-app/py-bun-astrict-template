from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from app.api.security import current_user, require, same_origin
from app.domain.identity import Identity
from app.services.access import assign_role

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/me")
def me(user: Identity = Depends(current_user)):
    return {"user_id": str(user.user_id)}


class RoleAssignment(BaseModel):
    user_id: UUID
    role: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")


@router.post("/users/roles", dependencies=[Depends(same_origin)])
async def add_user_role(body: RoleAssignment, user: Identity = Depends(require("app.users.manage"))):
    return await assign_role(user, str(body.user_id), body.role)
