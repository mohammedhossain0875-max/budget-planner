"""recurring expenses and income

- New `recurring_items` table.
- `transactions.recurring_id` shows which item added a row.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-26

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK_NAME = 'fk_transactions_recurring_id_recurring_items'


def upgrade() -> None:
    op.create_table('recurring_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('amount_minor', sa.Integer(), nullable=False),
    sa.Column('category', sa.String(length=50), nullable=False),
    sa.Column('frequency', sa.String(length=10), nullable=False),
    sa.Column('start_on', sa.Date(), nullable=False),
    sa.Column('next_due', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('recurring_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recurring_items_account_id'), ['account_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_recurring_items_next_due'), ['next_due'], unique=False)

    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('recurring_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_transactions_recurring_id'), ['recurring_id'], unique=False)
        batch_op.create_foreign_key(FK_NAME, 'recurring_items', ['recurring_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    # Transactions that recurring items added are real history, so they stay.
    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.drop_constraint(FK_NAME, type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_transactions_recurring_id'))
        batch_op.drop_column('recurring_id')

    with op.batch_alter_table('recurring_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recurring_items_next_due'))
        batch_op.drop_index(batch_op.f('ix_recurring_items_account_id'))
    op.drop_table('recurring_items')
