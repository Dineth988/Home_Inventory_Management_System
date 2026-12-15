from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import Category


def _to_dict(cat: Category | None) -> dict[str, Any] | None:
    if cat is None:
        return None
    return {
        "category_id": cat.category_id,
        "inventory_id": cat.inventory_id,
        "category_name": cat.category_name,
        "category_description": cat.category_description,
        "created_at": cat.created_at,
    }


def list_by_inventory(
    db: Session,
    inventory_id: int,
    offset: int,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    total = db.scalar(
        select(func.count())
        .select_from(Category)
        .where(Category.inventory_id == inventory_id, Category.deleted_at.is_(None))
    )
    rows = db.scalars(
        select(Category)
        .where(Category.inventory_id == inventory_id, Category.deleted_at.is_(None))
        .order_by(Category.category_id.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_dict(row) for row in rows], int(total or 0)  # type: ignore[misc]


def get_active_by_id(db: Session, category_id: int) -> dict[str, Any] | None:
    cat = db.scalar(
        select(Category).where(Category.category_id == category_id, Category.deleted_at.is_(None))
    )
    return _to_dict(cat)


def create_category(
    db: Session,
    inventory_id: int,
    category_name: str,
    category_description: str | None,
    now: str,
) -> dict[str, Any]:
    cat = Category(
        inventory_id=inventory_id,
        category_name=category_name,
        category_description=category_description,
        created_at=now,
        deleted_at=None,
    )
    db.add(cat)
    db.flush()
    return _to_dict(cat)  # type: ignore[return-value]


def update_category(
    db: Session,
    category_id: int,
    category_name: str,
    category_description: str | None,
) -> dict[str, Any] | None:
    res = db.execute(
        update(Category)
        .where(Category.category_id == category_id, Category.deleted_at.is_(None))
        .values(category_name=category_name, category_description=category_description)
        .execution_options(synchronize_session=False)
    )
    db.flush()
    db.expire_all()
    if res.rowcount == 0:
        return None
    return get_active_by_id(db, category_id)


def soft_delete_category(db: Session, category_id: int, deleted_at: str) -> bool:
    res = db.execute(
        update(Category)
        .where(Category.category_id == category_id, Category.deleted_at.is_(None))
        .values(deleted_at=deleted_at)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return (res.rowcount or 0) > 0
