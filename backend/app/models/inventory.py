from pydantic import BaseModel


class InventoryResponse(BaseModel):
    inventory_id: int
    owner_id: int
    created_at: str
