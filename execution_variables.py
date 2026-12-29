"""Typed, isolated execution arguments and scoped variables.

Semantics are deliberately explicit: names are case-sensitive; arguments are
read-only layered frames; variables resolve local-to-parent; JSON null is a
present value; interpolation is limited to scalar JSON values.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping

MAX_CONTEXT_ENTRIES = 256
MAX_CONTEXT_DEPTH = 8
MAX_VARIABLE_SCOPE_DEPTH = 12
MAX_CONTEXT_BYTES = 32_768
MAX_VARIABLE_NAME = 64
MAX_INTERPOLATION_LENGTH = 16_384
_TOKEN = re.compile(r"\$\{([A-Za-z0-9_][A-Za-z0-9_.-]{0,63})\}")


@dataclass(frozen=True)
class VariableLookup:
    found: bool
    value: Any = None
    source: str | None = None


def _validate_json_value(value: Any, *, depth: int = 0) -> Any:
    if depth > MAX_CONTEXT_DEPTH:
        raise ValueError("Execution context value exceeds the maximum nesting depth.")
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("Execution context numbers must be finite.")
        return value
    if isinstance(value, list):
        if len(value) > MAX_CONTEXT_ENTRIES:
            raise ValueError("Execution context list contains too many entries.")
        return [_validate_json_value(item, depth=depth + 1) for item in value]
    if isinstance(value, dict):
        if len(value) > MAX_CONTEXT_ENTRIES or any(not isinstance(key, str) for key in value):
            raise ValueError("Execution context objects must have bounded string keys.")
        return {key: _validate_json_value(item, depth=depth + 1) for key, item in value.items()}
    raise ValueError("Execution context values must be JSON-compatible.")


def _bounded_mapping(values: Mapping[str, Any], label: str) -> dict[str, Any]:
    if not isinstance(values, Mapping) or len(values) > MAX_CONTEXT_ENTRIES:
        raise ValueError(f"{label} must be a bounded mapping.")
    normalized: dict[str, Any] = {}
    for key, value in values.items():
        if not isinstance(key, str) or not key or len(key) > MAX_VARIABLE_NAME:
            raise ValueError(f"{label} names must be 1-64 characters.")
        if key in normalized:
            raise ValueError(f"{label} names must be unique.")
        normalized[key] = _validate_json_value(value)
    try:
        size = len(json.dumps(normalized, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ValueError(f"{label} must contain JSON values.") from exc
    if size > MAX_CONTEXT_BYTES:
        raise ValueError(f"{label} exceeds the maximum serialized size.")
    return normalized


class ExecutionArgumentStack:
    """Read-only stack of argument frames; newest frame wins."""

    def __init__(self, initial: Mapping[str, Any] | None = None) -> None:
        self._frames: list[dict[str, Any]] = []
        if initial is not None:
            self.push(initial)

    def push(self, frame: Mapping[str, Any]) -> None:
        if len(self._frames) >= MAX_CONTEXT_DEPTH:
            raise ValueError("Argument stack exceeds the maximum frame depth.")
        self._frames.append(_bounded_mapping(frame, "Arguments"))

    def pop(self) -> None:
        if not self._frames:
            raise IndexError("Argument stack is empty.")
        self._frames.pop()

    def set(self, name: str, value: Any) -> None:
        """Set a value in the current argument frame without mutating parent frames."""
        if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
            raise ValueError("Argument name must be 1-64 characters.")
        normalized = _validate_json_value(value)
        candidate = dict(self._frames[-1]) if self._frames else {}
        candidate[name] = normalized
        validated = _bounded_mapping(candidate, "Arguments")
        if self._frames:
            self._frames[-1] = validated
        else:
            self._frames.append(validated)

    def delete(self, name: str) -> bool:
        """Remove a value from the newest frame that defines it."""
        if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
            raise ValueError("Argument name must be 1-64 characters.")
        for frame in reversed(self._frames):
            if name in frame:
                del frame[name]
                return True
        return False

    def clear_current(self) -> int:
        """Remove only the newest argument frame's values."""
        if not self._frames:
            return 0
        removed = len(self._frames[-1])
        self._frames[-1] = {}
        return removed

    def lookup(self, name: str) -> VariableLookup:
        if not isinstance(name, str):
            raise ValueError("Argument name must be text.")
        for frame in reversed(self._frames):
            if name in frame:
                return VariableLookup(True, _validate_json_value(frame[name]), "argument")
        return VariableLookup(False)

    def snapshot(self) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        for frame in self._frames:
            merged.update(frame)
        return _bounded_mapping(merged, "Arguments")


