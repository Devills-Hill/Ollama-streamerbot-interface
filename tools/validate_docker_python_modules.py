"""Static check that Docker copies the local Python import closure of startup modules.

This is deliberately a source-level check: dynamic imports, installed third-party
packages and runtime-only import paths still require clean-image acceptance.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path, PurePosixPath
import shlex


class DockerImportInventoryError(RuntimeError):
    """Raised when startup import analysis cannot produce trustworthy coverage."""


def _docker_copy_sources(dockerfile: Path) -> set[str]:
    """Collect normalized local COPY/ADD source paths; '.' represents the whole context."""
    try:
        text = dockerfile.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise DockerImportInventoryError(
            f"Unable to read Dockerfile {dockerfile}: {exc}"
        ) from exc
    logical_lines: list[str] = []
    pending = ""
    for line in text.splitlines():
        stripped = line.rstrip()
        if stripped.endswith("\\"):
            pending += stripped[:-1] + " "
            continue
        logical_lines.append(pending + stripped)
        pending = ""
    if pending:
        logical_lines.append(pending)

    copied: set[str] = set()
    for line in logical_lines:
        # Dockerfile instructions are case-insensitive and may be indented;
        # separate the instruction from its arguments on any whitespace.
        match = re.match(r"^\s*([A-Za-z]+)\s+(.*?)\s*$", line)
        if match is None or match.group(1).upper() not in {"COPY", "ADD"}:
            continue
        argument_text = match.group(2)
        json_start = argument_text.find("[")
        flag_text = argument_text[:json_start].strip() if json_start >= 0 else argument_text
        try:
            flags = shlex.split(flag_text, comments=True)
        except ValueError as exc:
            raise DockerImportInventoryError(
                f"Unable to parse COPY/ADD options in Dockerfile: {line}"
            ) from exc
        json_operands = None
        if json_start >= 0:
            json_candidate = argument_text[json_start:].lstrip()
            looks_like_json_form = bool(
                re.match(r'^\[\s*(?:["\]]|$)', json_candidate)
                # Docker's JSON form requires quoted strings. An unquoted
                # comma-separated array is still an attempted JSON form, not
                # a shell glob; fail closed instead of crediting its tokens.
                or re.match(r'^\[[^\]]*,[^\]]*\](?:\s|$)', json_candidate)
            )
            try:
                parsed_operands = json.loads(json_candidate)
            except (TypeError, ValueError) as exc:
                # A bracket glob such as [h]elper.py is shell form, but a
                # bracket followed by a JSON string/closing bracket is an
                # attempted JSON instruction and must not silently downgrade.
                if looks_like_json_form:
                    raise DockerImportInventoryError(
                        f"Unable to parse JSON-form COPY/ADD operands: {line}"
                    ) from exc
                parsed_operands = None
            else:
                if not isinstance(parsed_operands, list) or len(parsed_operands) < 2 or any(
                    not isinstance(item, str) for item in parsed_operands
                ):
                    raise DockerImportInventoryError(
                        f"Invalid JSON-form COPY/ADD operand array: {line}"
                    )
                # JSON-form instruction options are the prefix before the array.
                if any(token == "--from" or token.startswith("--from=") for token in flags):
                    continue
                json_operands = parsed_operands

        if json_operands is not None:
            operands = json_operands
        else:
            try:
                tokens = shlex.split(argument_text, comments=True)
            except ValueError as exc:
                raise DockerImportInventoryError(
                    f"Unable to parse COPY/ADD operands in Dockerfile: {line}"
                ) from exc
            # Docker instruction options are a prefix, not arbitrary tokens to remove
            # from the operand list. Preserve legitimate source names beginning
            # with "--" after the option prefix has ended.
            option_index = 0
            cross_stage = False
            while option_index < len(tokens) and tokens[option_index].startswith("--"):
                option = tokens[option_index]
                if option == "--from":
                    # The value is a separate token in this spelling.
                    cross_stage = True
                    option_index += 2
                    continue
                if option.startswith("--from="):
                    cross_stage = True
                option_index += 1
            if cross_stage:
                continue
            operands = tokens[option_index:]
        for source in operands[:-1]:
            # ADD also accepts remote URLs and Git locations. They are not
            # build-context paths and cannot establish local module coverage.
            if match.group(1).upper() == "ADD" and (
                "://" in source or source.startswith("git@")
            ):
                continue
            normalized = str(PurePosixPath(source))
            if normalized.startswith("../") or normalized == "..":
                continue
            copied.add(normalized)
    return copied


def _is_copied(path: str, copied: set[str]) -> bool:
    """Whether an explicit COPY source covers a file or its containing package."""
    if "." in copied:
        return True
    pure = PurePosixPath(path)
    return any(
        source == path
        or source == str(pure.parent)
        or str(pure).startswith(source.rstrip("/") + "/")
        or pure.match(source)
        for source in copied
    )


def _module_candidates(root: Path, module: str) -> tuple[str, ...]:
    """Return local source files for a dotted module, including package initializers."""
    parts = module.split(".")
    candidates: list[str] = []
    for end in range(1, len(parts) + 1):
        dotted = ".".join(parts[:end])
        stem = dotted.replace(".", "/")
        module_file = stem + ".py"
        package_init = stem + "/__init__.py"
        candidate = module_file if (root / module_file).is_file() else (
            package_init if (root / package_init).is_file() else None
        )
        if candidate is not None:
            candidates.append(candidate)
    return tuple(candidates)


def _relative_import_name(source: str, level: int, module: str | None) -> str | None:
    """Resolve an AST relative import against the source file's package."""
    path = PurePosixPath(source)
    package_parts = list(path.parent.parts)
    if path.name == "__init__.py":
        pass
    elif package_parts:
        package_parts.pop()
    if level < 1 or level > len(package_parts) + 1:
        return None
    base = package_parts[: len(package_parts) - level + 1]
    if module:
        base.extend(module.split("."))
    return ".".join(base) if base else None


