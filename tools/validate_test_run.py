"""Validate that local test-runner selections executed their expected tests."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Sequence

SMOKE_GROUPS = (
    "test_provider_contracts.py",
    "test_offline_event_replay.py",
    "test_action_execution.py",
    "test_command_redeem_runtime.py",
    "test_safety_controls.py",
    "test_web_ui_contracts.py",
)
_RUN_PATTERN = re.compile(r"(?m)^Ran (\\d+) tests? in ")
_SMOKE_HEADER_PATTERN = re.compile(r"(?m)^===== SMOKE GROUP: (.+) =====$")


def validate_test_log(log: str, mode: str) -> str | None:
    """Return a diagnostic when a successful runner log contains an empty run."""
    if mode == "--smoke":
        headers = _SMOKE_HEADER_PATTERN.findall(log)
        sections = _SMOKE_HEADER_PATTERN.split(log)
        # split() retains the preamble at index zero, then alternates header
        # names and their section bodies. A stray unittest summary in the
        # preamble is not attributable to any required smoke group.
        preamble = sections[0]
        if _RUN_PATTERN.search(preamble):
            return "ERROR: smoke log contains an unittest run outside a named smoke group."
        bodies = sections[2::2]
        invalid_groups = []
        for index, expected in enumerate(SMOKE_GROUPS):
            section = bodies[index] if index < len(bodies) else ""
            counts = [int(value) for value in _RUN_PATTERN.findall(section)]
            if (
                index >= len(headers)
                or headers[index] != expected
                or len(counts) != 1
                or counts[0] == 0
            ):
                invalid_groups.append(expected)
        if len(headers) != len(SMOKE_GROUPS) or invalid_groups:
            return (
                "ERROR: every smoke group must contain exactly one non-empty "
                f"unittest run; invalid groups: {invalid_groups}; "
                f"observed groups: {headers}."
            )
        return None

    if mode not in {"--focus", "--ui", "--all"}:
        return f"ERROR: unsupported test-runner mode: {mode}"
    counts = [int(value) for value in _RUN_PATTERN.findall(log)]
    if len(counts) != 1 or counts[0] == 0:
        return (
            "ERROR: expected one non-empty unittest run, "
            f"found {len(counts)} run(s) with counts {counts}."
        )
    return None


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("Usage: validate_test_run.py LOG_PATH MODE", file=sys.stderr)
        return 2
    log_path, mode = pathlib.Path(args[0]), args[1]
    try:
        log = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"ERROR: could not read test log: {exc}", file=sys.stderr)
        return 2
    error = validate_test_log(log, mode)
    if error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
