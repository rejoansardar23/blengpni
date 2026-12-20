"""R08-F49: Live SQL/CSV/DuckDB-WASM Data-Table Canvas domain service."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ux.data_canvas.live_sql_csv_duckdb_canvas_schema import DuckdbCanvasRequest

FEATURE_ID = 'R08-F49'
EVENT_TYPE = 'com.kestrel.r08.live_sql_csv_duckdb_wasm_data_table_canvas.v1'

_FORBIDDEN_SQL_RE = re.compile(r'\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE)\b', re.IGNORECASE)

_f49_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f49_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f49_degraded: set[str] = set()


class ReadOnlySqlViolationError(ValueError):
    """Raised when a DuckDB-WASM canvas query contains mutating SQL keywords."""


def check_f49_rate_limit(tenant_id: str) -> bool:
    return _f49_rate_limiter.allow(tenant_id)


def evaluate_duckdb_canvas(tenant_id: str, req: DuckdbCanvasRequest) -> dict[str, Any]:
    started = time.perf_counter()

    match = _FORBIDDEN_SQL_RE.search(req.sql_query)
    if match is not None:
        raise ReadOnlySqlViolationError(f'Forbidden mutating SQL keyword detected: {match.group(1).upper()}')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f49_degraded) or _f49_circuit.is_open(tenant_id)

    reader = csv.DictReader(io.StringIO(req.csv_sample))
    columns = list(reader.fieldnames or [])
    row_count = sum(1 for _ in reader)

    execution_target = 'r37_server_handoff' if req.dataset_mb > 50.0 else 'client_duckdb_wasm'
    sla_within_200ms_pivot = req.pivot_latency_ms < 200.0
    result_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'dataset_name': req.dataset_name,
                'columns': columns,
                'row_count': row_count,
                'sql_query': req.sql_query,
                'dataset_mb': req.dataset_mb,
                'execution_target': execution_target,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f49_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'dataset_name': req.dataset_name,
                'columns': columns,
                'row_count': row_count,
                'execution_target': execution_target,
                'sla_within_200ms_pivot': sla_within_200ms_pivot,
                'result_sha256': result_sha256,
                'mode': 'degraded_static_table_fallback',
            },
        }

    _f49_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'dataset_name': req.dataset_name,
            'columns': columns,
            'row_count': row_count,
            'execution_target': execution_target,
            'sla_within_200ms_pivot': sla_within_200ms_pivot,
            'result_sha256': result_sha256,
            'mode': 'live_duckdb_wasm_canvas',
        },
    }
