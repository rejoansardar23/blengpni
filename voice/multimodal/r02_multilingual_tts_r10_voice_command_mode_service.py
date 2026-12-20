"""R08-F29: Domain logic for R02 Multilingual TTS & R10 Voice Command Mode."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from voice.multimodal.r02_multilingual_tts_r10_voice_command_mode_schema import (
    VoiceTtsRequest,
)

FEATURE_ID = 'R08-F29'
EVENT_TYPE = 'com.kestrel.r08.r02_multilingual_tts_r10_voice_command_mode.v1'

_f29_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f29_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_degraded_tenants: set[str] = set()


def check_f29_rate_limit(tenant_id: str) -> bool:
    return _f29_rate_limiter.allow(tenant_id)


def _chunk_text_to_audio_descriptors(
    tenant_id: str,
    language_code: str,
    codec: str,
    text_prompt: str,
    chunk_char_size: int,
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for seq, start in enumerate(range(0, len(text_prompt), chunk_char_size)):
        segment = text_prompt[start : start + chunk_char_size]
        digest = hashlib.sha256(f'{tenant_id}:{language_code}:{codec}:{seq}:{segment}'.encode()).hexdigest()
        chunks.append(
            {
                'seq': seq,
                'char_len': len(segment),
                'sha256': digest,
            }
        )
    return chunks


def evaluate_voice_tts(tenant_id: str, req: VoiceTtsRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _degraded_tenants) or _f29_circuit.is_open(tenant_id)

    speech_frame_count = sum(1 for f in req.vad_frames if f.rms_energy >= req.vad_threshold)
    barge_in_detected = speech_frame_count > 0

    audio_chunks = _chunk_text_to_audio_descriptors(
        tenant_id=tenant_id,
        language_code=req.language_code,
        codec=req.codec,
        text_prompt=req.text_prompt,
        chunk_char_size=req.chunk_char_size,
    )
    chunk_count = len(audio_chunks)
    stream_sha256 = hashlib.sha256(
        f'{tenant_id}:{req.language_code}:{req.codec}:{chunk_count}:{"|".join(c["sha256"] for c in audio_chunks)}'.encode()
    ).hexdigest()

    if degraded:
        _f29_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'language_code': req.language_code,
                'codec': req.codec,
                'vad_threshold': req.vad_threshold,
                'vad_frame_count': len(req.vad_frames),
                'speech_frame_count': speech_frame_count,
                'barge_in_detected': barge_in_detected,
                'audio_chunks': audio_chunks,
                'chunk_count': chunk_count,
                'stream_sha256': stream_sha256,
                'sla_within_220ms_ttfa': latency_ms < 220.0,
                'transcript_fallback': req.text_prompt,
                'mode': 'degraded_text_transcript_fallback',
            },
        }

    _f29_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'language_code': req.language_code,
            'codec': req.codec,
            'vad_threshold': req.vad_threshold,
            'vad_frame_count': len(req.vad_frames),
            'speech_frame_count': speech_frame_count,
            'barge_in_detected': barge_in_detected,
            'audio_chunks': audio_chunks,
            'chunk_count': chunk_count,
            'stream_sha256': stream_sha256,
            'sla_within_220ms_ttfa': latency_ms < 220.0,
            'mode': 'streaming_tts_vad_active',
        },
    }
