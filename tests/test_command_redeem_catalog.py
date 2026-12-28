"""Tests for GetCommands catalog to Command.Triggered profile matching."""
import unittest

from command_redeem_catalog import normalize_command_catalog, resolve_discovered_command_profile
from command_redeem_profiles import streamerbot_command_profile_id


class CommandCatalogTests(unittest.TestCase):
    def test_provider_id_is_canonical_profile_identity(self):
        catalog = [{"id": "42", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:42", "display_name": "!hello"}]
        self.assertEqual(resolve_discovered_command_profile(
            {"command": "!HELLO"}, catalog, profiles), profiles[0])

    def test_triggered_root_id_selects_provider_command_identity(self):
        catalog = [{"id": "provider-42", "name": "!hello"},
                   {"id": "provider-99", "name": "!other"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:provider-42"}]
        # The command resource ID wins even if a stale/contradictory label is present.
        self.assertEqual(resolve_discovered_command_profile(
            {"id": "PROVIDER-42", "command": "!other"}, catalog, profiles), profiles[0])

    def test_unmatched_provider_id_does_not_fall_back_to_command_label(self):
        catalog = [{"id": "provider-42", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:provider-42"}]
        self.assertIsNone(resolve_discovered_command_profile(
            {"id": "unknown-provider-id", "command": "!hello"}, catalog, profiles))

    def test_profile_identity_matching_is_case_insensitive(self):
        catalog = [{"id": "Provider-42", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "STREAMERBOT:COMMAND:PROVIDER-42"}]
        self.assertEqual(resolve_discovered_command_profile(
            {"id": "provider-42"}, catalog, profiles), profiles[0])

    def test_name_fallback_is_explicit_when_provider_id_absent(self):
        catalog = [{"name": "!hello"}]
        profiles = [{"kind": "command", "id": streamerbot_command_profile_id("", "!hello"),
                     "display_name": "!hello"}]
        normalized = normalize_command_catalog(catalog)
        self.assertEqual(normalized[0]["identity_source"], "name_fallback")
        self.assertEqual(normalized[0]["profile_id"],
                         streamerbot_command_profile_id("", "!hello"))
        self.assertEqual(resolve_discovered_command_profile(
            {"command": "!hello"}, catalog, profiles), profiles[0])

    def test_duplicate_names_are_ambiguous_even_with_distinct_ids(self):
        catalog = [{"id": "1", "name": "!hello"}, {"id": "2", "name": "!HELLO"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:1"}]
        self.assertIsNone(resolve_discovered_command_profile(
            {"command": "!hello"}, catalog, profiles))

    def test_duplicate_provider_ids_rejected(self):
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": "1", "name": "!a"},
                                       {"id": "1", "name": "!b"}])

    def test_unknown_command_and_missing_event_label_fail_closed(self):
        catalog = [{"id": "1", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:1"}]
        self.assertIsNone(resolve_discovered_command_profile(
            {"command": "!other"}, catalog, profiles))
        self.assertIsNone(resolve_discovered_command_profile({}, catalog, profiles))

    def test_unverified_name_alias_is_not_used_for_event_matching(self):
        catalog = [{"id": "1", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:1"}]
        self.assertIsNone(resolve_discovered_command_profile(
            {"name": "!hello"}, catalog, profiles))

    def test_truncated_provider_ids_cannot_collide(self):
        prefix = "x" * 161
        with self.assertRaises(ValueError):
            normalize_command_catalog([
                {"id": prefix + "a", "name": "!a"},
                {"id": prefix + "b", "name": "!b"},
            ])

    def test_single_oversized_provider_id_is_rejected_without_truncation(self):
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": "x" * 161, "name": "!hello"}])

    def test_provider_ids_must_use_profile_identity_ascii_alphabet(self):
        for provider_id in ("provider id", "provider/id", "café", "provider\\n"):
            with self.subTest(provider_id=repr(provider_id)), self.assertRaises(ValueError):
                normalize_command_catalog([{"id": provider_id, "name": "!hello"}])

    def test_provider_id_normalization_does_not_change_identity(self):
        catalog = normalize_command_catalog([{"id": " provider-42 ", "name": "!hello"}])
        self.assertEqual(catalog[0]["provider_id"], "provider-42")
        self.assertEqual(catalog[0]["profile_id"], "streamerbot:command:provider-42")

    def test_oversized_name_fallback_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"name": "!" + "x" * 140}])

    def test_profile_resolution_requires_bounded_list(self):
        event = {"command": "hello"}
        catalog = [{"name": "hello", "id": "cmd-1"}]
        for profiles in (None, {}, tuple(), [ {"kind": "command"} ] * 2001):
            with self.subTest(profile_count=(len(profiles) if hasattr(profiles, "__len__") else None)):
                with self.assertRaises(ValueError):
                    resolve_discovered_command_profile(event, catalog, profiles)

    def test_malformed_catalog_rejected(self):
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": [], "name": "!hello"}])

    def test_command_names_reject_control_characters_and_invalid_unicode(self):
        for name in ("!hello\\nworld", "!hello\\x7f", "!hello\\ud800"):
            with self.subTest(name=repr(name)), self.assertRaises(ValueError):
                normalize_command_catalog([{"id": "cmd-1", "name": name}])

    def test_command_names_and_provider_ids_require_plain_strings(self):
        class TextSubclass(str):
            pass

        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": "cmd-1", "name": TextSubclass("!hello")}])
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": TextSubclass("cmd-1"), "name": "!hello"}])


if __name__ == "__main__":
    unittest.main()
