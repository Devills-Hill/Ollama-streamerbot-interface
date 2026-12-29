"""Regression guard for the retired external Streamer.bot integration."""
from __future__ import annotations

from pathlib import Path
import unittest


class NoExternalStreamerbotRuntimeTests(unittest.TestCase):
    def test_dockerfile_copy_sources_exist(self):
        root = Path(__file__).resolve().parents[1]
        dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
        for line_number, line in enumerate(dockerfile.splitlines(), start=1):
            if not line.startswith("COPY ") or not line.endswith(" /app/"):
                continue
            for source in line[5:-6].split():
                with self.subTest(line=line_number, source=source):
                    self.assertTrue((root / source).is_file(), f"Missing Docker build source: {source}")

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
        # Include shipped browser assets and nested deployment scripts too;
        # external-provider UI or startup wiring must not reappear below root.
        for directory, suffixes in (
            (root / "web", {".js", ".html", ".css"}),
            (root / "scripts", {".sh", ".py", ".yml", ".yaml"}),
            (root / "deploy", {".sh", ".py", ".yml", ".yaml", ".service", ".conf"}),
            (root / "systemd", {".service", ".conf"}),
        ):
            if directory.is_dir():
                protected_paths.extend(
                    path for path in directory.rglob("*")
                    if path.is_file() and path.suffix.casefold() in suffixes
                )
        protected_paths.extend((
            root / "README.md",
            root / "docker-compose.yml",
            root / "Dockerfile",
        ))
        for path in sorted(set(protected_paths)):
            with self.subTest(path=path.relative_to(root).as_posix()):
                source = path.read_text(encoding="utf-8")
                self.assertNotIn("streamerbot", source.casefold())


if __name__ == "__main__":
    unittest.main()
