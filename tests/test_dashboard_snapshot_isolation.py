"""Dashboard snapshot requests remain responsive when diagnostics stall."""
import threading
import time
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import webapp


class DashboardSnapshotIsolationTests(unittest.TestCase):
    def setUp(self):
        with webapp._DASHBOARD_SNAPSHOT_LOCK:
            webapp._DASHBOARD_SNAPSHOT_CACHE = {
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "llama": {"state": "checking"},
                "runtime": {"running": False, "recent_activity": []},
                "gpu_telemetry": {"status": "unavailable", "gpus": []},
                "inference_gpu_uuids": [],
                "inference_hardware": {"backend_mode": "unknown", "tuning_mode": "unknown"},
                "audit": [],
            }
            webapp._DASHBOARD_SNAPSHOT_REFRESHING = False
            webapp._DASHBOARD_SNAPSHOT_REFRESHED_MONOTONIC = 0.0

    def test_requests_return_cached_snapshot_while_refresh_is_blocked(self):
        entered = threading.Event()
        release = threading.Event()

        def blocked_refresh():
            entered.set()
            release.wait(2)
            return {
                "captured_at": "2026-12-29T12:00:00+00:00",
                "llama": {"state": "ready"},
                "runtime": {"running": True, "recent_activity": []},
                "gpu_telemetry": {"status": "live", "gpus": []},
                "inference_gpu_uuids": [],
                "inference_hardware": {"backend_mode": "unknown", "tuning_mode": "unknown"},
                "audit": [],
            }

        def refresh_worker():
            try:
                snapshot = blocked_refresh()
                with webapp._DASHBOARD_SNAPSHOT_LOCK:
                    webapp._DASHBOARD_SNAPSHOT_CACHE = snapshot
                    webapp._DASHBOARD_SNAPSHOT_REFRESHED_MONOTONIC = time.monotonic()
            finally:
                with webapp._DASHBOARD_SNAPSHOT_LOCK:
                    webapp._DASHBOARD_SNAPSHOT_REFRESHING = False

        with patch.object(webapp, "_build_dashboard_activity_snapshot", side_effect=blocked_refresh):
            # Exercise the production endpoint helper's nonblocking contract,
            # while controlling its worker so it cannot complete prematurely.
            with patch.object(webapp, "_refresh_dashboard_activity_snapshot", side_effect=refresh_worker):
                started = time.monotonic()
                first = webapp.dashboard_activity_snapshot()
                self.assertLess(time.monotonic() - started, 0.2)
                self.assertTrue(first["refreshing"])
                self.assertTrue(entered.wait(1))

                started = time.monotonic()
                second = webapp.dashboard_activity_snapshot()
                self.assertLess(time.monotonic() - started, 0.2)
                self.assertTrue(second["refreshing"])
                self.assertIsInstance(second["captured_at"], str)
                release.set()

        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            with webapp._DASHBOARD_SNAPSHOT_LOCK:
                if (
                    webapp._DASHBOARD_SNAPSHOT_CACHE.get("llama", {}).get("state") == "ready"
                    and not webapp._DASHBOARD_SNAPSHOT_REFRESHING
                ):
                    break
            time.sleep(0.01)
        self.assertEqual(webapp._DASHBOARD_SNAPSHOT_CACHE["llama"]["state"], "ready")


if __name__ == "__main__":
    unittest.main()
