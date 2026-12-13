"""Create or reconcile the TAXI EMPIRE schema."""
from alembic import op
from sqlalchemy import inspect, text
from app.db import Base
from app import models  # noqa: F401

revision = '0001_schema'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    payment_columns = {c['name'] for c in inspect(bind).get_columns('payments')}
    if 'catalog_id' not in payment_columns:
        op.add_column('payments', __import__('sqlalchemy').Column('catalog_id', __import__('sqlalchemy').Integer(), nullable=True))
    columns = {c['name'] for c in inspect(bind).get_columns('users')}
    if 'reward_balance_nano' not in columns:
        op.add_column('users', __import__('sqlalchemy').Column('reward_balance_nano', __import__('sqlalchemy').BigInteger(), nullable=False, server_default='0'))

def downgrade():
    # Financial ledgers are intentionally not destructively downgraded.
    pass
