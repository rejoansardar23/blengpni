"""R08-F79: Live SQLAlchemy adapter for Open-Weight AI Model Research & Unit Economics."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch16_repo import BlengpniBatch16Repository
from sqlalchemy.orm import Session

from economics.models.open_weight_model_economics_schema import (
    ModelEconomicsRequest,
    ModelEconomicsUpdateRequest,
)
from economics.models.open_weight_model_economics_service import (
    FEATURE_ID,
    evaluate_model_economics,
)


class ModelEconomicsSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 16 repository for R08-F79."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch16Repository(db, FEATURE_ID)

    def create_profile(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ModelEconomicsRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_model_economics(tenant_id, req)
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

    def list_profiles(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_profile(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_profile(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ModelEconomicsUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = ModelEconomicsRequest(
            tier_profile=existing.payload['tier_profile'],
            monthly_tokens_per_seat_millions=req.monthly_tokens_per_seat_millions,
            cost_per_1m_tokens_usd=req.cost_per_1m_tokens_usd,
            seat_price_usd=req.seat_price_usd,
            e2ee_rooms_excluded=req.e2ee_rooms_excluded,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_model_economics(tenant_id, merged)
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

    def delete_profile(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_profile(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
