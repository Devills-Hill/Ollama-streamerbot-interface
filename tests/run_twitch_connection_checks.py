"""Run the focused automated checks for Native Twitch connection/lifecycle.

Run inside the backend container:
    python -u tests/run_twitch_connection_checks.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

# unittest discovery imports files from -s tests as top-level test_* modules.
sys.path.insert(0, str(Path(__file__).resolve().parent))


TESTS = (
    # EventSub welcome, required chat subscription, optional reconciliation,
    # worker lifecycle, reconnect state and diagnostics.
    "test_twitch_eventsub.TwitchEventSubLifecycleTests",
    "test_twitch_eventsub.TwitchEventSubStartStopLifecycleTests",
    "test_twitch_eventsub.TwitchEventSubConnectionHealthDiagnosticsTests",
    "test_twitch_eventsub.TwitchEventSubSessionPublicationTests",
    # Provider adapter startup/shutdown and operation-bound lifecycle callbacks.
    "test_twitch_provider_adapter.NativeTwitchProviderAdapterTests",
    "test_twitch_provider_adapter.NativeTwitchAdapterDiagnosticsTests",
    "test_twitch_provider_adapter.NativeTwitchAdapterShutdownPropagationTests",
    "test_twitch_provider_adapter.NativeTwitchAdapterStoppingStateTests",
    # Runtime lifecycle callback fencing and the dashboard diagnostics contract.
    "test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_status_does_not_duplicate_operation_bound_lifecycle_report",
    "test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_connected_reconciliation_uses_accepted_adapter",
    "test_headless_runtime.NativeTwitchStaleCallbackTests",
    "test_headless_runtime.NativeTwitchEventSubDiagnosticsTests",
)


def main() -> int:
    loader = unittest.defaultTestLoader
    suite = unittest.TestSuite()
    for name in TESTS:
        try:
            suite.addTests(loader.loadTestsFromName(name))
        except Exception as exc:
            print(f"Could not load {name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    count = suite.countTestCases()
    print(f"Running {count} focused Native Twitch connection tests across {len(TESTS)} targets.")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(
        "\nNative Twitch connection checks: "
        f"{result.testsRun} run, {len(result.failures)} failures, "
        f"{len(result.errors)} errors, {len(result.skipped)} skipped."
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
