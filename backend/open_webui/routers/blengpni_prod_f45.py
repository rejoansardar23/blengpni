"""R08-F45: Dedicated FastAPI router for Inline MCP Tool-Call Approval & Arg-Edit Cards."""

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

from ux.hitl.inline_mcp_tool_call_approval_adapter import McpHitlApprovalSqlAlchemyAdapter
from ux.hitl.inline_mcp_tool_call_approval_schema import (
    McpToolApprovalRequest,
    McpToolApprovalUpdateRequest,
)
from ux.hitl.inline_mcp_tool_call_approval_service import (
    EVENT_TYPE,
    FEATURE_ID,
    WriteToolApprovalRequiredError,
    check_f45_rate_limit,
)


def _build_f45_router(prefix: str) -> APIRouter:  # noqa: C901
    r = APIRouter(prefix=prefix, tags=['blengpni-r08-f45-mcp-approval'])

    @r.post('')
    def create_approval(
        body: McpToolApprovalRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
        idempotency_key: str | None = Header(default=None, alias='Idempotency-Key'),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        if not check_f45_rate_limit(principal.tenant_id):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={'error': 'RATE_LIMITED', 'message': 'Tenant rate limit exceeded'},
                headers=dict(NO_STORE_HEADERS),
            )
        idem = (idempotency_key or '').strip() or str(uuid.uuid4())
        try:
            record, created = McpHitlApprovalSqlAlchemyAdapter(db).create_approval(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                idempotency_key=idem,
                req=body,
            )
        except WriteToolApprovalRequiredError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={'error': 'WRITE_TOOL_APPROVAL_REQUIRED', 'message': str(exc)},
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
    def list_approvals(
        request: Request,
        response: Response,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        response.headers['Cache-Control'] = 'no-store'
        return McpHitlApprovalSqlAlchemyAdapter(db).list_approvals(
            tenant_id=principal.tenant_id, limit=limit, offset=offset
        )

    @r.get('/{record_id}')
    def get_approval(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = McpHitlApprovalSqlAlchemyAdapter(db).get_approval(
                tenant_id=principal.tenant_id, record_id=record_id
            )
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return {'feature_id': FEATURE_ID, 'record': record.to_dict()}

    @r.put('/{record_id}')
    def update_approval(
        record_id: str,
        body: McpToolApprovalUpdateRequest,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('member',))
        try:
            record = McpHitlApprovalSqlAlchemyAdapter(db).update_approval(
                tenant_id=principal.tenant_id,
                actor_id=principal.actor_id,
                record_id=record_id,
                req=body,
            )
        except WriteToolApprovalRequiredError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={'error': 'WRITE_TOOL_APPROVAL_REQUIRED', 'message': str(exc)},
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
    def delete_approval(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('admin',))
        try:
            res = McpHitlApprovalSqlAlchemyAdapter(db).delete_approval(
                tenant_id=principal.tenant_id, record_id=record_id
            )
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/verify')
    def verify_approval(
        record_id: str,
        request: Request,
        response: Response,
        db: Session = Depends(get_blengpni_db),
    ) -> dict[str, Any]:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            res = McpHitlApprovalSqlAlchemyAdapter(db).verify_approval(
                tenant_id=principal.tenant_id, record_id=record_id
            )
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        response.headers['Cache-Control'] = 'no-store'
        return res

    @r.get('/{record_id}/stream')
    def stream_approval(
        record_id: str,
        request: Request,
        db: Session = Depends(get_blengpni_db),
    ) -> StreamingResponse:
        principal = authenticate_fastapi_request(request, db, required_roles=('viewer',))
        try:
            record = McpHitlApprovalSqlAlchemyAdapter(db).get_approval(
                tenant_id=principal.tenant_id, record_id=record_id
            )
        except RecordNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={'error': 'NOT_FOUND', 'message': str(exc)},
                headers=dict(NO_STORE_HEADERS),
            ) from exc
        stages = [
            (0, 'approval_card_rendered', {'record_id': record.id, 'version': record.version}),
            (
                50,
                'decision_signed',
                {
                    'tool_name': record.result.get('tool_name'),
                    'decision': record.result.get('decision'),
                },
            ),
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


router = _build_f45_router('/api/v2/blengpni/mcp-approval')
alias_router = _build_f45_router('/api/v2/blengpni/inline-mcp-tool-call-approval-arg-edit-cards')
