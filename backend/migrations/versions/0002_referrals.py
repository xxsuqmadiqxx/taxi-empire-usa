"""Add referral tracking fields."""
from alembic import op
from sqlalchemy import inspect, Column, String, Integer, Boolean

revision = '0002_referrals'
down_revision = '0001_schema'
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    columns = {c['name'] for c in inspect(bind).get_columns('users')}
    if 'referral_code' not in columns:
        op.add_column('users', Column('referral_code', String(24), nullable=True))
        op.create_index('ix_users_referral_code', 'users', ['referral_code'], unique=True)
    if 'referred_by_id' not in columns:
        op.add_column('users', Column('referred_by_id', Integer(), nullable=True))
        op.create_index('ix_users_referred_by_id', 'users', ['referred_by_id'])
    if 'referral_rewarded' not in columns:
        op.add_column('users', Column('referral_rewarded', Boolean(), nullable=False, server_default='0'))
    indexes = {i['name'] for i in inspect(bind).get_indexes('users')}
    if 'ix_users_referral_code' not in indexes:
        op.create_index('ix_users_referral_code', 'users', ['referral_code'], unique=True)
    if 'ix_users_referred_by_id' not in indexes:
        op.create_index('ix_users_referred_by_id', 'users', ['referred_by_id'])

def downgrade():
    # Keep referral audit data; downgrade is intentionally non-destructive.
    pass
