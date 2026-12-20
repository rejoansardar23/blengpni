"""Normalized SQLAlchemy 2.0 ORM models for Batch 6 (R08-F26 through R08-F30)."""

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


class _Batch6StateMixin:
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


class BlengpniCommsDeliveryLogF26(_Batch6StateMixin, BlengpniProdBase):
    """R08-F26: R25 Branded Email Edge & Inbound Reply Pipe state."""

    __tablename__ = 'blengpni_comms_delivery_log_f26'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f26_tenant_idem'),
        Index('ix_f26_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniEnterpriseScimSyncF27(_Batch6StateMixin, BlengpniProdBase):
    """R08-F27: SSO (SAML/OIDC), SCIM & Immutable Audit Log state."""

    __tablename__ = 'blengpni_enterprise_scim_sync_f27'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f27_tenant_idem'),
        Index('ix_f27_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniGraphSyncEntitiesF28(_Batch6StateMixin, BlengpniProdBase):
    """R08-F28: R42 LightRAG Multi-Hop Context Enrichment state."""

    __tablename__ = 'blengpni_graph_sync_entities_f28'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f28_tenant_idem'),
        Index('ix_f28_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniAudioMediaSessionsF29(_Batch6StateMixin, BlengpniProdBase):
    """R08-F29: R02 Multilingual TTS & R10 Voice Command Mode state."""

    __tablename__ = 'blengpni_audio_media_sessions_f29'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f29_tenant_idem'),
        Index('ix_f29_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniOcrExtractionJobsF30(_Batch6StateMixin, BlengpniProdBase):
    """R08-F30: R34 Neural OCR & R43 Attachment Ingestion state."""

    __tablename__ = 'blengpni_ocr_extraction_jobs_f30'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f30_tenant_idem'),
        Index('ix_f30_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH6_MODEL_MAP = {
    'R08-F26': BlengpniCommsDeliveryLogF26,
    'R08-F27': BlengpniEnterpriseScimSyncF27,
    'R08-F28': BlengpniGraphSyncEntitiesF28,
    'R08-F29': BlengpniAudioMediaSessionsF29,
    'R08-F30': BlengpniOcrExtractionJobsF30,
}
