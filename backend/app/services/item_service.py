from sqlalchemy.orm import Session

from app.core.errors import conflict, not_found, validation_error
from app.core.security import format_utc, utc_now
from app.db.session import transaction
from app.models.common import PaginatedResponse
from app.models.item import ItemCreateRequest, ItemResponse, ItemUpdateRequest
from app.repository import category_repo, item_repo
from app.services.permissions import require_inventory_permission


def list_items(
    db: Session,
    user_id: int,
    category_id: int,
    page: int,
    limit: int,
    q: str | None = None,
) -> PaginatedResponse[ItemResponse]:
    cat = category_repo.get_active_by_id(db, category_id)
    if cat is None:
        raise not_found("Category not found")

    require_inventory_permission(db, user_id, cat["inventory_id"], "view_item")
    offset = (page - 1) * limit
    rows, total = item_repo.list_by_category(db, category_id, offset, limit, q)
    return PaginatedResponse(
        data=[ItemResponse(**row) for row in rows],
        page=page,
        limit=limit,
        total=total,
    )


def create_item(
    db: Session,
    user_id: int,
    category_id: int,
    payload: ItemCreateRequest,
) -> ItemResponse:
    cat = category_repo.get_active_by_id(db, category_id)
    if cat is None:
        raise not_found("Category not found")

    require_inventory_permission(db, user_id, cat["inventory_id"], "add_item")
    now_str = format_utc(utc_now())
    with transaction(db):
        row = item_repo.create_item(
            db=db,
            inventory_id=cat["inventory_id"],
            category_id=category_id,
            name=payload.name,
            quantity=payload.quantity,
            unit=payload.unit,
            comment=payload.comment,
            now=now_str,
        )
    return ItemResponse(**row)


def update_item(
    db: Session,
    user_id: int,
    item_id: int,
    payload: ItemUpdateRequest,
) -> ItemResponse:
    existing = item_repo.get_active_by_id(db, item_id)
    if existing is None:
        raise not_found("Item not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "update_item")

    target_category = category_repo.get_active_by_id(db, payload.category_id)
    if target_category is None or target_category["inventory_id"] != existing["inventory_id"]:
        raise validation_error(
            "category_id must refer to an active category in the same inventory",
            details=[{"field": "category_id", "issue": "must belong to the same inventory"}],
        )

    now_str = format_utc(utc_now())
    with transaction(db):
        updated = item_repo.update_item_optimistic(
            db=db,
            item_id=item_id,
            name=payload.name,
            quantity=payload.quantity,
            unit=payload.unit,
            comment=payload.comment,
            category_id=payload.category_id,
            expected_version=payload.version,
            now=now_str,
        )

    if updated is None:
        raise conflict(
            "Item was modified by someone else. Reload and retry.",
            code="VERSION_CONFLICT",
            details=[{"field": "version", "issue": "version conflict"}],
        )
    return ItemResponse(**updated)


def delete_item(db: Session, user_id: int, item_id: int) -> None:
    existing = item_repo.get_active_by_id(db, item_id)
    if existing is None:
        raise not_found("Item not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "delete_item")
    now_str = format_utc(utc_now())
    with transaction(db):
        item_repo.soft_delete_item(db, item_id, now_str)