class ExecutionVariableScope:
    """Mutable local variables with explicit parent-scope read inheritance."""

    def __init__(
        self,
        initial: Mapping[str, Any] | None = None,
        *,
        parent: "ExecutionVariableScope | None" = None,
    ) -> None:
        if parent is not None and not isinstance(parent, ExecutionVariableScope):
            raise ValueError("Variable scope parent must be an execution variable scope.")
        depth = 1
        ancestor = parent
        while ancestor is not None:
            depth += 1
            if depth > MAX_VARIABLE_SCOPE_DEPTH:
                raise ValueError("Variable scope exceeds the maximum parent depth.")
            ancestor = ancestor.parent
        self.parent = parent
        self._values = _bounded_mapping(initial if initial is not None else {}, "Variables")

    def lookup(self, name: str) -> VariableLookup:
        if not isinstance(name, str):
            raise ValueError("Variable name must be text.")
        if name in self._values:
            return VariableLookup(True, _validate_json_value(self._values[name]), "local")
        if self.parent is not None:
            inherited = self.parent.lookup(name)
            if inherited.found:
                return VariableLookup(True, inherited.value, "parent")
        return VariableLookup(False)

    def set(self, name: str, value: Any) -> None:
        if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
            raise ValueError("Variable name must be 1-64 characters.")
        normalized = _validate_json_value(value)
        candidate = dict(self._values)
        candidate[name] = normalized
        _bounded_mapping(candidate, "Variables")
        self._values = candidate

    def set_many(self, values: Mapping[str, Any]) -> None:
        """Atomically set several local values after validating the full scope."""
        if not isinstance(values, Mapping):
            raise ValueError("Variables to set must be a mapping.")
        candidate = dict(self._values)
        for name, value in values.items():
            if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
                raise ValueError("Variable name must be 1-64 characters.")
            candidate[name] = _validate_json_value(value)
        _bounded_mapping(candidate, "Variables")
        self._values = candidate

    def delete(self, name: str) -> bool:
        """Remove a local value; inherited parent values remain visible."""
        if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
            raise ValueError("Variable name must be 1-64 characters.")
        if name not in self._values:
            return False
        candidate = dict(self._values)
        del candidate[name]
        self._values = candidate
        return True

    def clear(self) -> int:
        """Remove every local variable while preserving inherited parent values."""
        removed = len(self._values)
        self._values = {}
        return removed

    def increment(self, name: str, amount: int | float = 1) -> int | float:
        current = self.lookup(name)
        if current.found and (isinstance(current.value, bool) or not isinstance(current.value, (int, float))):
            raise ValueError("Only numeric variables can be incremented.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise ValueError("Increment amount must be numeric.")
        value = (current.value if current.found else 0) + amount
        if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
            raise ValueError("Increment result must be finite.")
        self.set(name, value)
        return value

    def child(self) -> "ExecutionVariableScope":
        return ExecutionVariableScope(parent=self)

    def snapshot(self, *, include_parent: bool = True) -> dict[str, Any]:
        values = self.parent.snapshot(include_parent=True) if include_parent and self.parent else {}
        values.update(self._values)
        return _bounded_mapping(values, "Variables")


def _lookup_dotted_path(value: Any, path: str) -> VariableLookup:
    """Resolve bounded, case-sensitive object keys and numeric list indexes."""
    current = value
    segments = path.split(".")
    if len(segments) > MAX_CONTEXT_DEPTH or any(not segment for segment in segments):
        return VariableLookup(False)
    for segment in segments:
        if isinstance(current, Mapping):
            if segment not in current:
                return VariableLookup(False)
            current = current[segment]
        elif isinstance(current, list):
            if (not segment.isascii() or not segment.isdigit()
                    or (segment != "0" and segment.startswith("0"))):
                return VariableLookup(False)
            # Avoid converting arbitrarily large numeric tokens to integers.
            if len(segment) > 9:
                return VariableLookup(False)
            index = int(segment)
            if index >= len(current):
                return VariableLookup(False)
            current = current[index]
        else:
            return VariableLookup(False)
    return VariableLookup(True, _validate_json_value(current), "path")


def resolve_value(name: str, arguments: ExecutionArgumentStack, variables: ExecutionVariableScope) -> VariableLookup:
    """Resolve exact names first, then dotted paths; variables shadow arguments."""
    if not isinstance(name, str) or not name or len(name) > MAX_VARIABLE_NAME:
        raise ValueError("Execution value name must be 1-64 characters.")
    variable = variables.lookup(name)
    if variable.found:
        return variable
    argument = arguments.lookup(name)
    if argument.found:
        return argument
    if "." not in name:
        return VariableLookup(False)
    # Resolve a dotted path from the newest variable/argument root without
    # allowing a missing variable path to mask an available argument path.
    roots = []
    for frame in reversed(variables.snapshot().items()):
        roots.append((frame[0], frame[1], "variable"))
    for frame in reversed(arguments.snapshot().items()):
        roots.append((frame[0], frame[1], "argument"))
    root_name, separator, remainder = name.partition(".")
    for candidate_name, candidate_value, source in roots:
        if candidate_name != root_name:
            continue
        result = _lookup_dotted_path(candidate_value, remainder)
        if result.found:
            return VariableLookup(True, result.value, source)
    return VariableLookup(False)


def interpolate_template(
    template: str,
    arguments: ExecutionArgumentStack,
    variables: ExecutionVariableScope,
) -> str:
    """Resolve `${name}` tokens; reject missing and non-scalar values."""
    if not isinstance(template, str) or len(template) > MAX_INTERPOLATION_LENGTH:
        raise ValueError("Template must be bounded text.")
    def replace(match: re.Match[str]) -> str:
        result = resolve_value(match.group(1), arguments, variables)
        if not result.found:
            raise ValueError(f"Unknown execution value: {match.group(1)}")
        value = result.value
        if value is None:
            return ""
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, (str, int, float)):
            return str(value)
        raise ValueError("Only scalar values can be interpolated into text.")
    return _TOKEN.sub(replace, template)
