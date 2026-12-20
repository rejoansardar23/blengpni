"""Centralized fail-closed server-side auth, tenant isolation, and RBAC guard for Blengpni.

SECURITY INVARIANTS:
- Extracts ONLY verifiable credentials:
  1. API Key (`Authorization: Bearer sk-...` or `X-Api-Key: sk-...`) verified via
     SHA-256 `lookup_hash` against `blengpni_prod_api_keys`.
  2. Signed Bearer JWT / session token (`Authorization: Bearer <token>` or
     `token` cookie) verified via HMAC-SHA256 (`hmac.compare_digest`) using a
     validated server secret from environment (`BLENGPNI_SIGNING_SECRET` or
     `WEBUI_SECRET_KEY`), followed by active membership lookup in
     `blengpni_prod_memberships`.
- NEVER trusts raw `X-Tenant-Id`, `X-Actor-Id`, `X-Actor-Roles`, or
  `X-Actor-Permissions` headers as identity or authorization proof.
- Fails closed:
  - 401 UNAUTHENTICATED on missing/invalid/expired/revoked/spoofed-only credentials.
  - 403 TENANT_HEADER_MISMATCH / TENANT_MISMATCH on cross-tenant access.
  - 403 FORBIDDEN_ROLE on empty roles or insufficient role tier.
- Every error response sets `Cache-Control: no-store`.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from fastapi import HTTPException, Request, status
from open_webui.models.blengpni_prod_auth import (
    BlengpniProdApiKey,
    BlengpniProdMembership,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

ROLE_HIERARCHY: dict[str, int] = {
    'viewer': 10,
    'member': 20,
    'editor': 30,
    'admin': 40,
    'owner': 50,
}

NO_STORE_HEADERS = {'Cache-Control': 'no-store'}


def get_validated_signing_secret() -> bytes:
    """Load and validate server-side signing secret from environment (never hardcoded)."""
    secret = (os.environ.get('BLENGPNI_SIGNING_SECRET') or os.environ.get('WEBUI_SECRET_KEY') or '').strip()
    if len(secret) < 16:
        raise RuntimeError('BLENGPNI_SIGNING_SECRET (or WEBUI_SECRET_KEY) must be configured with >= 16 characters')
    return secret.encode('utf-8')


def hash_api_key(raw_key: str) -> str:
    """Deterministic SHA-256 lookup hash for database API key resolution."""
    return hashlib.sha256(raw_key.encode('utf-8')).hexdigest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _b64url_decode(data: str) -> bytes:
    padding = '=' * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def mint_signed_session_token(
    *,
    actor_id: str,
    tenant_id: str,
    ttl_seconds: int = 3600,
    secret: bytes | None = None,
) -> str:
    """Mint an HS256-signed JWT session token using validated server secret."""
    key = secret if secret is not None else get_validated_signing_secret()
    now = int(time.time())
    header = {'alg': 'HS256', 'typ': 'JWT'}
    payload = {
        'sub': actor_id,
        'tid': tenant_id,
        'iat': now,
        'exp': now + max(1, ttl_seconds),
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(',', ':'), sort_keys=True).encode())
    p_b64 = _b64url_encode(json.dumps(payload, separators=(',', ':'), sort_keys=True).encode())
    signing_input = f'{h_b64}.{p_b64}'.encode('ascii')
    sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    return f'{h_b64}.{p_b64}.{_b64url_encode(sig)}'


def verify_signed_session_token(token: str, secret: bytes | None = None) -> dict[str, object]:
    """Verify HS256 JWT signature and expiry using constant-time comparison."""
    key = secret if secret is not None else get_validated_signing_secret()
    parts = token.split('.')
    if len(parts) != 3:
        raise ValueError('MALFORMED_TOKEN')
    h_b64, p_b64, s_b64 = parts
    try:
        header = json.loads(_b64url_decode(h_b64).decode('utf-8'))
        payload = json.loads(_b64url_decode(p_b64).decode('utf-8'))
        provided_sig = _b64url_decode(s_b64)
    except Exception as exc:
        raise ValueError('MALFORMED_TOKEN') from exc

    if header.get('alg') != 'HS256':
        raise ValueError('UNSUPPORTED_ALG')

    signing_input = f'{h_b64}.{p_b64}'.encode('ascii')
    expected_sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise ValueError('INVALID_SIGNATURE')

    exp = payload.get('exp')
    if not isinstance(exp, int) or exp <= int(time.time()):
        raise ValueError('TOKEN_EXPIRED')

    sub = payload.get('sub')
    tid = payload.get('tid')
    if not isinstance(sub, str) or not sub.strip() or not isinstance(tid, str) or not tid.strip():
        raise ValueError('MISSING_CLAIMS')

    return payload


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified server-side identity, tenant scope, and DB-backed RBAC roles."""

    actor_id: str
    tenant_id: str
    roles: tuple[str, ...]
    auth_method: str  # 'api_key' | 'session_token'

    def has_any_role(self, required_roles: Iterable[str]) -> bool:
        if not self.roles:
            return False
        req_set = {r.strip().lower() for r in required_roles if r.strip()}
        if not req_set:
            return False
        actor_levels = [ROLE_HIERARCHY.get(r.lower(), 0) for r in self.roles]
        max_actor_level = max(actor_levels, default=0)
        min_required_level = min((ROLE_HIERARCHY.get(r, 999) for r in req_set), default=999)
        if any(r.lower() in req_set for r in self.roles):
            return True
        return max_actor_level >= min_required_level


