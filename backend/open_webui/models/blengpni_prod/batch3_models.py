"""Normalized SQLAlchemy 2.0 ORM models for Batch 3 (R08-F11 through R08-F15)."""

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


class _Batch3StateMixin:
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


class BlengpniTelemetrySloWindowsF11(_Batch3StateMixin, BlengpniProdBase):
    """R08-F11: R07 Telemetry, Error & Usage Metering Hook state."""

    __tablename__ = 'blengpni_telemetry_slo_windows_f11'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f11_tenant_idem'),
        Index('ix_f11_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMcpToolInvocationsF12(_Batch3StateMixin, BlengpniProdBase):
    """R08-F12: Typed MCP Server & Tool-Schema Contract state."""

    __tablename__ = 'blengpni_mcp_tool_invocations_f12'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f12_tenant_idem'),
        Index('ix_f12_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCloudeventsOutboxF13(_Batch3StateMixin, BlengpniProdBase):
    """R08-F13: R03 CloudEvents & Durable Workflow Bridge state."""

    __tablename__ = 'blengpni_cloudevents_outbox_f13'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f13_tenant_idem'),
        Index('ix_f13_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniSearchSyncCheckpointsF14(_Batch3StateMixin, BlengpniProdBase):
    """R08-F14: R24 Hybrid Lexical-Vector Search Adapter state."""

    __tablename__ = 'blengpni_search_sync_checkpoints_f14'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f14_tenant_idem'),
        Index('ix_f14_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCiQualitySnapshotsF15(_Batch3StateMixin, BlengpniProdBase):
    """R08-F15: Automated Contract, Load & Regression CI Suite state."""

    __tablename__ = 'blengpni_ci_quality_snapshots_f15'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f15_tenant_idem'),
        Index('ix_f15_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH3_MODEL_MAP = {
    'R08-F11': BlengpniTelemetrySloWindowsF11,
    'R08-F12': BlengpniMcpToolInvocationsF12,
    'R08-F13': BlengpniCloudeventsOutboxF13,
    'R08-F14': BlengpniSearchSyncCheckpointsF14,
    'R08-F15': BlengpniCiQualitySnapshotsF15,
}
