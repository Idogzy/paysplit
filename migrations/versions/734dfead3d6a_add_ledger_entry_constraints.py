from typing import Sequence, Union

from alembic import op


revision: str = "734dfead3d6a"
down_revision: Union[str, Sequence[str], None] = "eaebf934c5a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "check_ledger_entry_type",
        "ledger_entries",
        "entry_type IN ('debit', 'credit')"
    )

    op.create_check_constraint(
        "check_ledger_entry_amount_positive",
        "ledger_entries",
        "amount_kobo > 0"
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_ledger_entry_amount_positive",
        "ledger_entries",
        type_="check"
    )

    op.drop_constraint(
        "check_ledger_entry_type",
        "ledger_entries",
        type_="check"
    )