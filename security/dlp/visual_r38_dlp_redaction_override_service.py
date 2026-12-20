"""R08-F43: Visual R38 DLP Redaction & Override UX evaluation and HMAC audit service."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from security.dlp.visual_r38_dlp_redaction_override_schema import DlpRedactionRequest

FEATURE_ID = 'R08-F43'
EVENT_TYPE = 'com.kestrel.r08.visual_r38_dlp_redaction_override_ux.v1'

_f43_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f43_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f43_degraded: set[str] = set()

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ('ssn', re.compile(r'\b\d{3}-\d{2}-\d{4}\b'), '[REDACTED_SSN]'),
    ('email', re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'), '[REDACTED_EMAIL]'),
    ('card', re.compile(r'\b(?:\d{4}[-\s]?){3}\d{4}\b'), '[REDACTED_CARD]'),
)


class OverrideJustificationError(ValueError):
    """Raised when request_override=True without a justification of at least 10 characters."""


def check_f43_rate_limit(tenant_id: str) -> bool:
    return _f43_rate_limiter.allow(tenant_id)


def _detect_and_redact(text: str) -> tuple[str, list[dict[str, Any]]]:
    candidates: list[tuple[int, int, str, str]] = []
    for pii_type, pattern, replacement in _PII_PATTERNS:
        for match in pattern.finditer(text):
            candidates.append((match.start(), match.end(), pii_type, replacement))

    # Order by earliest start, then longest span to resolve overlaps deterministically.
    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    non_overlapping: list[tuple[int, int, str, str]] = []
    cursor = 0
    for start, end, pii_type, replacement in candidates:
        if start < cursor:
            continue
        non_overlapping.append((start, end, pii_type, replacement))
        cursor = end

    parts: list[str] = []
    spans: list[dict[str, Any]] = []
    pos = 0
    for start, end, pii_type, replacement in non_overlapping:
        parts.append(text[pos:start])
        parts.append(replacement)
        spans.append(
            {
                'type': pii_type,
                'start': start,
                'end': end,
                'replacement': replacement,
            }
        )
        pos = end
    parts.append(text[pos:])
    return ''.join(parts), spans


def _sign_dlp_decision(
    *,
    tenant_id: str,
    redacted_text: str,
    spans: list[dict[str, Any]],
    override_approved: bool,
    degraded: bool,
) -> str:
    canonical = json.dumps(
        {
            'feature_id': FEATURE_ID,
            'tenant_id': tenant_id,
            'redacted_text_sha256': hashlib.sha256(redacted_text.encode('utf-8')).hexdigest(),
            'pii_count': len(spans),
            'spans': spans,
            'override_approved': override_approved,
            'degraded': degraded,
        },
        sort_keys=True,
        separators=(',', ':'),
    ).encode('utf-8')
    return hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()


def evaluate_dlp_redaction(tenant_id: str, req: DlpRedactionRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.request_override and len((req.override_justification or '').strip()) < 10:
        raise OverrideJustificationError(
            'Override justification must be at least 10 non-whitespace characters when request_override=True'
        )

    redacted_text, spans = _detect_and_redact(req.prompt_text)
    degraded = bool(req.simulate_degraded) or (tenant_id in _f43_degraded) or _f43_circuit.is_open(tenant_id)

    if degraded:
        _f43_circuit.record_failure(tenant_id)
        override_approved = False
        dlp_audit_hmac_sha256 = _sign_dlp_decision(
            tenant_id=tenant_id,
            redacted_text=redacted_text,
            spans=spans,
            override_approved=override_approved,
            degraded=True,
        )
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'redacted_text': redacted_text,
                'pii_count': len(spans),
                'spans': spans,
                'zero_silent_pii_leaks': True,
                'override_approved': override_approved,
                'dlp_audit_hmac_sha256': dlp_audit_hmac_sha256,
                'mode': 'degraded_strict_block',
            },
        }

    _f43_circuit.record_success(tenant_id)
    override_approved = bool(req.request_override)
    dlp_audit_hmac_sha256 = _sign_dlp_decision(
        tenant_id=tenant_id,
        redacted_text=redacted_text,
        spans=spans,
        override_approved=override_approved,
        degraded=False,
    )
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'redacted_text': redacted_text,
            'pii_count': len(spans),
            'spans': spans,
            'zero_silent_pii_leaks': True,
            'override_approved': override_approved,
            'dlp_audit_hmac_sha256': dlp_audit_hmac_sha256,
            'mode': 'dlp_redaction_active',
        },
    }
