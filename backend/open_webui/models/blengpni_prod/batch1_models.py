"""Normalized SQLAlchemy 2.0 ORM models for Batch 1 (R08-F01 through R08-F05)."""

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


class _Batch1StateMixin:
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


class BlengpniCoreF01State(_Batch1StateMixin, BlengpniProdBase):
    """R08-F01: Rust OpenMLS RFC-9420 E2EE Engine state."""

    __tablename__ = 'blengpni_core_f01_state_f01'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f01_tenant_idem'),
        Index('ix_f01_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF02State(_Batch1StateMixin, BlengpniProdBase):
    """R08-F02: Standalone E2EE Crypto SDK (WASM/PyO3) state."""

    __tablename__ = 'blengpni_core_f02_state_f02'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f02_tenant_idem'),
        Index('ix_f02_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF03State(_Batch1StateMixin, BlengpniProdBase):
    """R08-F03: Encrypted Team AI Channels state."""

    __tablename__ = 'blengpni_core_f03_state_f03'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f03_tenant_idem'),
        Index('ix_f03_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF04State(_Batch1StateMixin, BlengpniProdBase):
    """R08-F04: Interactive Live Artifact Canvas state."""

    __tablename__ = 'blengpni_core_f04_state_f04'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f04_tenant_idem'),
        Index('ix_f04_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCoreF05State(_Batch1StateMixin, BlengpniProdBase):
    """R08-F05: Local Ollama VRAM Profiler state."""

    __tablename__ = 'blengpni_core_f05_state_f05'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f05_tenant_idem'),
        Index('ix_f05_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH1_MODEL_MAP = {
    'R08-F01': BlengpniCoreF01State,
    'R08-F02': BlengpniCoreF02State,
    'R08-F03': BlengpniCoreF03State,
    'R08-F04': BlengpniCoreF04State,
    'R08-F05': BlengpniCoreF05State,
}
