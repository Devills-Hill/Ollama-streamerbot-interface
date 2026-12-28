"""Run focused Native Twitch connection/lifecycle checks.

Run inside the backend container:
    python -u tests/run_twitch_connection_checks.py
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TEST_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

TARGETS = (
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", None),
    ("test_twitch_eventsub.py", "TwitchEventSubStartStopLifecycleTests", None),
    ("test_twitch_eventsub.py", "TwitchEventSubConnectionHealthDiagnosticsTests", None),
    ("test_twitch_eventsub.py", "TwitchEventSubSessionPublicationTests", None),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", None),
    ("test_twitch_provider_adapter.py", "NativeTwitchAdapterDiagnosticsTests", None),
    ("test_twitch_provider_adapter.py", "NativeTwitchAdapterShutdownPropagationTests", None),
    ("test_twitch_provider_adapter.py", "NativeTwitchAdapterStoppingStateTests", None),
    ("test_headless_runtime.py", "HeadlessRuntimeTests", "test_native_twitch_status_does_not_duplicate_operation_bound_lifecycle_report"),
    ("test_headless_runtime.py", "HeadlessRuntimeTests", "test_native_twitch_connected_reconciliation_uses_accepted_adapter"),
    ("test_headless_runtime.py", "NativeTwitchStaleCallbackTests", None),
    ("test_headless_runtime.py", "NativeTwitchEventSubDiagnosticsTests", None),
)


def load_test_module(filename: str):
    path = TEST_DIR / filename
    module_name = "_localcast_" + path.stem
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot create import spec for {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    modules = {}
    suite = unittest.TestSuite()
    loader = unittest.defaultTestLoader
    try:
        for filename, class_name, method_name in TARGETS:
            if filename not in modules:
                modules[filename] = load_test_module(filename)
            module = modules[filename]
            test_class = getattr(module, class_name)
            if method_name:
                suite.addTest(test_class(method_name))
            else:
                suite.addTests(loader.loadTestsFromTestCase(test_class))
    except Exception as exc:
        print(f"Test loading failed: {type(exc).__name__}: {exc}", file=sys.stderr)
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
