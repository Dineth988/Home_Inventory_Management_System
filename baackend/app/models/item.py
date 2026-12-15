from typing import Annotated
from pydantic import BaseModel, Field, StringConstraints

ItemNameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
CommentStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class ItemCreateRequest(BaseModel):
    name: ItemNameStr
    quantity: int = Field(default=0, ge=0)
    comment: CommentStr | None = None


class ItemUpdateRequest(BaseModel):
    name: ItemNameStr
    quantity: int = Field(ge=0)
    comment: CommentStr | None = None
    category_id: int = Field(gt=0)
    version: int = Field(ge=1)


class ItemResponse(BaseModel):
    item_id: int
    inventory_id: int
    category_id: int
    name: str
    quantity: int
    comment: str | None
    version: int
    created_at: str
    updated_at: str
