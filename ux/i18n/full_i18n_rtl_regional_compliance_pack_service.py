"""R08-F33: Domain logic for Full i18n, RTL & Regional Compliance Pack."""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ux.i18n.full_i18n_rtl_regional_compliance_pack_schema import (
    I18nBundleRequest,
)

FEATURE_ID = 'R08-F33'
EVENT_TYPE = 'com.kestrel.r08.full_i18n_rtl_regional_compliance_pack.v1'

_RTL_LANGUAGES: frozenset[str] = frozenset({'ar', 'he', 'fa', 'ur'})
_MAX_GZIP_BYTES = 15360

_f33_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f33_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f33_degraded: set[str] = set()


class InvalidIcuMessageError(ValueError):
    """Raised when an ICU message string contains unbalanced braces."""


def check_f33_rate_limit(tenant_id: str) -> bool:
    return _f33_rate_limiter.allow(tenant_id)


def _validate_icu_messages(messages: dict[str, str]) -> None:
    for key, msg in messages.items():
        if msg.count('{') != msg.count('}'):
            raise InvalidIcuMessageError(f'Unbalanced ICU braces in message key {key!r}')


def evaluate_i18n_bundle(tenant_id: str, req: I18nBundleRequest) -> dict[str, Any]:
    started = time.perf_counter()
    _validate_icu_messages(req.messages)

    degraded = bool(req.simulate_degraded) or (tenant_id in _f33_degraded) or _f33_circuit.is_open(tenant_id)

    lang = req.locale.split('-')[0].lower()
    direction = 'rtl' if lang in _RTL_LANGUAGES else 'ltr'

    canonical_bytes = json.dumps(req.messages, sort_keys=True, separators=(',', ':')).encode('utf-8')
    compressed = gzip.compress(canonical_bytes, mtime=0)
    gzip_bytes = len(compressed)
    sla_within_15kb_gzip = gzip_bytes <= _MAX_GZIP_BYTES
    bundle_sha256 = hashlib.sha256(canonical_bytes).hexdigest()

    if degraded:
        _f33_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'locale': 'en-US',
                'requested_locale': req.locale,
                'fallback_locale': 'en-US',
                'direction': 'ltr',
                'region_policy': req.region_policy,
                'message_count': len(req.messages),
                'gzip_bytes': gzip_bytes,
                'sla_within_15kb_gzip': sla_within_15kb_gzip,
                'bundle_sha256': bundle_sha256,
                'sla_within_500ms_fallback': latency_ms < 500.0,
                'mode': 'degraded_en_us_default_bundle',
            },
        }

    _f33_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'locale': req.locale,
            'direction': direction,
            'region_policy': req.region_policy,
            'message_count': len(req.messages),
            'gzip_bytes': gzip_bytes,
            'sla_within_15kb_gzip': sla_within_15kb_gzip,
            'bundle_sha256': bundle_sha256,
            'sla_within_500ms_fallback': latency_ms < 500.0,
            'mode': 'r08_f33_i18n_rtl_compliance_active',
        },
    }
