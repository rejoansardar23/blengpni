"""R08-F19: Live SQLAlchemy adapter for Zero-Friction Importer & Interactive Templates."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch4_repo import BlengpniBatch4Repository
from sqlalchemy.orm import Session

from ux.onboarding.zero_friction_importer_interactive_templates_schema import (
    OnboardingImportRequest,
    OnboardingImportUpdateRequest,
)
from ux.onboarding.zero_friction_importer_interactive_templates_service import (
    FEATURE_ID,
    evaluate_onboarding_import,
)


class OnboardingImporterSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch4Repository(db, FEATURE_ID)

    def create_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: OnboardingImportRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_onboarding_import(
            tenant_id=tenant_id,
            workspace_name=req.workspace_name,
            source_format=req.source_format,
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
            units_consumed=max(1, len(req.items) + len(req.template_ids)),
        )

    def list_sessions(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_session(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: OnboardingImportUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        workspace_name = str(existing.payload.get('workspace_name', 'workspace'))
        source_format = str(existing.payload.get('source_format', 'json_prompts'))
        result, degraded, latency_ms = evaluate_onboarding_import(
            tenant_id=tenant_id,
            workspace_name=workspace_name,
            source_format=source_format,
            req=req,
        )
        merged = {
            **existing.payload,
            'current_stage': req.current_stage,
            'target_stage': req.target_stage,
            'template_ids': list(req.template_ids),
            'items': [item.model_dump() for item in req.items],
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

    def delete_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
