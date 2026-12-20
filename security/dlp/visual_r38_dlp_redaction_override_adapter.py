"""R08-F43: Live SQLAlchemy adapter for Visual R38 DLP Redaction & Override UX."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch9_repo import BlengpniBatch9Repository
from sqlalchemy.orm import Session

from security.dlp.visual_r38_dlp_redaction_override_schema import (
    DlpRedactionRequest,
    DlpRedactionUpdateRequest,
)
from security.dlp.visual_r38_dlp_redaction_override_service import (
    FEATURE_ID,
    evaluate_dlp_redaction,
)


class DlpRedactionSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_dlp_redaction_override_f43."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch9Repository(db, FEATURE_ID)

    def create_redaction(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: DlpRedactionRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_dlp_redaction(tenant_id, req)
        # Persist only the redacted prompt so raw PII is never stored in SQL.
        sanitized_payload = req.model_dump()
        sanitized_payload['prompt_text'] = eval_out['result']['redacted_text']
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, int(eval_out['result']['pii_count'])),
        )

    def list_redactions(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_redaction(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_redaction(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: DlpRedactionUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = DlpRedactionRequest(
            prompt_text=str(existing.payload['prompt_text']),
            request_override=req.request_override,
            override_justification=req.override_justification,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_dlp_redaction(tenant_id, merged)
        sanitized_payload = merged.model_dump()
        sanitized_payload['prompt_text'] = eval_out['result']['redacted_text']
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_redaction(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_redaction(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
