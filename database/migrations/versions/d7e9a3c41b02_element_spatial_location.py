"""add nullable spatial location column to elements

Revision ID: d7e9a3c41b02
Revises: c4d8e2f10a91
Create Date: 2027-01-01 00:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "d7e9a3c41b02"
down_revision: str | None = "c4d8e2f10a91"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("elements", sa.Column("spatial", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("elements") as batch_op:
        batch_op.drop_column("spatial")
