"""R08-F25: Live SQLAlchemy adapter for R16 Feature Flags & Controlled Rollout SDK."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch5_repo import BlengpniBatch5Repository
from sqlalchemy.orm import Session

from flags.growthbook.r16_feature_flags_controlled_rollout_sdk_schema import (
    FlagEvalRequest,
    FlagEvalUpdateRequest,
)
from flags.growthbook.r16_feature_flags_controlled_rollout_sdk_service import (
    FEATURE_ID,
    evaluate_flag_assignment,
)


class FeatureFlagsSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch5Repository(db, FEATURE_ID)

    def create_assignment(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: FlagEvalRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_flag_assignment(
            tenant_id=tenant_id,
            flag_key=req.flag_key,
            subject_key=req.subject_key,
            req=req,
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
            units_consumed=1,
        )

    def list_assignments(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_assignment(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_assignment(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: FlagEvalUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        flag_key = str(existing.payload.get('flag_key', 'flag'))
        subject_key = str(existing.payload.get('subject_key', 'subject'))
        result, degraded, latency_ms = evaluate_flag_assignment(
            tenant_id=tenant_id,
            flag_key=flag_key,
            subject_key=subject_key,
            req=req,
        )
        merged = {
            **existing.payload,
            'rollout_pct': req.rollout_pct,
            'kill_switch': req.kill_switch,
            'variants': [v.model_dump() for v in req.variants],
            'simulate_degraded': req.simulate_degraded,
        }
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
        )

    def delete_assignment(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_assignment(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
