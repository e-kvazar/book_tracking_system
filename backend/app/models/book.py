import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class BookStatus(StrEnum):
    want_to_read = "want_to_read"
    reading = "reading"
    finished = "finished"


class Book(Base):
    __tablename__ = "books"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    title: Mapped[str] = mapped_column(String(300))
    author: Mapped[str] = mapped_column(String(200))
    status: Mapped[BookStatus] = mapped_column(
        Enum(BookStatus, name="book_status"),
        server_default=BookStatus.want_to_read.value,
        index=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # DB defaults exist, but the service sets both from its clock (services/book.py).
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index(
            "uq_books_title_author",
            func.lower(func.trim(title)),
            func.lower(func.trim(author)),
            unique=True,
        ),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 300", name="ck_books_title_length"),
        CheckConstraint("length(trim(author)) BETWEEN 1 AND 200", name="ck_books_author_length"),
    )
