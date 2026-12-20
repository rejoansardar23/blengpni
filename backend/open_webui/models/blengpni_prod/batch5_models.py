"""Normalized SQLAlchemy 2.0 ORM models for Batch 5 (R08-F21 through R08-F25)."""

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


class _Batch5StateMixin:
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


class BlengpniPerfBenchmarkRunsF21(_Batch5StateMixin, BlengpniProdBase):
    """R08-F21: Edge Caching, Streaming & Latency Optimization state."""

    __tablename__ = 'blengpni_perf_benchmark_runs_f21'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f21_tenant_idem'),
        Index('ix_f21_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniCollabCrdtSnapshotsF22(_Batch5StateMixin, BlengpniProdBase):
    """R08-F22: R11 CRDT Multiplayer Co-Editing & Presence state."""

    __tablename__ = 'blengpni_collab_crdt_snapshots_f22'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f22_tenant_idem'),
        Index('ix_f22_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniReportSchedulesF23(_Batch5StateMixin, BlengpniProdBase):
    """R08-F23: R37 Embedded Analytics & Executive Dashboards state."""

    __tablename__ = 'blengpni_report_schedules_f23'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f23_tenant_idem'),
        Index('ix_f23_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniDocumentExportJobsF24(_Batch5StateMixin, BlengpniProdBase):
    """R08-F24: R01 Deterministic PDF & Branded Report Export state."""

    __tablename__ = 'blengpni_document_export_jobs_f24'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f24_tenant_idem'),
        Index('ix_f24_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


class BlengpniExperimentAssignmentsF25(_Batch5StateMixin, BlengpniProdBase):
    """R08-F25: R16 Feature Flags & Controlled Rollout SDK state."""

    __tablename__ = 'blengpni_experiment_assignments_f25'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_f25_tenant_idem'),
        Index('ix_f25_tenant_active_created', 'tenant_id', 'deleted_at', 'created_at'),
    )


BATCH5_MODEL_MAP = {
    'R08-F21': BlengpniPerfBenchmarkRunsF21,
    'R08-F22': BlengpniCollabCrdtSnapshotsF22,
    'R08-F23': BlengpniReportSchedulesF23,
    'R08-F24': BlengpniDocumentExportJobsF24,
    'R08-F25': BlengpniExperimentAssignmentsF25,
}
