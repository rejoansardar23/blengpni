"""R08-F16: Live SQLAlchemy adapter for Frozen v1.0 OpenAPI/gRPC & Typed Client SDKs."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch4_repo import BlengpniBatch4Repository
from sqlalchemy.orm import Session

from sdk.v1.frozen_v1_0_openapi_grpc_typed_client_sdks_schema import (
    SdkContractRequest,
    SdkContractUpdateRequest,
)
from sdk.v1.frozen_v1_0_openapi_grpc_typed_client_sdks_service import (
    FEATURE_ID,
    evaluate_sdk_contract,
)


class SdkContractSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_api_key_grants_f16."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch4Repository(db, FEATURE_ID)

    def create_contract(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: SdkContractRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_sdk_contract(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.target_languages)),
        )

    def list_contracts(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_contract(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_contract(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: SdkContractUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = SdkContractRequest(
            api_version=existing.payload.get('api_version', 'v1.0'),
            spec_format=existing.payload.get('spec_format', 'openapi_3_1'),
            frozen_baseline_hash=existing.payload['frozen_baseline_hash'],
            candidate_spec_hash=req.candidate_spec_hash,
            target_languages=req.target_languages,
            grant_scopes=req.grant_scopes,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_sdk_contract(tenant_id, merged)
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

    def delete_contract(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_contract(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
