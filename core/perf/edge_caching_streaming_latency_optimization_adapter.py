"""R08-F21: Live SQLAlchemy adapter for Edge Caching, Streaming & Latency Optimization."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch5_repo import BlengpniBatch5Repository
from sqlalchemy.orm import Session

from core.perf.edge_caching_streaming_latency_optimization_schema import (
    EdgePerfBenchmarkRequest,
    EdgePerfBenchmarkUpdateRequest,
)
from core.perf.edge_caching_streaming_latency_optimization_service import (
    FEATURE_ID,
    evaluate_edge_perf,
)


class EdgePerfSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_perf_benchmark_runs_f21."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch5Repository(db, FEATURE_ID)

    def create_run(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: EdgePerfBenchmarkRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_edge_perf(tenant_id, req)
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

    def list_runs(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_run(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_run(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: EdgePerfBenchmarkUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = EdgePerfBenchmarkRequest(
            route_key=existing.payload['route_key'],
            baseline_p95_ms=existing.payload['baseline_p95_ms'],
            optimized_p95_ms=req.optimized_p95_ms,
            cache_hits=req.cache_hits,
            cache_misses=req.cache_misses,
            inflight_requests=req.inflight_requests,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_edge_perf(tenant_id, merged)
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

    def delete_run(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_run(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
