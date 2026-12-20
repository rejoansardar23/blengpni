"""R08-F26: Live SQLAlchemy adapter for R25 Branded Email Edge & Inbound Reply Pipe."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch6_repo import BlengpniBatch6Repository
from sqlalchemy.orm import Session

from comms.email.r25_branded_email_edge_inbound_reply_pipe_schema import (
    EmailEdgeDispatchRequest,
    EmailEdgeDispatchUpdateRequest,
)
from comms.email.r25_branded_email_edge_inbound_reply_pipe_service import (
    FEATURE_ID,
    evaluate_email_dispatch,
)


class EmailEdgeSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_comms_delivery_log_f26."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch6Repository(db, FEATURE_ID)

    def create_dispatch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: EmailEdgeDispatchRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_email_dispatch(tenant_id, req)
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

    def list_dispatches(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_dispatch(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_dispatch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: EmailEdgeDispatchUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = EmailEdgeDispatchRequest(
            sender_domain=existing.payload['sender_domain'],
            recipient_email=existing.payload['recipient_email'],
            subject=req.subject,
            body_text=req.body_text,
            mta_sts_mode=req.mta_sts_mode,
            tls_required=req.tls_required,
            thread_id=existing.payload['thread_id'],
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_email_dispatch(tenant_id, merged)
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

    def delete_dispatch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_dispatch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
