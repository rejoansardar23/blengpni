"""R08-F52: Dedicated FastAPI router for Hierarchical BYOK & Virtual Department Keys."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from open_webui.repositories.blengpni_batch1_repo import (
    IdempotencyConflictError,
    OptimisticLockError,
    RecordNotFoundError,
)
from open_webui.services.blengpni_prod_runtime import format_sse_cloudevents
from open_webui.utils.blengpni_auth_guard import NO_STORE_HEADERS, authenticate_fastapi_request
from open_webui.utils.blengpni_db_session import get_blengpni_db
from sqlalchemy.orm import Session

from enterprise.byok.hierarchical_byok_virtual_keys_adapter import (
    ByokVirtualKeySqlAlchemyAdapter,
)
from enterprise.byok.hierarchical_byok_virtual_keys_schema import (
    ByokVirtualKeyRequest,
    ByokVirtualKeyUpdateRequest,
)
from enterprise.byok.hierarchical_byok_virtual_keys_service import (
    EVENT_TYPE,
    FEATURE_ID,
    BudgetExceedsParentError,
    check_f52_rate_limit,
)


def _build_f52_router(prefix: str) -> APIRouter:  # noqa: C901
    r = APIRouter(prefix=prefix, tags=['blengpni-r08-f52-byok-virtual-keys'])

    @r.post('')
    def create_key(
        body: ByokVirtualKeyRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
        idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        if not check_f52_rate_limit(principal.tenant_id):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={'error': 'RATE_LIMITED', 'message': 'Tenant rate limit exceeded'},
                headers=dict(NO_STORE_HEADERS),
            )
        idem = (idempotency_key or '').strip() or str(uuid.uuid4())
        try:
            record, created = ByokVirtualKeySqlAlchemyAdapter(db).create_key(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                idempotency_key=idem,
                req=body,
            )
        except BudgetExceedsParentError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={'error': 'BUDGET_EXCEEDS_PARENT', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        except IdempotencyConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={'error': 'IDEMPOTENCY_CONFLICT', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        response.headers['Cache-Control'] = 'no-store'
        return {'feature_id': FEATURE_ID, 'replayed': not created, 'record': record.to_dict()}

    @r.get('')
    def list_keys(
        request: Request,
        response: Response,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        response.headers['Cache-Control'] = 'no-store'
        return ByokVirtualKeySqlAlchemyAdapter(db).list_keys(tenant_id=principal.tenant_id, limit=limit, offset=offset)

    @r.get('/{record_id}')
    def get_key(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = ByokVirtualKeySqlAlchemyAdapter(db).get_key(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return {'feature_id': FEATURE_ID, 'record': record.to_dict()}

    @r.put('/{record_id}')
    def update_key(
        record_id: str,
        body: ByokVirtualKeyUpdateRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        try:
            record = ByokVirtualKeySqlAlchemyAdapter(db).update_key(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                record_id=record_id,
                req=body,
            )
        except BudgetExceedsParentError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={'error': 'BUDGET_EXCEEDS_PARENT', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        except OptimisticLockError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={'error': 'OPTIMISTIC_LOCK_CONFLICT', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return {'feature_id': FEATURE_ID, 'record': record.to_dict()}

    @r.delete('/{record_id}')
    def delete_key(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('admin',))
        try:
            res = ByokVirtualKeySqlAlchemyAdapter(db).delete_key(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/verify')
    def verify_key(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            res = ByokVirtualKeySqlAlchemyAdapter(db).verify_key(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/stream')
    def stream_key(
        record_id: str,
        request: Request,
        db: Session = Depends(get_blengpni_db),
    ) -> StreamingResponse:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = ByokVirtualKeySqlAlchemyAdapter(db).get_key(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        stages = [
            (0, 'byok_received', {'record_id': record.id, 'version': record.version}),
            (50, 'aes_gcm_sealed', {'cipher': record.result.get('cipher')}),
            (100, 'completed', {'audit_checksum': record.audit_checksum, 'degraded': record.degraded}),
        ]
        gen = format_sse_cloudevents(
            event_type=EVENT_TYPE,
            source=prefix,
            tenant_id=principal.tenant_id,
            stages=stages,
        )
        return StreamingResponse(gen, media_type='text/event-stream', headers=dict(NO_STORE_HEADERS))

    return r


router = _build_f52_router('/api/v2/blengpni/byok-virtual-keys')
alias_router = _build_f52_router('/api/v2/blengpni/hierarchical-byok-virtual-department-keys')
