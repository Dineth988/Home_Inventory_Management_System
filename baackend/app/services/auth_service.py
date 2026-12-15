from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import conflict, invalid_credentials, rate_limited, unauthenticated
from app.core.rate_limit import LoginRateLimiter
from app.core.security import (
    create_access_token,
    format_utc,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    parse_utc,
    utc_now,
    verify_password,
)
from app.db.session import transaction
from app.models.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    SignupRequest,
    TokenPairResponse,
)
from app.repository import inventory_repo, refresh_token_repo, user_repo


def _issue_token_pair(
    db: Session,
    user_id: int,
    settings: Settings,
) -> TokenPairResponse:
    now_dt = utc_now()
    now_str = format_utc(now_dt)
    refresh_raw = generate_refresh_token()
    refresh_hash = hash_refresh_token(refresh_raw)
    refresh_expires_at = format_utc(now_dt + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))

    refresh_token_repo.create_token(db, user_id, refresh_hash, refresh_expires_at, now_str)
    access_token, expires_in = create_access_token(
        user_id=user_id,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_raw,
        token_type="Bearer",
        expires_in=expires_in,
    )


def signup(db: Session, payload: SignupRequest, settings: Settings) -> TokenPairResponse:
    email_lower = payload.email.lower()
    if user_repo.get_by_email(db, email_lower) is not None:
        raise conflict(
            "An account with this email already exists",
            code="EMAIL_TAKEN",
            details=[{"field": "email", "issue": "already registered"}],
        )

    password_hash = hash_password(payload.password)
    now_str = format_utc(utc_now())

    try:
        with transaction(db):
            user = user_repo.create_user(
                db=db,
                fname=payload.fname,
                lname=payload.lname,
                email=email_lower,
                password_hash=password_hash,
                now=now_str,
            )
            inventory_repo.create_inventory(db, owner_id=user["user_id"], now=now_str)
            token_pair = _issue_token_pair(db, user["user_id"], settings)
    except IntegrityError as exc:
        raise conflict(
            "An account with this email already exists",
            code="EMAIL_TAKEN",
            details=[{"field": "email", "issue": "already registered"}],
        ) from exc

    return token_pair


def login(
    db: Session,
    payload: LoginRequest,
    client_ip: str,
    settings: Settings,
    rate_limiter: LoginRateLimiter,
) -> TokenPairResponse:
    email_lower = payload.email.lower()
    if rate_limiter.is_blocked(email_lower, client_ip):
        raise rate_limited("Too many failed login attempts. Please try again later.")

    user = user_repo.get_by_email(db, email_lower)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        rate_limiter.record_failure(email_lower, client_ip)
        raise invalid_credentials()

    rate_limiter.reset(email_lower, client_ip)
    with transaction(db):
        return _issue_token_pair(db, user["user_id"], settings)


def refresh(
    db: Session,
    payload: RefreshRequest,
    settings: Settings,
) -> TokenPairResponse:
    token_hash = hash_refresh_token(payload.refresh_token)
    stored = refresh_token_repo.get_by_hash(db, token_hash)
    if stored is None:
        raise unauthenticated("Invalid refresh token")

    now_dt = utc_now()
    now_str = format_utc(now_dt)

    if stored["revoked_at"] is not None:
        # Reuse of a revoked refresh token indicates possible theft: revoke all tokens for this user.
        with transaction(db):
            refresh_token_repo.revoke_all_for_user(db, stored["user_id"], now_str)
        raise unauthenticated("Refresh token has been revoked")

    if parse_utc(stored["expires_at"]) <= now_dt:
        raise unauthenticated("Refresh token has expired")

    with transaction(db):
        refresh_token_repo.revoke_token(db, stored["token_id"], now_str)
        return _issue_token_pair(db, stored["user_id"], settings)


def logout(db: Session, user_id: int, payload: LogoutRequest) -> None:
    token_hash = hash_refresh_token(payload.refresh_token)
    stored = refresh_token_repo.get_by_hash(db, token_hash)
    if stored is not None and stored["user_id"] == user_id and stored["revoked_at"] is None:
        with transaction(db):
            refresh_token_repo.revoke_token(db, stored["token_id"], format_utc(utc_now()))
