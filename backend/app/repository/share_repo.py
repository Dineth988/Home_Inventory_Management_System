from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.db.models import Inventory, Sharing, User


def _row_to_dict(row: Any | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "share_id": row.share_id,
        "inventory_id": row.inventory_id,
        "user_id": row.user_id,
        "email": row.email,
        "permission": row.permission,
        "custom_name": row.custom_name,
        "shared_at": row.shared_at,
        "updated_at": row.updated_at,
    }


def get_permission(db: Session, inventory_id: int, user_id: int) -> str | None:
    return db.scalar(
        select(Sharing.permission).where(
            Sharing.inventory_id == inventory_id,
            Sharing.user_id == user_id,
        )
    )


def get_by_id(db: Session, share_id: int) -> dict[str, Any] | None:
    row = db.execute(
        select(
            Sharing.share_id,
            Sharing.inventory_id,
            Sharing.user_id,
            User.email,
            Sharing.permission,
            Sharing.custom_name,
            Sharing.shared_at,
            Sharing.updated_at,
        )
        .join(User, User.user_id == Sharing.user_id)
        .where(Sharing.share_id == share_id)
    ).first()
    return _row_to_dict(row)


def get_by_inventory_and_user(
    db: Session,
    inventory_id: int,
    user_id: int,
) -> dict[str, Any] | None:
    row = db.execute(
        select(
            Sharing.share_id,
            Sharing.inventory_id,
            Sharing.user_id,
            User.email,
            Sharing.permission,
            Sharing.custom_name,
            Sharing.shared_at,
            Sharing.updated_at,
        )
        .join(User, User.user_id == Sharing.user_id)
        .where(Sharing.inventory_id == inventory_id, Sharing.user_id == user_id)
    ).first()
    return _row_to_dict(row)


def list_by_owner(
    db: Session,
    owner_id: int,
    offset: int,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    total = db.scalar(
        select(func.count())
        .select_from(Sharing)
        .join(Inventory, Inventory.inventory_id == Sharing.inventory_id)
        .where(Inventory.owner_id == owner_id)
    )
    rows = db.execute(
        select(
            Sharing.share_id,
            Sharing.inventory_id,
            Sharing.user_id,
            User.email,
            Sharing.permission,
            Sharing.custom_name,
            Sharing.shared_at,
            Sharing.updated_at,
        )
        .join(Inventory, Inventory.inventory_id == Sharing.inventory_id)
        .join(User, User.user_id == Sharing.user_id)
        .where(Inventory.owner_id == owner_id)
        .order_by(Sharing.share_id.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_row_to_dict(r) for r in rows], int(total or 0)  # type: ignore[misc]


def list_by_recipient(
    db: Session,
    recipient_id: int,
    offset: int,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    total = db.scalar(
        select(func.count())
        .select_from(Sharing)
        .where(Sharing.user_id == recipient_id)
    )
    rows = db.execute(
        select(
            Sharing.share_id,
            Sharing.inventory_id,
            Sharing.user_id,
            User.email,
            Sharing.permission,
            Sharing.custom_name,
            Sharing.shared_at,
            Sharing.updated_at,
        )
        .join(User, User.user_id == Sharing.user_id)
        .where(Sharing.user_id == recipient_id)
        .order_by(Sharing.share_id.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_row_to_dict(r) for r in rows], int(total or 0)  # type: ignore[misc]


def create_share(
    db: Session,
    inventory_id: int,
    user_id: int,
    permission: str,
    now: str,
) -> dict[str, Any]:
    share = Sharing(
        inventory_id=inventory_id,
        user_id=user_id,
        permission=permission,
        shared_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(share)
    db.flush()
    return get_by_id(db, share.share_id)  # type: ignore[return-value]


def update_share(
    db: Session,
    share_id: int,
    permission: str,
    now: str,
) -> dict[str, Any] | None:
    res = db.execute(
        update(Sharing)
        .where(Sharing.share_id == share_id)
        .values(permission=permission, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if (res.rowcount or 0) == 0:
        return None
    db.flush()
    db.expire_all()
    return get_by_id(db, share_id)


def rename_share(
    db: Session,
    share_id: int,
    custom_name: str | None,
    now: str,
) -> dict[str, Any] | None:
    res = db.execute(
        update(Sharing)
        .where(Sharing.share_id == share_id)
        .values(custom_name=custom_name, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if (res.rowcount or 0) == 0:
        return None
    db.flush()
    db.expire_all()
    return get_by_id(db, share_id)


def delete_share(db: Session, share_id: int) -> bool:
    res = db.execute(
        delete(Sharing)
        .where(Sharing.share_id == share_id)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return (res.rowcount or 0) > 0
