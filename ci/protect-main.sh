#!/usr/bin/env bash
set -euo pipefail
REPO="${1:-rejoansardar23/blengpni}"
echo "Applying GitHub Ruleset from ci/main-rules.json to ${REPO}..."
gh api --method POST "repos/${REPO}/rulesets" --input ci/main-rules.json
echo "Done."
