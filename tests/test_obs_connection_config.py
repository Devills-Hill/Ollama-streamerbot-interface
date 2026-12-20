"""Tests for strict OBS connection configuration parsing."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from obs_connection_config import DEFAULT_PORT, obs_connection_config, validate_obs_endpoint


class ObsConnectionConfigTests(unittest.TestCase):
    def test_unconfigured_obs_keeps_default_port(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {}, clear=True):
            config = obs_connection_config({}, Path(directory))
        self.assertEqual(config["host"], "")
        self.assertEqual(config["port"], DEFAULT_PORT)

    def test_rejects_malformed_ports_instead_of_silently_using_default(self):
        invalid_ports = (0, 65536, True, 4455.5, "4455.0", "+4455", " 4455")
        for port in invalid_ports:
            with self.subTest(port=port), tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(ValueError):
                    obs_connection_config({"obs_websocket_host": "127.0.0.1", "obs_websocket_port": port}, Path(directory))

    def test_rejects_non_text_host_values(self):
        for host in (1234, False):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ValueError, "host must be text"):
                    obs_connection_config({"obs_websocket_host": host}, Path(directory))

    def test_rejects_invalid_host_when_endpoint_is_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "valid OBS host"):
                obs_connection_config({"obs_websocket_host": "bad host", "obs_websocket_port": 4455}, Path(directory))

    def test_shared_endpoint_validator_rejects_fractional_and_boolean_ports(self):
        for port in (4455.5, True, "4455.0", "+4455", " 4455"):
            with self.subTest(port=port):
                with self.assertRaises(ValueError):
                    validate_obs_endpoint("localhost", port)
    def test_secret_reader_rejects_fifo_symlink_and_oversized_entries(self):
        from obs_connection_config import read_obs_password
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            secret = root / "obs-websocket-secret"
            os.mkfifo(secret)
            with self.assertRaises(ValueError):
                read_obs_password(root)
            secret.unlink()

            target = Path(outside) / "secret"
            target.write_text("external-secret", encoding="utf-8")
            secret.symlink_to(target)
            with self.assertRaises(ValueError):
                read_obs_password(root)
            secret.unlink()

            secret.write_bytes(b"x" * 4097)
            with self.assertRaises(ValueError):
                read_obs_password(root)

    def test_password_revision_rejects_special_file_without_blocking(self):
        import os
        from obs_connection_config import obs_password_revision
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "obs-websocket-secret"
            os.mkfifo(secret)
            with self.assertRaises(ValueError):
                obs_password_revision(Path(directory))

    def test_accepts_valid_endpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            config = obs_connection_config({"obs_websocket_host": " localhost ", "obs_websocket_port": "4455"}, Path(directory))
        self.assertEqual(config["host"], "localhost")
        self.assertEqual(config["port"], 4455)


if __name__ == "__main__":
    unittest.main()
