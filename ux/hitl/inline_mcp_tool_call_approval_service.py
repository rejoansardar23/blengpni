"""R08-F45: Inline MCP tool-call approval gating, arg-edit diffing & HMAC-SHA256 audit signing."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from ux.hitl.inline_mcp_tool_call_approval_schema import McpToolApprovalRequest

FEATURE_ID = 'R08-F45'
EVENT_TYPE = 'com.kestrel.r08.inline_mcp_tool_call_approval_arg_edit_cards.v1'

_f45_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f45_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f45_degraded: set[str] = set()


class WriteToolApprovalRequiredError(PermissionError):
    """Raised when a write MCP tool attempts auto_allow without a policy auto-allow ID."""


def check_f45_rate_limit(tenant_id: str) -> bool:
    return _f45_rate_limiter.allow(tenant_id)


def evaluate_mcp_tool_approval(tenant_id: str, req: McpToolApprovalRequest) -> dict[str, Any]:
    started = time.perf_counter()
    policy_id = (req.policy_auto_allow_id or '').strip()
    if req.is_write_tool is True and req.decision == 'auto_allow' and not policy_id:
        raise WriteToolApprovalRequiredError(
            f'Write tool {req.tool_name} cannot use auto_allow without a valid policy_auto_allow_id'
        )

    edited_keys = sorted(
        k for k in set(req.original_args) | set(req.edited_args) if req.original_args.get(k) != req.edited_args.get(k)
    )
    write_tool_gated = bool(req.is_write_tool)
    degraded = bool(req.simulate_degraded) or (tenant_id in _f45_degraded) or _f45_circuit.is_open(tenant_id)

    audit_payload = {
        'tenant_id': tenant_id,
        'feature_id': FEATURE_ID,
        'tool_name': req.tool_name,
        'is_write_tool': write_tool_gated,
        'decision': req.decision,
        'policy_auto_allow_id': policy_id or None,
        'edited_keys': edited_keys,
        'edited_args': req.edited_args,
    }
    canonical = json.dumps(audit_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    audit_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f45_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'tool_name': req.tool_name,
                'is_write_tool': write_tool_gated,
                'decision': req.decision,
                'write_tool_gated': write_tool_gated,
                'edited_keys': edited_keys,
                'approval_audit_hmac_sha256': audit_hmac,
                'sla_within_500ms_degraded_pause': latency_ms < 500.0,
                'mode': 'degraded_fail_closed_pause',
            },
        }

    _f45_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'tool_name': req.tool_name,
            'is_write_tool': write_tool_gated,
            'decision': req.decision,
            'write_tool_gated': write_tool_gated,
            'edited_keys': edited_keys,
            'approval_audit_hmac_sha256': audit_hmac,
            'sla_within_500ms_degraded_pause': latency_ms < 500.0,
            'mode': 'inline_hitl_approval_recorded',
        },
    }
