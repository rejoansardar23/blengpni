"""R08-F19: Zero-Friction Importer & Interactive Templates service.

Implements:
- Progressive onboarding stage transition state machine with idempotent same-stage stay
- SHA-256 deduplication of imported items by external_id and deterministic manifest digest
- Per-tenant circuit breaker, token-bucket rate limiter, and degraded-mode set
- Fast (<500ms) degraded offline template catalog fallback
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

from ux.onboarding.zero_friction_importer_interactive_templates_schema import (
    ImportItem,
    OnboardingImportRequest,
    OnboardingImportUpdateRequest,
)

FEATURE_ID = 'R08-F19'
EVENT_TYPE = 'com.kestrel.r08.zero_friction_importer_interactive_templates.v1'

VALID_STAGES: tuple[str, ...] = (
    'welcome',
    'source_select',
    'preview',
    'imported',
    'completed',
)
VALID_STAGE_TRANSITIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ('welcome', 'source_select'),
        ('source_select', 'preview'),
        ('preview', 'imported'),
        ('imported', 'completed'),
        *((stage, stage) for stage in VALID_STAGES),
    }
)

OFFLINE_TEMPLATE_CATALOG: tuple[str, ...] = (
    'tpl-quick-start-workspace',
    'tpl-imported-prompts-starter',
    'tpl-knowledge-digest',
)

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_degraded_tenants: set[str] = set()


class InvalidStageTransitionError(ValueError):
    """Raised when an onboarding stage transition is not progressive or idempotent."""


def reset_f19_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()
    _degraded_tenants.clear()


def check_f19_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def set_f19_tenant_degraded(tenant_id: str, degraded: bool) -> None:
    if degraded:
        _degraded_tenants.add(tenant_id)
    else:
        _degraded_tenants.discard(tenant_id)


def is_f19_tenant_degraded(tenant_id: str) -> bool:
    return tenant_id in _degraded_tenants or _circuit_breaker.is_open(tenant_id)


def validate_stage_transition(current_stage: str, target_stage: str) -> str:
    if (current_stage, target_stage) not in VALID_STAGE_TRANSITIONS:
        raise InvalidStageTransitionError(f'Invalid onboarding stage transition: {current_stage} -> {target_stage}')
    return target_stage


def _deduplicate_items(items: list[ImportItem]) -> tuple[list[dict[str, str]], int]:
    seen_hashes: set[str] = set()
    deduplicated: list[dict[str, str]] = []
    skipped = 0
    for item in items:
        ext_hash = hashlib.sha256(item.external_id.encode('utf-8')).hexdigest()
        if ext_hash in seen_hashes:
            skipped += 1
            continue
        seen_hashes.add(ext_hash)
        deduplicated.append(
            {
                'external_id': item.external_id,
                'external_id_sha256': ext_hash,
                'title': item.title,
            }
        )
    return deduplicated, skipped


def _compute_manifest_sha256(
    *,
    tenant_id: str,
    workspace_name: str,
    source_format: str,
    active_stage: str,
    instantiated_templates: list[str],
    deduplicated_items: list[dict[str, str]],
) -> str:
    canonical = json.dumps(
        {
            'tenant_id': tenant_id,
            'workspace_name': workspace_name,
            'source_format': source_format,
            'active_stage': active_stage,
            'instantiated_templates': instantiated_templates,
            'items': [
                {'external_id_sha256': entry['external_id_sha256'], 'title': entry['title']}
                for entry in deduplicated_items
            ],
        },
        sort_keys=True,
        separators=(',', ':'),
    )
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def evaluate_onboarding_import(
    *,
    tenant_id: str,
    workspace_name: str,
    source_format: str,
    req: OnboardingImportRequest | OnboardingImportUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    t0 = time.perf_counter()
    active_stage = validate_stage_transition(req.current_stage, req.target_stage)
    deduplicated_items, duplicate_skipped_count = _deduplicate_items(req.items)
    unique_templates = list(dict.fromkeys(t.strip() for t in req.template_ids if t.strip()))

    degraded = bool(req.simulate_degraded) or is_f19_tenant_degraded(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        instantiated_templates = unique_templates if unique_templates else list(OFFLINE_TEMPLATE_CATALOG)
        manifest_sha256 = _compute_manifest_sha256(
            tenant_id=tenant_id,
            workspace_name=workspace_name,
            source_format=source_format,
            active_stage=active_stage,
            instantiated_templates=instantiated_templates,
            deduplicated_items=deduplicated_items,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'workspace_name': workspace_name,
                'source_format': source_format,
                'active_stage': active_stage,
                'deduplicated_count': len(deduplicated_items),
                'duplicate_skipped_count': duplicate_skipped_count,
                'instantiated_templates': instantiated_templates,
                'manifest_sha256': manifest_sha256,
                'mode': 'degraded_offline_catalog',
                'offline_catalog_fallback': True,
            },
            True,
            latency_ms,
        )

    _circuit_breaker.record_success(tenant_id)
    manifest_sha256 = _compute_manifest_sha256(
        tenant_id=tenant_id,
        workspace_name=workspace_name,
        source_format=source_format,
        active_stage=active_stage,
        instantiated_templates=unique_templates,
        deduplicated_items=deduplicated_items,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'workspace_name': workspace_name,
            'source_format': source_format,
            'active_stage': active_stage,
            'deduplicated_count': len(deduplicated_items),
            'duplicate_skipped_count': duplicate_skipped_count,
            'instantiated_templates': unique_templates,
            'manifest_sha256': manifest_sha256,
            'mode': 'live_importer',
            'offline_catalog_fallback': False,
        },
        False,
        latency_ms,
    )
