"""Normalized SQLAlchemy 2.0 ORM models for Batch 12 (R08-F56 through R08-F60, Issue #2)."""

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


class _Batch12StateMixin:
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


class BlengpniMemoryLedgerF56(_Batch12StateMixin, BlengpniProdBase):
    """R08-F56: Transparent Personal & Team Memory Ledger UI records."""

    __tablename__ = 'blengpni_memory_ledger_f56'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f56_tenant_idem'),
        Index('ix_f56_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMemoryCapsuleF57(_Batch12StateMixin, BlengpniProdBase):
    """R08-F57: Scoped Project Memory Capsules records."""

    __tablename__ = 'blengpni_memory_capsule_f57'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f57_tenant_idem'),
        Index('ix_f57_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMemoryConflictF58(_Batch12StateMixin, BlengpniProdBase):
    """R08-F58: Memory Conflict Detector & Provenance Citations records."""

    __tablename__ = 'blengpni_memory_conflict_f58'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f58_tenant_idem'),
        Index('ix_f58_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniBboxCitationF59(_Batch12StateMixin, BlengpniProdBase):
    """R08-F59: Visual Bounding-Box Citation Grounding Viewer records."""

    __tablename__ = 'blengpni_bbox_citation_f59'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f59_tenant_idem'),
        Index('ix_f59_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniKbFreshnessF60(_Batch12StateMixin, BlengpniProdBase):
    """R08-F60: Governed Knowledge-Base Freshness & Connector UI records."""

    __tablename__ = 'blengpni_kb_freshness_f60'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f60_tenant_idem'),
        Index('ix_f60_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH12_MODEL_MAP = {
    'R08-F56': BlengpniMemoryLedgerF56,
    'R08-F57': BlengpniMemoryCapsuleF57,
    'R08-F58': BlengpniMemoryConflictF58,
    'R08-F59': BlengpniBboxCitationF59,
    'R08-F60': BlengpniKbFreshnessF60,
}
