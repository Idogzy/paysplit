from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c91f4a2e8b70"
down_revision: Union[str, Sequence[str], None] = "a41df30c387e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "uq_ledger_accounts_user_account_type_system",
        "ledger_accounts",
        ["user_id", "account_type"],
        unique=True,
        postgresql_where=sa.text("wallet_id IS NULL")
    )

    op.alter_column(
        "transfers",
        "status",
        existing_type=sa.String(length=20),
        type_=sa.String(length=30),
        existing_nullable=False
    )


def downgrade() -> None:
    op.alter_column(
        "transfers",
        "status",
        existing_type=sa.String(length=30),
        type_=sa.String(length=20),
        existing_nullable=False
    )

    op.drop_index(
        "uq_ledger_accounts_user_account_type_system",
        table_name="ledger_accounts"
    )
