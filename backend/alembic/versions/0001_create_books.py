"""create books table

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

book_status = postgresql.ENUM("want_to_read", "reading", "finished", name="book_status")


def upgrade() -> None:
    # Written by hand: autogenerate misses the functional index and the enum drop.
    op.create_table(
        "books",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("author", sa.String(200), nullable=False),
        sa.Column("status", book_status, server_default="want_to_read", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_books_status", "books", ["status"])
    op.create_index(
        "uq_books_title_author",
        "books",
        [sa.text("lower(trim(title))"), sa.text("lower(trim(author))")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_books_title_author", table_name="books")
    op.drop_index("ix_books_status", table_name="books")
    op.drop_table("books")
    book_status.drop(op.get_bind())
