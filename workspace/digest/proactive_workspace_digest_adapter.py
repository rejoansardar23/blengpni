"""R08-F78: Live SQLAlchemy adapter for Proactive Context-Aware Workspace Digest Rail."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch16_repo import BlengpniBatch16Repository
from sqlalchemy.orm import Session

from workspace.digest.proactive_workspace_digest_schema import (
    DigestRailRequest,
    DigestRailUpdateRequest,
)
from workspace.digest.proactive_workspace_digest_service import (
    FEATURE_ID,
    evaluate_digest_rail,
)


class DigestRailSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 16 R08-F78 table."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch16Repository(db, FEATURE_ID)

    def create_digest(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: DigestRailRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_digest_rail(tenant_id, req)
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

    def list_digests(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_digest(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_digest(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: DigestRailUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = DigestRailRequest(
            workspace_slug=existing.payload['workspace_slug'],
            daily_click_rate_pct=req.daily_click_rate_pct,
            user_acl_only=req.user_acl_only,
            adaptive_mute_enabled=req.adaptive_mute_enabled,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_digest_rail(tenant_id, merged)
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

    def delete_digest(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_digest(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
