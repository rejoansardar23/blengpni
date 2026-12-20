"""Normalized SQLAlchemy 2.0 ORM models for Batch 14 (R08-F66 through R08-F70, Issue #2)."""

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


class _Batch14StateMixin:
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


class BlengpniFinopsChargebackF66(_Batch14StateMixin, BlengpniProdBase):
    """R08-F66: Department FinOps Chargeback & Quota Console records."""

    __tablename__ = 'blengpni_finops_chargeback_f66'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f66_tenant_idem'),
        Index('ix_f66_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniPromptLibraryF67(_Batch14StateMixin, BlengpniProdBase):
    """R08-F67: Governed Prompt Library, Versioning & R16 Eval UI records."""

    __tablename__ = 'blengpni_prompt_library_f67'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f67_tenant_idem'),
        Index('ix_f67_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniExecAdoptionF68(_Batch14StateMixin, BlengpniProdBase):
    """R08-F68: Executive AI Adoption & Time-Saved Telemetry UI records."""

    __tablename__ = 'blengpni_exec_adoption_f68'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f68_tenant_idem'),
        Index('ix_f68_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniTreeChatF69(_Batch14StateMixin, BlengpniProdBase):
    """R08-F69: Branching Tree-Chat & Forkable Team Threads records."""

    __tablename__ = 'blengpni_tree_chat_f69'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f69_tenant_idem'),
        Index('ix_f69_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniMultiplayerCrdtF70(_Batch14StateMixin, BlengpniProdBase):
    """R08-F70: Live Multiplayer Shared Threads (R11 CRDT) records."""

    __tablename__ = 'blengpni_multiplayer_crdt_f70'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f70_tenant_idem'),
        Index('ix_f70_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH14_MODEL_MAP = {
    'R08-F66': BlengpniFinopsChargebackF66,
    'R08-F67': BlengpniPromptLibraryF67,
    'R08-F68': BlengpniExecAdoptionF68,
    'R08-F69': BlengpniTreeChatF69,
    'R08-F70': BlengpniMultiplayerCrdtF70,
}
