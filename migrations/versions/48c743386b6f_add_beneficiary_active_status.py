from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '48c743386b6f'
down_revision: Union[str, Sequence[str], None] = '7646dc880d34'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'beneficiaries',
        sa.Column(
            'is_active',
            sa.Boolean(),
            nullable=False,
            server_default=sa.true()
        )
    )

    op.alter_column(
        'beneficiaries',
        'is_active',
        server_default=None
    )


def downgrade() -> None:
    op.drop_column('beneficiaries', 'is_active')