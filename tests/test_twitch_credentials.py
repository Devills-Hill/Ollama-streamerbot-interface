from __future__ import annotations
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from twitch_credentials import (
    read_twitch_credentials,
    save_twitch_credentials,
    twitch_credentials_revision,
    validate_twitch_credentials,
)


class TwitchCredentialStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip_uses_private_file_and_non_secret_revision(self):
        credentials = {"client_id": "client-123", "client_secret": "secret-value"}
        save_twitch_credentials(self.data_dir, credentials)
        path = self.data_dir / "twitch-app-credentials.json"
        self.assertEqual(read_twitch_credentials(self.data_dir, environ={}), credentials)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertTrue(twitch_credentials_revision(self.data_dir).startswith("dashboard:"))
        self.assertNotIn("secret-value", twitch_credentials_revision(self.data_dir))

    def test_read_rejects_group_or_world_access_without_changing_permissions(self):
        path = self.data_dir / "twitch-app-credentials.json"
        path.write_text('{"client_id":"id","client_secret":"secret"}')
        path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "permissions must be private"):
            read_twitch_credentials(self.data_dir, environ={})
        self.assertEqual(path.stat().st_mode & 0o777, 0o644)

    def test_atomic_save_does_not_chmod_replaced_path(self):
        credentials = {"client_id": "client-123", "client_secret": "secret-value"}
        with patch("twitch_credentials.os.chmod") as path_chmod:
            save_twitch_credentials(self.data_dir, credentials)
        path_chmod.assert_not_called()
        path = self.data_dir / "twitch-app-credentials.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_environment_fallback_requires_both_values(self):
        self.assertEqual(
            read_twitch_credentials(self.data_dir, environ={
                "TWITCH_CLIENT_ID": "env-id", "TWITCH_CLIENT_SECRET": "env-secret"
            }),
            {"client_id": "env-id", "client_secret": "env-secret"},
        )
        with self.assertRaises(ValueError):
            read_twitch_credentials(self.data_dir, environ={"TWITCH_CLIENT_ID": "only-id"})

    def test_environment_credentials_take_precedence_over_dashboard_file(self):
        save_twitch_credentials(self.data_dir, {"client_id": "saved", "client_secret": "saved-secret"})
        self.assertEqual(
            read_twitch_credentials(self.data_dir, environ={
                "TWITCH_CLIENT_ID": "env", "TWITCH_CLIENT_SECRET": "env-secret"
            }),
            {"client_id": "env", "client_secret": "env-secret"},
        )

    def test_partial_environment_credentials_do_not_fall_back_to_saved_pair(self):
        save_twitch_credentials(self.data_dir, {"client_id": "saved", "client_secret": "saved-secret"})
        with self.assertRaises(ValueError):
            read_twitch_credentials(self.data_dir, environ={"TWITCH_CLIENT_ID": "env"})

    def test_clear_removes_saved_credentials_and_revision(self):
        save_twitch_credentials(self.data_dir, {"client_id": "id", "client_secret": "secret"})
        save_twitch_credentials(self.data_dir, None, clear=True)
        self.assertIsNone(read_twitch_credentials(self.data_dir, environ={}))
        self.assertEqual(twitch_credentials_revision(self.data_dir), "none")

    def test_rejects_invalid_shapes_and_control_characters(self):
        for payload in (
            {}, {"client_id": "id"}, {"client_id": "id", "client_secret": "secret", "extra": "x"},
            {"client_id": "id\n", "client_secret": "secret"},
            {"client_id": "id\x7f", "client_secret": "secret"},
            {"client_id": "id", "client_secret": "secret\x85"},
            {"client_id": "id", "client_secret": ""},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_twitch_credentials(payload)

    def test_rejects_symlink_storage(self):
        target = self.data_dir / "target"
        target.write_text('{"client_id":"id","client_secret":"secret"}')
        link = self.data_dir / "twitch-app-credentials.json"
        link.symlink_to(target)
        with self.assertRaises(ValueError):
            read_twitch_credentials(self.data_dir, environ={})
        with self.assertRaises(ValueError):
            save_twitch_credentials(self.data_dir, None, clear=True)

    def test_rejects_duplicate_json_fields(self):
        path = self.data_dir / "twitch-app-credentials.json"
        path.write_text('{"client_id":"first","client_id":"second","client_secret":"secret"}')
        with self.assertRaisesRegex(ValueError, "duplicate fields"):
            read_twitch_credentials(self.data_dir, environ={})

    def test_rejects_excessively_nested_json(self):
        path = self.data_dir / "twitch-app-credentials.json"
        path.write_text("[" * 2000 + "0" + "]" * 2000)
        with self.assertRaisesRegex(ValueError, "unreadable"):
            read_twitch_credentials(self.data_dir, environ={})

    def test_rejects_malformed_file_without_exposing_contents(self):
        (self.data_dir / "twitch-app-credentials.json").write_text("not-json")
        with self.assertRaisesRegex(ValueError, "unreadable"):
            read_twitch_credentials(self.data_dir, environ={})


if __name__ == "__main__":
    unittest.main()
