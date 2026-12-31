"""Tests for native command/redeem profile validation and response RNG."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_redeem_profiles import (
    EventRollStore, ProfileStore, generate_random_values, render_template,
    validate_profile, validate_rng_sources,
)


class CommandRedeemProfileTests(unittest.TestCase):
    def profile(self, **changes):
        value = {"id": "twitch:123456:command:pp", "kind": "command", "display_name": "!pp",
                 "enabled": True,
                 "mode": "fixed_template", "template": "{user}: {random.length} cm",
                 "random_values": [{"name": "length", "minimum": 1, "maximum": 30}]}
        value.update(changes)
        return validate_profile(value)

    def test_template_supports_twitch_redemption_attribution_placeholders(self):
        context = {
            "user": "Viewer", "user_id": "123456",
            "redeemer_user_id": "123456", "redeemer_login": "viewer_login",
            "redeemer_display_name": "Viewer Name", "redemption_id": "redemption-uuid",
            "redeemed_at": "2026-12-24T12:00:00Z", "reward": "Hydrate",
            "reward_cost": 100, "input": "blue", "channel": "streamer",
        }
        rendered = render_template(
            "{redeemer_display_name} (@{redeemer_login}, {redeemer_user_id}) "
            "redeemed {reward} [{redemption_id}] for {reward_cost}: {input} at {redeemed_at}",
            context, {},
        )
        self.assertEqual(
            rendered,
            "Viewer Name (@viewer_login, 123456) redeemed Hydrate [redemption-uuid] "
            "for 100: blue at 2026-12-24T12:00:00Z",
        )

    def test_profiles_default_to_disabled_and_observe_only(self):
        profile = validate_profile({"id": "twitch:redeem:reward-1", "kind": "redeem",
                                    "display_name": "Mystery reward"})
        self.assertFalse(profile["enabled"])
        self.assertEqual(profile["mode"], "observe_only")

    def test_profiles_expose_provider_account_and_resource_identity(self):
        scoped = validate_profile({
            "id": "twitch:123456:command:greet", "kind": "command",
            "display_name": "!greet",
        })
        self.assertEqual(scoped["identity_provider"], "twitch")
        self.assertEqual(scoped["account_id"], "123456")
        self.assertEqual(scoped["resource_id"], "greet")
        self.assertEqual(scoped["identity_scope"], "account_scoped")
        legacy = validate_profile({
            "id": "twitch:command:pp", "kind": "command", "display_name": "!pp",
        })
        self.assertEqual(legacy["identity_scope"], "legacy_unscoped")
        retired = validate_profile({
            "id": "legacy:command:provider-42", "kind": "command",
            "display_name": "!hello",
        })
        self.assertEqual(retired["identity_provider"], "legacy")
        self.assertEqual(retired["identity_scope"], "legacy_unscoped")

    def test_profile_identity_metadata_cannot_be_spoofed(self):
        base = {
            "id": "twitch:123456:command:greet", "kind": "command",
            "display_name": "!greet", "identity_provider": "twitch",
            "account_id": "123456", "resource_id": "greet",
            "identity_scope": "account_scoped",
        }
        self.assertEqual(validate_profile(base)["account_id"], "123456")
        with self.assertRaisesRegex(ValueError, "metadata"):
            validate_profile({**base, "account_id": "999999"})

    def test_enabled_legacy_profile_requires_account_scoped_migration(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            with self.assertRaisesRegex(ValueError, "unscoped legacy profile"):
                store.save({
                    "id": "twitch:command:pp", "kind": "command",
                    "display_name": "!pp", "enabled": True,
                }, 0)
            saved = store.save({
                "id": "twitch:123456:command:pp", "kind": "command",
                "display_name": "!pp", "enabled": True,
            }, 0)
            self.assertEqual(saved["profiles"][0]["account_id"], "123456")

    def test_profile_store_disables_legacy_unscoped_profiles_when_loading(self):
        import json
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 4,
                "profiles": [{
                    "id": "twitch:command:old", "kind": "command",
                    "display_name": "!old", "enabled": True,
                }],
            }), encoding="utf-8")
            path.chmod(0o600)
            profile = ProfileStore(path).snapshot()["profiles"][0]
            self.assertFalse(profile["enabled"])
            self.assertEqual(profile["identity_scope"], "legacy_unscoped")

    def test_profile_store_reads_one_item_without_mutating_other_profiles(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            first = {"id": "twitch:123:command:one", "kind": "command", "display_name": "!one"}
            second = {"id": "twitch:456:redeem:two", "kind": "redeem", "display_name": "Two"}
            store.save(first, 0)
            store.save(second, 1)
            item = store.get("redeem", second["id"])
            self.assertEqual(item["account_id"], "456")
            self.assertIsNone(store.get("command", "twitch:999:command:missing"))
            self.assertEqual(store.snapshot()["revision"], 2)


    def test_profile_store_rejects_unhashable_kind_and_state_inputs(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            profile_id = "twitch:123:command:hello"
            for invalid_kind in ([], {}, ["command"]):
                with self.subTest(operation="get", kind=invalid_kind), self.assertRaises(ValueError):
                    store.get(invalid_kind, profile_id)
                with self.subTest(operation="set_enabled", kind=invalid_kind), self.assertRaises(ValueError):
                    store.set_enabled(invalid_kind, profile_id, "Enabled", 0)
                with self.subTest(operation="delete", kind=invalid_kind), self.assertRaises(ValueError):
                    store.delete(invalid_kind, profile_id, 0)
            for invalid_state in ([], {}, ["Enabled"], None, 1):
                with self.subTest(state=invalid_state), self.assertRaises(ValueError):
                    store.set_enabled("command", profile_id, invalid_state, 0)
            self.assertEqual(store.snapshot()["revision"], 0)

    def test_rng_integer_bounds_are_inclusive_and_unbiased_source_is_used(self):
        sources = [{"name": "roll", "minimum": 2, "maximum": 4}]
        with patch("command_redeem_profiles.secrets.randbelow", return_value=2) as randbelow:
            self.assertEqual(generate_random_values(sources), {"roll": 4})
            randbelow.assert_called_once_with(3)

    def test_decimal_precision_and_formatting(self):
        sources = [{"name": "score", "minimum": 1.2, "maximum": 1.8,
                    "type": "decimal", "precision": 1}]
        with patch("command_redeem_profiles.secrets.randbelow", return_value=3):
            self.assertEqual(generate_random_values(sources), {"score": 1.5})

    def test_multiple_named_random_values(self):
        sources = [{"name": "a", "minimum": 0, "maximum": 1},
                   {"name": "b", "minimum": 10, "maximum": 20}]
        with patch("command_redeem_profiles.secrets.randbelow", side_effect=[0, 10]):
            self.assertEqual(generate_random_values(sources), {"a": 0, "b": 20})

    def test_invalid_ranges_names_precision_and_duplicate_names_rejected(self):
        cases = [
            [{"name": "x", "minimum": 2, "maximum": 1}],
            [{"name": "1bad", "minimum": 0, "maximum": 1}],
            [{"name": "x", "minimum": 0, "maximum": 1, "type": "decimal", "precision": 99}],
            [{"name": "x", "minimum": 0, "maximum": 1}, {"name": "X", "minimum": 0, "maximum": 1}],
        ]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rng_sources(value)

    def test_decimal_bounds_must_match_configured_precision(self):
        with self.assertRaisesRegex(ValueError, "representable"):
            validate_rng_sources([{
                "name": "score", "minimum": 1.23, "maximum": 2.0,
                "type": "decimal", "precision": 1,
            }])

    def test_event_roll_store_syncs_file_and_directory_once_each(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.os.fsync", wraps=__import__("os").fsync) as sync:
                store.values_for_event(profile, "provider-event-sync")
            self.assertEqual(sync.call_count, 2)

    def test_event_roll_directory_fsync_failure_keeps_committed_retry_value(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            real_fsync = __import__("os").fsync
            calls = 0

            def fail_directory_sync(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("directory sync unavailable")
                return real_fsync(fd)

            with patch("command_redeem_profiles.os.fsync", side_effect=fail_directory_sync):
                with self.assertWarnsRegex(RuntimeWarning, "durability is uncertain"):
                    first = store.values_for_event(profile, "provider-event-fsync-failure")

            with patch("command_redeem_profiles.secrets.randbelow", side_effect=AssertionError("retry rerolled")):
                second = store.values_for_event(profile, "provider-event-fsync-failure")
            self.assertEqual(second, first)
            self.assertEqual(calls, 2)

    def test_event_roll_store_sets_private_file_mode_once(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.os.fchmod", wraps=__import__("os").fchmod) as chmod:
                store.values_for_event(profile, "provider-event-mode")
            self.assertEqual(chmod.call_count, 1)
            self.assertEqual(chmod.call_args.args[1], 0o600)

    def test_event_roll_store_skips_directory_fsync_on_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.os.name", "nt"):
                with patch("command_redeem_profiles.os.fsync", wraps=__import__("os").fsync) as sync:
                    store._write({"command:event": {"roll": 4}})
            self.assertEqual(sync.call_count, 1)
            self.assertTrue(store.path.exists())

    def test_event_roll_cache_rejects_control_and_unencodable_event_ids(self):
        profile = self.profile(
            id="twitch:123456:command:roll", display_name="!roll",
            random_values=[{
                "name": "roll", "type": "integer", "minimum": 1, "maximum": 6,
                "precision": 0,
            }],
        )
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            class TextSubclass(str):
                pass

            for event_id in (
                "event\nforged", "event\x7f", "event\ud800", " event ", "",
                "é" * 129, TextSubclass("event-subclass"),
            ):
                with self.subTest(event_id=repr(event_id)):
                    with self.assertRaisesRegex(ValueError, "provider event id"):
                        store.values_for_event(profile, event_id)
            # Rejected identities must not poison the cache or prevent later valid retries.
            first = store.values_for_event(profile, "event-valid")
            self.assertEqual(store.values_for_event(profile, "event-valid"), first)

    def test_retry_reuses_persisted_value_for_same_event(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", return_value=7) as roll:
                first = store.values_for_event(profile, "provider-event-123")
                second = store.values_for_event(profile, "provider-event-123")
            self.assertEqual(first, second)
            roll.assert_called_once()

    def test_retry_reuses_roll_when_profile_identity_casing_changes(self):
        profile = self.profile()
        renamed_case = dict(profile, id="twitch:123456:command:PP")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            with patch("command_redeem_profiles.secrets.randbelow", return_value=7) as roll:
                first = store.values_for_event(profile, "provider-event-123")
                second = store.values_for_event(renamed_case, "provider-event-123")
            self.assertEqual(first, second)
            roll.assert_called_once()
            cache = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                list(cache),
                ["command:twitch:123456:command:pp:provider-event-123"],
            )

    def test_retry_migrates_legacy_case_sensitive_roll_key(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            legacy_key = "command:" + profile["id"] + ":provider-event-123"
            path.write_text(json.dumps({legacy_key: {"length": 7}}), encoding="utf-8")
            path.chmod(0o600)
            changed_case = self.profile(id="twitch:123456:command:PP")
            with patch("command_redeem_profiles.secrets.randbelow") as roll:
                result = store.values_for_event(changed_case, "provider-event-123")
            self.assertEqual(result, {"length": 7})
            roll.assert_not_called()
            cache = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                list(cache),
                ["command:twitch:123456:command:pp:provider-event-123"],
            )

    def test_retry_rejects_corrupted_or_out_of_range_cached_values(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            key = "command:" + profile["id"] + ":provider-event"
            for invalid in ({"length": True}, {"length": 999}, {"unexpected": 4}, []):
                path.write_text(__import__("json").dumps({key: invalid}), encoding="utf-8")
                path.chmod(0o600)
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    store.values_for_event(profile, "provider-event")

    def test_event_roll_store_rejects_duplicate_keys_and_nonstandard_numbers(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            key = "command:" + profile["id"] + ":provider-event"
            invalid_documents = (
                '{"' + key + '":{"length":1},"' + key + '":{"length":2}}',
                '{"' + key + '":{"length":1,"length":2}}',
                '{"' + key + '":{"length":NaN}}',
                '{"' + key + '":{"length":Infinity}}',
                '{"' + key + '":{"length":-Infinity}}',
            )
            for document in invalid_documents:
                path.write_text(document, encoding="utf-8")
                path.chmod(0o600)
                with self.subTest(document=document), self.assertRaisesRegex(ValueError, "corrupt"):
                    store.values_for_event(profile, "provider-event")

    def test_retry_rejects_cached_values_with_wrong_decimal_precision(self):
        profile = self.profile(random_values=[{
            "name": "score", "minimum": 1.0, "maximum": 2.0,
            "type": "decimal", "precision": 1,
        }])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            key = "command:" + profile["id"] + ":event-decimal"
            path.write_text(__import__("json").dumps({key: {"score": 1.23}}), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                store.values_for_event(profile, "event-decimal")

    def test_distinct_events_get_fresh_rolls(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", side_effect=[1, 2]):
                self.assertNotEqual(store.values_for_event(profile, "event-1"),
                                    store.values_for_event(profile, "event-2"))

    def test_preview_rerolls_without_persisting_or_sending(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", side_effect=[1, 2]):
                first = store.values_for_event(profile, "preview", preview=True)
                second = store.values_for_event(profile, "preview", preview=True)
            self.assertNotEqual(first, second)
            self.assertFalse((Path(directory) / "rolls.json").exists())

    def test_profile_store_secures_parent_directory_and_rejects_symlink_parent(self):
        import os
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "profiles"
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            store = ProfileStore(parent / "profiles.json")
            store.snapshot()
            if os.name == "posix":
                self.assertEqual(parent.stat().st_mode & 0o777, 0o700)

            target = Path(directory) / "target"
            target.mkdir()
            link = Path(directory) / "linked"
            link.symlink_to(target, target_is_directory=True)
            unsafe = ProfileStore(link / "profiles.json")
            with self.assertRaisesRegex(OSError, "Unsafe command/redeem profile directory"):
                unsafe.snapshot()

    def test_profile_store_skips_directory_fsync_on_windows(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            document = {"schema_version": 1, "revision": 0, "profiles": []}
            with patch("command_redeem_profiles.os.name", "nt"):
                with patch("command_redeem_profiles.os.fsync", wraps=__import__("os").fsync) as sync:
                    store._write(document)
            self.assertEqual(sync.call_count, 1)
            self.assertTrue(store.path.exists())

    def test_profile_store_rejects_ambiguous_and_nonstandard_json(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            store = ProfileStore(path)
            documents = (
                '{"schema_version":1,"schema_version":1,"revision":0,"profiles":[]}',
                '{"schema_version":1,"revision":0,"profiles":[{"id":"twitch:1:command:a","id":"twitch:1:command:b","kind":"command","display_name":"!a"}]}',
                '{"schema_version":true,"revision":0,"profiles":[]}',
                '{"schema_version":1.0,"revision":0,"profiles":[]}',
                '{"schema_version":1,"revision":0,"profiles":[],"ignored":NaN}',
                '{"schema_version":1,"revision":0,"profiles":[],"ignored":Infinity}',
                '{"schema_version":1,"revision":0,"profiles":[],"ignored":-Infinity}',
            )
            for document in documents:
                path.write_text(document, encoding="utf-8")
                path.chmod(0o600)
                with self.subTest(document=document), self.assertRaisesRegex(ValueError, "unreadable|invalid"):
                    store.snapshot()

    def test_profile_store_rejects_oversized_document_before_json_parse(self):
        from command_redeem_profiles import MAX_PROFILE_DOCUMENT_BYTES, ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_bytes(b" " * (MAX_PROFILE_DOCUMENT_BYTES + 1))
            path.chmod(0o600)
            store = ProfileStore(path)
            with self.assertRaisesRegex(ValueError, "size limit"):
                store.snapshot()

    def test_profile_store_directory_fsync_failure_reports_uncertain_durability_after_commit(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            store = ProfileStore(path)
            profile = self.profile()
            real_fsync = __import__("os").fsync
            calls = 0

            def fail_directory_sync(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("directory sync unavailable")
                return real_fsync(fd)

            with patch("command_redeem_profiles.os.fsync", side_effect=fail_directory_sync):
                with self.assertWarnsRegex(RuntimeWarning, "durability is uncertain"):
                    saved = store.save(profile, 0)

            self.assertEqual(saved["revision"], 1)
            persisted = ProfileStore(path).snapshot()
            self.assertEqual(persisted["revision"], 1)
            self.assertEqual(persisted["profiles"], saved["profiles"])

    def test_profile_store_saves_with_revision_and_rejects_stale_editor(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            first = store.save(self.profile(), 0)
            self.assertEqual(first["revision"], 1)
            with self.assertRaises(RuntimeError):
                store.save(self.profile(display_name="stale edit"), 0)
            self.assertEqual(store.snapshot()["profiles"][0]["display_name"], "!pp")

    def test_disable_all_atomically_disables_active_profiles_and_preserves_revision_on_noop(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            first = self.profile()
            second = self.profile(id="twitch:123456:command:second", display_name="!second")
            saved = store.save(first, 0)
            saved = store.save(second, saved["revision"])
            disabled, count = store.disable_all(saved["revision"])
            self.assertEqual(count, 2)
            self.assertEqual(disabled["revision"], saved["revision"] + 1)
            self.assertFalse(any(profile["enabled"] for profile in disabled["profiles"]))
            unchanged, count = store.disable_all(disabled["revision"])
            self.assertEqual(count, 0)
            self.assertEqual(unchanged["revision"], disabled["revision"])

    def test_disable_all_rejects_stale_revision_without_mutation(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            saved = store.save(self.profile(), 0)
            with self.assertRaises(RuntimeError):
                store.disable_all(0)
            snapshot = store.snapshot()
            self.assertEqual(snapshot["revision"], saved["revision"])
            self.assertTrue(snapshot["profiles"][0]["enabled"])

    def test_profile_store_deletes_only_local_profile_and_checks_revision(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            saved = store.save(self.profile(), 0)
            deleted = store.delete("command", "twitch:123456:command:pp", saved["revision"])
            self.assertEqual(deleted["profiles"], [])
            self.assertEqual(deleted["revision"], 2)

    def test_template_accepts_only_allowlisted_context_and_rng_placeholders(self):
        result = render_template("Hi {user}, result={random.length}", {"user": "viewer"},
                                 {"length": 12})
        self.assertEqual(result, "Hi viewer, result=12")
        with self.assertRaises(ValueError):
            render_template("{unknown}", {}, {})

    def test_template_rejects_non_finite_or_unbounded_random_values(self):
        for value in (float("nan"), float("inf"), float("-inf"), 1_000_000_001):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render_template("{random.roll}", {}, {"roll": value})

    def test_template_rejects_non_scalar_or_non_finite_context_values(self):
        for value in ({"nested": "object"}, ["list"], float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render_template("{user}", {"user": value}, {})

    def test_builtin_profiles_require_allowlisted_handler(self):
        base = {"id": "twitch:123:command:greet", "kind": "command",
                "display_name": "!greet", "mode": "built_in"}
        with self.assertRaises(ValueError):
            validate_profile(base)
        with self.assertRaises(ValueError):
            validate_profile({**base, "handler": "arbitrary.python"})
        self.assertEqual(validate_profile({**base, "handler": "greet_user"})["handler"],
                         "greet_user")

    def test_bulk_profile_import_is_atomic_merges_and_forces_disabled(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            first = self.profile()
            saved = store.save(first, 0)
            changed = {**first, "display_name": "!changed", "enabled": True}
            second = self.profile(id="twitch:123456:command:other", display_name="!other",
                                  enabled=True)
            imported = store.import_disabled([changed, second], saved["revision"])
            self.assertEqual(imported["revision"], saved["revision"] + 1)
            self.assertEqual(len(imported["profiles"]), 2)
            self.assertEqual(imported["profiles"][0]["display_name"], "!changed")
            self.assertFalse(any(profile["enabled"] for profile in imported["profiles"]))

    def test_bulk_profile_import_is_idempotent_when_profiles_are_unchanged(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            profile = {**self.profile(), "enabled": False}
            first = store.import_disabled([profile], 0)
            persisted = (Path(directory) / "profiles.json").read_bytes()
            second = store.import_disabled([profile], first["revision"])
            self.assertEqual(second["revision"], first["revision"])
            self.assertEqual(second["profiles"], first["profiles"])
            self.assertEqual((Path(directory) / "profiles.json").read_bytes(), persisted)

    def test_bulk_profile_import_rejects_duplicates_without_mutation(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            profile = self.profile()
            with self.assertRaisesRegex(ValueError, "duplicate"):
                store.import_disabled([profile, profile], 0)
            self.assertEqual(store.snapshot()["revision"], 0)
            self.assertEqual(store.snapshot()["profiles"], [])

    def test_bulk_profile_import_rejects_stale_revision_without_mutation(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            store.save(self.profile(), 0)
            with self.assertRaises(RuntimeError):
                store.import_disabled([self.profile()], 0)
            self.assertEqual(store.snapshot()["revision"], 1)

if __name__ == "__main__":
    unittest.main()


class ProfileStoreExportTests(unittest.TestCase):
    def test_export_is_portable_and_does_not_expose_revision_or_mutate_profiles(self):
        from command_redeem_profiles import ProfileStore
        profile = {"id": "twitch:123:command:hello", "kind": "command",
                   "display_name": "!hello", "mode": "fixed_template",
                   "template": "Hello!", "enabled": True}
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            saved = store.save(profile, 0)
            exported = store.export_document()
            self.assertEqual(exported["schema_version"], 1)
            self.assertEqual(exported["profile_count"], 1)
            self.assertEqual(exported["profiles"], saved["profiles"])
            self.assertNotIn("revision", exported)
            self.assertTrue(store.get("command", "twitch:123:command:hello")["enabled"])
