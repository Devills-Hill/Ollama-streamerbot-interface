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


    def test_detects_local_package_missing_from_docker_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text(
                "from local_package.worker import start\n",
                encoding="utf-8",
            )
            package = root / "local_package"
            package.mkdir()
            (package / "__init__.py").write_text("", encoding="utf-8")
            (package / "worker.py").write_text("def start(): pass\n", encoding="utf-8")

            self.assertEqual(
                missing_startup_modules(root, ("webapp.py",)),
                ("local_package/__init__.py", "local_package/worker.py"),
            )

    def test_accepts_package_directory_copy_and_copy_entire_context(self):
        for docker_copy in ("COPY local_package /app/local_package\n", "COPY . /app\n"):
            with self.subTest(docker_copy=docker_copy), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "Dockerfile").write_text(
                    "FROM python:3.12-slim\n"
                    "COPY webapp.py /app/\n"
                    + docker_copy,
                    encoding="utf-8",
                )
                (root / "webapp.py").write_text(
                    "from local_package.worker import start\n",
                    encoding="utf-8",
                )
                package = root / "local_package"
                package.mkdir()
                (package / "__init__.py").write_text("", encoding="utf-8")
                (package / "worker.py").write_text("def start(): pass\n", encoding="utf-8")

                self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


    def test_detects_package_relative_import_missing_from_docker_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py local_package/__init__.py local_package/worker.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text(
                "from local_package.worker import start\n",
                encoding="utf-8",
            )
            package = root / "local_package"
            package.mkdir()
            (package / "__init__.py").write_text(
                "from . import sibling\n",
                encoding="utf-8",
            )
            (package / "worker.py").write_text("def start(): pass\n", encoding="utf-8")
            (package / "sibling.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(
                missing_startup_modules(root, ("webapp.py",)),
                ("local_package/sibling.py",),
            )

    def test_accepts_all_package_files_with_relative_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py local_package /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text(
                "from local_package.worker import start\n",
                encoding="utf-8",
            )
            package = root / "local_package"
            package.mkdir()
            (package / "__init__.py").write_text(
                "from . import sibling\n",
                encoding="utf-8",
            )
            (package / "worker.py").write_text("def start(): pass\n", encoding="utf-8")
            (package / "sibling.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


    def test_does_not_count_cross_stage_copy_as_build_context_source(self):
        for copy_instruction in (
            "COPY --from=builder helper.py /app/helper.py\n",
            "COPY --from builder helper.py /app/helper.py\n",
        ):
            with self.subTest(copy_instruction=copy_instruction), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "Dockerfile").write_text(
                    "FROM python:3.12-slim AS builder\n"
                    + copy_instruction,
                    encoding="utf-8",
                )
                (root / "webapp.py").write_text(
                    "import helper\n",
                    encoding="utf-8",
                )
                (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

                self.assertEqual(
                    missing_startup_modules(root, ("webapp.py",)),
                    ("helper.py",),
                )


    def test_accepts_indented_and_tab_separated_copy_instruction(self):
        for instruction in (
            "  COPY webapp.py helper.py /app/\n",
            "\tcopy\twebapp.py helper.py /app/\n",
        ):
            with self.subTest(instruction=instruction), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "Dockerfile").write_text(
                    "FROM python:3.12-slim\n" + instruction,
                    encoding="utf-8",
                )
                (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
                (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

                self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_preserves_source_names_starting_with_double_dash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py --helper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "--helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_preserves_from_named_source_after_copy_operands_begin(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py --from helper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "--from").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 2\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


    def test_accepts_local_add_source_for_startup_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "ADD webapp.py helper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_does_not_count_remote_add_url_as_local_module(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "ADD https://example.invalid/helper.py /app/helper.py\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(
                missing_startup_modules(root, ("webapp.py",)),
                ("helper.py",),
            )

    def test_accepts_bracket_glob_shell_copy_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py [h]elper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_accepts_comma_character_class_shell_copy_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py [h,a]elper.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_accepts_wildcard_copy_sources_for_startup_import_closure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY webapp.py helpers/*.py /app/\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helpers.worker\n", encoding="utf-8")
            package = root / "helpers"
            package.mkdir()
            (package / "__init__.py").write_text("", encoding="utf-8")
            (package / "worker.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())

    def test_accepts_json_array_copy_for_startup_import_closure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                'FROM python:3.12-slim\n'
                'COPY ["webapp.py", "helper.py", "/app/"]\n',
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


    def test_accepts_flagged_json_array_copy_for_startup_import_closure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                'FROM python:3.12-slim\n'
                'COPY --chown=10001:10001 ["webapp.py", "helper.py", "/app/"]\n',
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            self.assertEqual(missing_startup_modules(root, ("webapp.py",)), ())


    def test_fails_closed_when_startup_or_transitive_source_cannot_be_parsed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\nCOPY webapp.py helper.py /app/\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "webapp.py"):
                missing_startup_modules(root, ("webapp.py",))

            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("def broken(:\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "helper.py"):
                missing_startup_modules(root, ("webapp.py",))

    def test_fails_closed_when_startup_source_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Required startup/import source"):
                missing_startup_modules(root, ("webapp.py",))


    def test_fails_closed_when_dockerfile_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").mkdir()
            (root / "webapp.py").write_text("VALUE = 1\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Unable to read Dockerfile"):
                missing_startup_modules(root, ("webapp.py",))

    def test_fails_closed_on_malformed_shell_copy_quoting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                'FROM python:3.12-slim\nCOPY "webapp.py helper.py /app/\n',
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Unable to parse COPY/ADD"):
                missing_startup_modules(root, ("webapp.py",))


    def test_fails_closed_on_malformed_json_copy_with_trailing_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                'FROM python:3.12-slim\n'
                'COPY ["webapp.py", "helper.py", "/app/"] trailing\n',
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Unable to parse JSON-form"):
                missing_startup_modules(root, ("webapp.py",))

    def test_fails_closed_on_unquoted_json_form_copy_operands(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                "FROM python:3.12-slim\n"
                "COPY [webapp.py, helper.py, /app/]\n",
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("import helper\n", encoding="utf-8")
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Unable to parse JSON-form"):
                missing_startup_modules(root, ("webapp.py",))

    def test_fails_closed_on_invalid_json_copy_operand_array(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text(
                'FROM python:3.12-slim\n'
                'COPY ["webapp.py", 7, "/app/"]\n',
                encoding="utf-8",
            )
            (root / "webapp.py").write_text("VALUE = 1\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Invalid JSON-form"):
                missing_startup_modules(root, ("webapp.py",))


    def test_standalone_compose_does_not_inject_streamerbot_configuration(self):
        compose = (Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("STREAMERBOT_HOST", compose)
        self.assertNotIn("STREAMERBOT_PORT", compose)
        self.assertNotIn("STREAMERBOT_PASSWORD", compose)

    def test_environment_template_has_no_retired_streamerbot_credentials(self):
        environment = (Path(__file__).resolve().parents[1] / ".env.example").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("STREAMERBOT_HOST", environment)
        self.assertNotIn("STREAMERBOT_PORT", environment)
        self.assertNotIn("STREAMERBOT_PASSWORD", environment)


if __name__ == "__main__":
    unittest.main()
