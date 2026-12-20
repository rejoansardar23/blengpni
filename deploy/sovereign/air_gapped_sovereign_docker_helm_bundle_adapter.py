"""R08-F31: Live SQLAlchemy adapter for Air-Gapped Sovereign Docker/Helm Bundle."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch7_repo import BlengpniBatch7Repository
from sqlalchemy.orm import Session

from deploy.sovereign.air_gapped_sovereign_docker_helm_bundle_schema import (
    SovereignBundleRequest,
    SovereignBundleUpdateRequest,
)
from deploy.sovereign.air_gapped_sovereign_docker_helm_bundle_service import (
    FEATURE_ID,
    evaluate_sovereign_bundle,
)


class SovereignBundleSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_deployment_release_meta_f31."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch7Repository(db, FEATURE_ID)

    def create_bundle(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: SovereignBundleRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_sovereign_bundle(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.oci_images)),
        )

    def list_bundles(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_bundle(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_bundle(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: SovereignBundleUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = SovereignBundleRequest(
            release_version=existing.payload['release_version'],
            helm_chart=existing.payload['helm_chart'],
            oci_images=req.oci_images,
            air_gapped_strict=req.air_gapped_strict,
            estimated_boot_seconds=req.estimated_boot_seconds,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_sovereign_bundle(tenant_id, merged)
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

    def delete_bundle(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_bundle(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
