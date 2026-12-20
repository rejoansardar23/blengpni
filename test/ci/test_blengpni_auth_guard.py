"""Positive and negative regression tests for centralized Blengpni auth guard."""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
import types
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / 'backend'
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

if 'open_webui' not in sys.modules:
    _pkg = types.ModuleType('open_webui')
    _pkg.__path__ = [str(_BACKEND_DIR / 'open_webui')]
    sys.modules['open_webui'] = _pkg

from open_webui.models.blengpni_prod_auth import (  # noqa: E402
    BlengpniProdApiKey,
    BlengpniProdBase,
    BlengpniProdMembership,
)
from open_webui.utils.blengpni_auth_guard import (  # noqa: E402
    NO_STORE_HEADERS,
    authenticate_fastapi_request,
    get_validated_signing_secret,
    hash_api_key,
    mint_signed_session_token,
)

TEST_SECRET = b'test-blengpni-signing-secret-32-bytes!'


@pytest.fixture()
def db_session() -> Iterator[Session]:
    engine = create_engine(
        'sqlite:///:memory:',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )
    BlengpniProdBase.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def app_client(db_session: Session):
    app = FastAPI()

    def _get_db():
        yield db_session

    @app.get('/protected/read')
    def read_item(request=Depends(lambda r=None: r)):  # pragma: no cover
        return {'ok': True}

    @app.post('/protected/write')
    def write_item(request: Request, db: Session = Depends(_get_db)):
        principal = authenticate_fastapi_request(
            request,
            db,
            required_roles=('member',),
            signing_secret=TEST_SECRET,
        )
        return JSONResponse(
            {'actor_id': principal.actor_id, 'tenant_id': principal.tenant_id},
            headers=NO_STORE_HEADERS,
        )

    @app.post('/protected/admin')
    def admin_item(request: Request, db: Session = Depends(_get_db)):
        principal = authenticate_fastapi_request(
            request,
            db,
            required_roles=('admin',),
            signing_secret=TEST_SECRET,
        )
        return JSONResponse(
            {'actor_id': principal.actor_id, 'roles': list(principal.roles)},
            headers=NO_STORE_HEADERS,
        )

    return TestClient(app)


def test_missing_or_spoofed_only_headers_fail_closed_401(app_client: TestClient):
    resp = app_client.post(
        '/protected/write',
        headers={
            'X-Tenant-Id': 'tenant-spoof',
            'X-Actor-Id': 'actor-spoof',
            'X-Actor-Roles': 'admin,owner',
            'X-Actor-Permissions': '*',
        },
    )
    assert resp.status_code == 401
    assert resp.json()['detail']['error'] == 'UNAUTHENTICATED'
    assert resp.headers.get('cache-control') == 'no-store'


def test_valid_sha256_api_key_authenticates_and_enforces_tenant_match(db_session: Session, app_client: TestClient):
    raw_key = 'sk-blengpni-live-test-key-001'
    db_session.add(
        BlengpniProdApiKey(
            id='key-1',
            tenant_id='tenant-alpha',
            actor_id='user-alice',
            lookup_hash=hash_api_key(raw_key),
            roles_json='["member"]',
            revoked=False,
        )
    )
    db_session.commit()

    ok = app_client.post('/protected/write', headers={'X-Api-Key': raw_key})
    assert ok.status_code == 200
    assert ok.json() == {'actor_id': 'user-alice', 'tenant_id': 'tenant-alpha'}
    assert ok.headers.get('cache-control') == 'no-store'

    # Cross-tenant header mismatch MUST fail closed with 403
    mismatch = app_client.post(
        '/protected/write',
        headers={'X-Api-Key': raw_key, 'X-Tenant-Id': 'tenant-beta'},
    )
    assert mismatch.status_code == 403
    assert mismatch.json()['detail']['error'] == 'TENANT_HEADER_MISMATCH'
    assert mismatch.headers.get('cache-control') == 'no-store'


