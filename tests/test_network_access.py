"""Tests for optional CIDR allowlist validation and lockout protection."""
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


if __name__ == "__main__":
    unittest.main()
