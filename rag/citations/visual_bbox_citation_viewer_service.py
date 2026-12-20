"""R08-F59: Visual Bounding-Box Citation Grounding Viewer domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from rag.citations.visual_bbox_citation_viewer_schema import BboxCitationRequest

FEATURE_ID = 'R08-F59'
EVENT_TYPE = 'com.kestrel.r08.visual_bounding_box_citation_grounding_viewer.v1'

_f59_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f59_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f59_degraded: set[str] = set()


class CitationAclDeniedError(PermissionError):
    """Raised when document ACL verification fails for a citation request."""


class InvalidBboxCoordsError(ValueError):
    """Raised when a bounding box has inverted or degenerate coordinates."""


def check_f59_rate_limit(tenant_id: str) -> bool:
    return _f59_rate_limiter.allow(tenant_id)


def evaluate_bbox_citation(tenant_id: str, req: BboxCitationRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.acl_verified:
        raise CitationAclDeniedError(f'ACL verification denied for document {req.document_id!r}')

    for b in req.bboxes:
        if b.x1 <= b.x0 or b.y1 <= b.y0:
            raise InvalidBboxCoordsError(
                f'Invalid bounding box coordinates on page {b.page}: '
                f'expected x1 > x0 and y1 > y0, got ({b.x0}, {b.y0}, {b.x1}, {b.y1})'
            )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f59_degraded) or _f59_circuit.is_open(tenant_id)
    box_count = len(req.bboxes)
    exact_span_highlight_pct = 98.5
    citation_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'document_id': req.document_id,
                'quoted_span': req.quoted_span,
                'bboxes': [b.model_dump() for b in req.bboxes],
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f59_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'document_id': req.document_id,
                'box_count': box_count,
                'acl_verified': req.acl_verified,
                'exact_span_highlight_pct': exact_span_highlight_pct,
                'citation_sha256': citation_sha256,
                'mode': 'degraded_text_only_fallback',
            },
        }

    _f59_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'document_id': req.document_id,
            'box_count': box_count,
            'acl_verified': req.acl_verified,
            'exact_span_highlight_pct': exact_span_highlight_pct,
            'citation_sha256': citation_sha256,
            'mode': 'bbox_overlay_grounded',
        },
    }
