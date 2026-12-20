"""Normalized SQLAlchemy 2.0 ORM models for Batch 13 (R08-F61 through R08-F65, Issue #2)."""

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


class _Batch13StateMixin:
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


class BlengpniDocMatrixF61(_Batch13StateMixin, BlengpniProdBase):
    """R08-F61: Multi-Document Comparison Matrix View records."""

    __tablename__ = 'blengpni_doc_matrix_f61'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f61_tenant_idem'),
        Index('ix_f61_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniNotebookHandoffF62(_Batch13StateMixin, BlengpniProdBase):
    """R08-F62: One-Click Thread-to-R41 Deep Notebook Handoff records."""

    __tablename__ = 'blengpni_notebook_handoff_f62'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f62_tenant_idem'),
        Index('ix_f62_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDuplexVoiceF63(_Batch13StateMixin, BlengpniProdBase):
    """R08-F63: Low-Latency Duplex Voice Mode (R10 + R02) records."""

    __tablename__ = 'blengpni_duplex_voice_f63'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f63_tenant_idem'),
        Index('ix_f63_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCreativeStudioF64(_Batch13StateMixin, BlengpniProdBase):
    """R08-F64: Inline R17 ComfyUI Brand-Safe Creative Studio records."""

    __tablename__ = 'blengpni_creative_studio_f64'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f64_tenant_idem'),
        Index('ix_f64_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniVisionCopilotF65(_Batch13StateMixin, BlengpniProdBase):
    """R08-F65: Live Screen-Share & Camera Multimodal Co-Pilot records."""

    __tablename__ = 'blengpni_vision_copilot_f65'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f65_tenant_idem'),
        Index('ix_f65_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH13_MODEL_MAP = {
    'R08-F61': BlengpniDocMatrixF61,
    'R08-F62': BlengpniNotebookHandoffF62,
    'R08-F63': BlengpniDuplexVoiceF63,
    'R08-F64': BlengpniCreativeStudioF64,
    'R08-F65': BlengpniVisionCopilotF65,
}
