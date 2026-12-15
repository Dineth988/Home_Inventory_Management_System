from typing import Literal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import conflict, forbidden, not_found, validation_error
from app.core.security import format_utc, utc_now
from app.db.session import transaction
from app.models.common import PaginatedResponse
from app.models.share import (
    ShareCreateRequest,
    ShareRenameRequest,
    ShareResponse,
    ShareUpdateRequest,
)
from app.repository import inventory_repo, share_repo, user_repo
from app.services.permissions import get_role, require_inventory_permission


def list_shares(
    db: Session,
    user_id: int,
    role: Literal["owner", "recipient"],
    page: int,
    limit: int,
) -> PaginatedResponse[ShareResponse]:
    offset = (page - 1) * limit
    if role == "owner":
        rows, total = share_repo.list_by_owner(db, user_id, offset, limit)
    else:
        rows, total = share_repo.list_by_recipient(db, user_id, offset, limit)
    return PaginatedResponse(
        data=[ShareResponse(**row) for row in rows],
        page=page,
        limit=limit,
        total=total,
    )


def create_share(
    db: Session,
    user_id: int,
    payload: ShareCreateRequest,
) -> ShareResponse:
    inv = inventory_repo.get_by_owner_id(db, user_id)
    if inv is None:
        raise not_found("Inventory not found")

    target_user = user_repo.get_by_email(db, payload.email.lower())
    if target_user is None:
        raise not_found("User with that email was not found")

    if target_user["user_id"] == user_id:
        raise validation_error(
            "You cannot share your inventory with yourself",
            details=[{"field": "email", "issue": "cannot share with yourself"}],
        )

    if share_repo.get_by_inventory_and_user(db, inv["inventory_id"], target_user["user_id"]) is not None:
        raise conflict(
            "Inventory is already shared with this user",
            details=[{"field": "email", "issue": "already shared"}],
        )

    now_str = format_utc(utc_now())
    try:
        with transaction(db):
            row = share_repo.create_share(
                db=db,
                inventory_id=inv["inventory_id"],
                user_id=target_user["user_id"],
                permission=payload.permission,
                now=now_str,
            )
    except IntegrityError as exc:
        raise conflict(
            "Inventory is already shared with this user",
            details=[{"field": "email", "issue": "already shared"}],
        ) from exc

    return ShareResponse(**row)


def update_share(
    db: Session,
    user_id: int,
    share_id: int,
    payload: ShareUpdateRequest,
) -> ShareResponse:
    existing = share_repo.get_by_id(db, share_id)
    if existing is None:
        raise not_found("Share not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "manage_shares")
    now_str = format_utc(utc_now())
    with transaction(db):
        updated = share_repo.update_share(db, share_id, payload.permission, now_str)
    if updated is None:
        raise not_found("Share not found")
    return ShareResponse(**updated)


def rename_share(
    db: Session,
    user_id: int,
    share_id: int,
    payload: ShareRenameRequest,
) -> ShareResponse:
    existing = share_repo.get_by_id(db, share_id)
    if existing is None:
        raise not_found("Share not found")

    if existing["user_id"] != user_id:
        role = get_role(db, user_id, existing["inventory_id"])
        if role == "owner":
            raise forbidden("Only the share recipient can rename their shared inventory")
        raise not_found("Share not found")

    normalized_name = payload.custom_name.strip() if payload.custom_name else None
    if normalized_name == "":
        normalized_name = None

    now_str = format_utc(utc_now())
    with transaction(db):
        updated = share_repo.rename_share(db, share_id, normalized_name, now_str)
    if updated is None:
        raise not_found("Share not found")
    return ShareResponse(**updated)


def delete_share(db: Session, user_id: int, share_id: int) -> None:
    existing = share_repo.get_by_id(db, share_id)
    if existing is None:
        raise not_found("Share not found")

    require_inventory_permission(db, user_id, existing["inventory_id"], "manage_shares")
    with transaction(db):
        share_repo.delete_share(db, share_id)