def _fail(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={'error': code, 'message': message},
        headers=dict(NO_STORE_HEADERS),
    )


def _parse_roles(roles_json: str | None) -> tuple[str, ...]:
    if not roles_json:
        return ()
    try:
        parsed = json.loads(roles_json)
    except Exception:
        return ()
    if not isinstance(parsed, list):
        return ()
    return tuple(str(r).strip().lower() for r in parsed if isinstance(r, str) and r.strip())


def resolve_authenticated_principal(  # noqa: C901
    *,
    db: Session,
    authorization: str | None = None,
    x_api_key: str | None = None,
    session_cookie: str | None = None,
    claimed_tenant_id: str | None = None,
    required_roles: Sequence[str] = ('member',),
    signing_secret: bytes | None = None,
) -> AuthenticatedPrincipal:
    """Resolve and verify principal strictly from real DB records and signed tokens."""
    bearer_token: str | None = None
    if authorization:
        parts = authorization.strip().split(' ', 1)
        if len(parts) == 2 and parts[0].lower() == 'bearer' and parts[1].strip():
            bearer_token = parts[1].strip()

    api_key_candidate: str | None = None
    if x_api_key and x_api_key.strip():
        api_key_candidate = x_api_key.strip()
    elif bearer_token and bearer_token.startswith('sk-'):
        api_key_candidate = bearer_token

    principal: AuthenticatedPrincipal | None = None

    if api_key_candidate is not None:
        lookup = hash_api_key(api_key_candidate)
        row = db.execute(
            select(BlengpniProdApiKey).where(
                BlengpniProdApiKey.lookup_hash == lookup,
                BlengpniProdApiKey.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None or bool(row.revoked):
            raise _fail(
                status.HTTP_401_UNAUTHORIZED,
                'UNAUTHENTICATED',
                'Invalid or revoked API key',
            )
        if row.expires_at is not None:
            exp_dt = row.expires_at
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=dt.UTC)
            if exp_dt <= dt.datetime.now(dt.UTC):
                raise _fail(
                    status.HTTP_401_UNAUTHORIZED,
                    'UNAUTHENTICATED',
                    'API key has expired',
                )
        roles = _parse_roles(str(row.roles_json) if row.roles_json is not None else None)
        principal = AuthenticatedPrincipal(
            actor_id=str(row.actor_id),
            tenant_id=str(row.tenant_id),
            roles=roles,
            auth_method='api_key',
        )
    else:
        token_candidate = bearer_token or (session_cookie.strip() if session_cookie else None)
        if not token_candidate:
            raise _fail(
                status.HTTP_401_UNAUTHORIZED,
                'UNAUTHENTICATED',
                'Missing verifiable credentials',
            )
        try:
            claims = verify_signed_session_token(token_candidate, secret=signing_secret)
        except Exception:
            raise _fail(
                status.HTTP_401_UNAUTHORIZED,
                'UNAUTHENTICATED',
                'Invalid or expired session token',
            )
        actor_id = str(claims['sub'])
        tenant_id = str(claims['tid'])
        membership = db.execute(
            select(BlengpniProdMembership).where(
                BlengpniProdMembership.tenant_id == tenant_id,
                BlengpniProdMembership.actor_id == actor_id,
                BlengpniProdMembership.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if membership is None or not bool(membership.active):
            raise _fail(
                status.HTTP_401_UNAUTHORIZED,
                'UNAUTHENTICATED',
                'No active tenant membership for actor',
            )
        roles = _parse_roles(str(membership.roles_json) if membership.roles_json is not None else None)
        principal = AuthenticatedPrincipal(
            actor_id=actor_id,
            tenant_id=tenant_id,
            roles=roles,
            auth_method='session_token',
        )

    if claimed_tenant_id and claimed_tenant_id.strip() != principal.tenant_id:
        raise _fail(
            status.HTTP_403_FORBIDDEN,
            'TENANT_HEADER_MISMATCH',
            'Requested tenant does not match authenticated principal tenant',
        )

    if not principal.has_any_role(required_roles):
        raise _fail(
            status.HTTP_403_FORBIDDEN,
            'FORBIDDEN_ROLE',
            'Insufficient role for requested operation',
        )

    return principal


def authenticate_fastapi_request(
    request: Request,
    db: Session,
    *,
    required_roles: Sequence[str] = ('member',),
    target_tenant_id: str | None = None,
    signing_secret: bytes | None = None,
) -> AuthenticatedPrincipal:
    """FastAPI helper enforcing centralized auth, tenant match, and RBAC."""
    auth_header = request.headers.get('authorization')
    api_key_header = request.headers.get('x-api-key')
    cookie_token = request.cookies.get('token')
    claimed_tenant = target_tenant_id or request.headers.get('x-tenant-id')
    return resolve_authenticated_principal(
        db=db,
        authorization=auth_header,
        x_api_key=api_key_header,
        session_cookie=cookie_token,
        claimed_tenant_id=claimed_tenant,
        required_roles=required_roles,
        signing_secret=signing_secret,
    )
