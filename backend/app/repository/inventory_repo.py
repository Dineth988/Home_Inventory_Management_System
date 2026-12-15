from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Inventory


def _to_dict(inv: Inventory | None) -> dict[str, Any] | None:
    if inv is None:
        return None
    return {
        "inventory_id": inv.inventory_id,
        "owner_id": inv.owner_id,
        "created_at": inv.created_at,
    }


def create_inventory(db: Session, owner_id: int, now: str) -> dict[str, Any]:
    inv = Inventory(owner_id=owner_id, created_at=now)
    db.add(inv)
    db.flush()
    return _to_dict(inv)  # type: ignore[return-value]


def get_by_owner_id(db: Session, owner_id: int) -> dict[str, Any] | None:
    inv = db.scalar(select(Inventory).where(Inventory.owner_id == owner_id))
    return _to_dict(inv)


def get_by_id(db: Session, inventory_id: int) -> dict[str, Any] | None:
    inv = db.scalar(select(Inventory).where(Inventory.inventory_id == inventory_id))
    return _to_dict(inv)
