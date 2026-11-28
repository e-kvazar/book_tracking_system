import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models.book import BookStatus
from app.schemas.book import BookCreate, BookPage, BookRead, BookStatusUpdate
from app.services.book import BookNotFound, BookService, DuplicateBook

router = APIRouter(prefix="/books", tags=["books"])

NOT_FOUND = "Book not found."
DUPLICATE = "This book is already on your shelf."
MAX_PAGE_SIZE = 6  # contract §4: out-of-range limit is a 422, not clamped


def get_service(session: Annotated[AsyncSession, Depends(get_session)]) -> BookService:
    return BookService(session)


Service = Annotated[BookService, Depends(get_service)]


@router.get("", response_model=BookPage)
async def list_books(
    service: Service,
    status: BookStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = MAX_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await service.list(status, limit, offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=BookRead, status_code=status.HTTP_201_CREATED)
async def create_book(data: BookCreate, service: Service):
    try:
        return await service.create(data)
    except DuplicateBook:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE)


@router.patch("/{book_id}", response_model=BookRead)
async def update_status(book_id: uuid.UUID, data: BookStatusUpdate, service: Service):
    try:
        return await service.change_status(book_id, data.status)
    except BookNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(book_id: uuid.UUID, service: Service):
    try:
        await service.delete(book_id)
    except BookNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
