from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import Item


def _to_dict(item: Item | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {
        "item_id": item.item_id,
        "inventory_id": item.inventory_id,
        "category_id": item.category_id,
        "name": item.name,
        "quantity": item.quantity,
        "unit": item.unit,
        "comment": item.comment,
        "version": item.version,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_by_category(
    db: Session,
    category_id: int,
    offset: int,
    limit: int,
    query_text: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    filters = [Item.category_id == category_id, Item.deleted_at.is_(None)]
    if query_text:
        pattern = f"%{_escape_like(query_text)}%"
        filters.append(Item.name.ilike(pattern, escape="\\"))

    total = db.scalar(select(func.count()).select_from(Item).where(*filters))
    rows = db.scalars(
        select(Item)
        .where(*filters)
        .order_by(Item.item_id.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_dict(row) for row in rows], int(total or 0)  # type: ignore[misc]


def get_active_by_id(db: Session, item_id: int) -> dict[str, Any] | None:
    item = db.scalar(select(Item).where(Item.item_id == item_id, Item.deleted_at.is_(None)))
    return _to_dict(item)


def create_item(
    db: Session,
    inventory_id: int,
    category_id: int,
    name: str,
    quantity: float,
    unit: str,
    comment: str | None,
    now: str,
) -> dict[str, Any]:
    item = Item(
        inventory_id=inventory_id,
        category_id=category_id,
        name=name,
        quantity=quantity,
        unit=unit,
        comment=comment,
        version=1,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )
    db.add(item)
    db.flush()
    return _to_dict(item)  # type: ignore[return-value]


def update_item_optimistic(
    db: Session,
    item_id: int,
    name: str,
    quantity: float,
    unit: str,
    comment: str | None,
    category_id: int,
    expected_version: int,
    now: str,
) -> dict[str, Any] | None:
    res = db.execute(
        update(Item)
        .where(
            Item.item_id == item_id,
            Item.version == expected_version,
            Item.deleted_at.is_(None),
        )
        .values(
            name=name,
            quantity=quantity,
            unit=unit,
            comment=comment,
            category_id=category_id,
            version=Item.version + 1,
            updated_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    if (res.rowcount or 0) == 0:
        return None
    db.flush()
    db.expire_all()
    return get_active_by_id(db, item_id)


def soft_delete_item(db: Session, item_id: int, deleted_at: str) -> bool:
    res = db.execute(
        update(Item)
        .where(Item.item_id == item_id, Item.deleted_at.is_(None))
        .values(deleted_at=deleted_at, updated_at=deleted_at)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return (res.rowcount or 0) > 0


def soft_delete_by_category(db: Session, category_id: int, deleted_at: str) -> int:
    res = db.execute(
        update(Item)
        .where(Item.category_id == category_id, Item.deleted_at.is_(None))
        .values(deleted_at=deleted_at, updated_at=deleted_at)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return int(res.rowcount or 0)
