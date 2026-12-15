from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.db.session import get_db
from app.models.common import PaginatedResponse
from app.models.item import ItemCreateRequest, ItemResponse, ItemUpdateRequest
from app.services import item_service

router = APIRouter(tags=["Items"])


@router.get(
    "/categories/{category_id}/items",
    response_model=PaginatedResponse[ItemResponse],
    status_code=status.HTTP_200_OK,
)
def list_items(
    category_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ItemResponse]:
    return item_service.list_items(db, current_user_id, category_id, page, limit, q)


@router.post(
    "/categories/{category_id}/items",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_item(
    category_id: int,
    payload: ItemCreateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ItemResponse:
    return item_service.create_item(db, current_user_id, category_id, payload)


@router.put(
    "/items/{item_id}",
    response_model=ItemResponse,
    status_code=status.HTTP_200_OK,
)
def update_item(
    item_id: int,
    payload: ItemUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ItemResponse:
    return item_service.update_item(db, current_user_id, item_id, payload)


@router.delete(
    "/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_item(
    item_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    item_service.delete_item(db, current_user_id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
