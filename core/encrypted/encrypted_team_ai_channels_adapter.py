"""R08-F03: Live SQLAlchemy adapter bridging Encrypted Team AI Channels service with BlengpniBatch1Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import BlengpniBatch1Repository, RepoRecord
from sqlalchemy.orm import Session

from core.encrypted.encrypted_team_ai_channels_schema import (
    ChannelDeltaEvent,
    EncryptedChannelRequest,
    EncryptedChannelUpdateRequest,
)
from core.encrypted.encrypted_team_ai_channels_service import (
    FEATURE_ID,
    reconcile_channel_deltas,
)


class EncryptedChannelSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch1Repository(db, FEATURE_ID)

    def create_channel(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: EncryptedChannelRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, _reconciled_deltas, degraded, latency_ms = reconcile_channel_deltas(
            tenant_id=tenant_id,
            channel_name=req.channel_name,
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
            units_consumed=max(1, len(req.deltas)),
        )

    def get_channel(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_channels(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_channel(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: EncryptedChannelUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        channel_name = str(existing.payload.get('channel_name', 'default-channel'))
        raw_prior_deltas = existing.payload.get('deltas', [])
        prior_deltas = [ChannelDeltaEvent.model_validate(item) for item in raw_prior_deltas if isinstance(item, dict)]
        result, reconciled_deltas, degraded, latency_ms = reconcile_channel_deltas(
            tenant_id=tenant_id,
            channel_name=channel_name,
            req=req,
            prior_deltas=prior_deltas,
        )
        merged_payload = {
            **existing.payload,
            'channel_name': channel_name,
            'deltas': reconciled_deltas,
            'compaction_threshold': req.compaction_threshold,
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

    def delete_channel(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_channel(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
