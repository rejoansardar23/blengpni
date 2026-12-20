"""R08-F18: Live SQLAlchemy adapter for R08 Zero-Knowledge E2EE Sensitive Vault Mode."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch4_repo import BlengpniBatch4Repository
from sqlalchemy.orm import Session

from security.e2ee.r08_zero_knowledge_e2ee_sensitive_vault_mode_schema import (
    ZkVaultSealRequest,
    ZkVaultUpdateRequest,
)
from security.e2ee.r08_zero_knowledge_e2ee_sensitive_vault_mode_service import (
    FEATURE_ID,
    sanitize_vault_payload_for_persistence,
    seal_zk_vault_entry,
)


class ZkVaultSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_security_audit_ledger_f18."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch4Repository(db, FEATURE_ID)

    def create_vault_entry(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ZkVaultSealRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = seal_zk_vault_entry(tenant_id=tenant_id, actor_id=actor_id, req=req)
        safe_payload = sanitize_vault_payload_for_persistence(req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=safe_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_vault_entries(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_vault_entry(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_vault_entry(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ZkVaultUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = ZkVaultSealRequest(
            vault_id=existing.payload['vault_id'],
            purpose=existing.payload.get('purpose', 'sensitive_record'),
            secret_plaintext=req.secret_plaintext,
            rebac_tuples=req.rebac_tuples,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = seal_zk_vault_entry(tenant_id=tenant_id, actor_id=actor_id, req=merged)
        safe_payload = sanitize_vault_payload_for_persistence(merged)
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=safe_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_vault_entry(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_vault_entry(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
