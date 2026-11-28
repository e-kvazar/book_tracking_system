"""enforce title/author length after trim in the DB

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Written by hand. Limits match contract §3 and the Pydantic schema.
    op.create_check_constraint("ck_books_title_length", "books", "length(trim(title)) BETWEEN 1 AND 300")
    op.create_check_constraint("ck_books_author_length", "books", "length(trim(author)) BETWEEN 1 AND 200")


def downgrade() -> None:
    op.drop_constraint("ck_books_author_length", "books", type_="check")
    op.drop_constraint("ck_books_title_length", "books", type_="check")
