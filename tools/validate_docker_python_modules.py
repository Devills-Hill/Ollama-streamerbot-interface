"""Static check that Docker copies the local Python import closure of startup modules.

This is deliberately a source-level check: dynamic imports, installed third-party
packages and runtime-only import paths still require clean-image acceptance.
"""
from __future__ import annotations

import ast
from pathlib import Path, PurePosixPath
import shlex


def _docker_copy_sources(dockerfile: Path) -> set[str]:
    """Collect normalized local COPY source paths; '.' represents the whole context."""
    text = dockerfile.read_text(encoding="utf-8")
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
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            continue
        if not tokens or tokens[0].upper() != "COPY" or len(tokens) < 3:
            continue
        operands = [token for token in tokens[1:] if not token.startswith("--")]
        for source in operands[:-1]:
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
        for source in copied
    )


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
            continue
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        except (OSError, UnicodeError, SyntaxError):
            continue

        modules: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.add(node.module)
                if node.module != "*":
                    modules.update(
                        node.module + "." + alias.name
                        for alias in node.names
                        if alias.name != "*"
                    )

        for module in modules:
            parts = module.split(".")
            for end in range(1, len(parts) + 1):
                dotted = ".".join(parts[:end])
                module_file = dotted.replace(".", "/") + ".py"
                package_init = dotted.replace(".", "/") + "/__init__.py"
                candidate = module_file if (root / module_file).is_file() else (
                    package_init if (root / package_init).is_file() else None
                )
                if candidate is None:
                    continue
                if candidate not in visited:
                    pending.append(candidate)
                if not _is_copied(candidate, copied):
                    missing.add(candidate)

    return tuple(sorted(missing))


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    missing = missing_startup_modules(root)
    if missing:
        print("Dockerfile omits startup-imported local Python modules/packages:")
        for filename in missing:
            print(f"  {filename}")
        return 1
    print("PASS: statically discovered startup Python modules/packages are included in Docker COPY sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
