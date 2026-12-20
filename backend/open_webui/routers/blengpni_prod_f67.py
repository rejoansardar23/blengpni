"""R08-F67: Dedicated FastAPI router for Governed Prompt Library, Versioning & R16 Eval UI."""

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

from prompts.library.governed_prompt_library_adapter import PromptLibrarySqlAlchemyAdapter
from prompts.library.governed_prompt_library_schema import (
    PromptLibraryRequest,
    PromptLibraryUpdateRequest,
)
from prompts.library.governed_prompt_library_service import (
    EVENT_TYPE,
    FEATURE_ID,
    EvalThresholdNotMetError,
    OrgPublishApprovalRequiredError,
    check_f67_rate_limit,
)


def _build_f67_router(prefix: str) -> APIRouter:  # noqa: C901
    r = APIRouter(prefix=prefix, tags=['blengpni-r08-f67-prompt-library'])

    @r.post('')
    def create_prompt(
        body: PromptLibraryRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
        idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        if not check_f67_rate_limit(principal.tenant_id):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={'error': 'RATE_LIMITED', 'message': 'Tenant rate limit exceeded'},
                headers=dict(NO_STORE_HEADERS),
            )
        idem = (idempotency_key or '').strip() or str(uuid.uuid4())
        try:
            record, created = PromptLibrarySqlAlchemyAdapter(db).create_prompt(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                idempotency_key=idem,
                req=body,
            )
        except OrgPublishApprovalRequiredError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={'error': 'ORG_PUBLISH_APPROVAL_REQUIRED', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        except EvalThresholdNotMetError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={'error': 'EVAL_THRESHOLD_NOT_MET', 'message': str(exc)},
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
    def list_prompts(
        request: Request,
        response: Response,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        response.headers['Cache-Control'] = 'no-store'
        return PromptLibrarySqlAlchemyAdapter(db).list_prompts(
            tenant_id=principal.tenant_id, limit=limit, offset=offset
        )

    @r.get('/{record_id}')
    def get_prompt(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = PromptLibrarySqlAlchemyAdapter(db).get_prompt(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return {'feature_id': FEATURE_ID, 'record': record.to_dict()}

    @r.put('/{record_id}')
    def update_prompt(
        record_id: str,
        body: PromptLibraryUpdateRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        try:
            record = PromptLibrarySqlAlchemyAdapter(db).update_prompt(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                record_id=record_id,
                req=body,
            )
        except OrgPublishApprovalRequiredError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={'error': 'ORG_PUBLISH_APPROVAL_REQUIRED', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        except EvalThresholdNotMetError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={'error': 'EVAL_THRESHOLD_NOT_MET', 'message': str(exc)},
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
    def delete_prompt(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('admin',))
        try:
            res = PromptLibrarySqlAlchemyAdapter(db).delete_prompt(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/verify')
    def verify_prompt(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            res = PromptLibrarySqlAlchemyAdapter(db).verify_prompt(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/stream')
    def stream_prompt(
        record_id: str,
        request: Request,
        db: Session = Depends(get_blengpni_db),
    ) -> StreamingResponse:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = PromptLibrarySqlAlchemyAdapter(db).get_prompt(tenant_id=principal.tenant_id, record_id=record_id)
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        stages = [
            (0, 'prompt_committed', {'record_id': record.id, 'version': record.version}),
            (50, 'r16_eval_passed', {'eval_pass_rate': record.result.get('eval_pass_rate')}),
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


router = _build_f67_router('/api/v2/blengpni/prompt-library')
alias_router = _build_f67_router('/api/v2/blengpni/governed-prompt-library-versioning-r16-eval-ui')
