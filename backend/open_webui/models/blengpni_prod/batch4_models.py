"""Normalized SQLAlchemy 2.0 ORM models for Batch 4 (R08-F16 through R08-F20)."""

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


class _Batch4StateMixin:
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


class BlengpniApiKeyGrantsF16(_Batch4StateMixin, BlengpniProdBase):
    """R08-F16: Frozen v1.0 OpenAPI/gRPC & Typed Client SDKs state."""

    __tablename__ = 'blengpni_api_key_grants_f16'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f16_tenant_idem'),
        Index('ix_f16_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniStoragePartitionCatalogF17(_Batch4StateMixin, BlengpniProdBase):
    """R08-F17: Postgres/Object-Store Partitioning & Backup state."""

    __tablename__ = 'blengpni_storage_partition_catalog_f17'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f17_tenant_idem'),
        Index('ix_f17_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniSecurityAuditLedgerF18(_Batch4StateMixin, BlengpniProdBase):
    """R08-F18: R08 Zero-Knowledge E2EE Sensitive Vault Mode state."""

    __tablename__ = 'blengpni_security_audit_ledger_f18'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f18_tenant_idem'),
        Index('ix_f18_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniOnboardingProgressF19(_Batch4StateMixin, BlengpniProdBase):
    """R08-F19: Zero-Friction Importer & Interactive Templates state."""

    __tablename__ = 'blengpni_onboarding_progress_f19'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f19_tenant_idem'),
        Index('ix_f19_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniBillingEntitlementsF20(_Batch4StateMixin, BlengpniProdBase):
    """R08-F20: Stripe/Usage Metering & Self-Serve Billing state."""

    __tablename__ = 'blengpni_billing_entitlements_f20'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f20_tenant_idem'),
        Index('ix_f20_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH4_MODEL_MAP = {
    'R08-F16': BlengpniApiKeyGrantsF16,
    'R08-F17': BlengpniStoragePartitionCatalogF17,
    'R08-F18': BlengpniSecurityAuditLedgerF18,
    'R08-F19': BlengpniOnboardingProgressF19,
    'R08-F20': BlengpniBillingEntitlementsF20,
}
