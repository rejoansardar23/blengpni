"""R08-F17: Postgres/Object-Store Partitioning & Backup service.

Implements:
- Deterministic SHA-256 tenant-hash shard assignment and time-bucketed partition naming
- 90ms p95 read SLA budget verification
- Real SHA-256 snapshot digest over canonical partition and backup manifests
- Per-tenant circuit breaker, token-bucket rate limiter, and degraded-mode tracking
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

from db.storage.postgres_object_store_partitioning_backup_schema import (
    PartitionPlanRequest,
    PartitionPlanUpdateRequest,
)

FEATURE_ID = 'R08-F17'
EVENT_TYPE = 'com.kestrel.r08.postgres_object_store_partitioning_backup.v1'
SLA_P95_READ_MS_BUDGET = 90.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_degraded_tenants: set[str] = set()


def reset_f17_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()
    _degraded_tenants.clear()


def check_f17_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def is_f17_tenant_degraded(tenant_id: str) -> bool:
    return tenant_id in _degraded_tenants or _circuit_breaker.is_open(tenant_id)


def _compute_partition_assignment(
    *,
    tenant_id: str,
    table_family: str,
    time_bucket: str,
    partition_count: int,
) -> tuple[int, str]:
    digest = hashlib.sha256(f'{tenant_id}:{table_family}'.encode()).digest()
    partition_shard_index = int.from_bytes(digest[:4], 'big') % partition_count
    partition_name = f'{table_family}_p{partition_shard_index:03d}_{time_bucket}'
    return partition_shard_index, partition_name


def _canonical_snapshot_sha256(manifest: dict[str, Any]) -> str:
    canonical = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def evaluate_partition_plan(
    *,
    tenant_id: str,
    table_family: str,
    time_bucket: str,
    partition_count: int,
    req: PartitionPlanRequest | PartitionPlanUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    partition_shard_index, partition_name = _compute_partition_assignment(
        tenant_id=tenant_id,
        table_family=table_family,
        time_bucket=time_bucket,
        partition_count=partition_count,
    )
    sla_within_90ms_budget = req.estimated_p95_read_ms < SLA_P95_READ_MS_BUDGET

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        _degraded_tenants.add(tenant_id)
        degraded_manifest: dict[str, Any] = {
            'feature_id': FEATURE_ID,
            'tenant_id': tenant_id,
            'table_family': table_family,
            'time_bucket': time_bucket,
            'partition_count': partition_count,
            'partition_shard_index': partition_shard_index,
            'partition_name': partition_name,
            'retention_days': req.retention_days,
            'pitr_enabled': req.pitr_enabled,
            'backup_tier': 'degraded_local_wal_buffer',
            'mode': 'degraded_local_wal_fallback',
        }
        snapshot_sha256 = _canonical_snapshot_sha256(degraded_manifest)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'table_family': table_family,
                'time_bucket': time_bucket,
                'partition_count': partition_count,
                'partition_shard_index': partition_shard_index,
                'partition_name': partition_name,
                'retention_days': req.retention_days,
                'pitr_enabled': req.pitr_enabled,
                'estimated_p95_read_ms': req.estimated_p95_read_ms,
                'sla_within_90ms_budget': sla_within_90ms_budget,
                'sla_p95_read_ms_budget': SLA_P95_READ_MS_BUDGET,
                'snapshot_sha256': snapshot_sha256,
                'object_store_prefix': f's3://kestrel-backups/{tenant_id}/{table_family}/{partition_name}',
                'backup_tier': 'degraded_local_wal_buffer',
                'mode': 'degraded_local_wal_fallback',
            },
            True,
            latency_ms,
        )

    _circuit_breaker.record_success(tenant_id)
    _degraded_tenants.discard(tenant_id)
    object_store_prefix = f's3://kestrel-backups/{tenant_id}/{table_family}/{partition_name}'
    backup_manifest: dict[str, Any] = {
        'feature_id': FEATURE_ID,
        'tenant_id': tenant_id,
        'table_family': table_family,
        'time_bucket': time_bucket,
        'partition_count': partition_count,
        'partition_shard_index': partition_shard_index,
        'partition_name': partition_name,
        'retention_days': req.retention_days,
        'pitr_enabled': req.pitr_enabled,
        'estimated_p95_read_ms': req.estimated_p95_read_ms,
        'sla_within_90ms_budget': sla_within_90ms_budget,
        'object_store_prefix': object_store_prefix,
        'backup_tier': 'object_store_pitr' if req.pitr_enabled else 'object_store_snapshot',
        'mode': 'partitioned_object_store_backup',
    }
    snapshot_sha256 = _canonical_snapshot_sha256(backup_manifest)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'table_family': table_family,
            'time_bucket': time_bucket,
            'partition_count': partition_count,
            'partition_shard_index': partition_shard_index,
            'partition_name': partition_name,
            'retention_days': req.retention_days,
            'pitr_enabled': req.pitr_enabled,
            'estimated_p95_read_ms': req.estimated_p95_read_ms,
            'sla_within_90ms_budget': sla_within_90ms_budget,
            'sla_p95_read_ms_budget': SLA_P95_READ_MS_BUDGET,
            'snapshot_sha256': snapshot_sha256,
            'object_store_prefix': object_store_prefix,
            'backup_tier': 'object_store_pitr' if req.pitr_enabled else 'object_store_snapshot',
            'mode': 'partitioned_object_store_backup',
        },
        False,
        latency_ms,
    )
