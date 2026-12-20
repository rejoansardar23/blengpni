# Engineering Audit & Incident Root-Cause Catalog

| ID | Category | Root Cause Found During Phase 0 Audit | Permanent Prevention Control |
| :--- | :--- | :--- | :--- |
| INC-001 | Auth Spoofing | Legacy prototype routers trusted raw `X-Tenant-Id`, `X-Actor-Roles`, and `X-Zed-Token` headers without DB credential verification. | Centralized `backend/open_webui/utils/blengpni_auth_guard.py` + `verify-pr-evidence.mjs` diff ban on raw identity/role header reads. |
| INC-002 | Volatile Persistence | Prototype domain services stored runtime state in in-memory Python dicts instead of real ORM repositories. | Layer 1 rule requiring live SQLAlchemy repositories + chained Alembic migrations (`d0e1f2a00001+`) for every feature. |
| INC-003 | Hardcoded Secrets | Fallback signing secrets hardcoded inside service modules instead of validated environment secrets. | `get_validated_signing_secret()` failing closed when `BLENGPNI_SIGNING_SECRET`/`WEBUI_SECRET_KEY` is missing or `< 16` chars. |
| INC-004 | Missing Mounted UI | Prior batches shipped backend-only Python endpoints without mounted interactive SvelteKit CRUD pages. | Layer 4 rule requiring interactive CRUD UI mounted in `src/routes/(app)/blengpni-prod/+page.svelte` wired via authenticated `fetch()`. |
| INC-005 | Unpinned CI Actions | Existing `.github/workflows/backend.yaml` pinned Actions by mutable tags (`@v5.1.0`, `@v6.3.0`) without `harden-runner`. | `.github/workflows/blengpni-verification-gate.yml` pins every Action by immutable commit SHA + `step-security/harden-runner`. |
| INC-006 | Incomplete Roadmap Scope | Earlier automation tracked only Issue #1 (40 features) and missed Issue #2 (Features 41–80). | Live GitHub public API pagination across all pages of Issues & PRs, tracking all 80 features in `blengpni_prod_queue.md`. |
