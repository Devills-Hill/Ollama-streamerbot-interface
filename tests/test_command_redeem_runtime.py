"""Regression tests for the fail-closed native dispatch gate."""
import unittest

from command_redeem_runtime import DispatchGate


def profile(**overrides):
    value = {
        "kind": "command", "id": "cmd:hello", "enabled": True,
        "mode": "fixed_template", "permission": "everyone",
        "cooldown_seconds": 0, "per_user_cooldown_seconds": 0,
        "rate_limit_per_minute": 2,
    }
    value.update(overrides)
    return value


class DispatchGateTests(unittest.TestCase):

    def test_constructor_rejects_invalid_capacity_and_clock_configuration(self):
        for kwargs in (
            {"max_profiles": 0}, {"max_profiles": -1},
            {"max_profiles": True}, {"max_profiles": 100001},
            {"max_users": 0}, {"max_users": -1},
            {"max_users": False}, {"max_users": 500001},
            {"clock": None}, {"clock": "not-callable"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                DispatchGate(**kwargs)

    def test_constructor_accepts_capacity_boundaries(self):
        gate = DispatchGate(max_profiles=1, max_users=1, clock=lambda: 1.0)
        self.assertTrue(gate.evaluate(profile(), {}, now=1)[0])


    def test_evaluate_reports_lost_reservation_instead_of_accepting_unaccounted_event(self):
        gate = DispatchGate()
        original_commit = gate.commit
        gate.commit = lambda _token: False
        accepted, reason = gate.evaluate(profile(), {}, now=100)
        self.assertFalse(accepted)
        self.assertEqual(reason, "reservation_lost")
        # A failed commit must not leave the profile permanently in flight.
        gate.commit = original_commit
        self.assertEqual(gate.evaluate(profile(), {}, now=101), (True, "accepted"))

    def test_dispatch_commits_only_after_handler_succeeds(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)
        calls = []
        ok, reason, result = gate.dispatch(
            p, {"user_id": "alice"}, lambda context: calls.append(context["user_id"]) or "sent",
            now=100,
        )
        self.assertEqual((ok, reason, result), (True, "dispatched", "sent"))
        self.assertEqual(calls, ["alice"])
        self.assertEqual(gate.inspect(p, {"user_id": "alice"}, now=101),
                         (False, "cooldown"))

    def test_dispatch_failure_releases_reservation_and_preserves_budget(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)

        def broken(_):
            raise RuntimeError("provider details must not escape")

        self.assertEqual(gate.dispatch(p, {}, broken, now=100),
                         (False, "handler_failed", None))
        self.assertEqual(gate.dispatch(p, {}, lambda _: "recovered", now=101),
                         (True, "dispatched", "recovered"))


    def test_fatal_handler_error_releases_reservation_before_propagating(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)

        def fatal(_):
            raise SystemExit("provider worker terminated")

        with self.assertRaisesRegex(SystemExit, "provider worker terminated"):
            gate.dispatch(p, {}, fatal, now=100)
        self.assertEqual(
            gate.dispatch(p, {}, lambda _: "recovered", now=101),
            (True, "dispatched", "recovered"),
        )

    def test_permission_resolver_preserves_process_control_exceptions(self):
        for method in ("reserve", "inspect"):
            for control_exception in (KeyboardInterrupt, SystemExit):
                with self.subTest(method=method, exception=control_exception.__name__):
                    gate = DispatchGate()
                    resolver = lambda *_args, error=control_exception: (_ for _ in ()).throw(
                        error("authorization interrupted")
                    )
                    with self.assertRaises(control_exception):
                        getattr(gate, method)(
                            profile(permission="moderator"), {"user_id": "viewer"},
                            permission_resolver=resolver, now=1,
                        )
                    # A failed reservation must not leave the profile in flight.
                    if method == "reserve":
                        self.assertEqual(
                            gate.evaluate(profile(), {}, now=2),
                            (True, "accepted"),
                        )

    def test_permission_resolver_cannot_mutate_dispatch_identity_or_context(self):
        gate = DispatchGate()
        p = profile(permission="moderator", per_user_cooldown_seconds=10)
        context = {
            "user_id": "alice", "message": "!hello",
            "metadata": {"roles": ["moderator"], "source": {"verified": True}},
        }

        def resolver(_permission, supplied):
            supplied["user_id"] = "attacker"
            supplied["message"] = "rewritten"
            supplied["metadata"]["roles"].append("broadcaster")
            supplied["metadata"]["source"]["verified"] = False
            return True

        expected = {
            "user_id": "alice", "message": "!hello",
            "metadata": {"roles": ["moderator"], "source": {"verified": True}},
        }
        seen = []
        self.assertEqual(
            gate.dispatch(p, context, lambda supplied: seen.append(supplied) or "ok",
                          permission_resolver=resolver, now=10),
            (True, "dispatched", "ok"),
        )
        self.assertEqual(context, expected)
        self.assertEqual(seen, [expected])
        inspect_context = {
            "user_id": "alice",
            "metadata": {"roles": ["moderator"], "source": {"verified": True}},
        }
        self.assertEqual(
            gate.inspect(p, inspect_context, permission_resolver=resolver, now=11),
            (False, "per_user_cooldown"),
        )
        self.assertEqual(inspect_context, {
            "user_id": "alice",
            "metadata": {"roles": ["moderator"], "source": {"verified": True}},
        })

    def test_handler_receives_a_top_level_context_copy(self):
        gate = DispatchGate()
        context = {"user_id": "alice", "message": "original"}

        def handler(supplied):
            supplied["user_id"] = "changed"
            supplied["message"] = "changed"
            return "done"

        self.assertEqual(gate.dispatch(profile(), context, handler, now=1),
                         (True, "dispatched", "done"))
        self.assertEqual(context, {"user_id": "alice", "message": "original"})

    def test_dispatch_rejects_non_callable_handler_without_reserving(self):
        gate = DispatchGate()
        p = profile()
        self.assertEqual(gate.dispatch(p, {}, None, now=1),
                         (False, "invalid_handler", None))
        self.assertEqual(gate.evaluate(p, {}, now=1), (True, "accepted"))

    def test_dispatch_returns_gate_rejection_without_invoking_handler(self):
        gate = DispatchGate()
        p = profile(enabled=False)
        invoked = []
        self.assertEqual(gate.dispatch(p, {}, lambda _: invoked.append(True), now=1),
                         (False, "disabled", None))
        self.assertEqual(invoked, [])

    def test_disabled_and_observe_only_are_silent(self):
        gate = DispatchGate()
        self.assertEqual(gate.evaluate(profile(enabled=False), {})[1], "disabled")
        self.assertEqual(gate.evaluate(profile(mode="observe_only"), {})[1], "observe_only")

    def test_invalid_permission_policy_is_rejected_before_resolver(self):
        gate = DispatchGate()
        for permission in (None, [], {}, True, "owner", "Moderator"):
            calls = []
            with self.subTest(permission=permission):
                result = gate.evaluate(
                    profile(permission=permission), {"user_id": "viewer"},
                    permission_resolver=lambda *args: calls.append(args) or True,
                    now=1,
                )
                self.assertEqual(result, (False, "invalid_policy"))
                self.assertEqual(calls, [])

    def test_all_supported_permission_policies_reach_authorizer(self):
        for permission in ("everyone", "subscriber", "vip", "moderator", "broadcaster"):
            gate = DispatchGate()
            calls = []
            result = gate.evaluate(
                profile(permission=permission), {"user_id": "viewer"},
                permission_resolver=lambda requested, _: calls.append(requested) or True,
                now=1,
            )
            self.assertTrue(result[0], (permission, result))
            self.assertEqual(calls, [] if permission == "everyone" else [permission])

    def test_numeric_policy_requires_bounded_builtin_integers(self):
        class HostileInt(int):
            def __lt__(self, _other):
                raise AssertionError("numeric subclass comparison must not run")

        invalid = (
            True, -1, 86401, 1.5, "10", HostileInt(5),
        )
        for field in ("cooldown_seconds", "per_user_cooldown_seconds"):
            for value in invalid:
                with self.subTest(field=field, value=repr(value)):
                    p = profile(**{field: value})
                    self.assertEqual(DispatchGate().evaluate(p, {"user_id": "viewer"}, now=1),
                                     (False, "invalid_policy"))
                    self.assertEqual(DispatchGate().inspect(p, {"user_id": "viewer"}, now=1),
                                     (False, "invalid_policy"))
        for value in (True, 0, 121, 1.5, "2", HostileInt(2)):
            with self.subTest(rate_limit=value):
                p = profile(rate_limit_per_minute=value)
                self.assertEqual(DispatchGate().evaluate(p, {}, now=1),
                                 (False, "invalid_policy"))
                self.assertEqual(DispatchGate().inspect(p, {}, now=1),
                                 (False, "invalid_policy"))

    def test_invalid_numeric_policy_is_rejected_before_clock_callback(self):
        for method in ("reserve", "inspect"):
            calls = []
            gate = DispatchGate(clock=lambda: calls.append("clock") or 1)
            p = profile(cooldown_seconds=True)
            with self.subTest(method=method):
                result = getattr(gate, method)(p, {})
                self.assertEqual(result, (False, "invalid_policy", None) if method == "reserve"
                                 else (False, "invalid_policy"))
                self.assertEqual(calls, [])

    def test_invalid_numeric_policy_is_rejected_before_permission_resolution(self):
        class HostilePolicy:
            def __bool__(self):
                raise AssertionError("policy truthiness must not be evaluated")

        for method in ("reserve", "inspect"):
            calls = []
            resolver = lambda *args: calls.append(args) or True
            p = profile(permission="moderator", cooldown_seconds=HostilePolicy())
            gate = DispatchGate()
            with self.subTest(method=method):
                result = getattr(gate, method)(
                    p, {"user_id": "viewer"},
                    permission_resolver=resolver, now=1,
                )
                self.assertEqual(result, (False, "invalid_policy", None) if method == "reserve"
                                 else (False, "invalid_policy"))
                self.assertEqual(calls, [])

    def test_invalid_profile_identity_is_rejected_before_permission_resolution(self):
        for method in ("reserve", "inspect"):
            calls = []
            resolver = lambda *args: calls.append(args) or True
            p = profile(permission="moderator", id=" bad-id ")
            gate = DispatchGate()
            with self.subTest(method=method):
                result = getattr(gate, method)(
                    p, {}, permission_resolver=resolver, now=1
                )
                self.assertEqual(result, (False, "invalid_profile_identity", None) if method == "reserve"
                                 else (False, "invalid_profile_identity"))
                self.assertEqual(calls, [])

    def test_invalid_per_user_cooldown_never_evaluates_hostile_truthiness(self):
        class HostilePolicy:
            def __bool__(self):
                raise AssertionError("unvalidated cooldown truthiness must not run")

            def __gt__(self, _other):
                raise AssertionError("unvalidated cooldown comparison must not run")

        p = profile(per_user_cooldown_seconds=HostilePolicy())
        gate = DispatchGate()
        self.assertEqual(
            gate.reserve(p, {"user_id": "viewer"}, now=1),
            (False, "invalid_policy", None),
        )
        self.assertEqual(
            gate.inspect(p, {"user_id": "viewer"}, now=1),
            (False, "invalid_policy"),
        )

    def test_per_user_cooldown_requires_exact_provider_identity_only_when_enabled(self):
        gate = DispatchGate()
        p = profile(per_user_cooldown_seconds=0)
        self.assertEqual(gate.evaluate(p, {}, now=1), (True, "accepted"))
        p = profile(per_user_cooldown_seconds=10)
        for user_id in (None, "", " viewer", "viewer ", "x" * 257, 123, ["viewer"]):
            with self.subTest(user_id=repr(user_id)):
                self.assertEqual(
                    DispatchGate().evaluate(p, {"user_id": user_id}, now=1),
                    (False, "user_identity_missing"),
                )
        self.assertEqual(
            DispatchGate().evaluate(p, {"user_id": "provider-user-123"}, now=1),
            (True, "accepted"),
        )

    def test_numeric_policy_accepts_documented_boundaries(self):
        p = profile(cooldown_seconds=86400, per_user_cooldown_seconds=86400,
                    rate_limit_per_minute=120)
        self.assertEqual(DispatchGate().evaluate(p, {"user_id": "viewer"}, now=1),
                         (True, "accepted"))
        self.assertEqual(DispatchGate().inspect(p, {"user_id": "viewer"}, now=1),
                         (True, "eligible"))

    def test_timestamp_requires_builtin_numeric_type(self):
        class HostileFloat(float):
            def __float__(self):
                raise AssertionError("float subclass must not be coerced")

        gate = DispatchGate()
        self.assertEqual(gate.evaluate(profile(), {}, now=True),
                         (False, "invalid_policy"))
        self.assertEqual(gate.evaluate(profile(), {}, now=HostileFloat(1.0)),
                         (False, "invalid_policy"))
        self.assertEqual(gate.inspect(profile(), {}, now=HostileFloat(1.0)),
                         (False, "invalid_policy"))

    def test_dispatch_rejects_unsupported_and_non_string_modes(self):
        class HostileMode:
            def __eq__(self, _other):
                raise AssertionError("mode equality must not run")

        gate = DispatchGate()
        for mode in ("unknown", None, [], {}, HostileMode()):
            with self.subTest(mode=type(mode).__name__):
                self.assertEqual(
                    gate.evaluate(profile(mode=mode), {}, now=1),
                    (False, "invalid_policy"),
                )
        for mode in ("ai_prompt", "fixed_template", "built_in"):
            self.assertEqual(
                DispatchGate().evaluate(profile(mode=mode), {}, now=1),
                (True, "accepted"),
            )

    def test_dispatch_rejects_custom_profile_and_context_mappings_before_access(self):
        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("custom mapping must not be accessed")

        gate = DispatchGate()
        self.assertEqual(
            gate.evaluate(HostileDict(profile()), {}, now=1),
            (False, "invalid_profile"),
        )
        self.assertEqual(
            gate.evaluate(profile(), HostileDict(user_id="viewer"), now=1),
            (False, "invalid_context"),
        )
        self.assertEqual(gate.evaluate(profile(), {}, now=1), (True, "accepted"))

    def test_permission_policy_fails_closed_without_resolver(self):
        gate = DispatchGate()
        p = profile(permission="moderator")
        self.assertEqual(gate.evaluate(p, {"user_id": "u"})[1], "permission_unverified")
        self.assertEqual(gate.evaluate(p, {"user_id": "u"},
                                      permission_resolver=lambda *_: False)[1],
                         "permission_denied")
        self.assertTrue(gate.evaluate(p, {"user_id": "u"},
                                      permission_resolver=lambda *_: True, now=1)[0])

    def test_profile_and_per_user_cooldowns(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=5, per_user_cooldown_seconds=10)
        self.assertTrue(gate.evaluate(p, {"user_id": "alice"}, now=10)[0])
        self.assertEqual(gate.evaluate(p, {"user_id": "bob"}, now=11)[1], "cooldown")
        p["cooldown_seconds"] = 0
        self.assertEqual(gate.evaluate(p, {"user_id": "alice"}, now=11)[1],
                         "per_user_cooldown")
        self.assertTrue(gate.evaluate(p, {"user_id": "bob"}, now=11)[0])

    def test_missing_user_rejected_when_per_user_cooldown_enabled(self):
        gate = DispatchGate()
        self.assertEqual(gate.evaluate(
            profile(per_user_cooldown_seconds=2), {}, now=1)[1],
            "user_identity_missing")

    def test_noncanonical_or_non_scalar_actor_identity_is_rejected(self):
        gate = DispatchGate()
        configured = profile(per_user_cooldown_seconds=2)
        for user_id in (
            " alice", "alice ", "alice" + chr(10), "alice" + chr(127),
            "alice" + chr(0xD800),
        ):
            with self.subTest(user_id=repr(user_id)):
                self.assertEqual(
                    gate.evaluate(configured, {"user_id": user_id}, now=1)[1],
                    "user_identity_missing",
                )
        self.assertEqual(
            gate.evaluate(configured, {"user_id": "alice"}, now=1),
            (True, "accepted"),
        )

    def test_rate_limit_is_bounded_to_rolling_minute(self):
        gate = DispatchGate()
        p = profile(rate_limit_per_minute=2)
        self.assertTrue(gate.evaluate(p, {}, now=1)[0])
        self.assertTrue(gate.evaluate(p, {}, now=2)[0])
        self.assertEqual(gate.evaluate(p, {}, now=3)[1], "rate_limit")
        self.assertTrue(gate.evaluate(p, {}, now=62)[0])

    def test_rate_window_expires_stale_entries_after_clock_rollback(self):
        gate = DispatchGate()
        p = profile(rate_limit_per_minute=2)
        self.assertEqual(gate.evaluate(p, {}, now=100), (True, "accepted"))
        # A rollback appends a lower timestamp behind the future-dated entry.
        self.assertEqual(gate.evaluate(p, {}, now=50), (True, "accepted"))
        # At 111, the first entry is still in-window, but the second is stale.
        # Admission should prune the stale tail rather than count it forever.
        self.assertEqual(gate.evaluate(p, {}, now=111), (True, "accepted"))

    def test_reservation_blocks_concurrent_event_and_release_restores_budget(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)
        accepted, reason, token = gate.reserve(p, {}, now=100)
        self.assertEqual(reason, "reserved")
        self.assertEqual(gate.evaluate(p, {}, now=101)[1], "in_flight")
        self.assertTrue(gate.release(token))
        self.assertTrue(gate.evaluate(p, {}, now=101)[0])

    def test_concurrent_reservations_admit_only_one_event_per_profile(self):
        import threading

        gate = DispatchGate()
        p = profile(rate_limit_per_minute=120)
        barrier = threading.Barrier(16)
        results = []
        result_lock = threading.Lock()

        def submit(index):
            barrier.wait(timeout=2)
            result = gate.reserve(p, {"user_id": str(index)}, now=50)
            with result_lock:
                results.append(result)

        workers = [threading.Thread(target=submit, args=(index,)) for index in range(16)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=3)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        accepted = [result for result in results if result[0]]
        rejected = [result for result in results if not result[0]]
        self.assertEqual(len(accepted), 1)
        self.assertEqual(len(rejected), 15)
        self.assertTrue(all(result[1] == "in_flight" for result in rejected))
        self.assertTrue(gate.commit(accepted[0][2]))
        self.assertEqual(gate.evaluate(p, {}, now=51), (True, "accepted"))

    def test_commit_and_release_reject_non_opaque_tokens_without_hashing(self):
        class HostileToken:
            def __hash__(self):
                raise AssertionError("untrusted token must not be hashed")

        gate = DispatchGate()
        accepted, _, token = gate.reserve(
            profile(cooldown_seconds=10, rate_limit_per_minute=1), {}, now=100
        )
        self.assertTrue(accepted)
        for invalid in (None, [], {}, HostileToken(), object.__new__(type("TokenSubclass", (object,), {}))):
            with self.subTest(token_type=type(invalid).__name__):
                self.assertFalse(gate.commit(invalid))
                self.assertFalse(gate.release(invalid))
        self.assertEqual(gate.evaluate(profile(), {}, now=101)[1], "in_flight")
        self.assertTrue(gate.release(token))
        self.assertFalse(gate.commit(token))
        self.assertFalse(gate.release(token))

    def test_release_restores_prior_committed_cooldown_and_rate_history(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=3)
        self.assertEqual(gate.evaluate(p, {}, now=10), (True, "accepted"))
        # Temporarily remove cooldown so the later reservation can be created;
        # release must restore the prior committed timestamp, not erase it.
        p["cooldown_seconds"] = 0
        accepted, reason, token = gate.reserve(p, {}, now=15)
        self.assertTrue(accepted)
        self.assertEqual(reason, "reserved")
        self.assertEqual(gate.evaluate(p, {}, now=16)[1], "in_flight")
        self.assertTrue(gate.release(token))
        self.assertFalse(gate.release(token))
        p["cooldown_seconds"] = 10
        self.assertEqual(gate.evaluate(p, {}, now=16)[1], "cooldown")
        self.assertEqual(gate.evaluate(p, {}, now=20), (True, "accepted"))

    def test_commit_keeps_cooldown_and_rate_limit_consumed(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)
        accepted, _, token = gate.reserve(p, {}, now=100)
        self.assertTrue(accepted)
        self.assertTrue(gate.commit(token))
        self.assertEqual(gate.evaluate(p, {}, now=101)[1], "cooldown")



    def test_inspect_reports_cooldown_rate_limit_and_permissions_without_mutating(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10, rate_limit_per_minute=1)
        self.assertEqual(gate.inspect(p, {}, now=10), (True, "eligible"))
        self.assertEqual(gate.evaluate(p, {}, now=10), (True, "accepted"))
        self.assertEqual(gate.inspect(p, {}, now=11), (False, "cooldown"))
        p["cooldown_seconds"] = 0
        self.assertEqual(gate.inspect(p, {}, now=11), (False, "rate_limit"))
        p["permission"] = "moderator"
        self.assertEqual(gate.inspect(p, {}, now=12), (False, "permission_unverified"))
        self.assertEqual(
            gate.inspect(p, {"roles": ["viewer"]},
                         permission_resolver=lambda *_: False, now=12),
            (False, "permission_denied"),
        )
        self.assertEqual(
            gate.inspect(p, {"roles": ["moderator"]},
                         permission_resolver=lambda *_: True, now=12),
            (False, "rate_limit"),
        )

    def test_inspect_matches_reserve_after_clock_moves_backwards(self):
        gate = DispatchGate()
        p = profile(rate_limit_per_minute=1)
        self.assertEqual(gate.evaluate(p, {}, now=100), (True, "accepted"))
        # The retained event is in the future relative to this observation.
        # Admission conservatively counts it, so inspection must do likewise.
        self.assertEqual(gate.inspect(p, {}, now=99), (False, "rate_limit"))
        self.assertEqual(gate.reserve(p, {}, now=99)[:2], (False, "rate_limit"))

    def test_inspect_accounts_for_profile_and_user_capacity_without_mutating(self):
        profile_gate = DispatchGate(max_profiles=1, max_users=4)
        first = profile(id="first")
        second = profile(id="second")
        accepted, _, token = profile_gate.reserve(first, {}, now=1)
        self.assertTrue(accepted)
        self.assertEqual(profile_gate.inspect(second, {}, now=2), (False, "capacity"))
        self.assertTrue(profile_gate.commit(token))
        # The committed profile is evictable, so a new profile can be admitted.
        self.assertEqual(profile_gate.inspect(second, {}, now=2), (True, "eligible"))

        user_gate = DispatchGate(max_profiles=4, max_users=1)
        accepted, _, token = user_gate.reserve(
            profile(id="first", per_user_cooldown_seconds=10),
            {"user_id": "alice"}, now=1,
        )
        self.assertTrue(accepted)
        self.assertEqual(
            user_gate.inspect(
                profile(id="second", per_user_cooldown_seconds=10),
                {"user_id": "bob"}, now=2,
            ),
            (False, "capacity"),
        )
        self.assertTrue(user_gate.release(token))
        self.assertEqual(
            user_gate.inspect(
                profile(id="second", per_user_cooldown_seconds=10),
                {"user_id": "bob"}, now=2,
            ),
            (True, "eligible"),
        )

    def test_inspect_does_not_reserve_or_consume_cooldown(self):
        gate = DispatchGate()
        p = profile(cooldown_seconds=10)
        self.assertEqual(gate.inspect(p, {}, now=10), (True, "eligible"))
        self.assertEqual(gate.inspect(p, {}, now=10), (True, "eligible"))
        self.assertEqual(gate.evaluate(p, {}, now=10), (True, "accepted"))

    def test_non_finite_timestamps_are_rejected_without_reserving_capacity(self):
        gate = DispatchGate()
        p = profile()
        for timestamp in (float("nan"), float("inf"), float("-inf")):
            accepted, reason, token = gate.reserve(p, {}, now=timestamp)
            self.assertFalse(accepted)
            self.assertEqual(reason, "invalid_policy")
            self.assertIsNone(token)
        self.assertTrue(gate.evaluate(p, {}, now=1)[0])

    def test_non_finite_clock_output_fails_closed(self):
        for timestamp in (float("nan"), float("inf"), float("-inf")):
            gate = DispatchGate(clock=lambda value=timestamp: value)
            accepted, reason, token = gate.reserve(profile(), {})
            self.assertFalse(accepted)
            self.assertEqual(reason, "invalid_policy")
            self.assertIsNone(token)

    def test_permission_resolver_exception_fails_closed(self):
        gate = DispatchGate()
        def broken(*_):
            raise RuntimeError("unavailable")
        self.assertEqual(gate.evaluate(profile(permission="vip"), {},
                                            permission_resolver=broken)[1],
                         "permission_unverified")

    def test_permission_resolver_errors_fail_closed_in_reserve_and_inspect(self):
        gate = DispatchGate()
        def broken(*_):
            raise RuntimeError("sensitive resolver detail")
        p = profile(permission="moderator")
        self.assertEqual(
            gate.reserve(p, {}, permission_resolver=broken),
            (False, "permission_unverified", None),
        )
        self.assertEqual(
            gate.inspect(p, {}, permission_resolver=broken),
            (False, "permission_unverified"),
        )
        # A failed authorization lookup must not reserve cooldown/rate capacity.
        self.assertEqual(gate.evaluate(
            profile(), {}, now=1), (True, "accepted"))

    def test_process_control_exceptions_from_permission_resolver_propagate(self):
        gate = DispatchGate()
        def stopping(*_):
            raise SystemExit("shutdown")
        p = profile(permission="moderator")
        for operation in (gate.reserve, gate.inspect):
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(SystemExit, "shutdown"):
                operation(p, {}, permission_resolver=stopping)


    def test_oversized_integer_timestamps_fail_closed_without_raising(self):
        gate = DispatchGate(clock=lambda: 1.0)
        huge = 10 ** 10_000
        for operation in (
            lambda: gate.reserve(profile(), {}, now=huge),
            lambda: gate.inspect(profile(), {}, now=huge),
            lambda: gate.evaluate(profile(), {}, now=huge),
            lambda: gate.dispatch(profile(), {}, lambda _: True, now=huge),
        ):
            with self.subTest(operation=operation):
                result = operation()
                self.assertEqual(result[0], False)
                self.assertEqual(result[1], "invalid_policy")



    def test_clock_failures_fail_closed_for_reserve_and_inspect(self):
        def broken_clock():
            raise RuntimeError("clock backend unavailable")

        gate = DispatchGate(clock=broken_clock)
        self.assertEqual(gate.reserve(profile(), {}), (False, "invalid_policy", None))
        self.assertEqual(gate.inspect(profile(), {}), (False, "invalid_policy"))
        self.assertEqual(gate.evaluate(profile(), {}), (False, "invalid_policy"))
        self.assertEqual(gate.dispatch(profile(), {}, lambda _: True),
                         (False, "invalid_policy", None))



if __name__ == "__main__":
    unittest.main()
