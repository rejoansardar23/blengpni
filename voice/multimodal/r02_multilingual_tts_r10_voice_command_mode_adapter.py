"""R08-F29: Live SQLAlchemy adapter for R02 Multilingual TTS & R10 Voice Command Mode."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch6_repo import BlengpniBatch6Repository
from sqlalchemy.orm import Session

from voice.multimodal.r02_multilingual_tts_r10_voice_command_mode_schema import (
    VoiceTtsRequest,
    VoiceTtsUpdateRequest,
)
from voice.multimodal.r02_multilingual_tts_r10_voice_command_mode_service import (
    FEATURE_ID,
    evaluate_voice_tts,
)


class VoiceTtsSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_audio_media_sessions_f29."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch6Repository(db, FEATURE_ID)

    def create_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: VoiceTtsRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_voice_tts(tenant_id, req)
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
        req: VoiceTtsUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = VoiceTtsRequest(
            language_code=existing.payload['language_code'],
            codec=req.codec,
            text_prompt=req.text_prompt,
            vad_threshold=req.vad_threshold,
            vad_frames=req.vad_frames,
            chunk_char_size=existing.payload.get('chunk_char_size', 32),
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_voice_tts(tenant_id, merged)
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
