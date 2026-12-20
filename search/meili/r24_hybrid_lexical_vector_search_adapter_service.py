"""R08-F14: R24 Hybrid Lexical-Vector Search Adapter service (BM25 + Cosine + RRF).

Implements:
- BM25-style token overlap lexical ranking
- Cosine similarity vector ranking
- Reciprocal Rank Fusion (RRF) combining lexical and vector rankings
- Lexical-only degraded fallback under simulated or circuit-breaker degradation
- Per-tenant circuit breaker and token-bucket rate limiter
- Server-measured `time.perf_counter()` latency (SLA P95 < 45ms)
"""

from __future__ import annotations

import hashlib
import math
import re
import time
from collections import Counter
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from search.meili.r24_hybrid_lexical_vector_search_adapter_schema import (
    HybridSearchDoc,
    HybridSearchRequest,
    HybridSearchUpdateRequest,
)

FEATURE_ID = 'R08-F14'
EVENT_TYPE = 'com.kestrel.r08.r24_hybrid_lexical_vector_search_adapter.v1'
SLA_P95_MS = 45.0

_TOKEN_RE = re.compile(r'[a-z0-9]+')

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f14_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f14_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _compute_bm25_scores(query_text: str, documents: list[HybridSearchDoc]) -> dict[str, float]:
    query_terms = list(dict.fromkeys(_tokenize(query_text)))
    doc_tokens: dict[str, list[str]] = {doc.doc_id: _tokenize(doc.text) for doc in documents}
    n_docs = len(documents)
    avg_dl = max(1.0, sum(len(toks) for toks in doc_tokens.values()) / max(1, n_docs))

    df_counts: Counter[str] = Counter()
    for toks in doc_tokens.values():
        for term in set(toks):
            df_counts[term] += 1

    k1 = 1.5
    b = 0.75
    scores: dict[str, float] = {}
    for doc in documents:
        toks = doc_tokens[doc.doc_id]
        tf_counts = Counter(toks)
        dl = len(toks)
        score = 0.0
        for term in query_terms:
            tf = tf_counts.get(term, 0)
            if tf <= 0:
                continue
            df = df_counts.get(term, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        scores[doc.doc_id] = round(score, 6)
    return scores


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dim = min(len(vec_a), len(vec_b))
    if dim == 0:
        return 0.0
    dot = sum(vec_a[i] * vec_b[i] for i in range(dim))
    norm_a = math.sqrt(sum(vec_a[i] * vec_a[i] for i in range(dim)))
    norm_b = math.sqrt(sum(vec_b[i] * vec_b[i] for i in range(dim)))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 6)


def _rank_scores(scores: dict[str, float]) -> dict[str, int]:
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return {doc_id: rank for rank, (doc_id, _score) in enumerate(ordered, start=1)}


def evaluate_hybrid_search(
    *,
    tenant_id: str,
    req: HybridSearchRequest | HybridSearchUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Execute BM25 lexical + cosine vector hybrid search fused with RRF."""
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    lexical_scores = _compute_bm25_scores(req.query_text, req.documents)
    lexical_ranks = _rank_scores(lexical_scores)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        ranked_lexical: list[dict[str, Any]] = []
        for doc in req.documents:
            lex_rank = lexical_ranks[doc.doc_id]
            rrf_score = round(1.0 / (req.rrf_k + lex_rank), 6)
            ranked_lexical.append(
                {
                    'doc_id': doc.doc_id,
                    'lexical_score': lexical_scores[doc.doc_id],
                    'lexical_rank': lex_rank,
                    'vector_score': None,
                    'vector_rank': None,
                    'rrf_score': rrf_score,
                }
            )
        ranked_lexical.sort(key=lambda item: (-item['rrf_score'], -item['lexical_score'], item['doc_id']))
        digest = hashlib.sha256(
            f'degraded:{tenant_id}|{req.query_text}|{"|".join(r["doc_id"] for r in ranked_lexical)}'.encode()
        ).hexdigest()
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'query_text': req.query_text,
                'rrf_k': req.rrf_k,
                'ranked_results': ranked_lexical,
                'result_digest_sha256': digest,
                'document_count': len(req.documents),
                'mode': 'degraded_lexical_only',
                'sla_target_ms': SLA_P95_MS,
            },
            True,
            latency_ms,
        )

    vector_scores = {doc.doc_id: _cosine_similarity(req.query_embedding, doc.embedding) for doc in req.documents}
    vector_ranks = _rank_scores(vector_scores)

    ranked_hybrid: list[dict[str, Any]] = []
    for doc in req.documents:
        lex_rank = lexical_ranks[doc.doc_id]
        vec_rank = vector_ranks[doc.doc_id]
        rrf_score = round(1.0 / (req.rrf_k + lex_rank) + 1.0 / (req.rrf_k + vec_rank), 6)
        ranked_hybrid.append(
            {
                'doc_id': doc.doc_id,
                'lexical_score': lexical_scores[doc.doc_id],
                'lexical_rank': lex_rank,
                'vector_score': vector_scores[doc.doc_id],
                'vector_rank': vec_rank,
                'rrf_score': rrf_score,
            }
        )

    ranked_hybrid.sort(key=lambda item: (-item['rrf_score'], -item['lexical_score'], item['doc_id']))
    digest = hashlib.sha256(
        f'{tenant_id}|{req.query_text}|{req.rrf_k}|{"|".join(r["doc_id"] for r in ranked_hybrid)}'.encode()
    ).hexdigest()
    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'query_text': req.query_text,
            'rrf_k': req.rrf_k,
            'ranked_results': ranked_hybrid,
            'result_digest_sha256': digest,
            'document_count': len(req.documents),
            'mode': 'hybrid_rrf_active',
            'sla_target_ms': SLA_P95_MS,
        },
        False,
        latency_ms,
    )
