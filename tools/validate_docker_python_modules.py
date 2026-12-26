"""Static check that Docker copies the local Python import closure of startup modules.

This is deliberately a source-level check: dynamic imports, installed third-party
packages and runtime-only import paths still require clean-image acceptance.
"""
from __future__ import annotations

import ast
from pathlib import Path
import shlex


def _docker_copy_sources(dockerfile: Path) -> set[str]:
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
            if source.startswith("--") or source in {".", ".."}:
                continue
            copied.add(Path(source).name)
    return copied


def missing_startup_modules(root: Path, startup: tuple[str, ...] = ("webapp.py", "headless_runtime.py")) -> tuple[str, ...]:
    """Return root-level local modules reachable by static imports but not copied."""
    dockerfile = root / "Dockerfile"
    copied = _docker_copy_sources(dockerfile)
    pending = list(startup)
    visited: set[str] = set()
    missing: set[str] = set()

    while pending:
        filename = pending.pop()
        if filename in visited:
            continue
        visited.add(filename)
        source = root / filename
        if not source.is_file():
            continue
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        except (OSError, UnicodeError, SyntaxError):
            continue
        modules: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.add(node.module.split(".", 1)[0])
        for module in modules:
            local_file = module + ".py"
            if (root / local_file).is_file() and local_file not in visited:
                pending.append(local_file)
                if local_file not in copied:
                    missing.add(local_file)

    return tuple(sorted(missing))


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    missing = missing_startup_modules(root)
    if missing:
        print("Dockerfile omits startup-imported local Python modules:")
        for filename in missing:
            print(f"  {filename}")
        return 1
    print("PASS: statically discovered startup Python modules are included in Docker COPY sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
