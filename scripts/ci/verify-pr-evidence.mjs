#!/usr/bin/env node
/**
 * Fail-closed PR Evidence, Diff & Test Report Validator for rejoansardar23/blengpni.
 * Usage:
 *   node scripts/ci/verify-pr-evidence.mjs [--pr-body <file>] [--diff <file>] [--test-report <file>]
 */

import fs from 'node:fs';
import process from 'node:process';

function parseArgs(argv) {
  const args = { prBody: null, diff: null, testReport: null };
  for (let i = 2; i < argv.length; i += 1) {
    const flag = argv[i];
    const val = argv[i + 1];
    if (flag === '--pr-body' && val) {
      args.prBody = val;
      i += 1;
    } else if (flag === '--diff' && val) {
      args.diff = val;
      i += 1;
    } else if (flag === '--test-report' && val) {
      args.testReport = val;
      i += 1;
    }
  }
  return args;
}

export function validatePrBody(bodyText) {
  const errors = [];
  const requiredSections = [
    /##\s+Summary/i,
    /##\s+Acceptance Evidence/i,
    /##\s+Negative-Case\s*\/\s*Before-Fix Proof/i,
    /##\s+Verification Commands\s*&\s*Results/i,
    /##\s+Checklist/i,
  ];
  for (const rx of requiredSections) {
    if (!rx.test(bodyText)) {
      errors.push(`Missing required PR template section matching ${rx}`);
    }
  }

  // Reject auto-closing master tracker issues (#1 or #2)
  if (/\b(closes|fixes|resolves)\s+#(1|2)\b/i.test(bodyText)) {
    errors.push('Forbidden auto-close keyword (Closes/Fixes/Resolves) on master tracker #1 or #2; use "Part of #1" or "Part of #2"');
  }

  // Require explicit Part of #<tracker> reference
  if (!/\bPart of #(1|2)\b/i.test(bodyText)) {
    errors.push('Missing required "Part of #1" or "Part of #2" tracker reference');
  }

  // Reject unchecked checklist items
  if (/^\s*-\s*\[\s*\]\s+/m.test(bodyText)) {
    errors.push('PR checklist contains unchecked items (- [ ]); complete all items or keep PR in Draft');
  }

  // Require at least 8 checked checklist items
  const checkedCount = (bodyText.match(/^\s*-\s*\[[xX]\]\s+/gm) || []).length;
  if (checkedCount < 8) {
    errors.push(`PR checklist requires at least 8 checked items (found ${checkedCount})`);
  }

  return errors;
}

export function validateDiff(diffText) {
  const errors = [];
  const lines = diffText.split(/\r?\n/);
  let currentFile = '';

  for (const line of lines) {
    if (line.startsWith('+++ b/')) {
      currentFile = line.slice(6).trim();
      continue;
    }
    if (!line.startsWith('+') || line.startsWith('+++')) {
      continue;
    }
    const added = line.slice(1);
    const isValidatorOrDoc =
      currentFile.startsWith('scripts/ci/verify-pr-evidence') ||
      currentFile.startsWith('docs/') ||
      currentFile.startsWith('ci/') ||
      currentFile.endsWith('.md');

    if (isValidatorOrDoc) {
      continue;
    }

    // Hidden test bypasses
    if (/\b(it|test|describe)\.(skip|only)\s*\(/.test(added) || /@pytest\.mark\.skip\b/.test(added)) {
      errors.push(`Forbidden test skip/only in ${currentFile}: ${added.trim()}`);
    }

    // continue-on-error: true in required workflows
    if (currentFile.startsWith('.github/workflows/') && /continue-on-error:\s*true/i.test(added)) {
      errors.push(`Forbidden continue-on-error: true in workflow ${currentFile}`);
    }

    // Unresolved TODO/FIXME in added source lines
    if (/\b(TODO|FIXME)\b/.test(added) && !currentFile.startsWith('test/')) {
      errors.push(`Unresolved TODO/FIXME in ${currentFile}: ${added.trim()}`);
    }

    // Non-cryptographic placeholder hashes for seals/tokens/signatures
    if (/\b(fnv1a|fnv_1a|hashlib\.md5)\b/i.test(added)) {
      errors.push(`Forbidden non-cryptographic hash in ${currentFile}: ${added.trim()}`);
    }

    // Spoofable raw identity/role headers read directly in API routers
    const isRouter =
      currentFile.startsWith('backend/open_webui/routers/') &&
      !currentFile.includes('blengpni_auth_guard');
    if (
      isRouter &&
      /headers\.get\(\s*['"](x-actor-roles|x-actor-permissions|x-actor-id)['"]/i.test(added)
    ) {
      errors.push(`Forbidden spoofable identity/role header read in router ${currentFile}: ${added.trim()}`);
    }
  }

  return errors;
}

export function validateTestReport(reportObj) {
  const errors = [];
  if (!reportObj || typeof reportObj !== 'object') {
    return ['Test report must be a valid JSON object'];
  }
  const total = Number(reportObj.numTotalTests ?? 0);
  const passed = Number(reportObj.numPassedTests ?? 0);
  const failed = Number(reportObj.numFailedTests ?? 0);
  const skipped = Number(reportObj.numPendingTests ?? reportObj.numSkippedTests ?? 0);

  if (!Number.isFinite(total) || total <= 0) {
    errors.push(`Test report must contain > 0 tests (found ${total})`);
  }
  if (failed > 0) {
    errors.push(`Test report contains ${failed} failing tests`);
  }
  if (skipped > 0) {
    errors.push(`Test report contains ${skipped} skipped tests (0 skips allowed)`);
  }
  if (passed !== total) {
    errors.push(`Test report passed count (${passed}) does not equal total (${total})`);
  }
  if (reportObj.success !== true) {
    errors.push('Test report success flag is not true');
  }
  return errors;
}

export function runCli(argv = process.argv) {
  const args = parseArgs(argv);
  if (!args.prBody && !args.diff && !args.testReport) {
    console.error('Usage: verify-pr-evidence.mjs [--pr-body <file>] [--diff <file>] [--test-report <file>]');
    return 2;
  }

  const allErrors = [];
  if (args.prBody) {
    if (!fs.existsSync(args.prBody)) {
      allErrors.push(`PR body file not found: ${args.prBody}`);
    } else {
      allErrors.push(...validatePrBody(fs.readFileSync(args.prBody, 'utf8')));
    }
  }
  if (args.diff) {
    if (!fs.existsSync(args.diff)) {
      allErrors.push(`Diff file not found: ${args.diff}`);
    } else {
      allErrors.push(...validateDiff(fs.readFileSync(args.diff, 'utf8')));
    }
  }
  if (args.testReport) {
    if (!fs.existsSync(args.testReport)) {
      allErrors.push(`Test report file not found: ${args.testReport}`);
    } else {
      try {
        const parsed = JSON.parse(fs.readFileSync(args.testReport, 'utf8'));
        allErrors.push(...validateTestReport(parsed));
      } catch (err) {
        allErrors.push(`Failed to parse JSON test report: ${err.message}`);
      }
    }
  }

  if (allErrors.length > 0) {
    console.error('PR EVIDENCE GATE FAILED:');
    for (const err of allErrors) {
      console.error(`  - ${err}`);
    }
    return 1;
  }

  console.log('PR EVIDENCE GATE PASSED');
  return 0;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  process.exit(runCli(process.argv));
}
