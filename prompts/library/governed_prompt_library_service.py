"""R08-F67: Governed Prompt Library, Versioning & R16 Eval UI domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from prompts.library.governed_prompt_library_schema import PromptLibraryRequest

FEATURE_ID = 'R08-F67'
EVENT_TYPE = 'com.kestrel.r08.governed_prompt_library_versioning_r16_eval_ui.v1'

_f67_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f67_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f67_degraded: set[str] = set()


class OrgPublishApprovalRequiredError(PermissionError):
    """Raised when publishing a prompt to org scope without signed approval."""


class EvalThresholdNotMetError(ValueError):
    """Raised when an org-published prompt fails the R16 eval pass-rate floor (>= 0.80)."""


def check_f67_rate_limit(tenant_id: str) -> bool:
    return _f67_rate_limiter.allow(tenant_id)


def evaluate_prompt_library(tenant_id: str, req: PromptLibraryRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.publish_scope == 'org' and not req.approval_signed:
        raise OrgPublishApprovalRequiredError('Org-scoped prompt publish requires approval_signed=True')
    if req.publish_scope == 'org' and req.eval_pass_rate < 0.8:
        raise EvalThresholdNotMetError(f'R16 eval_pass_rate {req.eval_pass_rate} must be >= 0.80 for org publish')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f67_degraded) or _f67_circuit.is_open(tenant_id)
    prompt_version_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'prompt_slug': req.prompt_slug,
                'semver': req.semver,
                'publish_scope': req.publish_scope,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f67_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'prompt_slug': req.prompt_slug,
                'semver': req.semver,
                'publish_scope': req.publish_scope,
                'eval_pass_rate': req.eval_pass_rate,
                'approval_signed': req.approval_signed,
                'prompt_version_sha256': prompt_version_sha256,
                'mode': 'degraded_cached_prompt_catalog',
            },
        }

    _f67_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'prompt_slug': req.prompt_slug,
            'semver': req.semver,
            'publish_scope': req.publish_scope,
            'eval_pass_rate': req.eval_pass_rate,
            'approval_signed': req.approval_signed,
            'prompt_version_sha256': prompt_version_sha256,
            'mode': 'r16_eval_verified_prompt_repo',
        },
    }
