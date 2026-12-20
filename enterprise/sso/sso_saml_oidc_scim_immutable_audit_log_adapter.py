"""R08-F27: Live SQLAlchemy adapter for SSO (SAML/OIDC), SCIM & Immutable Audit Log."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch6_repo import BlengpniBatch6Repository
from sqlalchemy.orm import Session

from enterprise.sso.sso_saml_oidc_scim_immutable_audit_log_schema import (
    EnterpriseScimSyncRequest,
    EnterpriseScimSyncUpdateRequest,
)
from enterprise.sso.sso_saml_oidc_scim_immutable_audit_log_service import (
    FEATURE_ID,
    evaluate_scim_sync,
)


class EnterpriseScimSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_enterprise_scim_sync_f27."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch6Repository(db, FEATURE_ID)

    def create_sync(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: EnterpriseScimSyncRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_scim_sync(tenant_id=tenant_id, actor_id=actor_id, req=req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.add_members) + len(req.remove_members)),
        )

    def list_syncs(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_sync(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_sync(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: EnterpriseScimSyncUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = EnterpriseScimSyncRequest(
            idp_provider=existing.payload.get('idp_provider', 'okta_oidc'),
            scim_group=existing.payload['scim_group'],
            target_tenant_id=tenant_id,
            add_members=req.add_members,
            remove_members=req.remove_members,
            prev_audit_hash=req.prev_audit_hash,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_scim_sync(tenant_id=tenant_id, actor_id=actor_id, req=merged)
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

    def delete_sync(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_sync(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
