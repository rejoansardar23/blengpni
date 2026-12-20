# Contributing to Blengpni (`rejoansardar23/blengpni`)

Please read `AGENTS.md` and `docs/engineering/verification.md` before opening a pull request.

## Local Verification Baseline
```bash
ruff format --check <touched_python_paths>
ruff check --select=F --ignore=F401,F403,F405,F541,F811,F841 <touched_python_paths>
ty check <touched_python_paths>
node --test scripts/ci/verify-pr-evidence.test.mjs
PYTHONPATH=.:backend python3 scripts/ci/run_pytest_json.py --report /tmp/pytest-report.json test/ci/test_blengpni_auth_guard.py
node scripts/ci/verify-pr-evidence.mjs --test-report /tmp/pytest-report.json
```

Keep incomplete PRs in **Draft** until all 8 PR template checklist items are checked and verified.
