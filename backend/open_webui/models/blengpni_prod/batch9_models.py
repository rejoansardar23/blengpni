"""Normalized SQLAlchemy 2.0 ORM models for Batch 9 (R08-F41 through R08-F45, Issue #2)."""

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


class _Batch9StateMixin:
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


class BlengpniR38RoutingHudF41(_Batch9StateMixin, BlengpniProdBase):
    """R08-F41: Live R38 Routing, Cost & Latency HUD snapshots."""

    __tablename__ = 'blengpni_r38_routing_hud_f41'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f41_tenant_idem'),
        Index('ix_f41_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniArenaDiffMergeF42(_Batch9StateMixin, BlengpniProdBase):
    """R08-F42: Side-by-Side Arena & Diff-Merge Composer sessions."""

    __tablename__ = 'blengpni_arena_diff_merge_f42'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f42_tenant_idem'),
        Index('ix_f42_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDlpRedactionOverrideF43(_Batch9StateMixin, BlengpniProdBase):
    """R08-F43: Visual R38 DLP Redaction & Override audit records."""

    __tablename__ = 'blengpni_dlp_redaction_override_f43'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f43_tenant_idem'),
        Index('ix_f43_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMcpOauthBrokerF44(_Batch9StateMixin, BlengpniProdBase):
    """R08-F44: Zero-Code MCP Server Catalog & OAuth Broker connections."""

    __tablename__ = 'blengpni_mcp_oauth_broker_f44'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f44_tenant_idem'),
        Index('ix_f44_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMcpHitlApprovalF45(_Batch9StateMixin, BlengpniProdBase):
    """R08-F45: Inline MCP Tool-Call Approval & Arg-Edit HITL decisions."""

    __tablename__ = 'blengpni_mcp_hitl_approval_f45'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f45_tenant_idem'),
        Index('ix_f45_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH9_MODEL_MAP = {
    'R08-F41': BlengpniR38RoutingHudF41,
    'R08-F42': BlengpniArenaDiffMergeF42,
    'R08-F43': BlengpniDlpRedactionOverrideF43,
    'R08-F44': BlengpniMcpOauthBrokerF44,
    'R08-F45': BlengpniMcpHitlApprovalF45,
}
