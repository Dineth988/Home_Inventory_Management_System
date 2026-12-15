from typing import Annotated, Literal
from pydantic import BaseModel, EmailStr, StringConstraints

PermissionLiteral = Literal["read", "edit"]
ShareCustomNameStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


class ShareCreateRequest(BaseModel):
    email: EmailStr
    permission: PermissionLiteral


class ShareUpdateRequest(BaseModel):
    permission: PermissionLiteral


class ShareRenameRequest(BaseModel):
    custom_name: ShareCustomNameStr | None = None


class ShareResponse(BaseModel):
    share_id: int
    inventory_id: int
    user_id: int
    email: str
    permission: PermissionLiteral
    custom_name: str | None = None
    shared_at: str
    updated_at: str
