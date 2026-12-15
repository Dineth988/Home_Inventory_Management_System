from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import conflict, not_found
from app.core.security import format_utc, utc_now
from app.db.session import transaction
from app.models.category import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
)
from app.models.common import PaginatedResponse
from app.repository import category_repo, item_repo
from app.services.permissions import require_inventory_permission


def list_categories(
    db: Session,
    user_id: int,
    inventory_id: int,
    page: int,
    limit: int,
) -> PaginatedResponse[CategoryResponse]:
    require_inventory_permission(db, user_id, inventory_id, "view_category")
    offset = (page - 1) * limit
    rows, total = category_repo.list_by_inventory(db, inventory_id, offset, limit)
    return PaginatedResponse(
        data=[CategoryResponse(**row) for row in rows],
        page=page,
        limit=limit,
        total=total,
    )


def create_category(
    db: Session,
    user_id: int,
    inventory_id: int,
    payload: CategoryCreateRequest,
) -> CategoryResponse:
    require_inventory_permission(db, user_id, inventory_id, "add_category")
    now_str = format_utc(utc_now())
    try:
        with transaction(db):
            row = category_repo.create_category(
                db=db,
                inventory_id=inventory_id,
                category_name=payload.category_name,
                category_description=payload.category_description,
                now=now_str,
            )
    except IntegrityError as exc:
        raise conflict(
            "A category with this name already exists in the inventory",
            details=[{"field": "category_name", "issue": "already exists"}],
        ) from exc

    return CategoryResponse(**row)


def update_category(
    db: Session,
    user_id: int,
    category_id: int,
    payload: CategoryUpdateRequest,
) -> CategoryResponse:
    existing = category_repo.get_active_by_id(db, category_id)
    if existing is None:
        raise not_found("Category not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "update_category")
    try:
        with transaction(db):
            updated = category_repo.update_category(
                db=db,
                category_id=category_id,
                category_name=payload.category_name,
                category_description=payload.category_description,
            )
    except IntegrityError as exc:
        raise conflict(
            "A category with this name already exists in the inventory",
            details=[{"field": "category_name", "issue": "already exists"}],
        ) from exc

    if updated is None:
        raise not_found("Category not found")
    return CategoryResponse(**updated)


def delete_category(db: Session, user_id: int, category_id: int) -> None:
    existing = category_repo.get_active_by_id(db, category_id)
    if existing is None:
        raise not_found("Category not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "delete_category")
    now_str = format_utc(utc_now())
    with transaction(db):
        item_repo.soft_delete_by_category(db, category_id, now_str)
        category_repo.soft_delete_category(db, category_id, now_str)
