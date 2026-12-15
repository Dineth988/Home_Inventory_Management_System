from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.db.session import get_db
from app.models.inventory import InventoryResponse
from app.services import inventory_service

router = APIRouter(tags=["Inventory"])


@router.get("/users/me/inventory", response_model=InventoryResponse, status_code=status.HTTP_200_OK)
def get_my_inventory(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    return inventory_service.get_my_inventory(db, current_user_id)
