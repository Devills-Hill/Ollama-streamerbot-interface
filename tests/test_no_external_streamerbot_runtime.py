"""Regression guard for the retired external Streamer.bot integration."""
from __future__ import annotations

from pathlib import Path
import unittest


class NoExternalStreamerbotRuntimeTests(unittest.TestCase):
    def test_runtime_and_deployment_surfaces_do_not_reference_external_product(self):
        root = Path(__file__).resolve().parents[1]
        # Audit every active top-level Python/runtime and deployment script,
        # not just the initial integration entrypoints. Exclude the retired
        # compatibility stub and historical reference archive intentionally:
        # neither is imported or deployed by the supported application.
        protected_paths = sorted(
            path for pattern in ("*.py", "*.sh", "*.yml", "*.yaml")
            for path in root.glob(pattern)
            if path.name != "streamerbot_ai.py"
        )
        protected_paths.extend((
            root / "docker-compose.yml",
        ))
        for path in sorted(set(protected_paths)):
            with self.subTest(path=path.relative_to(root).as_posix()):
                source = path.read_text(encoding="utf-8")
                self.assertNotIn("streamerbot", source.casefold())


if __name__ == "__main__":
    unittest.main()
