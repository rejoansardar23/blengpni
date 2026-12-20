"""R08-F06: Unified MCP Tool Consent UI service (predicate pushdown + RRF + bitmap pre-filter).

Implements:
- Cost-based predicate pushdown filtering candidates by role & risk tier
- Reciprocal Rank Fusion (RRF) scoring over lexical and semantic ranks
- Deterministic bitmask pre-filter digest for R22 permission intersection
- SHA-256 consent policy fingerprint & per-tenant circuit breaker / rate limiter
- Server-measured `time.perf_counter()` latency (SLA P95 < 120ms)
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from core.unified.unified_mcp_tool_consent_ui_schema import (
    McpConsentQueryRequest,
    McpConsentQueryUpdateRequest,
)

FEATURE_ID = 'R08-F06'
EVENT_TYPE = 'com.kestrel.r08.unified_mcp_tool_consent_ui.v1'
SLA_P95_MS = 120.0

_RISK_ORDER: dict[str, int] = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f06_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f06_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def evaluate_mcp_consent_plan(
    *,
    tenant_id: str,
    query_text: str,
    req: McpConsentQueryRequest | McpConsentQueryUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Plan and rank eligible MCP tools requiring consent using predicate pushdown + RRF."""
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    max_risk = _RISK_ORDER[req.max_risk_tier]
    role_norm = req.principal_role.strip().lower()

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        low_risk_only = [
            {
                'tool_id': c.tool_id,
                'server_id': c.server_id,
                'risk_tier': c.risk_tier,
                'rrf_score': 0.0,
                'requires_explicit_consent': True,
            }
            for c in req.candidates
            if _RISK_ORDER[c.risk_tier] <= 1
        ]
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'query_text': query_text,
                'ranked_tools': low_risk_only,
                'prefilter_bitmap_hex': '0x0',
                'consent_digest_sha256': hashlib.sha256(f'degraded:{tenant_id}:{query_text}'.encode()).hexdigest(),
                'filtered_out_count': len(req.candidates) - len(low_risk_only),
                'mode': 'degraded_fail_closed',
                'sla_target_ms': SLA_P95_MS,
            },
            True,
            latency_ms,
        )

    bitmap = 0
    ranked: list[dict[str, Any]] = []
    for idx, cand in enumerate(req.candidates):
        role_set = {r.strip().lower() for r in cand.allowed_roles}
        risk_val = _RISK_ORDER[cand.risk_tier]
        if role_norm in role_set and risk_val <= max_risk:
            bitmap |= 1 << idx
            score = round(1.0 / (req.rrf_k + cand.lexical_rank) + 1.0 / (req.rrf_k + cand.semantic_rank), 6)
            ranked.append(
                {
                    'tool_id': cand.tool_id,
                    'server_id': cand.server_id,
                    'risk_tier': cand.risk_tier,
                    'rrf_score': score,
                    'requires_explicit_consent': risk_val >= 2,
                }
            )

    ranked.sort(key=lambda item: (-item['rrf_score'], item['tool_id']))
    digest = hashlib.sha256(
        f'{tenant_id}|{query_text}|{hex(bitmap)}|{"|".join(r["tool_id"] for r in ranked)}'.encode()
    ).hexdigest()
    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'query_text': query_text,
            'ranked_tools': ranked,
            'prefilter_bitmap_hex': hex(bitmap),
            'consent_digest_sha256': digest,
            'filtered_out_count': len(req.candidates) - len(ranked),
            'mode': 'rrf_bitmap_active',
            'sla_target_ms': SLA_P95_MS,
        },
        False,
        latency_ms,
    )
