"""Add Batch 2 (R08-F06..R08-F10) normalized tenant-scoped tables.

Revision ID: d0e1f2a00003
Revises: d0e1f2a00002
Create Date: 2026-12-19
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = 'd0e1f2a00003'
down_revision = 'd0e1f2a00002'
branch_labels = None
depends_on = None

_TABLES = (
    ('blengpni_core_f06_state_f06', 'uq_f06_tenant_idem', 'ix_f06_tenant_active_created'),
    ('blengpni_core_f07_state_f07', 'uq_f07_tenant_idem', 'ix_f07_tenant_active_created'),
    ('blengpni_core_f08_state_f08', 'uq_f08_tenant_idem', 'ix_f08_tenant_active_created'),
    ('blengpni_reliability_incidents_f09', 'uq_f09_tenant_idem', 'ix_f09_tenant_active_created'),
    ('blengpni_ai_routing_traces_f10', 'uq_f10_tenant_idem', 'ix_f10_tenant_active_created'),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    for table_name, uq_name, ix_name in _TABLES:
        if table_name in existing:
            continue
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
        )
        op.create_index(f'ix_{table_name}_tenant_id', table_name, ['tenant_id'])
        op.create_index(ix_name, table_name, ['tenant_id', 'deleted_at', 'created_at'])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    for table_name, _uq_name, ix_name in reversed(_TABLES):
        if table_name not in existing:
            continue
        op.drop_index(ix_name, table_name=table_name)
        op.drop_index(f'ix_{table_name}_tenant_id', table_name=table_name)
        op.drop_table(table_name)
