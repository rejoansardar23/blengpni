"""R08-F02: Live SQLAlchemy adapter bridging Crypto SDK service with BlengpniBatch1Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import BlengpniBatch1Repository, RepoRecord
from sqlalchemy.orm import Session

from core.standalone.standalone_e2ee_crypto_sdk_wasm_pyo3_schema import (
    CryptoSdkStreamRequest,
    CryptoSdkStreamUpdateRequest,
)
from core.standalone.standalone_e2ee_crypto_sdk_wasm_pyo3_service import (
    FEATURE_ID,
    execute_crypto_sdk_stream,
)


class CryptoSdkSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch1Repository(db, FEATURE_ID)

    def create_stream(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: CryptoSdkStreamRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = execute_crypto_sdk_stream(
            tenant_id=tenant_id,
            req=req,
            runtime_target=req.runtime_target,
        )
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
            units_consumed=max(1, len(req.chunks)),
        )

    def get_stream(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_streams(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_stream(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: CryptoSdkStreamUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        runtime_target = str(existing.payload.get('runtime_target', 'wasm'))
        result, degraded, latency_ms = execute_crypto_sdk_stream(
            tenant_id=tenant_id,
            req=req,
            runtime_target=runtime_target,
        )
        merged_payload = {
            **existing.payload,
            'chunks': req.chunks,
            'max_concurrency': req.max_concurrency,
            'aad_context': req.aad_context,
            'simulate_degraded': req.simulate_degraded,
        }
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged_payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
        )

    def delete_stream(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_stream(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
