"""Add blengpni_prod_api_keys, blengpni_prod_memberships, and blengpni_prod_usage_ledger tables.

Revision ID: d0e1f2a00001
Revises: 9f6c2a8d1b43
Create Date: 2026-12-19 01:10:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd0e1f2a00001'
down_revision: str | Sequence[str] | None = '9f6c2a8d1b43'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'blengpni_prod_api_keys',
        sa.Column('id', sa.String(length=64), primary_key=True),
        sa.Column('tenant_id', sa.String(length=128), nullable=False),
        sa.Column('actor_id', sa.String(length=128), nullable=False),
        sa.Column('lookup_hash', sa.String(length=64), nullable=False),
        sa.Column('roles_json', sa.Text(), nullable=False, server_default='["member"]'),
        sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('lookup_hash', name='uq_blengpni_prod_api_keys_lookup_hash'),
        if_not_exists=True,
    )
    op.create_index(
        'ix_blengpni_prod_api_keys_tenant_actor',
        'blengpni_prod_api_keys',
        ['tenant_id', 'actor_id'],
        if_not_exists=True,
    )

    op.create_table(
        'blengpni_prod_memberships',
        sa.Column('id', sa.String(length=64), primary_key=True),
        sa.Column('tenant_id', sa.String(length=128), nullable=False),
        sa.Column('actor_id', sa.String(length=128), nullable=False),
        sa.Column('roles_json', sa.Text(), nullable=False, server_default='["member"]'),
        sa.Column('active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('tenant_id', 'actor_id', name='uq_blengpni_prod_membership_tenant_actor'),
        if_not_exists=True,
    )
    op.create_index(
        'ix_blengpni_prod_membership_actor',
        'blengpni_prod_memberships',
        ['actor_id'],
        if_not_exists=True,
    )

    op.create_table(
        'blengpni_prod_usage_ledger',
        sa.Column('id', sa.String(length=64), primary_key=True),
        sa.Column('tenant_id', sa.String(length=128), nullable=False),
        sa.Column('actor_id', sa.String(length=128), nullable=False),
        sa.Column('feature_id', sa.String(length=32), nullable=False),
        sa.Column('operation', sa.String(length=64), nullable=False),
        sa.Column('units_consumed', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('resource_id', sa.String(length=128), nullable=True),
        sa.Column('audit_checksum', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        if_not_exists=True,
    )
    op.create_index(
        'ix_blengpni_prod_usage_ledger_tenant_feature',
        'blengpni_prod_usage_ledger',
        ['tenant_id', 'feature_id'],
        if_not_exists=True,
    )
    op.create_index(
        'ix_blengpni_prod_usage_ledger_tenant_created',
        'blengpni_prod_usage_ledger',
        ['tenant_id', 'created_at'],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index('ix_blengpni_prod_usage_ledger_tenant_created', table_name='blengpni_prod_usage_ledger')
    op.drop_index('ix_blengpni_prod_usage_ledger_tenant_feature', table_name='blengpni_prod_usage_ledger')
    op.drop_table('blengpni_prod_usage_ledger')
    op.drop_index('ix_blengpni_prod_membership_actor', table_name='blengpni_prod_memberships')
    op.drop_table('blengpni_prod_memberships')
    op.drop_index('ix_blengpni_prod_api_keys_tenant_actor', table_name='blengpni_prod_api_keys')
    op.drop_table('blengpni_prod_api_keys')
