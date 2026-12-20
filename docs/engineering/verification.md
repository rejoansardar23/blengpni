# Verification & 4-Layer Production Completion Standard

## Local & CI Baseline Commands
1. **Format:** `ruff format --check`
2. **Lint:** `ruff check --select=F --ignore=F401,F403,F405,F541,F811,F841 --output-format=github`
3. **Typecheck:** `ty check` (0 errors)
4. **Policy Validator Tests:** `node --test scripts/ci/verify-pr-evidence.test.mjs`
5. **Pytest JSON Suite:** `PYTHONPATH=.:backend python3 scripts/ci/run_pytest_json.py --report /tmp/pytest-report.json ...`
6. **Fail-Closed Evidence Gate:** `node scripts/ci/verify-pr-evidence.mjs --diff <diff> --test-report /tmp/pytest-report.json`

## 4-Layer Completion Checklist
- **Layer 1 (Persistence):** Normalized SQLAlchemy 2.0 models with tenant-scoped composite indexes, optimistic `version`, soft-delete `deleted_at`, chained Alembic migration, and live SQLAlchemy repositories.
- **Layer 2 (Domain & Crypto):** Real SHA-256 / HMAC-SHA256 / AES-256-GCM / Ed25519 cryptography, idempotency deduplication, optimistic locking (`409`), immutable usage ledger (`DELETE` never refunds), cascading deletes, server-measured latency, per-tenant circuit breakers & rate limiters (`429`), CloudEvents 1.0, and SSE.
- **Layer 3 (Auth & Routes):** Centralized `blengpni_auth_guard` (DB API key SHA-256 lookup + signed HMAC session token + DB membership + validated env secret), dedicated Pydantic-v2 (`extra='forbid'`) route + roadmap slug alias, `Cache-Control: no-store`.
- **Layer 4 (Mounted UI & Regression Tests):** Interactive SvelteKit CRUD page mounted in `src/routes/(app)/blengpni-prod/+page.svelte` with authenticated `fetch()`, plus 100% passing positive and negative tests.
