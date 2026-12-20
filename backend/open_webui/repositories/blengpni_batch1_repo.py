"""Live SQLAlchemy 2.0 repository for Batch 1 (R08-F01..R08-F05) + immutable usage ledger."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from open_webui.models.blengpni_prod.batch1_models import BATCH1_MODEL_MAP
from open_webui.models.blengpni_prod_auth import BlengpniProdUsageLedger, utcnow


class IdempotencyConflictError(Exception):
    """Raised when an Idempotency-Key is reused with a different request payload."""


class OptimisticLockError(Exception):
    """Raised when expected_version does not match the current persisted record version."""


class RecordNotFoundError(Exception):
    """Raised when a tenant-scoped record does not exist or has been soft-deleted."""


def canonical_sha256(data: Any) -> str:
    """Compute canonical SHA-256 hex digest over JSON-serializable data."""
    raw = json.dumps(data, sort_keys=True, separators=(',', ':'), default=str).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class RepoRecord:
    """Immutable DTO returned by live SQLAlchemy repository operations."""

    id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    request_hash: str
    status: str
    version: int
    payload: dict[str, Any]
    result: dict[str, Any]
    audit_checksum: str
    degraded: bool
    latency_ms: float
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.id,
            'tenant_id': self.tenant_id,
            'actor_id': self.actor_id,
            'idempotency_key': self.idempotency_key,
            'status': self.status,
            'version': self.version,
            'payload': self.payload,
            'result': self.result,
            'audit_checksum': self.audit_checksum,
            'degraded': self.degraded,
            'latency_ms': self.latency_ms,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
        }


def _row_to_dto(row: Any) -> RepoRecord:
    return RepoRecord(
        id=str(row.id),
        tenant_id=str(row.tenant_id),
        actor_id=str(row.actor_id),
        idempotency_key=str(row.idempotency_key),
        request_hash=str(row.request_hash),
        status=str(row.status),
        version=int(row.version),
        payload=json.loads(str(row.payload_json)),
        result=json.loads(str(row.result_json)),
        audit_checksum=str(row.audit_checksum),
        degraded=bool(row.degraded),
        latency_ms=float(row.latency_ms),
        created_at=row.created_at.isoformat() if row.created_at else '',
        updated_at=row.updated_at.isoformat() if row.updated_at else '',
    )


class BlengpniBatch1Repository:
    """Live SQLAlchemy repository backed by real ORM tables (zero in-memory state)."""

    def __init__(self, db: Session, feature_id: str) -> None:
        if feature_id not in BATCH1_MODEL_MAP:
            raise ValueError(f'Unsupported Batch 1 feature_id: {feature_id}')
        self.db = db
        self.feature_id = feature_id
        self.model = BATCH1_MODEL_MAP[feature_id]

    def _append_usage_ledger(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        operation: str,
        units: int,
        resource_id: str | None,
    ) -> None:
        checksum = canonical_sha256(
            {
                'tenant_id': tenant_id,
                'actor_id': actor_id,
                'feature_id': self.feature_id,
                'operation': operation,
                'units': units,
                'resource_id': resource_id,
            }
        )
        self.db.add(
            BlengpniProdUsageLedger(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                actor_id=actor_id,
                feature_id=self.feature_id,
                operation=operation,
                units_consumed=max(1, int(units)),
                resource_id=resource_id,
                audit_checksum=checksum,
            )
        )

    def get_total_usage_units(self, tenant_id: str) -> int:
        total = self.db.execute(
            select(func.coalesce(func.sum(BlengpniProdUsageLedger.units_consumed), 0)).where(
                BlengpniProdUsageLedger.tenant_id == tenant_id,
                BlengpniProdUsageLedger.feature_id == self.feature_id,
            )
        ).scalar_one()
        return int(total or 0)

    def create_or_replay(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        result: dict[str, Any],
        status: str,
        degraded: bool,
        latency_ms: float,
        units_consumed: int = 1,
    ) -> tuple[RepoRecord, bool]:
        """Insert a new record or replay an identical idempotent request.

        Returns `(record, created)` where `created=True` -> HTTP 201, `created=False` -> HTTP 200.
        Raises `IdempotencyConflictError` -> HTTP 409 if reused with a different payload or after deletion.
        """
        req_hash = canonical_sha256(payload)
        existing = self.db.execute(
            select(self.model).where(
                self.model.tenant_id == tenant_id,
                self.model.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()

        if existing is not None:
            if existing.deleted_at is not None:
                raise IdempotencyConflictError(
                    'Idempotency-Key belongs to a soft-deleted record and cannot be resurrected'
                )
            if not hmac.compare_digest(str(existing.request_hash), req_hash):
                raise IdempotencyConflictError('Idempotency-Key already used with a different request payload')
            return _row_to_dto(existing), False

        rec_id = str(uuid.uuid4())
        audit_checksum = canonical_sha256(
            {
                'id': rec_id,
                'tenant_id': tenant_id,
                'feature_id': self.feature_id,
                'payload': payload,
                'result': result,
                'version': 1,
            }
        )
        now = utcnow()
        row = self.model(
            id=rec_id,
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
            status=status,
            version=1,
            payload_json=json.dumps(payload, sort_keys=True, separators=(',', ':')),
            result_json=json.dumps(result, sort_keys=True, separators=(',', ':')),
            audit_checksum=audit_checksum,
            degraded=degraded,
            latency_ms=float(latency_ms),
            deleted_at=None,
            created_at=now,
            updated_at=now,
        )
        self.db.add(row)
        self._append_usage_ledger(
            tenant_id=tenant_id,
            actor_id=actor_id,
            operation='create',
            units=units_consumed,
            resource_id=rec_id,
        )
        self.db.commit()
        self.db.refresh(row)
        return _row_to_dto(row), True

    def get_by_id(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        row = self.db.execute(
            select(self.model).where(
                self.model.id == record_id,
                self.model.tenant_id == tenant_id,
                self.model.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None:
            raise RecordNotFoundError(f'Record {record_id} not found for tenant')
        return _row_to_dto(row)

    def list_by_tenant(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> list[RepoRecord]:
        safe_limit = max(1, min(100, int(limit)))
        safe_offset = max(0, int(offset))
        rows = (
            self.db.execute(
                select(self.model)
                .where(
                    self.model.tenant_id == tenant_id,
                    self.model.deleted_at.is_(None),
                )
                .order_by(self.model.created_at.desc(), self.model.id.desc())
                .limit(safe_limit)
                .offset(safe_offset)
            )
            .scalars()
            .all()
        )
        return [_row_to_dto(r) for r in rows]

    def update_with_optimistic_lock(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        expected_version: int,
        payload: dict[str, Any],
        result: dict[str, Any],
        status: str,
        degraded: bool,
        latency_ms: float,
    ) -> RepoRecord:
        row = self.db.execute(
            select(self.model).where(
                self.model.id == record_id,
                self.model.tenant_id == tenant_id,
                self.model.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None:
            raise RecordNotFoundError(f'Record {record_id} not found for tenant')
        if int(row.version) != int(expected_version):
            raise OptimisticLockError(f'Version conflict: expected {expected_version}, current {row.version}')

        next_version = int(row.version) + 1
        row.version = next_version
        row.actor_id = actor_id
        row.status = status
        row.payload_json = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        row.result_json = json.dumps(result, sort_keys=True, separators=(',', ':'))
        row.degraded = degraded
        row.latency_ms = float(latency_ms)
        row.audit_checksum = canonical_sha256(
            {
                'id': str(row.id),
                'tenant_id': tenant_id,
                'feature_id': self.feature_id,
                'payload': payload,
                'result': result,
                'version': next_version,
            }
        )
        row.updated_at = utcnow()
        self._append_usage_ledger(
            tenant_id=tenant_id,
            actor_id=actor_id,
            operation='update',
            units=1,
            resource_id=record_id,
        )
        self.db.commit()
        self.db.refresh(row)
        return _row_to_dto(row)

    def soft_delete(self, *, tenant_id: str, record_id: str) -> bool:
        """Soft-delete a record (NEVER refunds immutable usage ledger units, prevents resurrection)."""
        row = self.db.execute(
            select(self.model).where(
                self.model.id == record_id,
                self.model.tenant_id == tenant_id,
                self.model.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None:
            raise RecordNotFoundError(f'Record {record_id} not found for tenant')
        row.deleted_at = utcnow()
        row.status = 'deleted'
        row.updated_at = utcnow()
        self.db.commit()
        return True

    def verify_checksum(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        row = self.db.execute(
            select(self.model).where(
                self.model.id == record_id,
                self.model.tenant_id == tenant_id,
                self.model.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None:
            raise RecordNotFoundError(f'Record {record_id} not found for tenant')
        expected = canonical_sha256(
            {
                'id': str(row.id),
                'tenant_id': tenant_id,
                'feature_id': self.feature_id,
                'payload': json.loads(str(row.payload_json)),
                'result': json.loads(str(row.result_json)),
                'version': int(row.version),
            }
        )
        valid = hmac.compare_digest(str(row.audit_checksum), expected)
        return {
            'id': str(row.id),
            'valid': valid,
            'stored_checksum': str(row.audit_checksum),
            'computed_checksum': expected,
        }
