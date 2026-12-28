"""Tests for safe native command event observation."""
import unittest

from command_redeem_observer import observe_command_event


class CommandEventObserverTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [{"name": "!hello", "id": "provider-1"}]
        self.profile = {
            "kind": "command",
            "id": "streamerbot:command:provider-1",
            "display_name": "!hello",
            "enabled": True,
            "mode": "fixed_template",
            "template": "Hello {user}",
        }

    def test_valid_event_matches_without_exposing_viewer_content(self):
        result = observe_command_event(
            {"command": "!HELLO", "message": "private viewer input", "user": None},
            self.catalog,
            [self.profile],
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["profile_id"], self.profile["id"])
        self.assertTrue(result["enabled"])
        self.assertEqual(result["catalog_identity_source"], "provider_id")
        self.assertNotIn("private viewer input", repr(result))
        self.assertNotIn("output_performed", result)
        self.assertNotIn("delivery_identity", result)


    def test_identity_provenance_comes_from_catalog_not_profile_id_shape(self):
        legacy_profile = dict(self.profile, id="legacy-command-draft")
        result = observe_command_event(
            {"command": "!hello"}, [{"name": "!hello"}], [legacy_profile]
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["catalog_identity_source"], "name_fallback")

    def test_provider_id_event_uses_provider_id_provenance(self):
        result = observe_command_event(
            {"id": "provider-1", "command": "!different"}, self.catalog, [self.profile]
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["catalog_identity_source"], "provider_id")

    def test_missing_command_label_fails_closed(self):
        self.assertEqual(
            observe_command_event({}, self.catalog, [self.profile])["status"],
            "unmatched_or_ambiguous",
        )

    def test_ambiguous_catalog_fails_closed(self):
        result = observe_command_event(
            {"command": "!hello"},
            self.catalog + [{"name": "!HELLO", "id": "provider-2"}],
            [self.profile],
        )
        self.assertEqual(result["status"], "unmatched_or_ambiguous")

    def test_unknown_command_fails_closed(self):
        self.assertEqual(
            observe_command_event({"command": "!unknown"}, self.catalog, [self.profile])["status"],
            "unmatched_or_ambiguous",
        )

    def test_malformed_event_or_catalog_is_rejected(self):
        self.assertEqual(
            observe_command_event(
                {"command": "!hello", "unexpected": "field"}, self.catalog, [self.profile]
            )["status"],
            "malformed_event_or_catalog",
        )
        self.assertEqual(
            observe_command_event({"command": "!hello"}, "not-a-catalog", [self.profile])["status"],
            "catalog_unavailable",
        )

    def test_disabled_profile_is_observed_but_not_activated(self):
        disabled = dict(self.profile, enabled=False)
        result = observe_command_event({"command": "!hello"}, self.catalog, [disabled])
        self.assertEqual(result["status"], "matched")
        self.assertFalse(result["enabled"])

    def test_invalid_profiles_are_rejected(self):
        self.assertEqual(
            observe_command_event({"command": "!hello"}, self.catalog, None)["status"],
            "invalid_profiles",
        )
        self.assertEqual(
            observe_command_event({"command": "!hello"}, self.catalog, [{}] * 2001)["status"],
            "invalid_profiles",
        )

    def test_matching_but_invalid_saved_profile_is_not_reported_ready(self):
        invalid = dict(self.profile, template="")
        result = observe_command_event({"command": "!hello"}, self.catalog, [invalid])
        self.assertEqual(result, {"status": "invalid_profile"})


if __name__ == "__main__":
    unittest.main()
