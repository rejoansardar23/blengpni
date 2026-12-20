"""R08-F61: Multi-Document Comparison Matrix View domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from rag.matrix.multi_doc_comparison_matrix_schema import DocMatrixRequest

FEATURE_ID = 'R08-F61'
EVENT_TYPE = 'com.kestrel.r08.multi_document_comparison_matrix_view.v1'

_f61_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f61_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f61_degraded: set[str] = set()


class UnverifiedMatrixCitationsError(ValueError):
    """Raised when comparison matrix cells lack verified per-cell source citations."""


def check_f61_rate_limit(tenant_id: str) -> bool:
    return _f61_rate_limiter.allow(tenant_id)


def evaluate_doc_matrix(tenant_id: str, req: DocMatrixRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.citations_verified:
        raise UnverifiedMatrixCitationsError('Per-cell source citations must be verified (citations_verified=True)')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f61_degraded) or _f61_circuit.is_open(tenant_id)
    cell_count = len(req.document_ids) * len(req.schema_fields)
    sla_under_30s = req.elapsed_seconds < 30.0
    matrix_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'matrix_name': req.matrix_name,
                'document_ids': req.document_ids,
                'schema_fields': req.schema_fields,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f61_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'matrix_name': req.matrix_name,
                'doc_count': len(req.document_ids),
                'field_count': len(req.schema_fields),
                'cell_count': cell_count,
                'elapsed_seconds': req.elapsed_seconds,
                'sla_under_30s': sla_under_30s,
                'citations_verified': True,
                'matrix_sha256': matrix_sha256,
                'mode': 'degraded_queued_batch_extract',
            },
        }

    _f61_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'matrix_name': req.matrix_name,
            'doc_count': len(req.document_ids),
            'field_count': len(req.schema_fields),
            'cell_count': cell_count,
            'elapsed_seconds': req.elapsed_seconds,
            'sla_under_30s': sla_under_30s,
            'citations_verified': True,
            'matrix_sha256': matrix_sha256,
            'mode': 'schema_locked_parallel_matrix',
        },
    }
