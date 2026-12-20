"""Normalized SQLAlchemy 2.0 ORM models for Batch 16 (R08-F76 through R08-F80, Issue #2 Final Batch)."""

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


class _Batch16StateMixin:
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


class BlengpniCmdkSearchF76(_Batch16StateMixin, BlengpniProdBase):
    """R08-F76: Cross-Workspace Universal Cmd+K Semantic Search records."""

    __tablename__ = 'blengpni_cmdk_search_f76'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f76_tenant_idem'),
        Index('ix_f76_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCustomAssistantsF77(_Batch16StateMixin, BlengpniProdBase):
    """R08-F77: Custom Enterprise Branded Assistants (GPTs v2) records."""

    __tablename__ = 'blengpni_custom_assistants_f77'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f77_tenant_idem'),
        Index('ix_f77_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDigestRailF78(_Batch16StateMixin, BlengpniProdBase):
    """R08-F78: Proactive Context-Aware Workspace Digest Rail records."""

    __tablename__ = 'blengpni_digest_rail_f78'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f78_tenant_idem'),
        Index('ix_f78_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniModelEconomicsF79(_Batch16StateMixin, BlengpniProdBase):
    """R08-F79: Open-Weight AI Model Research & Unit Economics records."""

    __tablename__ = 'blengpni_model_economics_f79'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f79_tenant_idem'),
        Index('ix_f79_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniAutonomousExecF80(_Batch16StateMixin, BlengpniProdBase):
    """R08-F80: Autonomous Natural-Language AI Execution records."""

    __tablename__ = 'blengpni_autonomous_exec_f80'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f80_tenant_idem'),
        Index('ix_f80_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH16_MODEL_MAP = {
    'R08-F76': BlengpniCmdkSearchF76,
    'R08-F77': BlengpniCustomAssistantsF77,
    'R08-F78': BlengpniDigestRailF78,
    'R08-F79': BlengpniModelEconomicsF79,
    'R08-F80': BlengpniAutonomousExecF80,
}
