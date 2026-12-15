from typing import Literal
from pydantic import BaseModel, EmailStr

PermissionLiteral = Literal["read", "edit"]


class ShareCreateRequest(BaseModel):
    email: EmailStr
    permission: PermissionLiteral


class ShareUpdateRequest(BaseModel):
    permission: PermissionLiteral


class ShareResponse(BaseModel):
    share_id: int
    inventory_id: int
    user_id: int
    email: str
    permission: PermissionLiteral
    shared_at: str
    updated_at: str
