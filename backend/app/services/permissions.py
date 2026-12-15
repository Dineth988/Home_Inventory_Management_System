from typing import Literal

from sqlalchemy.orm import Session

from app.core.errors import forbidden, not_found
from app.repository import inventory_repo, share_repo

Role = Literal["owner", "edit", "read"]
Action = Literal[
    "view_inventory",
    "view_category",
    "add_category",
    "update_category",
    "delete_category",
    "view_item",
    "add_item",
    "update_item",
    "delete_item",
    "manage_shares",
]

_ROLE_PERMISSIONS: dict[Role, frozenset[Action]] = {
    "owner": frozenset(
        {
            "view_inventory",
            "view_category",
            "add_category",
            "update_category",
            "delete_category",
            "view_item",
            "add_item",
            "update_item",
            "delete_item",
            "manage_shares",
        }
    ),
    "edit": frozenset(
        {
            "view_inventory",
            "view_category",
            "add_category",
            "update_category",
            "delete_category",
            "view_item",
            "add_item",
            "update_item",
            "delete_item",
        }
    ),
    "read": frozenset(
        {
            "view_inventory",
            "view_category",
            "view_item",
        }
    ),
}


def get_role(db: Session, user_id: int, inventory_id: int) -> Role | None:
    """Resolve the user's effective role on an inventory: owner, edit, read, or None."""
    inv = inventory_repo.get_by_id(db, inventory_id)
    if inv is None:
        return None
    if inv["owner_id"] == user_id:
        return "owner"

    perm = share_repo.get_permission(db, inventory_id, user_id)
    if perm in ("edit", "read"):
        return perm  # type: ignore[return-value]
    return None


def can(role: Role | None, action: Action) -> bool:
    """Return True if the given role permits the action."""
    if role is None:
        return False
    return action in _ROLE_PERMISSIONS.get(role, frozenset())


def require_inventory_permission(
    db: Session,
    user_id: int,
    inventory_id: int,
    action: Action,
) -> Role:
    """Ensure the user can access the inventory (404 if not) and perform action (403 if not)."""
    role = get_role(db, user_id, inventory_id)
    if role is None:
        raise not_found("Resource not found")
    if not can(role, action):
        raise forbidden("You do not have permission to perform this action")
    return role
