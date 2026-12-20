"""R08-F25: R16 Feature Flags & Controlled Rollout SDK service.

Implements:
- Variant weight sum validation (must equal 100)
- Deterministic SHA-256 sticky bucketing on tenant_id:flag_key:subject_key
- Kill-switch and degraded fail-safe fallback to disabled 'control' variant
- Per-tenant circuit breaker, token-bucket rate limiter, and degraded-mode set
- Server-measured evaluation latency with 2ms SLA budget indicator
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from flags.growthbook.r16_feature_flags_controlled_rollout_sdk_schema import (
    FlagEvalRequest,
    FlagEvalUpdateRequest,
    VariantWeight,
)

FEATURE_ID = 'R08-F25'
EVENT_TYPE = 'com.kestrel.r08.r16_feature_flags_controlled_rollout_sdk.v1'

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_degraded_tenants: set[str] = set()


class InvalidVariantWeightsError(ValueError):
    """Raised when the sum of variant weights does not equal 100."""


def reset_f25_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()
    _degraded_tenants.clear()


def check_f25_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def set_f25_tenant_degraded(tenant_id: str, degraded: bool) -> None:
    if degraded:
        _degraded_tenants.add(tenant_id)
    else:
        _degraded_tenants.discard(tenant_id)


def is_f25_tenant_degraded(tenant_id: str) -> bool:
    return tenant_id in _degraded_tenants or _circuit_breaker.is_open(tenant_id)


def validate_variant_weights(variants: list[VariantWeight]) -> None:
    total = sum(v.weight for v in variants)
    if total != 100:
        raise InvalidVariantWeightsError(f'Variant weights must sum to 100, got {total}')


def _select_variant(bucket: int, variants: list[VariantWeight]) -> str:
    cumulative = 0
    for variant in variants:
        cumulative += variant.weight
        if bucket < cumulative:
            return variant.name
    return variants[-1].name


def _compute_assignment_sha256(
    *,
    tenant_id: str,
    flag_key: str,
    subject_key: str,
    bucket: int,
    rollout_pct: int,
    enabled: bool,
    assigned_variant: str,
    kill_switch_active: bool,
    degraded: bool,
) -> str:
    canonical = json.dumps(
        {
            'tenant_id': tenant_id,
            'flag_key': flag_key,
            'subject_key': subject_key,
            'bucket': bucket,
            'rollout_pct': rollout_pct,
            'enabled': enabled,
            'assigned_variant': assigned_variant,
            'kill_switch_active': kill_switch_active,
            'degraded': degraded,
        },
        sort_keys=True,
        separators=(',', ':'),
    )
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def evaluate_flag_assignment(
    *,
    tenant_id: str,
    flag_key: str,
    subject_key: str,
    req: FlagEvalRequest | FlagEvalUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    t0 = time.perf_counter()
    validate_variant_weights(req.variants)

    digest = hashlib.sha256(f'{tenant_id}:{flag_key}:{subject_key}'.encode()).digest()
    bucket = int.from_bytes(digest[:4], 'big') % 100

    degraded = bool(req.simulate_degraded) or is_f25_tenant_degraded(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
    else:
        _circuit_breaker.record_success(tenant_id)

    kill_switch_active = bool(req.kill_switch)
    if kill_switch_active or degraded:
        enabled = False
        assigned_variant = 'control'
        mode = 'degraded_fail_closed' if degraded else 'kill_switch'
    elif bucket >= req.rollout_pct:
        enabled = False
        assigned_variant = 'control'
        mode = 'rollout_holdout'
    else:
        enabled = True
        assigned_variant = _select_variant(bucket, req.variants)
        mode = 'live_evaluation'

    assignment_sha256 = _compute_assignment_sha256(
        tenant_id=tenant_id,
        flag_key=flag_key,
        subject_key=subject_key,
        bucket=bucket,
        rollout_pct=req.rollout_pct,
        enabled=enabled,
        assigned_variant=assigned_variant,
        kill_switch_active=kill_switch_active,
        degraded=degraded,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'flag_key': flag_key,
            'subject_key': subject_key,
            'bucket': bucket,
            'rollout_pct': req.rollout_pct,
            'enabled': enabled,
            'assigned_variant': assigned_variant,
            'kill_switch_active': kill_switch_active,
            'assignment_sha256': assignment_sha256,
            'latency_ms': latency_ms,
            'sla_within_2ms_budget': latency_ms < 2.0,
            'mode': mode,
        },
        degraded,
        latency_ms,
    )
