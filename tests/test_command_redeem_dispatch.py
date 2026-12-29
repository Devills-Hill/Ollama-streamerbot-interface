"""Tests for strict Streamer.bot command event adapters."""
import unittest

from command_redeem_dispatch import (
    build_command_context, resolve_command_profile, validate_command_triggered,
)


class CommandTriggeredAdapterTests(unittest.TestCase):
    def event(self, **changes):
        value = {
            "id": "command-resource-id",
            "name": "!hello",
            "command": "!hello",
            "message": "hello there",
            "counter": 3,
            "userCounter": 2,
            "FirstMessage": False,
            "ReturningChatter": True,
            "user": {
                "id": "viewer-1", "name": "viewer", "display": "Viewer",
                "type": "twitch", "role": 1, "subscribed": True,
            },
        }
        value.update(changes)
        return value

    def test_valid_event_preserves_invoking_user_and_untrusted_input(self):
        result = validate_command_triggered(self.event())
        context = build_command_context(result, {"roll": 8})
        self.assertEqual(context["user"], "Viewer")
        self.assertEqual(context["user_id"], "viewer-1")
        self.assertEqual(context["user_name"], "viewer")
        self.assertEqual(context["user_type"], "twitch")
        self.assertEqual(context["command_resource_id"], "command-resource-id")
        self.assertEqual(context["input"], "hello there")
        missing_id = build_command_context(self.event(id=None))
        self.assertEqual(missing_id["command_resource_id"], "")
        self.assertEqual(context["random_values"], {"roll": 8})
        self.assertIsNone(context["first_message_timestamp"])

    def test_first_message_timestamp_is_preserved_in_typed_context(self):
        timestamp = "2026-12-26T20:15:30Z"
        context = build_command_context(self.event(FirstMessageTimestamp=timestamp))
        self.assertEqual(context["first_message_timestamp"], timestamp)

    def test_first_message_timestamp_requires_valid_timezone_aware_iso8601(self):
        for value in (
            "https://example.com", "not-a-timestamp", "2026-12-26T20:15:30",
            "2026-12-26", "2026-12-26 20:15:30Z",
            "2026-W52-6T20:15:30Z", "2026-12-26T20:15:30+01:00:00",
            "2026-12-26T20:15:30,5Z",
            "2026-12-26T20:15:30\\x5Z",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_command_triggered(self.event(FirstMessageTimestamp=value))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(FirstMessageTimestamp="x" * 101))
        for value in (
            "2026-12-26T20:15:30Z",
            "2026-12-26T21:15:30+01:00",
            "2026-12-26T20:15:30.5Z",
            "2026-12-26T20:15:30.123456+01:00",
            "2026-12-26t20:15:30z",
            "2026-12-26t20:15:30.5z",
            "2026-12-26T20:15:30.5z",
        ):
            with self.subTest(value=value):
                self.assertEqual(
                    build_command_context(self.event(FirstMessageTimestamp=value))[
                        "first_message_timestamp"
                    ],
                    value,
                )

    def test_random_values_are_bounded_typed_and_copied(self):
        source = {"roll_1": 8, "decimal": 1.25}
        context = build_command_context(self.event(), source)
        source["roll_1"] = 99
        self.assertEqual(context["random_values"], {"roll_1": 8, "decimal": 1.25})
        for invalid in (
            {"bad-name": 1}, {"roll": True}, {"roll": float("inf")},
            {"roll": float("nan")}, {"roll": 1_000_000_001}, {"roll": 10 ** 1_000},
            {f"roll_{index}": index for index in range(33)},
        ):
            with self.subTest(invalid=repr(invalid)), self.assertRaises(ValueError):
                build_command_context(self.event(), invalid)

    def test_nullable_user_is_not_replaced_with_another_identity(self):
        context = build_command_context(self.event(user=None))
        self.assertEqual(context["user"], "")
        self.assertEqual(context["user_id"], "")
        self.assertEqual(context["user_name"], "")
        self.assertEqual(context["user_type"], "")

    def test_rejects_undeclared_root_and_user_properties(self):
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(broadcaster={"name": "owner"}))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(user={"name": "viewer", "moderator": True}))

    def test_rejects_negative_and_oversized_counters(self):
        for field in ("counter", "userCounter"):
            for value in (-1, 2_147_483_648):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate_command_triggered(self.event(**{field: value}))
        self.assertEqual(validate_command_triggered(
            self.event(counter=0, userCounter=2_147_483_647)
        )["counter"], 0)

    def test_rejects_boolean_as_integer_and_non_boolean_flags(self):
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(counter=True))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(FirstMessage=1))

    def test_rejects_invalid_user_role_and_overlong_strings(self):
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(user={"role": 5}))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(counter=None))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(message="x" * 501))

    def test_redacts_links_and_emails(self):
        result = validate_command_triggered(self.event(message="visit https://example.com or a@b.com"))
        self.assertEqual(result["message"], "visit [link] or [email]")

    def test_redacts_bare_domains_and_paths_without_redacting_email_domains(self):
        result = validate_command_triggered(self.event(
            message="visit example.org/path and www.example.net or viewer@example.com"
        ))
        self.assertEqual(result["message"], "visit [link] and [link] or [email]")

    def test_profile_resolution_requires_one_exact_match(self):
        profiles = [
            {"kind": "command", "id": "a", "display_name": "!hello"},
            {"kind": "redeem", "id": "b", "display_name": "!hello"},
        ]
        self.assertEqual(resolve_command_profile(self.event(id=None), profiles), profiles[0])
        self.assertIsNone(resolve_command_profile(self.event(id=None), profiles + [
            {"kind": "command", "id": "c", "display_name": "!HELLO"}
        ]))

    def test_profile_resolution_prefers_canonical_provider_resource_id(self):
        profile = {"kind": "command", "id": "streamerbot:command:42",
                   "display_name": "!hello"}
        self.assertIs(resolve_command_profile(
            self.event(id="42", command="!different"), [profile]), profile)
        self.assertIsNone(resolve_command_profile(
            self.event(id="unknown", command="!hello"), [profile]))

    def test_profile_resolution_ignores_malformed_stored_identity_fields(self):
        valid = {"kind": "command", "id": "streamerbot:command:42",
                 "display_name": "!hello"}
        malformed_ids = [
            {"kind": "command", "id": " streamerbot:command:42", "display_name": "!hello"},
            {"kind": "command", "id": "streamerbot:command:42 ", "display_name": "!hello"},
            {"kind": "command", "id": "x" * 257, "display_name": "!hello"},
            {"kind": "command", "id": "streamerbot:command:42\\ud800", "display_name": "!hello"},
        ]
        self.assertIs(resolve_command_profile(
            self.event(id="42"), malformed_ids + [valid]), valid)
        malformed_labels = [
            {"kind": "command", "id": "bad-1", "display_name": " !hello"},
            {"kind": "command", "id": "bad-2", "display_name": "!hello "},
            {"kind": "command", "id": "bad-3", "display_name": "!hello\\x7f"},
            {"kind": "command", "id": "bad-4", "display_name": "x" * 161},
        ]
        self.assertIs(resolve_command_profile(
            self.event(id=None), malformed_labels + [valid]), valid)
        self.assertIsNone(resolve_command_profile(
            self.event(id="42"), malformed_ids))

    def test_rejects_empty_supplied_provider_and_viewer_ids(self):
        for value in ("",):
            with self.subTest(root_id=value), self.assertRaisesRegex(ValueError, "must not be empty"):
                validate_command_triggered(self.event(id=value))
            with self.subTest(user_id=value), self.assertRaisesRegex(ValueError, "must not be empty"):
                validate_command_triggered(self.event(user={"id": value}))
        # Null and omitted IDs remain valid for providers that do not supply them.
        self.assertIsNone(validate_command_triggered(self.event(id=None))["id"])
        self.assertIsNone(validate_command_triggered(self.event(user={"id": None}))["user"]["id"])

    def test_rejects_whitespace_in_opaque_provider_and_viewer_ids(self):
        for value in (" resource-id", "resource-id ", "resource id", "\tresource-id"):
            with self.subTest(root_id=value), self.assertRaises(ValueError):
                validate_command_triggered(self.event(id=value))
        for value in (" viewer-1", "viewer-1 ", "viewer 1", "\tviewer-1"):
            with self.subTest(user_id=value), self.assertRaises(ValueError):
                validate_command_triggered(self.event(user={"id": value}))

        # Non-identity display fields still receive normal whitespace cleanup.
        normalized = validate_command_triggered(self.event(command="  !hello   world  "))
        self.assertEqual(normalized["command"], "!hello world")

    def test_opaque_ids_are_not_modified_by_url_or_email_redaction(self):
        for value in ("resource.example", "resource@example.com", "https://resource.example/id"):
            with self.subTest(root_id=value):
                self.assertEqual(validate_command_triggered(self.event(id=value))["id"], value)
        for value in ("viewer.example", "viewer@example.com", "https://viewer.example/id"):
            with self.subTest(user_id=value):
                normalized = validate_command_triggered(self.event(user={"id": value}))
                self.assertEqual(normalized["user"]["id"], value)

    def test_bare_domain_redaction_does_not_mutate_command_labels_or_ids(self):
        event = self.event(command="!hello.world", id="resource.example")
        normalized = validate_command_triggered(event)
        self.assertEqual(normalized["command"], "!hello.world")
        self.assertEqual(normalized["id"], "resource.example")
        profiles = [{"kind": "command", "id": "p", "display_name": "!hello.world"}]
        self.assertEqual(resolve_command_profile(event, profiles), profiles[0])

    def test_profile_resolution_does_not_guess_from_message_or_unverified_name_alias(self):
        profiles = [{"kind": "command", "id": "a", "display_name": "!hello"}]
        self.assertIsNone(resolve_command_profile(self.event(command="!hell", name="!hell"), profiles))
        self.assertIsNone(resolve_command_profile(self.event(command=None, name=None), profiles))
        # The schema declares name, but its command-alias semantics are not
        # verified against a sanitized live packet; only command may match.
        self.assertIsNone(resolve_command_profile(self.event(command=None, name="!hello"), profiles))
        self.assertEqual(build_command_context(self.event(command=None, name="!hello"))["command"], "")


    def test_rejects_surrogates_del_and_string_subclasses(self):
        class TextSubclass(str):
            pass
        for value in ("bad\ud800", "bad\x7f", TextSubclass("!hello")):
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    validate_command_triggered(self.event(command=value))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(message="bad\udfff"))

    def test_rejects_container_subclasses_and_non_string_keys(self):
        class EventDict(dict):
            pass
        class UserDict(dict):
            pass
        with self.assertRaises(ValueError):
            validate_command_triggered(EventDict(self.event()))
        with self.assertRaises(ValueError):
            validate_command_triggered({**self.event(), 1: "unexpected"})
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(user=UserDict({"id": "viewer"})))

    def test_rejects_integer_and_boolean_subclasses(self):
        class IntegerSubclass(int):
            pass
        class BooleanLike:
            def __bool__(self):
                return True
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(counter=IntegerSubclass(2)))
        with self.assertRaises(ValueError):
            validate_command_triggered(self.event(FirstMessage=BooleanLike()))


if __name__ == "__main__":
    unittest.main()
