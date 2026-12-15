from typing import Annotated, Literal
from pydantic import BaseModel, Field, StringConstraints

ItemNameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
CommentStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
QuantityUnit = Literal["count", "kg", "g", "ml", "l"]


class ItemCreateRequest(BaseModel):
    name: ItemNameStr
    quantity: float = Field(default=0, ge=0)
    unit: QuantityUnit = "count"
    comment: CommentStr | None = None


class ItemUpdateRequest(BaseModel):
    name: ItemNameStr
    quantity: float = Field(ge=0)
    unit: QuantityUnit = "count"
    comment: CommentStr | None = None
    category_id: int = Field(gt=0)
    version: int = Field(ge=1)


class ItemResponse(BaseModel):
    item_id: int
    inventory_id: int
    category_id: int
    name: str
    quantity: float
    unit: QuantityUnit
    comment: str | None
    version: int
    created_at: str
    updated_at: str
