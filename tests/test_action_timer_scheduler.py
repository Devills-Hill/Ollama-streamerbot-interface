import tempfile
import threading
import time
import unittest
from pathlib import Path

from action_definitions import ActionDefinitionStore
from action_timer_scheduler import NativeActionTimerScheduler


def action(interval=5, enabled=True):
    return {
        "schema_version": 1, "id": "timer-action", "name": "Timer action",
        "group": "Timers", "description": "", "enabled": enabled,
        "options": {"enabled": enabled, "concurrent": False, "always_run": False,
                    "exclude_from_history": False, "offline_safe": False,
                    "random_weight": 1, "queue": "default"},
        "triggers": [{"id": "timer-trigger", "type": "timer.interval", "enabled": True,
                      "config": {"interval_seconds": interval}}],
        "subactions": [{"id": "log", "type": "log.write", "enabled": True,
                        "name": "Tick", "config": {"message": "tick", "level": "info"}}],
    }


class NativeActionTimerSchedulerTests(unittest.TestCase):
    def test_interval_validation_rejects_bool_and_out_of_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            for value in (True, 4, 86401, "5"):
                item = action(value)
                with self.assertRaises(ValueError):
                    store.save(item, 0)

    def test_scheduler_queues_only_after_full_interval_and_never_catches_up(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        submitted = []
        safety = lambda: True
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: submitted.append((args, kwargs)) or "job")
        scheduler._safety_check = safety
        scheduler._tick()
        self.assertEqual(submitted, [])
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(len(submitted), 1)
        self.assertEqual(submitted[0][1]["context"].arguments.snapshot()["event_type"], "timer.interval")
        self.assertGreater(scheduler._deadlines[key], time.monotonic())

    def test_disabled_actions_and_triggers_are_not_scheduled(self):
        class Store:
            def snapshot(self):
                item = action()
                item["enabled"] = False
                return {"actions": [item]}
        submitted = []
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: submitted.append(args))
        scheduler._safety_check = lambda: True
        scheduler._tick()
        self.assertEqual(submitted, [])
        self.assertEqual(scheduler.snapshot()["tracked_triggers"], 0)

    def test_runtime_safety_denial_does_not_queue(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        submitted = []
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: submitted.append(args))
        scheduler._safety_check = lambda: False
        scheduler._tick()
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(submitted, [])

    def test_snapshot_reports_bounded_next_fire_estimates(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job")
        scheduler._safety_check = lambda: True
        scheduler._tick()
        snapshot = scheduler.snapshot()
        self.assertEqual(snapshot["tracked_triggers"], 1)
        self.assertEqual(len(snapshot["next_fires"]), 1)
        self.assertEqual(snapshot["next_fires"][0]["action_id"], "timer-action")
        self.assertGreaterEqual(snapshot["next_fires"][0]["next_fire_in_seconds"], 0)
        self.assertFalse(snapshot["next_fires_truncated"])

    def test_deferred_timer_safety_callback_fails_closed_on_exception(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}

        submitted = []
        calls = {"count": 0}
        def broken_safety():
            calls["count"] += 1
            if calls["count"] > 1:
                raise RuntimeError("safety backend unavailable")
            return True

        scheduler = NativeActionTimerScheduler(
            Store(), lambda *args, **kwargs: submitted.append(kwargs) or "job",
        )
        scheduler._safety_check = broken_safety
        scheduler._tick()
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()

        self.assertEqual(len(submitted), 1)
        guard = submitted[0]["safety_check"]
        self.assertIs(guard(), False)
        self.assertEqual(scheduler.snapshot()["last_error"], "RuntimeError")

    def test_active_action_skips_due_timer_and_counts_overlap(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        submitted = []
        scheduler = NativeActionTimerScheduler(
            Store(), lambda *args, **kwargs: submitted.append(args),
            active_check=lambda action_id: True,
        )
        scheduler._safety_check = lambda: True
        scheduler._tick()
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(submitted, [])
        snapshot = scheduler.snapshot()
        self.assertEqual(snapshot["skipped_overlaps"], 1)
        self.assertGreater(scheduler._deadlines[key], time.monotonic())

    def test_inactive_action_allows_due_timer(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        submitted = []
        scheduler = NativeActionTimerScheduler(
            Store(), lambda *args, **kwargs: submitted.append(args) or "job",
            active_check=lambda action_id: False,
        )
        scheduler._safety_check = lambda: True
        scheduler._tick()
        scheduler._deadlines[("timer-action", "timer-trigger")] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(len(submitted), 1)
        self.assertEqual(scheduler.snapshot()["skipped_overlaps"], 0)

    def test_jitter_is_positive_and_bounded(self):
        for interval in (5, 60, 86400):
            jitter = NativeActionTimerScheduler._jitter_for_interval(interval)
            self.assertGreaterEqual(jitter, 0)
            self.assertLessEqual(jitter, min(30, interval * 0.10))

    def test_first_deadline_includes_bounded_jitter(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job")
        scheduler._safety_check = lambda: True
        scheduler._jitter_for_interval = lambda interval: 1.25
        before = time.monotonic()
        scheduler._tick()
        key = ("timer-action", "timer-trigger")
        self.assertAlmostEqual(scheduler._deadlines[key] - before, 6.25, delta=0.1)
        self.assertEqual(scheduler.snapshot()["next_fires"][0]["jitter_seconds"], 1.25)

    def test_editing_interval_resets_existing_deadline_to_new_full_interval(self):
        class Store:
            def __init__(self):
                self.definition = action(interval=5)
            def snapshot(self):
                return {"actions": [self.definition]}
        store = Store()
        submitted = []
        scheduler = NativeActionTimerScheduler(
            store, lambda *args, **kwargs: submitted.append(args) or "job")
        scheduler._safety_check = lambda: True
        key = ("timer-action", "timer-trigger")
        scheduler._tick()
        self.assertEqual(scheduler._interval_by_trigger[key], 5)

        store.definition["triggers"][0]["config"]["interval_seconds"] = 60
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()

        self.assertEqual(submitted, [])
        self.assertEqual(scheduler._interval_by_trigger[key], 60)
        self.assertGreater(scheduler._deadlines[key], time.monotonic() + 59)
        snapshot = scheduler.snapshot()
        self.assertEqual(snapshot["next_fires"][0]["interval_seconds"], 60)

        store.definition["triggers"][0]["config"]["interval_seconds"] = 5
        scheduler._deadlines[key] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(submitted, [])
        self.assertEqual(scheduler._interval_by_trigger[key], 5)
        self.assertGreater(scheduler._deadlines[key], time.monotonic() + 4)

    def test_restart_resets_deadlines_and_waits_full_interval(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        submitted = []
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: submitted.append(args))
        scheduler._safety_check = lambda: True
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 100
        scheduler._jitter_by_trigger[key] = 2.0
        scheduler.start(lambda: True)
        try:
            self.assertNotIn(key, scheduler._deadlines)
            scheduler._tick()
            self.assertEqual(submitted, [])
            self.assertGreater(scheduler._deadlines[key], time.monotonic() + 4)
        finally:
            scheduler.stop()

    def test_restart_policy_is_explicit_and_never_persists_deadlines(self):
        class Store:
            def snapshot(self):
                return {"actions": []}
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job")
        snapshot = scheduler.snapshot()
        self.assertEqual(snapshot["restart_policy"], "full_interval_after_start")
        self.assertEqual(snapshot["missed_tick_policy"], "skip_without_catch_up")
        self.assertFalse(snapshot["deadlines_persisted"])

    def test_submit_callback_can_read_scheduler_snapshot_without_lock_blocking(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        observed = []
        def submit(*args, **kwargs):
            reader = threading.Thread(target=lambda: observed.append(scheduler.snapshot()["status"]))
            reader.start()
            reader.join(0.5)
            self.assertFalse(reader.is_alive(), "snapshot blocked behind timer callback")
        scheduler = NativeActionTimerScheduler(Store(), submit)
        scheduler._safety_check = lambda: True
        scheduler._tick()
        scheduler._deadlines[("timer-action", "timer-trigger")] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(observed, ["stopped"])

    def test_stop_invalidates_queued_timer_safety_guard_even_after_restart(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        captured = []
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: captured.append(kwargs["safety_check"]))
        scheduler.start(lambda: True)
        try:
            scheduler._tick()
            scheduler._deadlines[("timer-action", "timer-trigger")] = time.monotonic() - 1
            scheduler._tick()
            self.assertEqual(len(captured), 1)
        finally:
            scheduler.stop()
        scheduler.start(lambda: True)
        try:
            self.assertFalse(captured[0]())
        finally:
            scheduler.stop()

    def test_deferred_safety_callback_rechecks_shutdown_after_callback_returns(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}

        entered = threading.Event()
        release = threading.Event()
        captured = []
        calls = {"count": 0}
        def blocking_safety():
            calls["count"] += 1
            if calls["count"] > 1:
                entered.set()
                self.assertTrue(release.wait(1.0))
            return True

        scheduler = NativeActionTimerScheduler(
            Store(), lambda *args, **kwargs: captured.append(kwargs["safety_check"]),
        )
        scheduler.start(blocking_safety)
        try:
            scheduler._tick()
            key = ("timer-action", "timer-trigger")
            scheduler._deadlines[key] = time.monotonic() - 1
            scheduler._tick()
            self.assertEqual(len(captured), 1)

            result = []
            worker = threading.Thread(target=lambda: result.append(captured[0]()))
            worker.start()
            self.assertTrue(entered.wait(1.0))
            scheduler.stop()
            release.set()
            worker.join(1.0)
            self.assertFalse(worker.is_alive())
            self.assertEqual(result, [False])
        finally:
            release.set()
            scheduler.stop()

    def test_stop_during_submit_admission_fence_prevents_late_queue(self):
        class Store:
            def snapshot(self):
                return {"actions": [action()]}
        entered = threading.Event()
        release = threading.Event()
        submitted = []
        scheduler = NativeActionTimerScheduler(
            Store(),
            lambda *args, **kwargs: (entered.set(), release.wait(1.0), submitted.append(args)),
        )
        scheduler._safety_check = lambda: True
        scheduler._tick()
        key = ("timer-action", "timer-trigger")
        scheduler._deadlines[key] = time.monotonic() - 1
        tick = threading.Thread(target=scheduler._tick)
        tick.start()
        self.assertTrue(entered.wait(1.0))
        stopped = threading.Event()
        stop_thread = threading.Thread(target=lambda: (scheduler.stop(), stopped.set()))
        stop_thread.start()
        time.sleep(0.02)
        self.assertFalse(stopped.is_set(), "stop must wait for an in-flight atomic admission")
        release.set()
        tick.join(1.0)
        stop_thread.join(1.0)
        self.assertFalse(tick.is_alive())
        self.assertFalse(stop_thread.is_alive())
        self.assertTrue(stopped.is_set())
        self.assertEqual(len(submitted), 1)

    def test_definition_disabled_during_safety_check_is_not_submitted(self):
        class Store:
            def __init__(self):
                self.definition = action()
            def snapshot(self):
                return {"actions": [self.definition]}
        store = Store()
        submitted = []
        calls = 0
        def safety():
            nonlocal calls
            calls += 1
            if calls == 1:
                store.definition["enabled"] = False
            return True
        scheduler = NativeActionTimerScheduler(
            store, lambda *args, **kwargs: submitted.append(args) or "job",
        )
        scheduler._safety_check = safety
        scheduler._tick()
        scheduler._deadlines[("timer-action", "timer-trigger")] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(submitted, [])

    def test_interval_edit_during_safety_check_is_not_submitted(self):
        class Store:
            def __init__(self):
                self.definition = action(interval=5)
            def snapshot(self):
                return {"actions": [self.definition]}
        store = Store()
        submitted = []
        calls = 0
        def safety():
            nonlocal calls
            calls += 1
            if calls == 1:
                store.definition["triggers"][0]["config"]["interval_seconds"] = 60
            return True
        scheduler = NativeActionTimerScheduler(
            store, lambda *args, **kwargs: submitted.append(args) or "job",
        )
        scheduler._safety_check = safety
        scheduler._tick()
        scheduler._deadlines[("timer-action", "timer-trigger")] = time.monotonic() - 1
        scheduler._tick()
        self.assertEqual(submitted, [])

    def test_stop_joins_scheduler_thread(self):
        class Store:
            def snapshot(self):
                return {"actions": []}
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job", poll_seconds=0.1)
        scheduler.start(lambda: True)
        scheduler.stop()
        self.assertEqual(scheduler.snapshot()["status"], "stopped")



    def test_stop_rejects_invalid_timeouts_before_changing_scheduler_state(self):
        class Store:
            def snapshot(self):
                return {"actions": []}
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job")
        for timeout in (True, -1, float("nan"), float("inf"), "1", None):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    scheduler.stop(timeout=timeout)
        self.assertEqual(scheduler.snapshot()["status"], "stopped")

    def test_stop_clamps_arbitrarily_large_integer_before_join(self):
        class Store:
            def snapshot(self):
                return {"actions": []}
        class Worker:
            def __init__(self):
                self.join_timeout = None
            def is_alive(self):
                return True
            def join(self, timeout):
                self.join_timeout = timeout
        scheduler = NativeActionTimerScheduler(Store(), lambda *args, **kwargs: "job")
        worker = Worker()
        scheduler._thread = worker
        scheduler.stop(timeout=10**10000)
        self.assertEqual(worker.join_timeout, 5.0)


if __name__ == "__main__":
    unittest.main()
