"""Normalized SQLAlchemy 2.0 ORM models for Batch 2 (R08-F06 through R08-F10)."""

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


class _Batch2StateMixin:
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


class BlengpniCoreF06State(_Batch2StateMixin, BlengpniProdBase):
    """R08-F06: Unified MCP Tool Consent UI state."""

    __tablename__ = 'blengpni_core_f06_state_f06'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f06_tenant_idem'),
        Index('ix_f06_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF07State(_Batch2StateMixin, BlengpniProdBase):
    """R08-F07: Branching Conversation DAGs state."""

    __tablename__ = 'blengpni_core_f07_state_f07'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f07_tenant_idem'),
        Index('ix_f07_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF08State(_Batch2StateMixin, BlengpniProdBase):
    """R08-F08: Air-Gapped Sovereign AI Bundle state."""

    __tablename__ = 'blengpni_core_f08_state_f08'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f08_tenant_idem'),
        Index('ix_f08_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniReliabilityIncidentsF09(_Batch2StateMixin, BlengpniProdBase):
    """R08-F09: R22 Authzed ReBAC & Tenant Isolation state."""

    __tablename__ = 'blengpni_reliability_incidents_f09'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f09_tenant_idem'),
        Index('ix_f09_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniAiRoutingTracesF10(_Batch2StateMixin, BlengpniProdBase):
    """R08-F10: R38 Unified AI Router & DLP Guardrails state."""

    __tablename__ = 'blengpni_ai_routing_traces_f10'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f10_tenant_idem'),
        Index('ix_f10_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH2_MODEL_MAP = {
    'R08-F06': BlengpniCoreF06State,
    'R08-F07': BlengpniCoreF07State,
    'R08-F08': BlengpniCoreF08State,
    'R08-F09': BlengpniReliabilityIncidentsF09,
    'R08-F10': BlengpniAiRoutingTracesF10,
}
