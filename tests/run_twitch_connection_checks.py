"""Run focused Native Twitch connection/lifecycle checks.

Run inside the backend container:
    python -u tests/run_twitch_connection_checks.py
"""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_DIR))

# (module, test class, optional single method)
TARGETS = (
    ("test_twitch_eventsub", "TwitchEventSubLifecycleTests", None),
    ("test_twitch_eventsub", "TwitchEventSubStartStopLifecycleTests", None),
    ("test_twitch_eventsub", "TwitchEventSubConnectionHealthDiagnosticsTests", None),
    ("test_twitch_eventsub", "TwitchEventSubSessionPublicationTests", None),
    ("test_twitch_provider_adapter", "NativeTwitchProviderAdapterTests", None),
    ("test_twitch_provider_adapter", "NativeTwitchAdapterDiagnosticsTests", None),
    ("test_twitch_provider_adapter", "NativeTwitchAdapterShutdownPropagationTests", None),
    ("test_twitch_provider_adapter", "NativeTwitchAdapterStoppingStateTests", None),
    ("test_headless_runtime", "HeadlessRuntimeTests", "test_native_twitch_status_does_not_duplicate_operation_bound_lifecycle_report"),
    ("test_headless_runtime", "HeadlessRuntimeTests", "test_native_twitch_connected_reconciliation_uses_accepted_adapter"),
    ("test_headless_runtime", "NativeTwitchStaleCallbackTests", None),
    ("test_headless_runtime", "NativeTwitchEventSubDiagnosticsTests", None),
)


def main() -> int:
    loader = unittest.defaultTestLoader
    suite = unittest.TestSuite()
    for module_name, class_name, method_name in TARGETS:
        try:
            module = importlib.import_module(module_name)
            test_class = getattr(module, class_name)
            if method_name:
                suite.addTest(test_class(method_name))
            else:
                suite.addTests(loader.loadTestsFromTestCase(test_class))
        except Exception as exc:
            print(
                f"Could not load {module_name}.{class_name}"
                f"{'.' + method_name if method_name else ''}: "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            return 2

    count = suite.countTestCases()
    print(f"Running {count} focused Native Twitch connection tests across {len(TARGETS)} targets.")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(
        "\nNative Twitch connection checks: "
        f"{result.testsRun} run, {len(result.failures)} failures, "
        f"{len(result.errors)} errors, {len(result.skipped)} skipped."
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
