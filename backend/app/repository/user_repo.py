from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User


def _to_dict(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "user_id": user.user_id,
        "fname": user.fname,
        "lname": user.lname,
        "email": user.email,
        "password_hash": user.password_hash,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }


def create_user(
    db: Session,
    fname: str,
    lname: str,
    email: str,
    password_hash: str,
    now: str,
) -> dict[str, Any]:
    user = User(
        fname=fname,
        lname=lname,
        email=email,
        password_hash=password_hash,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()
    return _to_dict(user)  # type: ignore[return-value]


def get_by_email(db: Session, email: str) -> dict[str, Any] | None:
    user = db.scalar(select(User).where(User.email == email))
    return _to_dict(user)


def get_by_id(db: Session, user_id: int) -> dict[str, Any] | None:
    user = db.scalar(select(User).where(User.user_id == user_id))
    return _to_dict(user)
