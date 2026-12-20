"""R08-F54: Live SQLAlchemy adapter for Ephemeral Zero-Retention Incognito Legal Rooms."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch11_repo import BlengpniBatch11Repository
from sqlalchemy.orm import Session

from enterprise.privacy.ephemeral_incognito_legal_room_schema import (
    IncognitoLegalRoomRequest,
    IncognitoLegalRoomUpdateRequest,
)
from enterprise.privacy.ephemeral_incognito_legal_room_service import (
    FEATURE_ID,
    WIPED_PLACEHOLDER,
    evaluate_incognito_legal_room,
)


class IncognitoLegalRoomSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 11 repository with zero transcript persistence."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch11Repository(db, FEATURE_ID)

    def create_room(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: IncognitoLegalRoomRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_incognito_legal_room(tenant_id, req)
        payload = req.model_dump()
        payload['ephemeral_transcript'] = WIPED_PLACEHOLDER
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_rooms(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_room(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_room(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: IncognitoLegalRoomUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = IncognitoLegalRoomRequest(
            room_label=existing.payload['room_label'],
            zero_log=req.zero_log,
            ephemeral_transcript=req.ephemeral_transcript,
            ttl_seconds=req.ttl_seconds,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_incognito_legal_room(tenant_id, merged)
        payload = merged.model_dump()
        payload['ephemeral_transcript'] = WIPED_PLACEHOLDER
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_room(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_room(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
