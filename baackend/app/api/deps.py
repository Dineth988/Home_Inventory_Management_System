from functools import lru_cache

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import unauthenticated
from app.core.rate_limit import LoginRateLimiter
from app.core.security import decode_access_token
from app.db.session import get_db
from app.repository import user_repo

_bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_login_rate_limiter() -> LoginRateLimiter:
    """Return shared login rate limiter instance."""
    settings = get_settings()
    return LoginRateLimiter(
        max_attempts=settings.LOGIN_MAX_ATTEMPTS,
        window_seconds=settings.LOGIN_WINDOW_MINUTES * 60,
    )


def get_client_ip(request: Request) -> str:
    """Extract client IP address from the request."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> int:
    """Authenticate Bearer JWT and return the verified caller user_id."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise unauthenticated("Missing or invalid Authorization header")

    token = credentials.credentials.strip()
    user_id = decode_access_token(
        token=token,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    if user_repo.get_by_id(db, user_id) is None:
        raise unauthenticated("Invalid or expired access token")
    return user_id
