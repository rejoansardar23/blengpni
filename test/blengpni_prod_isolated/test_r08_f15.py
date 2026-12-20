"""Isolated single-feature E2E regression tests for R08-F15."""

from __future__ import annotations

import sys
import types
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / 'backend'
for _path in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

if 'open_webui' not in sys.modules:
    _pkg = types.ModuleType('open_webui')
    _pkg.__path__ = [str(_BACKEND_DIR / 'open_webui')]
    sys.modules['open_webui'] = _pkg

from open_webui.models.blengpni_prod.batch3_models import (  # noqa: E402, F401
    BATCH3_MODEL_MAP,
)
from open_webui.models.blengpni_prod_auth import (  # noqa: E402
    BlengpniProdApiKey,
    BlengpniProdBase,
    BlengpniProdMembership,
    BlengpniProdUsageLedger,
)
from open_webui.routers import blengpni_prod_f15  # noqa: E402
from open_webui.utils.blengpni_auth_guard import (  # noqa: E402
    hash_api_key,
    mint_signed_session_token,
)
from open_webui.utils.blengpni_db_session import get_blengpni_db  # noqa: E402

SIGNING_SECRET = 'test-isolated-signing-secret-32bytes!'
FEATURE_ID = 'R08-F15'
PRIMARY_ROUTE = '/api/v2/blengpni/ci-suite'
ALIAS_ROUTE = '/api/v2/blengpni/automated-contract-load-regression-ci-suite'
CREATE_PAYLOAD: dict[str, Any] = {
    'pipeline_id': 'ci-nightly-1',
    'runtime_minutes': 4.2,
    'checks': [
        {
            'contract_id': 'OWN-19',
            'baseline_schema_hash': 'abcd1234',
            'candidate_schema_hash': 'abcd1234',
            'p95_latency_ms': 40.0,
            'p95_budget_ms': 100.0,
            'idor_fuzz_cases': 25,
            'idor_failures': 0,
        }
    ],
}
CONFLICT_PAYLOAD: dict[str, Any] = {
    'pipeline_id': 'ci-nightly-1-conflict',
    'runtime_minutes': 4.2,
    'checks': [
        {
            'contract_id': 'OWN-19',
            'baseline_schema_hash': 'abcd1234',
            'candidate_schema_hash': 'abcd1234',
            'p95_latency_ms': 40.0,
            'p95_budget_ms': 100.0,
            'idor_fuzz_cases': 25,
            'idor_failures': 0,
        }
    ],
}
UPDATE_PAYLOAD: dict[str, Any] = {
    'expected_version': 1,
    'runtime_minutes': 3.8,
    'checks': [
        {
            'contract_id': 'OWN-19',
            'baseline_schema_hash': 'abcd1234',
            'candidate_schema_hash': 'abcd1234',
            'p95_latency_ms': 35.0,
            'p95_budget_ms': 100.0,
            'idor_fuzz_cases': 30,
            'idor_failures': 0,
        }
    ],
}


@pytest.fixture()
def isolated_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session], dict[str, str]]]:
    monkeypatch.setenv('BLENGPNI_SIGNING_SECRET', SIGNING_SECRET)
    engine = create_engine(
        'sqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
        future=True,
    )
    BlengpniProdBase.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    t_a_key = f'blg_iso_a_{uuid.uuid4().hex}'
    t_b_key = f'blg_iso_b_{uuid.uuid4().hex}'
    with session_local() as db:
        db.add_all(
            [
                BlengpniProdMembership(
                    id=str(uuid.uuid4()),
                    tenant_id='tenant-alpha',
                    actor_id='admin-alpha',
                    roles_json='["admin"]',
                    active=True,
                ),
                BlengpniProdMembership(
                    id=str(uuid.uuid4()),
                    tenant_id='tenant-beta',
                    actor_id='admin-beta',
                    roles_json='["admin"]',
                    active=True,
                ),
                BlengpniProdApiKey(
                    id=str(uuid.uuid4()),
                    tenant_id='tenant-alpha',
                    actor_id='admin-alpha',
                    lookup_hash=hash_api_key(t_a_key),
                    roles_json='["admin"]',
                    revoked=False,
                ),
                BlengpniProdApiKey(
                    id=str(uuid.uuid4()),
                    tenant_id='tenant-beta',
                    actor_id='admin-beta',
                    lookup_hash=hash_api_key(t_b_key),
                    roles_json='["admin"]',
                    revoked=False,
                ),
            ]
        )
        db.commit()

    app = FastAPI()
    app.include_router(blengpni_prod_f15.router)
    app.include_router(blengpni_prod_f15.alias_router)

    def _override_db() -> Iterator[Session]:
        with session_local() as db:
            yield db

    app.dependency_overrides[get_blengpni_db] = _override_db
    creds = {
        'tenant_a_key': t_a_key,
        'tenant_b_key': t_b_key,
        'tenant_a_jwt': mint_signed_session_token(
            tenant_id='tenant-alpha',
            actor_id='admin-alpha',
            secret=SIGNING_SECRET.encode(),
        ),
    }
    with TestClient(app) as client:
        yield client, session_local, creds
    engine.dispose()


