"""Run focused Native Twitch connection/lifecycle checks.

Run inside the backend container:
    python -u tests/run_twitch_connection_checks.py
"""
from __future__ import annotations

import faulthandler
import importlib.util
import sys
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TEST_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

TARGETS = (
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_session_subscription_reconciles_required_chat_for_welcomed_session"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_session_reconciliation_fails_closed_when_required_chat_is_missing"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_stop_is_safe_when_called_from_worker_thread"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_initial_welcome_subscribes_chat_and_stream_lifecycle"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_welcome_extracts_session_and_timeout"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_reconnect_welcome_survives_old_socket_closing"),
    ("test_twitch_eventsub.py", "TwitchEventSubLifecycleTests", "test_revocation_degrades_and_stops_client"),
    ("test_twitch_eventsub.py", "TwitchEventSubStartStopLifecycleTests", "test_blocked_connect_keeps_stopping_state_and_prevents_restart_until_exit"),
    ("test_twitch_eventsub.py", "TwitchEventSubSessionPublicationTests", "test_stale_subscription_completion_cannot_publish_readiness_for_same_session_id"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_disconnect_waits_for_inflight_connect_transaction"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_connect_starts_eventsub_only_after_bot_scope_validation"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_connect_retains_lifecycle_reporter_when_eventsub_start_fails"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_connect_stops_eventsub_when_reconciliation_worker_fails_to_start"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_connect_rolls_back_partially_started_reconciliation_worker"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_eventsub_worker_reports_through_captured_operation_reporter"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_disconnect_stops_eventsub_even_when_reconciliation_shutdown_fails"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_disconnect_reports_registered_only_after_eventsub_stops"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_disconnect_retains_lifecycle_reporter_when_eventsub_stop_fails"),
    ("test_twitch_provider_adapter.py", "NativeTwitchProviderAdapterTests", "test_reconnecting_and_handoff_are_not_reported_as_connected"),
    ("test_twitch_provider_adapter.py", "NativeTwitchAdapterDiagnosticsTests", "test_eventsub_diagnostics_are_bounded_and_allowlisted"),
    ("test_twitch_provider_adapter.py", "NativeTwitchAdapterDiagnosticsTests", "test_diagnostics_fail_closed_on_unhashable_state_and_shutdown_values"),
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
    class DiagnosticSuite(unittest.TestSuite):
        def _handleClassSetUp(self, test, result):
            cls = test.__class__
            print(f"CLASS SETUP {cls.__module__}.{cls.__qualname__}", flush=True)
            return super()._handleClassSetUp(test, result)

    suite = DiagnosticSuite()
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
                suite.addTests(test_class(name) for name in loader.getTestCaseNames(test_class))
    except Exception as exc:
        print(f"Test loading failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    count = suite.countTestCases()
    print(f"Running {count} focused Native Twitch connection tests across {len(TARGETS)} targets.")
    class CompactResult(unittest.TextTestResult):
        def printErrors(self):
            problems = [("FAIL", test, err) for test, err in self.failures]
            problems += [("ERROR", test, err) for test, err in self.errors]
            self.stream.writeln()
            for label, test, err in problems[:25]:
                # unittest stores formatted traceback text in failures/errors,
                # not the original exc_info tuple.
                lines = [line.strip() for line in str(err).splitlines() if line.strip()]
                message = " | ".join(lines[-2:])[:260] or "No traceback detail captured."
                self.stream.writeln(f"{label} {test.id()}: {message}")
            if len(problems) > 25:
                self.stream.writeln(f"... {len(problems) - 25} more failures/errors omitted.")

    class ProgressResult(CompactResult):
        def startTest(self, test):
            self.stream.write(f"START {test.id()}\\n")
            self.stream.flush()
            super().startTest(test)

    # A stuck lifecycle test must identify the blocked test and every thread stack.
    faulthandler.dump_traceback_later(20, repeat=True, file=sys.stderr)
    try:
        result = unittest.TextTestRunner(verbosity=0, resultclass=ProgressResult, buffer=False).run(suite)
    finally:
        faulthandler.cancel_dump_traceback_later()
    print(
        "\nNative Twitch connection checks: "
        f"{result.testsRun} run, {len(result.failures)} failures, "
        f"{len(result.errors)} errors, {len(result.skipped)} skipped."
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
