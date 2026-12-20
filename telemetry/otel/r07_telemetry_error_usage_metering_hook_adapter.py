"""R08-F11: Live SQLAlchemy adapter for R07 Telemetry, Error & Usage Metering Hook."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch3_repo import BlengpniBatch3Repository
from sqlalchemy.orm import Session

from telemetry.otel.r07_telemetry_error_usage_metering_hook_schema import (
    TelemetryWindowRequest,
    TelemetryWindowUpdateRequest,
)
from telemetry.otel.r07_telemetry_error_usage_metering_hook_service import (
    FEATURE_ID,
    evaluate_telemetry_window,
)


class TelemetryHookSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch3Repository(db, FEATURE_ID)

    def create_window(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: TelemetryWindowRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_telemetry_window(
            tenant_id=tenant_id, window_label=req.window_label, req=req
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
            units_consumed=max(1, len(req.spans)),
        )

    def get_window(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_windows(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_window(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: TelemetryWindowUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        window_label = str(existing.payload.get('window_label', 'window'))
        result, degraded, latency_ms = evaluate_telemetry_window(
            tenant_id=tenant_id, window_label=window_label, req=req
        )
        merged = {
            **existing.payload,
            'head_sample_rate': req.head_sample_rate,
            'high_latency_threshold_ms': req.high_latency_threshold_ms,
            'cost_anomaly_threshold_usd': req.cost_anomaly_threshold_usd,
            'spans': [s.model_dump() for s in req.spans],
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

    def delete_window(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_window(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
