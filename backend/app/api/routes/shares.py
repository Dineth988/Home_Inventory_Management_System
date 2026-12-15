from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.db.session import get_db
from app.models.common import PaginatedResponse
from app.models.share import (
    ShareCreateRequest,
    ShareRenameRequest,
    ShareResponse,
    ShareUpdateRequest,
)
from app.services import share_service

router = APIRouter(tags=["Sharing"])


@router.get(
    "/users/me/shares",
    response_model=PaginatedResponse[ShareResponse],
    status_code=status.HTTP_200_OK,
)
def list_shares(
    role: Literal["owner", "recipient"] = Query(default="owner"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ShareResponse]:
    return share_service.list_shares(db, current_user_id, role, page, limit)


@router.post(
    "/users/me/shares",
    response_model=ShareResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_share(
    payload: ShareCreateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ShareResponse:
    return share_service.create_share(db, current_user_id, payload)


@router.put(
    "/shares/{share_id}",
    response_model=ShareResponse,
    status_code=status.HTTP_200_OK,
)
def update_share(
    share_id: int,
    payload: ShareUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ShareResponse:
    return share_service.update_share(db, current_user_id, share_id, payload)


@router.put(
    "/shares/{share_id}/name",
    response_model=ShareResponse,
    status_code=status.HTTP_200_OK,
)
def rename_share(
    share_id: int,
    payload: ShareRenameRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ShareResponse:
    return share_service.rename_share(db, current_user_id, share_id, payload)


@router.delete(
    "/shares/{share_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_share(
    share_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    share_service.delete_share(db, current_user_id, share_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
