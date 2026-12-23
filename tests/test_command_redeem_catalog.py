"""Tests for GetCommands catalog to Command.Triggered profile matching."""
import unittest

from command_redeem_catalog import normalize_command_catalog, resolve_discovered_command_profile


class CommandCatalogTests(unittest.TestCase):
    def test_provider_id_is_canonical_profile_identity(self):
        catalog = [{"id": "42", "name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command:42", "display_name": "!hello"}]
        self.assertEqual(resolve_discovered_command_profile(
            {"command": "!HELLO"}, catalog, profiles), profiles[0])

    def test_name_fallback_is_explicit_when_provider_id_absent(self):
        catalog = [{"name": "!hello"}]
        profiles = [{"kind": "command", "id": "streamerbot:command-name:!hello",
                     "display_name": "!hello"}]
        normalized = normalize_command_catalog(catalog)
        self.assertEqual(normalized[0]["identity_source"], "name_fallback")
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

    def test_malformed_catalog_rejected(self):
        with self.assertRaises(ValueError):
            normalize_command_catalog([{"id": [], "name": "!hello"}])


if __name__ == "__main__":
    unittest.main()
