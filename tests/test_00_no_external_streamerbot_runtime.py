"""Regression guard ensuring no retired external Streamer.bot integration remains."""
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
        # and configuration inputs. No Streamer.bot-named runtime shim is retained.
        protected_paths = sorted(
            path for pattern in ("*.py", "*.sh", "*.yml", "*.yaml", "*.toml", "*.ini", "*.conf", "*.service")
            for path in root.glob(pattern)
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
        # Test modules are executable project code too: stale imports of removed
        # transport modules must fail during collection, not reintroduce a shim.
        test_directory = root / "tests"
        if test_directory.is_dir():
            protected_paths.extend(test_directory.rglob("*.py"))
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
            r"(?im)^\s*(?:from|import)\s+streamerbot_[a-z0-9_]+\b",
            r"\\bstreamer[\\s._-]*bot\\b",
            r"\\b(?:WebsocketClient|WebsocketCustomServer|StreamerBotRemote)\\b",
            r"\\bRaw\\.Action(?:Completed)?\\b",
            r"\bStreamerBot(?:Connection|Protocol|ProviderAdapter)\b",
            r"\b(?:STREAMERBOT|STREAMER_BOT)_[A-Z0-9_]+\b",
            r"\bstreamerbot_(?:host|port|password|url)\b",
            r"\bstreamerbot[-_]command\.py\b",
        )
        for path in sorted(set(protected_paths)):
            with self.subTest(path=path.relative_to(root).as_posix()):
                source = path.read_text(encoding="utf-8")
                # Test fixtures may name forbidden environment keys to assert
                # their absence; only prohibit imports in test source itself.
                patterns = (forbidden_patterns[0],) if (root / "tests") in path.parents else forbidden_patterns
                for pattern in patterns:
                    self.assertIsNone(
                        re.search(pattern, source),
                        f"Retired external integration marker found in {path.relative_to(root)}: {pattern}",
                    )


if __name__ == "__main__":
    unittest.main()
