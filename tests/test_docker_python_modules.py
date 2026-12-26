from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.validate_docker_python_modules import missing_startup_modules


class DockerPythonModuleInventoryTests(unittest.TestCase):
    def test_detects_transitive_local_import_omitted_from_docker_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py helper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text(
                "from helper import run\n",
                encoding="utf-8",
            )
            (root / "helper.py").write_text(
                "import transitive_dependency\n",
                encoding="utf-8",
            )
            (root / "transitive_dependency.py").write_text(
                "VALUE = 1\n",
                encoding="utf-8",
            )

            self.assertEqual(
                missing_startup_modules(root, ("webapp.py",)),
                ("transitive_dependency.py",),
            )

    def test_accepts_complete_transitive_import_closure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY \\\n"
                "  webapp.py helper.py transitive_dependency.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text(
                "from helper import run\n",
                encoding="utf-8",
            )
            (root / "helper.py").write_text(
                "import transitive_dependency\n",
                encoding="utf-8",
            )
            (root / "transitive_dependency.py").write_text(
                "VALUE = 1\n",
                encoding="utf-8",
            )

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


if __name__ == "__main__":
    unittest.main()
