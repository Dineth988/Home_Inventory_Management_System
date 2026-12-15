from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models.inventory import InventoryResponse
from app.repository import inventory_repo


def get_my_inventory(db: Session, user_id: int) -> InventoryResponse:
    inv = inventory_repo.get_by_owner_id(db, user_id)
    if inv is None:
        raise not_found("Inventory not found")
    return InventoryResponse(**inv)
