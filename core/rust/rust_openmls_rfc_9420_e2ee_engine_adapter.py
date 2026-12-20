"""R08-F01: Live SQLAlchemy adapter bridging OpenMLS service with BlengpniBatch1Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import BlengpniBatch1Repository, RepoRecord
from sqlalchemy.orm import Session

from core.rust.rust_openmls_rfc_9420_e2ee_engine_schema import (
    OpenMlsEpochRequest,
    OpenMlsEpochUpdateRequest,
)
from core.rust.rust_openmls_rfc_9420_e2ee_engine_service import (
    FEATURE_ID,
    compile_openmls_epoch,
)


class OpenMlsSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch1Repository(db, FEATURE_ID)

    def create_epoch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: OpenMlsEpochRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = compile_openmls_epoch(
            tenant_id=tenant_id,
            req=req,
            group_id=req.group_id,
            cipher_suite=req.cipher_suite,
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
            units_consumed=max(1, len(req.member_leaf_ids)),
        )

    def get_epoch(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_epochs(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_epoch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: OpenMlsEpochUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        group_id = str(existing.payload.get('group_id', 'default-group'))
        cipher_suite = str(existing.payload.get('cipher_suite', 'MLS_128_DHKEMX25519_AES128GCM_SHA256_Ed25519'))
        result, degraded, latency_ms = compile_openmls_epoch(
            tenant_id=tenant_id,
            req=req,
            group_id=group_id,
            cipher_suite=cipher_suite,
        )
        merged_payload = {
            **existing.payload,
            'epoch': req.epoch,
            'member_leaf_ids': req.member_leaf_ids,
            'state_nodes': req.state_nodes,
            'state_edges': [e.model_dump() for e in req.state_edges],
            'plaintext_welcome': req.plaintext_welcome,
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

    def delete_epoch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_epoch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
