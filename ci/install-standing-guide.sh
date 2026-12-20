#!/usr/bin/env bash
set -euo pipefail
REPO="${1:-rejoansardar23/blengpni}"
gh issue create --repo "${REPO}" --title "Standing Engineering Guide & Verification Gate" --body-file ci/standing-guide-issue.md
