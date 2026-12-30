"""Tests for bounded, non-blocking typed dispatch handoff."""
import unittest
import threading

from command_redeem_queue import BoundedDispatchQueue


class BoundedDispatchQueueTests(unittest.TestCase):
    def test_profile_scheduler_key_is_casefolded_by_service_identity(self):
        dispatch = BoundedDispatchQueue()
        self.assertEqual(dispatch.submit(
            "case-a", {"kind": "command", "id": "Command:Hello"}, {}),
            (True, "queued"))
        self.assertEqual(dispatch.submit(
            "case-b", {"kind": "COMMAND", "id": "command:hello"}, {}),
            (True, "queued"))

        started = threading.Event()
        release = threading.Event()
        first = threading.Thread(target=lambda: dispatch.process_one_available(
            lambda _item: (started.set(), release.wait(2)),
            profile_key=lambda item: (
                str(item.profile["kind"]).casefold(),
                str(item.profile["id"]).casefold(),
            ),
            timeout=1,
        ))
        first.start()
        self.assertTrue(started.wait(1))
        consumed, _ = dispatch.process_one_available(
            lambda _item: self.fail("case-folded profile must remain serialized"),
            profile_key=lambda item: (
                str(item.profile["kind"]).casefold(),
                str(item.profile["id"]).casefold(),
            ),
            timeout=0,
        )
        self.assertFalse(consumed)
        self.assertEqual(dispatch.size, 1)
        release.set()
        first.join(timeout=2)
        self.assertFalse(first.is_alive())
        self.assertTrue(dispatch.process_one_available(
            lambda _item: None,
            profile_key=lambda item: (
                str(item.profile["kind"]).casefold(),
                str(item.profile["id"]).casefold(),
            ),
            timeout=0,
        )[0])
        dispatch._queue.join()

    def test_invalid_profile_key_fallback_does_not_serialize_unrelated_events(self):
        dispatch = BoundedDispatchQueue()
        self.assertEqual(dispatch.submit("invalid-a", {}, {}), (True, "queued"))
        self.assertEqual(dispatch.submit("invalid-b", {}, {}), (True, "queued"))

        started = threading.Event()
        release = threading.Event()
        processed = []
        processed_lock = threading.Lock()
        entered = []

        def processor(envelope):
            with processed_lock:
                entered.append(envelope.provider_event_id)
                if len(entered) == 2:
                    started.set()
            release.wait(timeout=2)
            with processed_lock:
                processed.append(envelope.provider_event_id)

        def worker():
            dispatch.process_one_available(
                processor,
                profile_key=lambda _item: (_ for _ in ()).throw(ValueError("invalid key")),
                timeout=1,
            )

        workers = [threading.Thread(target=worker) for _ in range(2)]
        for item in workers:
            item.start()
        try:
            # Both workers must claim a distinct malformed-key envelope before
            # either processor is released. A shared sentinel deadlocks here.
            self.assertTrue(started.wait(timeout=2))
        finally:
            release.set()
        for item in workers:
            item.join(timeout=2)
        self.assertTrue(all(not item.is_alive() for item in workers))
        self.assertCountEqual(processed, ["invalid-a", "invalid-b"])
        self.assertEqual(dispatch.size, 0)
        dispatch._queue.join()

    def test_profile_scheduler_skips_busy_profile_and_preserves_its_fifo(self):
        dispatch = BoundedDispatchQueue()
        self.assertEqual(dispatch.submit(
            "profile-a-first", {"id": "a"}, {}), (True, "queued"))
        self.assertEqual(dispatch.submit(
            "profile-a-second", {"id": "a"}, {}), (True, "queued"))
        self.assertEqual(dispatch.submit(
            "profile-b-first", {"id": "b"}, {}), (True, "queued"))

        first_started = threading.Event()
        release_first = threading.Event()
        first_results = []

        def first_processor(envelope):
            first_started.set()
            release_first.wait(2)
            first_results.append(envelope.provider_event_id)

        first_worker = threading.Thread(target=lambda: dispatch.process_one_available(
            first_processor, profile_key=lambda item: item.profile["id"], timeout=1))
        first_worker.start()
        self.assertTrue(first_started.wait(1))

        # A second consumer must skip the queued A event and take B rather than
        # block on A or lose it to an in-flight suppression.
        second_results = []
        consumed, result = dispatch.process_one_available(
            lambda item: second_results.append(item.provider_event_id),
            profile_key=lambda item: item.profile["id"], timeout=0)
        self.assertTrue(consumed)
        self.assertIsNone(result)
        self.assertEqual(second_results, ["profile-b-first"])

        # A is still active, so its next event remains pending and unconsumed.
        consumed, _ = dispatch.process_one_available(
            lambda item: self.fail("busy profile must not be consumed"),
            profile_key=lambda item: item.profile["id"], timeout=0)
        self.assertFalse(consumed)
        self.assertEqual(dispatch.size, 1)

        release_first.set()
        first_worker.join(timeout=2)
        self.assertFalse(first_worker.is_alive())
        self.assertEqual(first_results, ["profile-a-first"])
        consumed, _ = dispatch.process_one_available(
            lambda item: second_results.append(item.provider_event_id),
            profile_key=lambda item: item.profile["id"], timeout=0)
        self.assertTrue(consumed)
        self.assertEqual(second_results, ["profile-b-first", "profile-a-second"])
        self.assertEqual(dispatch.size, 0)
        dispatch._queue.join()

    def test_empty_generic_worker_poll_returns_false(self):
        dispatch = BoundedDispatchQueue()
        self.assertFalse(dispatch.run_one(lambda _: self.fail("no event expected")))
        self.assertEqual(dispatch.size, 0)

    def test_requires_verified_provider_event_id(self):
        dispatch = BoundedDispatchQueue()
        self.assertEqual(dispatch.submit("", {}, {})[1], "provider_event_id_required")
        self.assertEqual(dispatch.submit(None, {}, {})[1], "provider_event_id_required")

    def test_delivery_identity_must_be_canonical_bounded_plain_text(self):
        dispatch = BoundedDispatchQueue()
        class TextSubclass(str):
            pass
        invalid = (
            " leading", "trailing ", "control\n", "delete\x7f",
            "surrogate\ud800", "x" * 257, TextSubclass("subclass-id"),
        )
        for event_id in invalid:
            with self.subTest(event_id=repr(event_id)):
                self.assertEqual(dispatch.submit(event_id, {}, {}),
                                 (False, "provider_event_id_required"))
        self.assertEqual(dispatch.size, 0)
        self.assertEqual(dispatch.submit("canonical-id", {}, {}),
                         (True, "queued"))
        self.assertFalse(dispatch.release_event_id(" canonical-id"))
        self.assertTrue(dispatch.run_one(lambda _: None))
        self.assertTrue(dispatch.release_event_id("canonical-id"))

    def test_queue_is_bounded_and_producer_does_not_block(self):
        dispatch = BoundedDispatchQueue(maxsize=1)
        self.assertTrue(dispatch.submit("event-1", {"id": "p"}, {})[0])
        self.assertEqual(dispatch.submit("event-2", {"id": "p"}, {})[1], "queue_full")
        self.assertEqual(dispatch.dropped, 1)
        self.assertEqual(dispatch.size, 1)

    def test_fatal_deepcopy_failure_is_rejected_before_queue_admission(self):
        class FatalCopy:
            def __deepcopy__(self, _memo):
                raise SystemExit("fatal payload copy")

        queue = BoundedDispatchQueue(maxsize=4)
        accepted, reason = queue.submit(
            "fatal-copy-delivery",
            {"kind": "command", "id": "profile"},
            {"kind": "command", "untrusted": FatalCopy()},
        )
        self.assertEqual((accepted, reason), (False, "invalid_envelope"))
        self.assertEqual(queue.size, 0)
        self.assertTrue(queue.release_event_id("fatal-copy-delivery"))
        accepted, reason = queue.submit(
            "fatal-copy-delivery",
            {"kind": "command", "id": "profile"},
            {"kind": "command", "text": "valid retry"},
        )
        self.assertEqual((accepted, reason), (True, "queued"))

    def test_wait_for_capacity_observes_full_queue_and_consumer_dequeue(self):
        dispatch = BoundedDispatchQueue(maxsize=1)
        self.assertEqual(dispatch.submit(
            "full-queue-event", {"kind": "command", "id": "profile-1"}, {},
        ), (True, "queued"))
        self.assertFalse(dispatch.wait_for_capacity(timeout=0.01))
        processed, _ = dispatch.process_one_available(
            lambda _item: None,
            profile_key=lambda item: item.profile["id"],
            timeout=0,
        )
        self.assertTrue(processed)
        self.assertTrue(dispatch.wait_for_capacity(timeout=0.01))

    def test_release_event_id_is_idempotent_after_historical_eviction(self):
        dispatch = BoundedDispatchQueue(maxsize=4, dedupe_entries=1)
        self.assertEqual(dispatch.submit("completed", {}, {}), (True, "queued"))
        self.assertEqual(dispatch.submit("newer", {}, {}), (True, "queued"))
        self.assertTrue(dispatch.run_one(lambda _: None))
        self.assertTrue(dispatch.run_one(lambda _: None))
        self.assertNotIn("completed", dispatch._seen)
        self.assertTrue(dispatch.release_event_id("completed"))
        self.assertTrue(dispatch.submit("completed", {}, {})[0])

    def test_duplicate_is_suppressed_until_dedupe_eviction(self):
        dispatch = BoundedDispatchQueue(maxsize=4, dedupe_entries=1)
        self.assertTrue(dispatch.submit("event-1", {}, {})[0])
        self.assertEqual(dispatch.submit("event-1", {}, {})[1], "duplicate")
        self.assertTrue(dispatch.submit("event-2", {}, {})[0])
        # Both IDs are still pending, so neither may be evicted to make room.
        self.assertEqual(dispatch.submit("event-1", {}, {})[1], "duplicate")
        self.assertTrue(dispatch.run_one(lambda _: None))
        self.assertTrue(dispatch.run_one(lambda _: None))
        # Completed IDs are subject to the bounded historical cache.
        self.assertLessEqual(len(dispatch._seen), 1)
        self.assertTrue(dispatch.submit("event-1", {}, {})[0])

    def test_concurrent_submit_of_same_id_enqueues_exactly_once(self):
        dispatch = BoundedDispatchQueue(maxsize=8)
        barrier = threading.Barrier(8)
        results = []
        result_lock = threading.Lock()

        def submit():
            barrier.wait()
            result = dispatch.submit("one-delivery", {}, {})
            with result_lock:
                results.append(result)

        workers = [threading.Thread(target=submit) for _ in range(8)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=2)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(sum(1 for ok, _ in results if ok), 1)
        self.assertEqual(sum(1 for ok, reason in results if reason == "duplicate"), 7)
        self.assertEqual(dispatch.size, 1)

    def test_pending_ids_are_not_evicted_from_duplicate_cache(self):
        dispatch = BoundedDispatchQueue(maxsize=4, dedupe_entries=1)
        self.assertEqual(dispatch.submit("event-1", {}, {}), (True, "queued"))
        self.assertEqual(dispatch.submit("event-2", {}, {}), (True, "queued"))
        # The cache may temporarily exceed its target rather than evict an ID
        # whose event is still waiting in the queue.
        self.assertEqual(dispatch.submit("event-1", {}, {})[1], "duplicate")
        self.assertFalse(dispatch.release_event_id("event-1"))
        self.assertTrue(dispatch.run_one(lambda _: None))
        self.assertTrue(dispatch.run_one(lambda _: None))
        # Once processing is complete, normal bounded eviction can resume.
        self.assertLessEqual(len(dispatch._seen), 1)

    def test_snapshot_failure_rejects_envelope_without_claiming_delivery(self):
        class Uncopyable:
            def __deepcopy__(self, _memo):
                raise RuntimeError("snapshot unavailable")

        dispatch = BoundedDispatchQueue()
        self.assertEqual(dispatch.submit(
            "snapshot-failure", {"id": "command", "value": Uncopyable()}, {}),
            (False, "invalid_envelope"))
        self.assertEqual(dispatch.size, 0)
        self.assertEqual(dispatch._seen, {})
        self.assertEqual(dispatch._pending, set())
        self.assertEqual(dispatch.dropped, 0)
        # A failed snapshot has no dedupe side effect; a corrected retry works.
        self.assertEqual(dispatch.submit(
            "snapshot-failure", {"id": "command"}, {}),
            (True, "queued"))
        self.assertTrue(dispatch.run_one(lambda _envelope: None))

    def test_worker_timeout_inputs_are_validated_and_large_values_clamped(self):
        dispatch = BoundedDispatchQueue()
        for invalid in (-1, True, float("nan"), float("inf"), "1"):
            with self.subTest(timeout=invalid):
                with self.assertRaises(ValueError):
                    dispatch.run_one(lambda _: None, timeout=invalid)
                with self.assertRaises(ValueError):
                    dispatch.process_one(lambda _: None, timeout=invalid)
        self.assertFalse(dispatch.run_one(lambda _: None, timeout=0))
        self.assertEqual(dispatch.process_one(lambda _: None, timeout=0), (False, None))
        # An empty queue with the maximum supported timeout would correctly
        # block for an extremely long time. Queue work first so this verifies
        # oversized values are accepted/clamped without creating a hanging test.
        self.assertTrue(dispatch.submit("large-timeout-run", {}, {})[0])
        self.assertTrue(dispatch.run_one(lambda _: None, timeout=10**100))
        self.assertTrue(dispatch.submit("large-timeout-process", {}, {})[0])
        self.assertEqual(dispatch.process_one(lambda _: None, timeout=10**100), (True, None))

    def test_worker_receives_snapshotted_envelope_and_marks_task_done(self):
        dispatch = BoundedDispatchQueue()
        profile = {"id": "command:hello"}
        context = {"kind": "command"}
        self.assertTrue(dispatch.submit("provider-123", profile, context)[0])
        profile["id"] = "mutated"
        context["kind"] = "mutated"
        received = []
        self.assertTrue(dispatch.run_one(received.append))
        self.assertEqual(received[0].provider_event_id, "provider-123")
        self.assertEqual(received[0].profile, {"id": "command:hello"})
        self.assertEqual(received[0].context, {"kind": "command"})
        self.assertEqual(dispatch.size, 0)
        dispatch._queue.join()

    def test_generic_worker_failure_releases_delivery_for_retry(self):
        dispatch = BoundedDispatchQueue()
        self.assertTrue(dispatch.submit("retry-id", {}, {})[0])
        self.assertFalse(dispatch.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("temporary"))))
        self.assertEqual(dispatch.submit("retry-id", {}, {}), (True, "queued"))
        self.assertTrue(dispatch.run_one(lambda _: None))

    def test_fatal_generic_worker_failure_releases_delivery_and_keeps_queue_usable(self):
        dispatch = BoundedDispatchQueue()
        dispatch.submit("fatal-id", {}, {})
        self.assertFalse(dispatch.run_one(
            lambda _: (_ for _ in ()).throw(SystemExit("sensitive payload"))))
        self.assertEqual(dispatch.submit("fatal-id", {}, {}), (True, "queued"))
        received = []
        self.assertTrue(dispatch.run_one(received.append))
        self.assertEqual(len(received), 1)
        dispatch._queue.join()

    def test_fatal_processor_exception_propagates_after_queue_cleanup(self):
        dispatch = BoundedDispatchQueue()
        dispatch.submit("fatal-processor", {}, {})
        with self.assertRaises(SystemExit):
            dispatch.process_one(
                lambda _: (_ for _ in ()).throw(SystemExit("process shutdown")))
        # The task is acknowledged, but its event remains deduplicated because
        # the processor may have crossed an external side-effect boundary.
        self.assertEqual(dispatch.submit("fatal-processor", {}, {}), (False, "duplicate"))
        dispatch.submit("next-event", {}, {})
        received = []
        self.assertEqual(dispatch.process_one(received.append), (True, None))
        self.assertEqual(len(received), 1)
        self.assertEqual(dispatch.size, 0)
        dispatch._queue.join()

    def test_handler_exception_does_not_leave_queue_task_unfinished(self):
        dispatch = BoundedDispatchQueue()
        dispatch.submit("provider-1", {}, {})
        self.assertFalse(dispatch.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("failed"))))
        self.assertTrue(dispatch.submit("provider-2", {}, {})[0])
        completed = []
        self.assertTrue(dispatch.run_one(completed.append))
        self.assertEqual(len(completed), 1)
        dispatch._queue.join()


if __name__ == "__main__":
    unittest.main()
