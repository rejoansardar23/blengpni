"""R08-F10: R38 Unified AI Router & DLP Guardrails service.

Implements:
- Deterministic DLP redaction guardrails (API keys, emails, SSNs, credit-card-like tokens)
- Pareto cost-latency-quality model routing under strict per-1k token budget ceiling
- Per-tenant circuit breaker & token-bucket rate limiter
- Server-measured `time.perf_counter()` latency (SLA router overhead < 10ms P99)
"""

from __future__ import annotations

import hashlib
import re
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ai.router.r38_unified_ai_router_dlp_guardrails_schema import (
    AiRouterDlpRequest,
    AiRouterDlpUpdateRequest,
    ModelCandidateRoute,
)

FEATURE_ID = 'R08-F10'
EVENT_TYPE = 'com.kestrel.r08.r38_unified_ai_router_dlp_guardrails.v1'
SLA_P99_MS = 10.0

_DLP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('api_key', re.compile(r'\bsk-[A-Za-z0-9_-]{8,}\b')),
    ('ssn', re.compile(r'\b\d{3}-\d{2}-\d{4}\b')),
    ('email', re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')),
    ('card', re.compile(r'\b(?:\d[ -]*?){13,16}\b')),
)

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f10_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f10_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _redact_dlp(text: str, enabled: bool) -> tuple[str, list[dict[str, Any]]]:
    if not enabled:
        return text, []
    redacted = text
    findings: list[dict[str, Any]] = []
    for label, pattern in _DLP_PATTERNS:
        matches = pattern.findall(redacted)
        if matches:
            findings.append({'category': label, 'count': len(matches)})
            redacted = pattern.sub(f'[REDACTED_{label.upper()}]', redacted)
    return redacted, findings


def _pareto_filter(candidates: list[ModelCandidateRoute]) -> list[ModelCandidateRoute]:
    frontier: list[ModelCandidateRoute] = []
    for c in candidates:
        dominated = False
        for other in candidates:
            if other is c:
                continue
            no_worse = (
                other.cost_per_1k_tokens <= c.cost_per_1k_tokens
                and other.p95_latency_ms <= c.p95_latency_ms
                and other.quality_score >= c.quality_score
            )
            strictly_better = (
                other.cost_per_1k_tokens < c.cost_per_1k_tokens
                or other.p95_latency_ms < c.p95_latency_ms
                or other.quality_score > c.quality_score
            )
            if no_worse and strictly_better:
                dominated = True
                break
        if not dominated:
            frontier.append(c)
    return frontier or candidates


def route_and_redact(
    *,
    tenant_id: str,
    req: AiRouterDlpRequest | AiRouterDlpUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Run DLP redaction and select the optimal Pareto-frontier model route."""
    t0 = time.perf_counter()
    sanitized_prompt, findings = _redact_dlp(req.prompt_text, req.enforce_dlp_redaction)
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        local_fallback = {
            'provider': 'ollama-local-fallback',
            'model_id': 'llama3.2:8b',
            'cost_per_1k_tokens': 0.0,
            'p95_latency_ms': 190.0,
            'quality_score': 0.78,
        }
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'selected_route': local_fallback,
                'pareto_frontier_count': 1,
                'dlp_redactions': findings,
                'sanitized_prompt_sha256': hashlib.sha256(sanitized_prompt.encode('utf-8')).hexdigest(),
                'sanitized_prompt_preview': sanitized_prompt[:120],
                'objective': req.objective,
                'mode': 'degraded_local_fallback',
                'sla_target_ms': SLA_P99_MS,
            },
            True,
            latency_ms,
        )

    eligible = [c for c in req.candidates if c.cost_per_1k_tokens <= req.max_cost_per_1k_tokens]
    if not eligible:
        raise ValueError('NO_ROUTE_WITHIN_BUDGET')

    frontier = _pareto_filter(eligible)
    if req.objective == 'lowest_cost':
        chosen = min(frontier, key=lambda c: (c.cost_per_1k_tokens, c.p95_latency_ms, -c.quality_score))
    elif req.objective == 'lowest_latency':
        chosen = min(frontier, key=lambda c: (c.p95_latency_ms, c.cost_per_1k_tokens, -c.quality_score))
    elif req.objective == 'highest_quality':
        chosen = max(frontier, key=lambda c: (c.quality_score, -c.cost_per_1k_tokens, -c.p95_latency_ms))
    else:
        chosen = max(
            frontier,
            key=lambda c: (
                c.quality_score * 0.5
                - (c.cost_per_1k_tokens / max(0.001, req.max_cost_per_1k_tokens)) * 0.25
                - (c.p95_latency_ms / 10000.0) * 0.25
            ),
        )

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'selected_route': chosen.model_dump(),
            'pareto_frontier_count': len(frontier),
            'dlp_redactions': findings,
            'sanitized_prompt_sha256': hashlib.sha256(sanitized_prompt.encode('utf-8')).hexdigest(),
            'sanitized_prompt_preview': sanitized_prompt[:120],
            'objective': req.objective,
            'mode': 'pareto_dlp_active',
            'sla_target_ms': SLA_P99_MS,
        },
        False,
        latency_ms,
    )
