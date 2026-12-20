"""R08-F75: Live SQLAlchemy adapter for Sovereign Air-Gapped Offline PWA & Local Cache."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch15_repo import BlengpniBatch15Repository
from sqlalchemy.orm import Session

from sovereign.offline.airgapped_offline_pwa_schema import (
    OfflinePwaRequest,
    OfflinePwaUpdateRequest,
)
from sovereign.offline.airgapped_offline_pwa_service import (
    FEATURE_ID,
    evaluate_offline_pwa,
)


class OfflinePwaSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_offline_pwa_f75."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch15Repository(db, FEATURE_ID)

    def create_enclave(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: OfflinePwaRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_offline_pwa(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_enclaves(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_enclave(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_enclave(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: OfflinePwaUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = OfflinePwaRequest(
            enclave_id=existing.payload['enclave_id'],
            local_runtime=req.local_runtime,
            external_calls_count=req.external_calls_count,
            offline_search_ready=req.offline_search_ready,
            crdt_reconnect_merge=req.crdt_reconnect_merge,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_offline_pwa(tenant_id, merged)
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_enclave(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_enclave(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
