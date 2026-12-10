"""add separate BVN and liveness statuses

Revision ID: eaebf934c5a5
Revises: d4487670311f
Create Date: 2026-12-10 11:20:25.042796

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'eaebf934c5a5'
down_revision: Union[str, Sequence[str], None] = 'd4487670311f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column(
            'bvn_status',
            sa.String(length=30),
            nullable=False,
            server_default='not_started'
        )
    )

    op.add_column(
        'users',
        sa.Column(
            'liveness_status',
            sa.String(length=30),
            nullable=False,
            server_default='not_started'
        )
    )


def downgrade() -> None:
    op.drop_column('users', 'liveness_status')
    op.drop_column('users', 'bvn_status')