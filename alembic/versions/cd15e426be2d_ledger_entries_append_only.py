"""ledger entries append only

Revision ID: cd15e426be2d
Revises: 9ead6642c891
Create Date: 2027-01-02 15:01:25.745259

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cd15e426be2d'
down_revision: Union[str, Sequence[str], None] = '9ead6642c891'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_ledger_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'ledger entries are append-only: % is not allowed', TG_OP;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER ledger_entries_append_only
        BEFORE UPDATE OR DELETE ON "LedgerEntry"
        FOR EACH ROW EXECUTE FUNCTION prevent_ledger_mutation()
        """
    )


def downgrade() -> None:
    op.execute('DROP TRIGGER IF EXISTS ledger_entries_append_only ON "LedgerEntry"')
    op.execute("DROP FUNCTION IF EXISTS prevent_ledger_mutation()")
