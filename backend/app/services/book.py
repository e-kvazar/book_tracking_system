import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book, BookStatus
from app.repositories.book import BookRepository
from app.schemas.book import BookCreate


class BookNotFound(Exception):
    pass


class DuplicateBook(Exception):
    pass


def now() -> datetime:
    """Single clock for the service; tests monkeypatch this."""
    return datetime.now(UTC)


def apply_status(book: Book, status: BookStatus, ts: datetime) -> bool:
    """Contract §2 transition table. Same status is a no-op; returns whether anything changed."""
    if book.status == status:
        return False
    if status is BookStatus.want_to_read:
        book.started_at = None
        book.finished_at = None
    elif status is BookStatus.reading:
        if book.started_at is None:
            book.started_at = ts
        book.finished_at = None
    else:  # finished
        book.finished_at = ts
    book.status = status
    return True


class BookService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = BookRepository(session)

    async def list(
        self, status: BookStatus | None, limit: int, offset: int
    ) -> tuple[list[Book], int]:
        return await self.repo.list_page(status, limit, offset)

    async def create(self, data: BookCreate) -> Book:
        # New books start as want_to_read with no dates; then the normal transition applies.
        # One timestamp for the whole create, so started_at/finished_at never precede created_at.
        ts = now()
        book = Book(
            title=data.title,
            author=data.author,
            status=BookStatus.want_to_read,
            started_at=None,
            finished_at=None,
            created_at=ts,
            updated_at=ts,
        )
        apply_status(book, data.status, ts)
        try:
            await self.repo.add(book)
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if getattr(exc.orig, "sqlstate", None) != "23505":  # not unique_violation, e.g. a CHECK
                raise
            raise DuplicateBook from exc
        return book

    async def change_status(self, book_id: uuid.UUID, status: BookStatus) -> Book:
        book = await self._get(book_id)
        ts = now()
        if apply_status(book, status, ts):
            book.updated_at = ts
            await self.session.commit()
        return book

    async def delete(self, book_id: uuid.UUID) -> None:
        book = await self._get(book_id)
        await self.repo.delete(book)
        await self.session.commit()

    async def _get(self, book_id: uuid.UUID) -> Book:
        book = await self.repo.get(book_id)
        if book is None:
            raise BookNotFound
        return book
