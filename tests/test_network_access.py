"""Tests for optional CIDR allowlist validation and lockout protection."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from network_access import client_allowed, read_allowed_networks, save_allowed_networks, validate_networks


class NetworkAccessTests(unittest.TestCase):
    def test_empty_allowlist_preserves_existing_access(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(client_allowed(Path(directory), "203.0.113.8"))

    def test_cidr_allowlist_and_current_client_lockout_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            networks = save_allowed_networks(root, ["192.168.1.9/24"], "192.168.1.25", "APPLY NETWORK ALLOWLIST")
            self.assertEqual(networks, ["192.168.1.0/24"])
            self.assertTrue(client_allowed(root, "192.168.1.99"))
            self.assertFalse(client_allowed(root, "203.0.113.8"))
            with self.assertRaises(ValueError):
                save_allowed_networks(root, ["10.0.0.0/8"], "192.168.1.25", "APPLY NETWORK ALLOWLIST")

    def test_rejects_default_route_and_invalid_cidr(self):
        with self.assertRaises(ValueError):
            validate_networks(["0.0.0.0/0"])
        with self.assertRaises(ValueError):
            validate_networks(["not-a-network"])

    def test_allowlist_read_rejects_symlink_and_non_regular_files(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            target = Path(outside) / "secret.json"
            target.write_text(json.dumps({"schema_version": 1, "networks": ["192.0.2.0/24"]}))
            (root / "allowed-networks.json").symlink_to(target)
            with self.assertRaises(ValueError):
                read_allowed_networks(root)

    def test_allowlist_read_rejects_oversized_and_extra_schema_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "allowed-networks.json"
            path.write_text(" " * (16 * 1024 + 1))
            with self.assertRaises(ValueError):
                read_allowed_networks(root)
            path.write_text(json.dumps({"schema_version": 1, "networks": [], "unexpected": True}))
            with self.assertRaises(ValueError):
                read_allowed_networks(root)

    def test_allowlist_schema_version_must_be_an_integer_not_boolean(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "allowed-networks.json"
            path.write_text(json.dumps({"schema_version": True, "networks": []}))
            with self.assertRaisesRegex(ValueError, "invalid or unsupported"):
                read_allowed_networks(Path(directory))

    def test_save_uses_owner_only_mode_and_replaces_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            save_allowed_networks(root, ["192.0.2.0/24"], "192.0.2.8", "APPLY NETWORK ALLOWLIST")
            self.assertEqual(stat.S_IMODE((root / "allowed-networks.json").stat().st_mode), 0o600)
            self.assertEqual(read_allowed_networks(root), ["192.0.2.0/24"])


if __name__ == "__main__":
    unittest.main()
