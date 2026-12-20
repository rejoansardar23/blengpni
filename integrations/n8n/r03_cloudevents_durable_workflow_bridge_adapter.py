"""R08-F13: Live SQLAlchemy adapter for R03 CloudEvents & Durable Workflow Bridge."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch3_repo import BlengpniBatch3Repository
from sqlalchemy.orm import Session

from integrations.n8n.r03_cloudevents_durable_workflow_bridge_schema import (
    WorkflowOutboxRequest,
    WorkflowOutboxUpdateRequest,
)
from integrations.n8n.r03_cloudevents_durable_workflow_bridge_service import (
    FEATURE_ID,
    enqueue_workflow_cloudevent,
)


class WorkflowBridgeSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch3Repository(db, FEATURE_ID)

    def create_event(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: WorkflowOutboxRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = enqueue_workflow_cloudevent(
            tenant_id=tenant_id,
            workflow_id=req.workflow_id,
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
            units_consumed=max(1, len(req.payload_data)),
        )

    def get_event(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_events(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_event(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: WorkflowOutboxUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        workflow_id = str(existing.payload.get('workflow_id', 'workflow-default'))
        result, degraded, latency_ms = enqueue_workflow_cloudevent(
            tenant_id=tenant_id,
            workflow_id=workflow_id,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'event_type': req.event_type,
            'payload_data': dict(req.payload_data),
            'delivery_attempt': req.delivery_attempt,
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

    def delete_event(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_event(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
