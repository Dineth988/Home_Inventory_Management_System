from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.db.session import get_db
from app.models.category import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
)
from app.models.common import PaginatedResponse
from app.services import category_service

router = APIRouter(tags=["Categories"])


@router.get(
    "/inventories/{inventory_id}/categories",
    response_model=PaginatedResponse[CategoryResponse],
    status_code=status.HTTP_200_OK,
)
def list_categories(
    inventory_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CategoryResponse]:
    return category_service.list_categories(db, current_user_id, inventory_id, page, limit)


@router.post(
    "/inventories/{inventory_id}/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    inventory_id: int,
    payload: CategoryCreateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return category_service.create_category(db, current_user_id, inventory_id, payload)


@router.put(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
)
def update_category(
    category_id: int,
    payload: CategoryUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return category_service.update_category(db, current_user_id, category_id, payload)


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_category(
    category_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    category_service.delete_category(db, current_user_id, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
