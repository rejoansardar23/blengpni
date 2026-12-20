"""Normalized SQLAlchemy 2.0 ORM models for Batch 15 (R08-F71 through R08-F75, Issue #2)."""

from __future__ import annotations

import datetime as dt

from open_webui.models.blengpni_prod_auth import BlengpniProdBase, utcnow
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column


class _Batch15StateMixin:
    """Shared normalized columns for tenant-scoped, optimistic-locked, soft-deletable state."""

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default='completed')
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    audit_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    degraded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class BlengpniWorkflowTriggerF71(_Batch15StateMixin, BlengpniProdBase):
    """R08-F71: R03 Workflow Trigger Cards & Live Run Monitor records."""

    __tablename__ = 'blengpni_workflow_trigger_f71'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f71_tenant_idem'),
        Index('ix_f71_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniSwarmTrackerF72(_Batch15StateMixin, BlengpniProdBase):
    """R08-F72: R11 Swarm Delegation & Inline PR/Issue Tracker records."""

    __tablename__ = 'blengpni_swarm_tracker_f72'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f72_tenant_idem'),
        Index('ix_f72_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniBrowserCopilotF73(_Batch15StateMixin, BlengpniProdBase):
    """R08-F73: R15 OpenMausBot Live Browser-Pane Co-Pilot records."""

    __tablename__ = 'blengpni_browser_copilot_f73'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f73_tenant_idem'),
        Index('ix_f73_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniWhitelabelWidgetF74(_Batch15StateMixin, BlengpniProdBase):
    """R08-F74: Embeddable White-Label Enterprise AI Widget records."""

    __tablename__ = 'blengpni_whitelabel_widget_f74'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f74_tenant_idem'),
        Index('ix_f74_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniOfflinePwaF75(_Batch15StateMixin, BlengpniProdBase):
    """R08-F75: Sovereign Air-Gapped Offline PWA & Local Cache records."""

    __tablename__ = 'blengpni_offline_pwa_f75'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f75_tenant_idem'),
        Index('ix_f75_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH15_MODEL_MAP = {
    'R08-F71': BlengpniWorkflowTriggerF71,
    'R08-F72': BlengpniSwarmTrackerF72,
    'R08-F73': BlengpniBrowserCopilotF73,
    'R08-F74': BlengpniWhitelabelWidgetF74,
    'R08-F75': BlengpniOfflinePwaF75,
}
