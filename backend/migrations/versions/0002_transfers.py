"""transfers between your own accounts

- New `transfers` table.
- `transactions.transfer_id` links both sides of a transfer (and its fee) to it.
- `transactions.kind` widened from 10 to 20 characters ("transfer_out" is 12).
- Category "transfer" is retired: income from family becomes "family support",
  anything else that used it becomes "other".

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-19 21:56:24.646689

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK_NAME = 'fk_transactions_transfer_id_transfers'


def upgrade() -> None:
    op.create_table('transfers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('from_account_id', sa.Integer(), nullable=False),
    sa.Column('to_account_id', sa.Integer(), nullable=False),
    sa.Column('amount_sent_minor', sa.Integer(), nullable=False),
    sa.Column('amount_received_minor', sa.Integer(), nullable=False),
    sa.Column('fee_minor', sa.Integer(), nullable=False),
    sa.Column('market_rate', sa.String(length=40), nullable=False),
    sa.Column('occurred_on', sa.Date(), nullable=False),
    sa.Column('note', sa.String(length=255), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['from_account_id'], ['accounts.id'], ),
    sa.ForeignKeyConstraint(['to_account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('transfers', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_transfers_from_account_id'), ['from_account_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_transfers_occurred_on'), ['occurred_on'], unique=False)
        batch_op.create_index(batch_op.f('ix_transfers_to_account_id'), ['to_account_id'], unique=False)

    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('transfer_id', sa.Integer(), nullable=True))
        batch_op.alter_column('kind',
               existing_type=sa.VARCHAR(length=10),
               type_=sa.String(length=20),
               existing_nullable=False)
        batch_op.create_index(batch_op.f('ix_transactions_transfer_id'), ['transfer_id'], unique=False)
        batch_op.create_foreign_key(FK_NAME, 'transfers', ['transfer_id'], ['id'], ondelete='CASCADE')

    # Data change (decision 27): retire the "transfer" category.
    op.execute("UPDATE transactions SET category = 'family support' WHERE category = 'transfer' AND kind = 'income'")
    op.execute("UPDATE transactions SET category = 'other' WHERE category = 'transfer'")


def downgrade() -> None:
    # Transfers can't be represented in the old schema, so their rows are removed.
    op.execute("DELETE FROM transactions WHERE transfer_id IS NOT NULL")
    op.execute("UPDATE transactions SET category = 'transfer' WHERE category = 'family support'")
    # (Rows changed from "transfer" to "other" can't be told apart from real "other" rows, so they stay.)

    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.drop_constraint(FK_NAME, type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_transactions_transfer_id'))
        batch_op.alter_column('kind',
               existing_type=sa.String(length=20),
               type_=sa.VARCHAR(length=10),
               existing_nullable=False)
        batch_op.drop_column('transfer_id')

    with op.batch_alter_table('transfers', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_transfers_to_account_id'))
        batch_op.drop_index(batch_op.f('ix_transfers_occurred_on'))
        batch_op.drop_index(batch_op.f('ix_transfers_from_account_id'))

    op.drop_table('transfers')
