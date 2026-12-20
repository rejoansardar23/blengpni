"""Normalized SQLAlchemy 2.0 ORM models for Batch 10 (R08-F46 through R08-F50, Issue #2)."""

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


class _Batch10StateMixin:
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


class BlengpniMcpTraceReplayF46(_Batch10StateMixin, BlengpniProdBase):
    """R08-F46: MCP Live Trace Drawer & Payload Replay records."""

    __tablename__ = 'blengpni_mcp_trace_replay_f46'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f46_tenant_idem'),
        Index('ix_f46_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniArtifactCanvasV2F47(_Batch10StateMixin, BlengpniProdBase):
    """R08-F47: Sandboxed Interactive Artifact Canvas v2 sessions."""

    __tablename__ = 'blengpni_artifact_canvas_v2_f47'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f47_tenant_idem'),
        Index('ix_f47_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniArtifactPatchEditF48(_Batch10StateMixin, BlengpniProdBase):
    """R08-F48: Inline Patch-Edit & Commenting on Artifacts records."""

    __tablename__ = 'blengpni_artifact_patch_edit_f48'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f48_tenant_idem'),
        Index('ix_f48_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDuckdbTableCanvasF49(_Batch10StateMixin, BlengpniProdBase):
    """R08-F49: Live SQL/CSV/DuckDB-WASM Data-Table Canvas queries."""

    __tablename__ = 'blengpni_duckdb_table_canvas_f49'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f49_tenant_idem'),
        Index('ix_f49_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniArtifactPromotionF50(_Batch10StateMixin, BlengpniProdBase):
    """R08-F50: One-Click Artifact-to-R36/R01/R05 Promotion manifests."""

    __tablename__ = 'blengpni_artifact_promotion_f50'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f50_tenant_idem'),
        Index('ix_f50_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH10_MODEL_MAP = {
    'R08-F46': BlengpniMcpTraceReplayF46,
    'R08-F47': BlengpniArtifactCanvasV2F47,
    'R08-F48': BlengpniArtifactPatchEditF48,
    'R08-F49': BlengpniDuckdbTableCanvasF49,
    'R08-F50': BlengpniArtifactPromotionF50,
}
