from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user_id, get_login_rate_limiter
from app.core.config import Settings, get_settings
from app.core.rate_limit import LoginRateLimiter
from app.db.session import get_db
from app.models.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    SignupRequest,
    TokenPairResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenPairResponse:
    return auth_service.signup(db, payload, settings)


@router.post("/login", response_model=TokenPairResponse, status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    rate_limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
) -> TokenPairResponse:
    client_ip = get_client_ip(request)
    return auth_service.login(db, payload, client_ip, settings, rate_limiter)


@router.post("/refresh", response_model=TokenPairResponse, status_code=status.HTTP_200_OK)
def refresh(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenPairResponse:
    return auth_service.refresh(db, payload, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.logout(db, current_user_id, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
