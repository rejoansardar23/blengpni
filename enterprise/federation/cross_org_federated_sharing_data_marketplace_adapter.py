"""R08-F37: Live SQLAlchemy adapter for Cross-Org Federated Sharing & Data Marketplace."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch8_repo import BlengpniBatch8Repository
from sqlalchemy.orm import Session

from enterprise.federation.cross_org_federated_sharing_data_marketplace_schema import (
    FederationHandshakeRequest,
    FederationHandshakeUpdateRequest,
)
from enterprise.federation.cross_org_federated_sharing_data_marketplace_service import (
    FEATURE_ID,
    evaluate_federation_handshake,
)


class FederationSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_ecosystem_federation_links_f37."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch8Repository(db, FEATURE_ID)

    def create_link(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: FederationHandshakeRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_federation_handshake(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(eval_out['result']['negotiated_capabilities'])),
        )

    def list_links(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_link(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_link(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: FederationHandshakeUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = FederationHandshakeRequest(
            peer_org_id=existing.payload['peer_org_id'],
            offered_capabilities=req.offered_capabilities,
            peer_capabilities=req.peer_capabilities,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_federation_handshake(tenant_id, merged)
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

    def delete_link(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_link(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
