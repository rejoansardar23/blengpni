"""Normalized SQLAlchemy 2.0 ORM models for Batch 8 (R08-F36 through R08-F40)."""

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


class _Batch8StateMixin:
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


class BlengpniRegionalShardDirectoryF36(_Batch8StateMixin, BlengpniProdBase):
    """R08-F36: Active-Active Multi-Region Geo-Replication state."""

    __tablename__ = 'blengpni_regional_shard_directory_f36'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f36_tenant_idem'),
        Index('ix_f36_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniEcosystemFederationLinksF37(_Batch8StateMixin, BlengpniProdBase):
    """R08-F37: Cross-Org Federated Sharing & Data Marketplace state."""

    __tablename__ = 'blengpni_ecosystem_federation_links_f37'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f37_tenant_idem'),
        Index('ix_f37_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniWebWorkspaceSessionsF38(_Batch8StateMixin, BlengpniProdBase):
    """R08-F38: Standalone Web Application session bootstrap state."""

    __tablename__ = 'blengpni_web_workspace_sessions_f38'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f38_tenant_idem'),
        Index('ix_f38_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDesktopSyncStateF39(_Batch8StateMixin, BlengpniProdBase):
    """R08-F39: Standalone Desktop Application sync cursor state."""

    __tablename__ = 'blengpni_desktop_sync_state_f39'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f39_tenant_idem'),
        Index('ix_f39_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniPlatformIntegrationBindingsF40(_Batch8StateMixin, BlengpniProdBase):
    """R08-F40: Final Platform Integration (P3 Kestrel Agentic OS) bindings."""

    __tablename__ = 'blengpni_platform_integration_bindings_f40'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f40_tenant_idem'),
        Index('ix_f40_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH8_MODEL_MAP = {
    'R08-F36': BlengpniRegionalShardDirectoryF36,
    'R08-F37': BlengpniEcosystemFederationLinksF37,
    'R08-F38': BlengpniWebWorkspaceSessionsF38,
    'R08-F39': BlengpniDesktopSyncStateF39,
    'R08-F40': BlengpniPlatformIntegrationBindingsF40,
}
