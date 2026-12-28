"""Run the focused automated checks for Native Twitch connection/lifecycle.

Run inside the backend container:
    python -u tests/run_twitch_connection_checks.py
"""
from __future__ import annotations

import sys
import unittest


TESTS = (
    # EventSub welcome, required chat subscription, optional reconciliation,
    # worker lifecycle, reconnect state and diagnostics.
    "tests.test_twitch_eventsub.TwitchEventSubLifecycleTests",
    "tests.test_twitch_eventsub.TwitchEventSubStartStopLifecycleTests",
    "tests.test_twitch_eventsub.TwitchEventSubConnectionHealthDiagnosticsTests",
    "tests.test_twitch_eventsub.TwitchEventSubSessionPublicationTests",
    # Provider adapter startup/shutdown and operation-bound lifecycle callbacks.
    "tests.test_twitch_provider_adapter.NativeTwitchProviderAdapterTests",
    "tests.test_twitch_provider_adapter.NativeTwitchAdapterDiagnosticsTests",
    "tests.test_twitch_provider_adapter.NativeTwitchAdapterShutdownPropagationTests",
    "tests.test_twitch_provider_adapter.NativeTwitchAdapterStoppingStateTests",
    # Runtime lifecycle callback fencing and the dashboard diagnostics contract.
    "tests.test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_status_does_not_duplicate_operation_bound_lifecycle_report",
    "tests.test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_connected_reconciliation_uses_accepted_adapter",
    "tests.test_headless_runtime.NativeTwitchStaleCallbackTests",
    "tests.test_headless_runtime.NativeTwitchEventSubDiagnosticsTests",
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
