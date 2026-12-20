import assert from 'node:assert/strict';
import test from 'node:test';

import { validateDiff, validatePrBody, validateTestReport } from './verify-pr-evidence.mjs';

const VALID_PR_BODY = `
## Summary
Implements Batch 1 (R08-F01..R08-F05) at 100% 4-layer production depth.

Part of #1 (R08-F01, R08-F02, R08-F03, R08-F04, R08-F05)

## Acceptance Evidence
| Requirement | Proof |
| :--- | :--- |
| Real DB Persistence | SQLAlchemy 2.0 + Alembic |

## Negative-Case / Before-Fix Proof
Verified 401 on spoofed headers and 403 on cross-tenant access.

## Verification Commands & Results
- ruff format --check: PASSED
- pytest JSON report: 100% passed

## Checklist
- [x] Normalized DB models & Alembic migration verified
- [x] Zero in-memory runtime adapters in production routes
- [x] Centralized fail-closed auth guard wired
- [x] Dedicated Pydantic-v2 routes + roadmap slug aliases
- [x] Mounted interactive SvelteKit UI page
- [x] Positive and negative tests 100% passing (0 skipped)
- [x] Ruff format/check and ty check 0 errors
- [x] Uses "Part of #<tracker>" (no auto-close keyword)
`;

test('validatePrBody passes on complete valid PR body', () => {
  assert.deepEqual(validatePrBody(VALID_PR_BODY), []);
});

test('validatePrBody fails closed on Closes #1 and unchecked checklist items', () => {
  const bad = VALID_PR_BODY.replace('Part of #1', 'Closes #1').replace('- [x] Normalized', '- [ ] Normalized');
  const errs = validatePrBody(bad);
  assert.ok(errs.some((e) => e.includes('Forbidden auto-close')));
  assert.ok(errs.some((e) => e.includes('unchecked items')));
});

test('validateDiff rejects spoofable headers, fnv1a, test skips, and continue-on-error', () => {
  const badDiff = [
    '+++ b/backend/open_webui/routers/demo.py',
    "+roles = request.headers.get('x-actor-roles')",
    '+digest = fnv1a(payload)',
    '+++ b/.github/workflows/ci.yml',
    '+    continue-on-error: true',
    '+++ b/test/test_demo.py',
    '+@pytest.mark.skip(reason="flaky")',
  ].join('\n');
  const errs = validateDiff(badDiff);
  assert.ok(errs.some((e) => e.includes('spoofable identity/role header')));
  assert.ok(errs.some((e) => e.includes('non-cryptographic hash')));
  assert.ok(errs.some((e) => e.includes('continue-on-error')));
  assert.ok(errs.some((e) => e.includes('test skip/only')));
});

test('validateDiff passes on clean diff', () => {
  const cleanDiff = [
    '+++ b/backend/open_webui/routers/blengpni_prod_f01.py',
    '+principal = authenticate_fastapi_request(request, db, required_roles=("member",))',
    '+digest = hashlib.sha256(payload).hexdigest()',
  ].join('\n');
  assert.deepEqual(validateDiff(cleanDiff), []);
});

test('validateTestReport passes on 100% green report and rejects empty/failing/skipped', () => {
  assert.deepEqual(
    validateTestReport({
      success: true,
      numTotalTests: 12,
      numPassedTests: 12,
      numFailedTests: 0,
      numPendingTests: 0,
    }),
    [],
  );

  assert.ok(validateTestReport({ success: true, numTotalTests: 0, numPassedTests: 0, numFailedTests: 0, numPendingTests: 0 }).length > 0);
  assert.ok(validateTestReport({ success: false, numTotalTests: 5, numPassedTests: 4, numFailedTests: 1, numPendingTests: 0 }).length > 0);
  assert.ok(validateTestReport({ success: true, numTotalTests: 5, numPassedTests: 4, numFailedTests: 0, numPendingTests: 1 }).length > 0);
});
