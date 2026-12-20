"""R08-F30: Domain logic for R34 Neural OCR & R43 Attachment Ingestion."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_schema import (
    OcrExtractionRequest,
)

FEATURE_ID = 'R08-F30'
EVENT_TYPE = 'com.kestrel.r08.r34_neural_ocr_r43_attachment_ingestion.v1'

_f30_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f30_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_degraded_tenants: set[str] = set()


def check_f30_rate_limit(tenant_id: str) -> bool:
    return _f30_rate_limiter.allow(tenant_id)


def _select_engine(avg_confidence: float) -> str:
    if avg_confidence >= 0.85:
        return 'tesseract_fast'
    if avg_confidence >= 0.60:
        return 'surya_paddle'
    return 'minicpm_v_fallback'


def _serialize_markdown_table(table_rows: list[list[str]]) -> str:
    if not table_rows or not table_rows[0]:
        return ''
    header = table_rows[0]
    lines = [
        f'| {" | ".join(header)} |',
        f'| {" | ".join("---" for _ in header)} |',
    ]
    for row in table_rows[1:]:
        lines.append(f'| {" | ".join(row)} |')
    return '\n'.join(lines)


def evaluate_neural_ocr(tenant_id: str, req: OcrExtractionRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _degraded_tenants) or _f30_circuit.is_open(tenant_id)

    avg_confidence = round(sum(w.confidence for w in req.words) / len(req.words), 4)
    selected_engine = _select_engine(avg_confidence)
    extracted_text = ' '.join(w.text for w in req.words)
    markdown_table = _serialize_markdown_table(req.table_rows)

    extraction_sha256 = hashlib.sha256(
        f'{tenant_id}:{req.attachment_name}:{req.page_count}:{extracted_text}:{markdown_table}'.encode()
    ).hexdigest()

    if degraded:
        _f30_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        sla_within_180ms_per_page = (latency_ms / req.page_count) < 180.0
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'attachment_name': req.attachment_name,
                'page_count': req.page_count,
                'word_count': len(req.words),
                'avg_confidence': avg_confidence,
                'selected_engine': 'plain_text_fallback',
                'extracted_text': extracted_text,
                'markdown_table': '',
                'table_row_count': len(req.table_rows),
                'extraction_sha256': extraction_sha256,
                'sla_within_180ms_per_page': sla_within_180ms_per_page,
                'mode': 'degraded_plain_text_fallback',
            },
        }

    _f30_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    sla_within_180ms_per_page = (latency_ms / req.page_count) < 180.0
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'attachment_name': req.attachment_name,
            'page_count': req.page_count,
            'word_count': len(req.words),
            'avg_confidence': avg_confidence,
            'selected_engine': selected_engine,
            'extracted_text': extracted_text,
            'markdown_table': markdown_table,
            'table_row_count': len(req.table_rows),
            'extraction_sha256': extraction_sha256,
            'sla_within_180ms_per_page': sla_within_180ms_per_page,
            'mode': 'neural_ocr_confidence_routed',
        },
    }
