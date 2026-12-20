"""R08-F77: Live SQLAlchemy adapter for Custom Enterprise Branded Assistants (GPTs v2)."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch16_repo import BlengpniBatch16Repository
from sqlalchemy.orm import Session

from assistants.custom.enterprise_branded_assistants_schema import (
    CustomAssistantRequest,
    CustomAssistantUpdateRequest,
)
from assistants.custom.enterprise_branded_assistants_service import (
    FEATURE_ID,
    evaluate_custom_assistant,
)


class CustomAssistantSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by BlengpniBatch16Repository for R08-F77."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch16Repository(db, FEATURE_ID)

    def create_assistant(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: CustomAssistantRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_custom_assistant(tenant_id, req)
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

    def list_assistants(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_assistant(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_assistant(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: CustomAssistantUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = CustomAssistantRequest(
            assistant_slug=existing.payload['assistant_slug'],
            creation_time_sec=req.creation_time_sec,
            dlp_enabled=req.dlp_enabled,
            citation_mandatory=req.citation_mandatory,
            owner_expiry_days=req.owner_expiry_days,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_custom_assistant(tenant_id, merged)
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

    def delete_assistant(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_assistant(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