def test_revoked_and_expired_api_keys_rejected_401(db_session: Session, app_client: TestClient):
    revoked_key = 'sk-blengpni-revoked-002'
    expired_key = 'sk-blengpni-expired-003'
    db_session.add_all(
        [
            BlengpniProdApiKey(
                id='key-rev',
                tenant_id='tenant-alpha',
                actor_id='user-bob',
                lookup_hash=hash_api_key(revoked_key),
                roles_json='["admin"]',
                revoked=True,
            ),
            BlengpniProdApiKey(
                id='key-exp',
                tenant_id='tenant-alpha',
                actor_id='user-carol',
                lookup_hash=hash_api_key(expired_key),
                roles_json='["admin"]',
                revoked=False,
                expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=5),
            ),
        ]
    )
    db_session.commit()

    assert app_client.post('/protected/write', headers={'X-Api-Key': revoked_key}).status_code == 401
    assert app_client.post('/protected/write', headers={'X-Api-Key': expired_key}).status_code == 401


def test_signed_session_token_membership_and_rbac_enforcement(db_session: Session, app_client: TestClient):
    db_session.add_all(
        [
            BlengpniProdMembership(
                id='mem-viewer',
                tenant_id='tenant-alpha',
                actor_id='user-viewer',
                roles_json='["viewer"]',
                active=True,
            ),
            BlengpniProdMembership(
                id='mem-empty',
                tenant_id='tenant-alpha',
                actor_id='user-empty',
                roles_json='[]',
                active=True,
            ),
            BlengpniProdMembership(
                id='mem-admin',
                tenant_id='tenant-alpha',
                actor_id='user-admin',
                roles_json='["admin"]',
                active=True,
            ),
        ]
    )
    db_session.commit()

    viewer_tok = mint_signed_session_token(actor_id='user-viewer', tenant_id='tenant-alpha', secret=TEST_SECRET)
    empty_tok = mint_signed_session_token(actor_id='user-empty', tenant_id='tenant-alpha', secret=TEST_SECRET)
    admin_tok = mint_signed_session_token(actor_id='user-admin', tenant_id='tenant-alpha', secret=TEST_SECRET)

    # Viewer cannot write (member required) -> 403 FORBIDDEN_ROLE
    r_viewer = app_client.post('/protected/write', headers={'Authorization': f'Bearer {viewer_tok}'})
    assert r_viewer.status_code == 403
    assert r_viewer.json()['detail']['error'] == 'FORBIDDEN_ROLE'

    # Empty roles MUST fail closed (no RBAC bypass) -> 403 FORBIDDEN_ROLE
    r_empty = app_client.post('/protected/write', headers={'Authorization': f'Bearer {empty_tok}'})
    assert r_empty.status_code == 403
    assert r_empty.json()['detail']['error'] == 'FORBIDDEN_ROLE'

    # Admin succeeds on both write and admin endpoints
    r_admin = app_client.post('/protected/admin', headers={'Authorization': f'Bearer {admin_tok}'})
    assert r_admin.status_code == 200
    assert r_admin.json()['actor_id'] == 'user-admin'

    # Tampered token rejected -> 401
    bad_tok = admin_tok[:-4] + 'AAAA'
    assert app_client.post('/protected/admin', headers={'Authorization': f'Bearer {bad_tok}'}).status_code == 401


def test_validated_env_secret_rejects_missing_or_weak(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv('BLENGPNI_SIGNING_SECRET', raising=False)
    monkeypatch.delenv('WEBUI_SECRET_KEY', raising=False)
    with pytest.raises(RuntimeError):
        get_validated_signing_secret()

    monkeypatch.setenv('BLENGPNI_SIGNING_SECRET', 'short')
    with pytest.raises(RuntimeError):
        get_validated_signing_secret()

    monkeypatch.setenv('BLENGPNI_SIGNING_SECRET', 'a-strong-secret-at-least-16-chars')
    assert get_validated_signing_secret() == b'a-strong-secret-at-least-16-chars'


def test_alembic_auth_migration_upgrade_and_downgrade():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    mig_path = _REPO_ROOT / 'backend/open_webui/migrations/versions/d0e1f2a00001_add_blengpni_prod_auth_and_ledger.py'
    spec = importlib.util.spec_from_file_location('mig_d0e1f2a00001', mig_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    engine = create_engine('sqlite:///:memory:')
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            mod.upgrade()
        tables = set(inspect(conn).get_table_names())
        assert {
            'blengpni_prod_api_keys',
            'blengpni_prod_memberships',
            'blengpni_prod_usage_ledger',
        }.issubset(tables)

        with Operations.context(ctx):
            mod.downgrade()
        tables_after = set(inspect(conn).get_table_names())
        assert 'blengpni_prod_api_keys' not in tables_after
        assert 'blengpni_prod_usage_ledger' not in tables_after
