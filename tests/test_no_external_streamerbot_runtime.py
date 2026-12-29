"""Regression guard for the retired external Streamer.bot integration."""
from __future__ import annotations

from pathlib import Path
import unittest


class NoExternalStreamerbotRuntimeTests(unittest.TestCase):
    def test_runtime_and_deployment_surfaces_do_not_reference_external_product(self):
        root = Path(__file__).resolve().parents[1]
        protected_paths = (
            "headless_runtime.py",
            "webapp.py",
            "twitch_provider_adapter.py",
            "docker-compose.yml",
        )
        for relative_path in protected_paths:
            with self.subTest(path=relative_path):
                source = (root / relative_path).read_text(encoding="utf-8")
                self.assertNotIn("streamerbot", source.casefold())


if __name__ == "__main__":
    unittest.main()
