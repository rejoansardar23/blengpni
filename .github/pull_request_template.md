## Summary
Describe the exact scope of changes.

Part of #1 (<FEATURE_IDs>)

## Acceptance Evidence
| Requirement | Implementation File(s) | Verification Proof |
| :--- | :--- | :--- |
| Layer 1: DB Schema, Migration & Live SQLAlchemy Repo | | |
| Layer 2: Domain Logic, Real Crypto & Concurrency | | |
| Layer 3: Centralized Fail-Closed Auth & Dedicated Routes | | |
| Layer 4: Mounted Interactive SvelteKit UI & Regression Tests | | |

## Negative-Case / Before-Fix Proof
- Document exact 400/422, 401, 403, 404, 409, and 429 negative test cases proving fail-closed behavior.

## Verification Commands & Results
- `ruff format --check`:
- `ruff check --select=F`:
- `ty check`:
- `node --test scripts/ci/verify-pr-evidence.test.mjs`:
- `python3 scripts/ci/run_pytest_json.py --report /tmp/pytest-report.json ...`:
- `node scripts/ci/verify-pr-evidence.mjs --test-report /tmp/pytest-report.json`:

## Checklist
- [ ] Normalized SQLAlchemy models & Alembic migration verified (upgrade + downgrade)
- [ ] Zero volatile in-memory Map/dict runtime adapters in production routes
- [ ] Centralized fail-closed `blengpni_auth_guard` wired (no spoofable headers, no hardcoded secrets)
- [ ] Dedicated Pydantic-v2 (`extra='forbid'`) REST routes + exact roadmap slug aliases
- [ ] Interactive SvelteKit UI mounted in `src/routes/(app)/` with authenticated `fetch()`
- [ ] Positive and negative tests 100% passing (0 failed, 0 skipped)
- [ ] `ruff format --check`, `ruff check`, `ty check`, and `verify-pr-evidence.mjs` PASSED
- [ ] References `Part of #1` or `Part of #2` (never `Closes #1` / `Fixes #1` / `Closes #2` / `Fixes #2`)
