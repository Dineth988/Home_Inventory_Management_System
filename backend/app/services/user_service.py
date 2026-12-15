from sqlalchemy.orm import Session

from app.core.errors import unauthenticated
from app.models.user import UserResponse
from app.repository import user_repo


def get_me(db: Session, user_id: int) -> UserResponse:
    user = user_repo.get_by_id(db, user_id)
    if user is None:
        raise unauthenticated("Invalid or expired access token")
    return UserResponse(
        user_id=user["user_id"],
        fname=user["fname"],
        lname=user["lname"],
        email=user["email"],
        created_at=user["created_at"],
        updated_at=user["updated_at"],
    )
