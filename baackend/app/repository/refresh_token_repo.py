from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import RefreshToken


def _to_dict(token: RefreshToken | None) -> dict[str, Any] | None:
    if token is None:
        return None
    return {
        "token_id": token.token_id,
        "user_id": token.user_id,
        "token_hash": token.token_hash,
        "expires_at": token.expires_at,
        "revoked_at": token.revoked_at,
        "created_at": token.created_at,
    }


def create_token(
    db: Session,
    user_id: int,
    token_hash: str,
    expires_at: str,
    now: str,
) -> dict[str, Any]:
    token = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
        revoked_at=None,
        created_at=now,
    )
    db.add(token)
    db.flush()
    return _to_dict(token)  # type: ignore[return-value]


def get_by_hash(db: Session, token_hash: str) -> dict[str, Any] | None:
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    return _to_dict(token)


def revoke_token(db: Session, token_id: int, revoked_at: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_id == token_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=revoked_at)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()


def revoke_all_for_user(db: Session, user_id: int, revoked_at: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=revoked_at)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
