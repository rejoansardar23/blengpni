"""R08-F52: Live SQLAlchemy adapter for Hierarchical BYOK & Virtual Department Keys."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch11_repo import BlengpniBatch11Repository
from sqlalchemy.orm import Session

from enterprise.byok.hierarchical_byok_virtual_keys_schema import (
    ByokVirtualKeyRequest,
    ByokVirtualKeyUpdateRequest,
)
from enterprise.byok.hierarchical_byok_virtual_keys_service import (
    FEATURE_ID,
    evaluate_byok_virtual_key,
)


class ByokVirtualKeySqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_byok_virtual_key_f52 (zero plaintext keys)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch11Repository(db, FEATURE_ID)

    def create_key(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ByokVirtualKeyRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_byok_virtual_key(tenant_id, req)
        sanitized_payload = req.model_dump()
        sanitized_payload['raw_provider_key'] = '[ENCRYPTED_BYOK_AES256GCM]'
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_keys(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_key(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_key(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ByokVirtualKeyUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = ByokVirtualKeyRequest(
            department=existing.payload['department'],
            provider=existing.payload['provider'],
            raw_provider_key=req.raw_provider_key,
            org_budget_usd=req.org_budget_usd,
            dept_budget_usd=req.dept_budget_usd,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_byok_virtual_key(tenant_id, merged)
        sanitized_payload = merged.model_dump()
        sanitized_payload['raw_provider_key'] = '[ENCRYPTED_BYOK_AES256GCM]'
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_key(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_key(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
