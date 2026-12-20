"""R08-F20: Live SQLAlchemy adapter for Stripe/Usage Metering & Self-Serve Billing."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch4_repo import BlengpniBatch4Repository
from sqlalchemy.orm import Session

from billing.metering.stripe_usage_metering_self_serve_billing_schema import (
    BillingEntitlementRequest,
    BillingEntitlementUpdateRequest,
)
from billing.metering.stripe_usage_metering_self_serve_billing_service import (
    FEATURE_ID,
    evaluate_billing_entitlement,
)


class BillingMeteringSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch4Repository(db, FEATURE_ID)

    def create_entitlement(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: BillingEntitlementRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_billing_entitlement(
            tenant_id=tenant_id,
            billing_period=req.billing_period,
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
            units_consumed=max(1, sum(m.units for m in req.meters)),
        )

    def get_entitlement(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_entitlements(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_entitlement(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: BillingEntitlementUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        billing_period = str(existing.payload.get('billing_period', '2026-01'))
        result, degraded, latency_ms = evaluate_billing_entitlement(
            tenant_id=tenant_id,
            billing_period=billing_period,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'plan_tier': req.plan_tier,
            'hard_cap_usd': req.hard_cap_usd,
            'meters': [m.model_dump() for m in req.meters],
            'simulate_degraded': req.simulate_degraded,
        }
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged_payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
        )

    def delete_entitlement(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_entitlement(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
