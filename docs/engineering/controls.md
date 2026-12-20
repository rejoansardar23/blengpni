# In-Repo Controls & Host-Side Governance Inventory

## In-Repo Automated Controls
- `.github/workflows/blengpni-verification-gate.yml`: Two-job fail-closed CI gate (`Blengpni Policy` -> `Blengpni Verification Gate`).
- `scripts/ci/verify-pr-evidence.mjs` + `scripts/ci/verify-pr-evidence.test.mjs`: Fail-closed validator for PR templates, diffs, and JSON test reports.
- `scripts/ci/run_pytest_json.py`: Deterministic pytest JSON report generator.
- `backend/open_webui/utils/blengpni_auth_guard.py`: Centralized fail-closed server-side auth, tenant isolation, and RBAC guard.
- `CODEOWNERS`: Requires maintainer approval on workflows, CI scripts, governance docs, and auth guard.

## Host-Side Activation Commands (Run Locally with Authenticated `gh` CLI)
```bash
bash ci/protect-main.sh rejoansardar23/blengpni
bash ci/install-standing-guide.sh rejoansardar23/blengpni
```
