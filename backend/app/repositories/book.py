import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book, BookStatus


class BookRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_page(
        self, status: BookStatus | None, limit: int, offset: int
    ) -> tuple[list[Book], int]:
        """Filter -> sort -> paginate, all in the DB. Returns (page items, filtered total)."""
        where = [Book.status == status] if status is not None else []
        total = await self.session.scalar(select(func.count()).select_from(Book).where(*where))
        stmt = (
            select(Book)
            .where(*where)
            .order_by(Book.created_at.desc(), Book.id)
            .limit(limit)
            .offset(offset)
        )
        return list(await self.session.scalars(stmt)), total

    async def get(self, book_id: uuid.UUID) -> Book | None:
        return await self.session.get(Book, book_id)

    async def add(self, book: Book) -> None:
        self.session.add(book)
        await self.session.flush()

    async def delete(self, book: Book) -> None:
        await self.session.delete(book)
