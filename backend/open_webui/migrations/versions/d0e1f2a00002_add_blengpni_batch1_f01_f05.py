"""Add normalized Batch 1 tables (blengpni_core_f01_state_f01 through blengpni_core_f05_state_f05).

Revision ID: d0e1f2a00002
Revises: d0e1f2a00001
Create Date: 2026-12-19 01:15:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd0e1f2a00002'
down_revision: str | Sequence[str] | None = 'd0e1f2a00001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = [
    ('blengpni_core_f01_state_f01', 'uq_f01_tenant_idem', 'ix_f01_tenant_active_created'),
    ('blengpni_core_f02_state_f02', 'uq_f02_tenant_idem', 'ix_f02_tenant_active_created'),
    ('blengpni_core_f03_state_f03', 'uq_f03_tenant_idem', 'ix_f03_tenant_active_created'),
    ('blengpni_core_f04_state_f04', 'uq_f04_tenant_idem', 'ix_f04_tenant_active_created'),
    ('blengpni_core_f05_state_f05', 'uq_f05_tenant_idem', 'ix_f05_tenant_active_created'),
]


def upgrade() -> None:
    for table_name, uq_name, ix_name in TABLES:
        op.create_table(
            table_name,
            sa.Column('id', sa.String(length=64), primary_key=True),
            sa.Column('tenant_id', sa.String(length=128), nullable=False),
            sa.Column('actor_id', sa.String(length=128), nullable=False),
            sa.Column('idempotency_key', sa.String(length=128), nullable=False),
            sa.Column('request_hash', sa.String(length=64), nullable=False),
            sa.Column('status', sa.String(length=32), nullable=False, server_default='completed'),
            sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
            sa.Column('payload_json', sa.Text(), nullable=False),
            sa.Column('result_json', sa.Text(), nullable=False),
            sa.Column('audit_checksum', sa.String(length=64), nullable=False),
            sa.Column('degraded', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('latency_ms', sa.Float(), nullable=False, server_default='0.0'),
            sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('tenant_id', 'idempotency_key', name=uq_name),
            if_not_exists=True,
        )
        op.create_index(
            ix_name,
            table_name,
            ['tenant_id', 'deleted_at', 'created_at'],
            if_not_exists=True,
        )


def downgrade() -> None:
    for table_name, _, ix_name in reversed(TABLES):
        op.drop_index(ix_name, table_name=table_name)
        op.drop_table(table_name)
