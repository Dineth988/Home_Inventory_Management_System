import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.errors import unauthenticated

_password_hasher = PasswordHasher()


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def format_utc(dt: datetime) -> str:
    """Format a datetime as UTC ISO 8601 ending in 'Z'."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(timestamp: str) -> datetime:
    """Parse an ISO 8601 UTC timestamp string."""
    normalized = timestamp.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(
    user_id: int,
    secret_key: str,
    algorithm: str,
    expires_minutes: int,
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    now = utc_now()
    expires_delta = timedelta(minutes=expires_minutes)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "type": "access",
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, expires_minutes * 60


def decode_access_token(token: str, secret_key: str, algorithm: str) -> int:
    """Verify and decode a JWT access token, returning the integer user_id."""
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[algorithm],
            options={"require": ["sub", "iat", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise unauthenticated("Invalid or expired access token") from exc

    if payload.get("type") != "access":
        raise unauthenticated("Invalid access token type")

    try:
        return int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise unauthenticated("Invalid token subject") from exc


def generate_refresh_token() -> str:
    """Generate a random 256-bit opaque refresh token."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a raw refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
