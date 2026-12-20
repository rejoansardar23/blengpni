"""Normalized SQLAlchemy 2.0 ORM models for Batch 11 (R08-F51 through R08-F55, Issue #2)."""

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


class _Batch11StateMixin:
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


class BlengpniScimOrgUnitF51(_Batch11StateMixin, BlengpniProdBase):
    """R08-F51: SCIM 2.0, OIDC Group-Sync & Org-Unit Workspaces records."""

    __tablename__ = 'blengpni_scim_org_unit_f51'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f51_tenant_idem'),
        Index('ix_f51_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniByokVirtualKeyF52(_Batch11StateMixin, BlengpniProdBase):
    """R08-F52: Hierarchical BYOK & Virtual Department Keys records."""

    __tablename__ = 'blengpni_byok_virtual_key_f52'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f52_tenant_idem'),
        Index('ix_f52_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniWormEdiscoveryF53(_Batch11StateMixin, BlengpniProdBase):
    """R08-F53: Immutable WORM Compliance Archive & eDiscovery records."""

    __tablename__ = 'blengpni_worm_ediscovery_f53'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f53_tenant_idem'),
        Index('ix_f53_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniIncognitoLegalRoomF54(_Batch11StateMixin, BlengpniProdBase):
    """R08-F54: Ephemeral Zero-Retention Incognito Legal Rooms receipts."""

    __tablename__ = 'blengpni_incognito_legal_room_f54'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f54_tenant_idem'),
        Index('ix_f54_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniRegionalResidencyF55(_Batch11StateMixin, BlengpniProdBase):
    """R08-F55: Regional Data-Residency Workspace Pinning records."""

    __tablename__ = 'blengpni_regional_residency_f55'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f55_tenant_idem'),
        Index('ix_f55_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH11_MODEL_MAP = {
    'R08-F51': BlengpniScimOrgUnitF51,
    'R08-F52': BlengpniByokVirtualKeyF52,
    'R08-F53': BlengpniWormEdiscoveryF53,
    'R08-F54': BlengpniIncognitoLegalRoomF54,
    'R08-F55': BlengpniRegionalResidencyF55,
}
