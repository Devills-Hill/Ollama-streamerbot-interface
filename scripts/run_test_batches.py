#!/usr/bin/env python3
"""Run the discovered unittest suite in three balanced, isolated batches.

Test modules are kept intact and assigned largest-first to the currently
smallest batch. This keeps module-level fixtures together while balancing
the number of individual test cases.
"""
from __future__ import annotations

import os
import sys
import unittest
from collections import defaultdict
from pathlib import Path


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main() -> int:
    result_dir = Path(os.environ.get("TEST_RESULTS_DIR", "/test-results"))
    result_dir.mkdir(parents=True, exist_ok=True)

    project_root = str(Path.cwd().resolve())
    tests_dir = str((Path.cwd() / "tests").resolve())
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    # Match the repository's established "python -m unittest discover -s tests"
    # behaviour. The tests directory is intentionally not required to contain
    # __init__.py, so use it as both start_dir and top_level_dir.
    discovered = unittest.defaultTestLoader.discover(
        start_dir=tests_dir, pattern="test*.py", top_level_dir=tests_dir
    )
    by_module = defaultdict(list)
    for case in flatten(discovered):
        by_module[case.__class__.__module__].append(case)

    if not by_module:
        print("ERROR: unittest discovery found no tests.", file=sys.stderr)
        return 2

    batches = [dict(), dict(), dict()]
    totals = [0, 0, 0]
    modules = sorted(by_module.items(), key=lambda item: (-len(item[1]), item[0]))
    for module_name, cases in modules:
        target = min(range(3), key=lambda index: (totals[index], index))
        batches[target][module_name] = cases
        totals[target] += len(cases)

    summary_lines = [
        "Isolated unittest results",
        f"Discovered: {sum(totals)} tests across {len(by_module)} modules",
        "Batch allocation: " + ", ".join(
            f"Batch {i + 1}={totals[i]}" for i in range(3)
        ),
        "",
    ]
    failed_batches = 0

    for index, modules_in_batch in enumerate(batches):
        batch_number = index + 1
        cases = [
            case
            for module_name in sorted(modules_in_batch)
            for case in modules_in_batch[module_name]
        ]
        log_path = result_dir / f"batch-{batch_number}.log"
        with log_path.open("w", encoding="utf-8") as log:
            log.write(f"Batch {batch_number}: {len(cases)} tests\n")
            log.write("Modules: " + ", ".join(sorted(modules_in_batch)) + "\n\n")
            test_result = unittest.TextTestRunner(
                stream=log, verbosity=2
            ).run(unittest.TestSuite(cases))

        status = "PASS" if test_result.wasSuccessful() else "FAIL"
        if not test_result.wasSuccessful():
            failed_batches += 1
        summary_lines.append(
            f"Batch {batch_number}: {status} — {test_result.testsRun} run, "
            f"{len(test_result.failures)} failures, {len(test_result.errors)} errors, "
            f"{len(test_result.skipped)} skipped; log: batch-{batch_number}.log"
        )

    summary_lines.extend([
        "",
        f"Result: {'PASS' if failed_batches == 0 else 'FAIL'} "
        f"({3 - failed_batches}/3 batches passed)",
        "Detailed tracebacks are in the three batch log files.",
    ])
    summary = "\n".join(summary_lines) + "\n"
    (result_dir / "SUMMARY.txt").write_text(summary, encoding="utf-8")
    print(summary, end="")
    return 0 if failed_batches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
