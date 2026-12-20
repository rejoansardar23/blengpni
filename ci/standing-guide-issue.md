# Standing Engineering Guide & CI Gate Governance

All pull requests targeting `main` MUST pass the required **Blengpni Verification Gate** status check and satisfy the 4-layer production standard documented in `AGENTS.md` and `docs/engineering/verification.md`.

- Always reference `Part of #1` or `Part of #2` (never `Closes` / `Fixes` on master tracker issues).
- Keep incomplete PRs in Draft.
- Never trust raw `X-Tenant-Id`, `X-Actor-Id`, `X-Actor-Roles`, or `X-Actor-Permissions` headers.
