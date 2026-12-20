"""R08-F72: Live SQLAlchemy adapter for R11 Swarm Delegation & Inline PR/Issue Tracker."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch15_repo import BlengpniBatch15Repository
from sqlalchemy.orm import Session

from orchestration.swarm.swarm_delegation_tracker_schema import (
    SwarmTrackerRequest,
    SwarmTrackerUpdateRequest,
)
from orchestration.swarm.swarm_delegation_tracker_service import (
    FEATURE_ID,
    evaluate_swarm_tracker,
)


class SwarmTrackerSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_swarm_tracker_f72."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch15Repository(db, FEATURE_ID)

    def create_tracker(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: SwarmTrackerRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_swarm_tracker(tenant_id, req)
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

    def list_trackers(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_tracker(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_tracker(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: SwarmTrackerUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = SwarmTrackerRequest(
            repo_slug=existing.payload['repo_slug'],
            total_steps=req.total_steps,
            visible_steps=req.visible_steps,
            repo_acl_inherited=req.repo_acl_inherited,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_swarm_tracker(tenant_id, merged)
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

    def delete_tracker(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_tracker(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