def test_fail_closed_auth_and_strict_schema(
    isolated_env: tuple[TestClient, sessionmaker[Session], dict[str, str]],
) -> None:
    client, _, creds = isolated_env
    # Missing auth -> 401
    r_unauth = client.post(PRIMARY_ROUTE, json=CREATE_PAYLOAD)
    assert r_unauth.status_code == 401
    # Spoofed headers without valid key/JWT -> 401
    r_spoof = client.post(
        PRIMARY_ROUTE,
        json=CREATE_PAYLOAD,
        headers={'x-tenant-id': 'tenant-alpha', 'x-actor-id': 'admin-alpha'},
    )
    assert r_spoof.status_code == 401
    # Extra unknown field rejected by Pydantic extra='forbid' -> 422
    bad_payload = dict(CREATE_PAYLOAD)
    bad_payload['__unexpected_extra_field__'] = 'reject-me'
    r_bad = client.post(
        PRIMARY_ROUTE,
        json=bad_payload,
        headers={'X-API-Key': creds['tenant_a_key']},
    )
    assert r_bad.status_code == 422


def test_isolated_crud_idempotency_optimistic_lock_sse_and_tenant_isolation(
    isolated_env: tuple[TestClient, sessionmaker[Session], dict[str, str]],
) -> None:
    client, session_local, creds = isolated_env
    hdr_a = {'X-API-Key': creds['tenant_a_key'], 'Idempotency-Key': f'iso-idem-{uuid.uuid4().hex}'}
    hdr_b = {'X-API-Key': creds['tenant_b_key']}

    # 1. Create -> 201
    r_create = client.post(PRIMARY_ROUTE, json=CREATE_PAYLOAD, headers=hdr_a)
    assert r_create.status_code == 201, r_create.text
    assert r_create.headers.get('cache-control') == 'no-store'
    body = r_create.json()
    rec_id = body['record']['id']
    assert body['record']['version'] == 1

    # 2. Idempotent replay -> 200 same record ID
    r_replay = client.post(PRIMARY_ROUTE, json=CREATE_PAYLOAD, headers=hdr_a)
    assert r_replay.status_code == 200
    assert r_replay.json()['record']['id'] == rec_id

    # 3. Idempotency conflict -> 409
    r_conflict = client.post(PRIMARY_ROUTE, json=CONFLICT_PAYLOAD, headers=hdr_a)
    assert r_conflict.status_code == 409

    # 4. Cross-tenant isolation -> 404
    r_cross = client.get(f'{PRIMARY_ROUTE}/{rec_id}', headers=hdr_b)
    assert r_cross.status_code == 404

    # 5. Alias route + JWT Bearer auth + cryptographic checksum verify -> 200
    r_alias = client.get(
        f'{ALIAS_ROUTE}/{rec_id}',
        headers={'Authorization': f'Bearer {creds["tenant_a_jwt"]}'},
    )
    assert r_alias.status_code == 200
    assert r_alias.json()['record']['id'] == rec_id
    r_verify = client.get(
        f'{ALIAS_ROUTE}/{rec_id}/verify',
        headers={'Authorization': f'Bearer {creds["tenant_a_jwt"]}'},
    )
    assert r_verify.status_code == 200
    assert r_verify.json()['valid'] is True

    # 6. Optimistic lock PUT update -> 200 then stale version -> 409
    upd = dict(UPDATE_PAYLOAD)
    upd['expected_version'] = 1
    r_upd = client.put(f'{PRIMARY_ROUTE}/{rec_id}', json=upd, headers={'X-API-Key': creds['tenant_a_key']})
    assert r_upd.status_code == 200, r_upd.text
    assert r_upd.json()['record']['version'] == 2
    r_stale = client.put(f'{PRIMARY_ROUTE}/{rec_id}', json=upd, headers={'X-API-Key': creds['tenant_a_key']})
    assert r_stale.status_code == 409

    # 7. SSE CloudEvents stream -> 200 text/event-stream
    r_sse = client.get(f'{PRIMARY_ROUTE}/{rec_id}/stream', headers={'X-API-Key': creds['tenant_a_key']})
    assert r_sse.status_code == 200
    assert 'text/event-stream' in r_sse.headers.get('content-type', '')

    # 8. Soft-delete -> 200 and usage ledger remains immutable
    with session_local() as db:
        before_ledger = len(db.execute(select(BlengpniProdUsageLedger)).scalars().all())
    r_del = client.delete(f'{PRIMARY_ROUTE}/{rec_id}', headers={'X-API-Key': creds['tenant_a_key']})
    assert r_del.status_code == 200
    r_after = client.get(f'{PRIMARY_ROUTE}/{rec_id}', headers={'X-API-Key': creds['tenant_a_key']})
    assert r_after.status_code == 404
    with session_local() as db:
        after_ledger = len(db.execute(select(BlengpniProdUsageLedger)).scalars().all())
    assert after_ledger >= before_ledger >= 1