def missing_startup_modules(
    root: Path,
    startup: tuple[str, ...] = ("webapp.py", "headless_runtime.py"),
) -> tuple[str, ...]:
    """Return local modules/packages reachable by static imports but not copied."""
    copied = _docker_copy_sources(root / "Dockerfile")
    pending = list(startup)
    visited: set[str] = set()
    missing: set[str] = set()

    while pending:
        relative = pending.pop()
        if relative in visited:
            continue
        visited.add(relative)
        source = root / relative
        if not source.is_file():
            raise DockerImportInventoryError(
                f"Required startup/import source is missing: {relative}"
            )
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        except (OSError, UnicodeError, SyntaxError) as exc:
            raise DockerImportInventoryError(
                f"Unable to inspect startup/import source {relative}: {exc}"
            ) from exc

        modules: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    resolved = _relative_import_name(relative, node.level, node.module)
                    if resolved:
                        modules.add(resolved)
                        modules.update(
                            resolved + "." + alias.name
                            for alias in node.names
                            if alias.name != "*"
                        )
                elif node.module:
                    modules.add(node.module)
                    modules.update(
                        node.module + "." + alias.name
                        for alias in node.names
                        if alias.name != "*"
                    )

        for module in modules:
            for candidate in _module_candidates(root, module):
                if candidate not in visited:
                    pending.append(candidate)
                if not _is_copied(candidate, copied):
                    missing.add(candidate)

    return tuple(sorted(missing))


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    try:
        missing = missing_startup_modules(root)
    except DockerImportInventoryError as exc:
        print(f"ERROR: Docker startup import inventory is incomplete: {exc}")
        return 1
    if missing:
        print("Dockerfile omits startup-imported local Python modules/packages:")
        for filename in missing:
            print(f"  {filename}")
        return 1
    print("PASS: statically discovered startup Python modules/packages are included in Docker COPY sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
