"""Regression guard for the retired external Streamer.bot integration."""
from __future__ import annotations

from pathlib import Path
import re
import unittest


class NoExternalStreamerbotRuntimeTests(unittest.TestCase):
    def test_dockerfile_copy_sources_exist(self):
        root = Path(__file__).resolve().parents[1]
        dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
        for line_number, line in enumerate(dockerfile.splitlines(), start=1):
            if not line.startswith("COPY "):
                continue
            # This project uses local-context COPY instructions (no --from or
            # JSON form). Docker treats every token except the final destination
            # as a source, including single-file destinations such as
            # requirements.txt -> /app/requirements.txt.
            fields = line.split()[1:]
            self.assertGreaterEqual(len(fields), 2, f"Malformed COPY at line {line_number}")
            for source in fields[:-1]:
                with self.subTest(line=line_number, source=source):
                    self.assertTrue((root / source).exists(), f"Missing Docker build source: {source}")

    def test_runtime_and_deployment_surfaces_do_not_reference_external_product(self):
        root = Path(__file__).resolve().parents[1]
        # Audit executable source, shipped browser assets, deployment manifests,
        # and configuration inputs. The retired compatibility stub and the
        # historical reference archive are intentionally outside the runtime.
        protected_paths = sorted(
            path for pattern in ("*.py", "*.sh", "*.yml", "*.yaml", "*.toml", "*.ini", "*.conf", "*.service")
            for path in root.glob(pattern)
            if path.name != "streamerbot_ai.py"
        )
        # Environment templates and dependency manifests are deployment inputs
        # too: stale endpoint variables or optional client packages must fail
        # this contract before a release is built.
        protected_paths.append(root / ".env.example")
        protected_paths.extend(root.glob("requirements*.txt"))
        protected_paths.extend(root.glob("docker-compose*.yml"))
        protected_paths.extend(root.glob("docker-compose*.yaml"))
        protected_paths.extend((
            root / "README.md",
            root / "Dockerfile",
        ))
        # Include every shipped browser asset and nested deployment script.
        for directory, suffixes in (
            (root / "web", {".js", ".html", ".css"}),
            (root / "scripts", {".sh", ".py", ".yml", ".yaml", ".toml", ".ini", ".conf"}),
            (root / "deploy", {".sh", ".py", ".yml", ".yaml", ".toml", ".ini", ".conf", ".service"}),
            (root / "systemd", {".service", ".conf"}),
        ):
            if directory.is_dir():
                protected_paths.extend(
                    path for path in directory.rglob("*")
                    if path.is_file() and path.suffix.casefold() in suffixes
                )
        # Do not ban every historical product-name mention: the native remake
        # intentionally preserves some documented data semantics and disabled
        # legacy profile IDs. Ban actual runtime/deployment integration points.
        forbidden_patterns = (
            r"(?im)^\\s*(?:from|import)\\s+streamerbot_(?:connection|protocol|provider_adapter)\\b",
            r"\\bStreamerBot(?:Connection|Protocol|ProviderAdapter)\\b",
            r"\\b(?:STREAMERBOT|STREAMER_BOT)_[A-Z0-9_]+\\b",
            r"\\bstreamerbot_(?:host|port|password|url)\\b",
            r"\\bstreamerbot[-_]command\\.py\\b",
        )
        for path in sorted(set(protected_paths)):
            with self.subTest(path=path.relative_to(root).as_posix()):
                source = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    self.assertIsNone(
                        re.search(pattern, source),
                        f"Retired external integration marker found in {path.relative_to(root)}: {pattern}",
                    )


if __name__ == "__main__":
    unittest.main()
