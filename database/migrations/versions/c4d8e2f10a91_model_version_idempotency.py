"""model version scoped idempotency and processing warnings

Revision ID: c4d8e2f10a91
Revises: b82ecf339125
Create Date: 2026-12-30 00:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d8e2f10a91'
down_revision: str | None = 'b82ecf339125'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index('ix_model_versions_idempotency_key', table_name='model_versions')
    with op.batch_alter_table('model_versions') as batch_op:
        batch_op.create_index('ix_model_versions_idempotency_key', ['idempotency_key'], unique=False)
        batch_op.create_unique_constraint(
            'uq_model_version_idempotency_key', ['model_id', 'idempotency_key']
        )
    op.add_column(
        'model_versions',
        sa.Column('processing_warnings', sa.JSON(), server_default='[]', nullable=False),
    )


def downgrade() -> None:
    op.drop_index('ix_model_versions_idempotency_key', table_name='model_versions')
    with op.batch_alter_table('model_versions') as batch_op:
        batch_op.drop_constraint('uq_model_version_idempotency_key', type_='unique')
        batch_op.create_index('ix_model_versions_idempotency_key', ['idempotency_key'], unique=True)
        batch_op.drop_column('processing_warnings')
