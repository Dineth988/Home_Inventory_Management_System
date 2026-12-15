from typing import Annotated
from pydantic import BaseModel, StringConstraints

CategoryNameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
DescriptionStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class CategoryCreateRequest(BaseModel):
    category_name: CategoryNameStr
    category_description: DescriptionStr | None = None


class CategoryUpdateRequest(BaseModel):
    category_name: CategoryNameStr
    category_description: DescriptionStr | None = None


class CategoryResponse(BaseModel):
    category_id: int
    inventory_id: int
    category_name: str
    category_description: str | None
    created_at: str
