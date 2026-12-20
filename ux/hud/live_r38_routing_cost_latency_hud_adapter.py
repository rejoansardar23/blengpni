"""R08-F41: Live SQLAlchemy adapter for Live R38 Routing, Cost & Latency HUD."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch9_repo import BlengpniBatch9Repository
from sqlalchemy.orm import Session

from ux.hud.live_r38_routing_cost_latency_hud_schema import (
    RoutingHudRequest,
    RoutingHudUpdateRequest,
)
from ux.hud.live_r38_routing_cost_latency_hud_service import (
    FEATURE_ID,
    evaluate_routing_hud,
)


class RoutingHudSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_r38_routing_hud_f41."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch9Repository(db, FEATURE_ID)

    def create_snapshot(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: RoutingHudRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_routing_hud(tenant_id, req)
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

    def list_snapshots(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_snapshot(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_snapshot(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: RoutingHudUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = RoutingHudRequest(
            model_id=existing.payload['model_id'],
            route_tier=req.route_tier,
            prompt_tokens=req.prompt_tokens,
            completion_tokens=req.completion_tokens,
            prompt_cost_per_1k=existing.payload['prompt_cost_per_1k'],
            completion_cost_per_1k=existing.payload['completion_cost_per_1k'],
            prompt_sha256=existing.payload['prompt_sha256'],
            hud_render_ms=req.hud_render_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_routing_hud(tenant_id, merged)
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

    def delete_snapshot(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_snapshot(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
