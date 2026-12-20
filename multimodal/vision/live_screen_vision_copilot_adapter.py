"""R08-F65: Live SQLAlchemy adapter for Live Screen-Share & Camera Multimodal Co-Pilot."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch13_repo import BlengpniBatch13Repository
from sqlalchemy.orm import Session

from multimodal.vision.live_screen_vision_copilot_schema import (
    VisionCopilotRequest,
    VisionCopilotUpdateRequest,
)
from multimodal.vision.live_screen_vision_copilot_service import (
    FEATURE_ID,
    evaluate_vision_copilot,
)


class VisionCopilotSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_vision_copilot_f65."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch13Repository(db, FEATURE_ID)

    def create_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: VisionCopilotRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_vision_copilot(tenant_id, req)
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

    def list_sessions(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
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
        req: VisionCopilotUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = VisionCopilotRequest(
            capture_source=existing.payload['capture_source'],
            fps=req.fps,
            diff_frames_enabled=req.diff_frames_enabled,
            recording_border_opt_in=req.recording_border_opt_in,
            frame_to_answer_ms=req.frame_to_answer_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_vision_copilot(tenant_id, merged)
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

    def delete_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
