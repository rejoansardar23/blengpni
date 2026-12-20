#!/usr/bin/env python3
"""Run pytest and emit a deterministic JSON test report compatible with verify-pr-evidence.mjs."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import pytest


class _JsonReportPlugin:
    def __init__(self) -> None:
        self.tests: list[dict[str, object]] = []
        self.passed = 0
        self.failed = 0
        self.skipped = 0

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == 'call' or (report.when == 'setup' and report.skipped):
            outcome = report.outcome
            if outcome == 'passed':
                self.passed += 1
            elif outcome == 'failed':
                self.failed += 1
            elif outcome == 'skipped':
                self.skipped += 1
            self.tests.append(
                {
                    'nodeid': report.nodeid,
                    'outcome': outcome,
                    'duration_s': round(float(report.duration), 6),
                }
            )


def main() -> int:
    parser = argparse.ArgumentParser(description='Run pytest and emit JSON report.')
    parser.add_argument('--report', required=True, help='Output JSON report path')
    parser.add_argument('pytest_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()

    plugin = _JsonReportPlugin()
    pt_args = [a for a in args.pytest_args if a != '--']
    exit_code = int(pytest.main(pt_args, plugins=[plugin]))

    total = plugin.passed + plugin.failed + plugin.skipped
    payload = {
        'success': exit_code == 0 and total > 0 and plugin.failed == 0 and plugin.skipped == 0,
        'exitCode': exit_code,
        'numTotalTests': total,
        'numPassedTests': plugin.passed,
        'numFailedTests': plugin.failed,
        'numPendingTests': plugin.skipped,
        'tests': plugin.tests,
    }
    report_path = pathlib.Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
