"""Normalized SQLAlchemy 2.0 ORM models for Batch 7 (R08-F31 through R08-F35)."""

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


class _Batch7StateMixin:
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


class BlengpniDeploymentReleaseMetaF31(_Batch7StateMixin, BlengpniProdBase):
    """R08-F31: Air-Gapped Sovereign Docker/Helm Bundle state."""

    __tablename__ = 'blengpni_deployment_release_meta_f31'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f31_tenant_idem'),
        Index('ix_f31_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniInstalledExtensionsF32(_Batch7StateMixin, BlengpniProdBase):
    """R08-F32: Sandboxed Plugin & Marketplace Hook Runtime state."""

    __tablename__ = 'blengpni_installed_extensions_f32'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f32_tenant_idem'),
        Index('ix_f32_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniI18nOverrideBundlesF33(_Batch7StateMixin, BlengpniProdBase):
    """R08-F33: Full i18n, RTL & Regional Compliance Pack state."""

    __tablename__ = 'blengpni_i18n_override_bundles_f33'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f33_tenant_idem'),
        Index('ix_f33_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMobileSyncCursorsF34(_Batch7StateMixin, BlengpniProdBase):
    """R08-F34: Offline-First Responsive PWA & Push Alerts state."""

    __tablename__ = 'blengpni_mobile_sync_cursors_f34'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f34_tenant_idem'),
        Index('ix_f34_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniAutonomousAgentRunsF35(_Batch7StateMixin, BlengpniProdBase):
    """R08-F35: Self-Optimizing Autonomous Domain Agent v2 state."""

    __tablename__ = 'blengpni_autonomous_agent_runs_f35'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f35_tenant_idem'),
        Index('ix_f35_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH7_MODEL_MAP = {
    'R08-F31': BlengpniDeploymentReleaseMetaF31,
    'R08-F32': BlengpniInstalledExtensionsF32,
    'R08-F33': BlengpniI18nOverrideBundlesF33,
    'R08-F34': BlengpniMobileSyncCursorsF34,
    'R08-F35': BlengpniAutonomousAgentRunsF35,
}
