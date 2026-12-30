"""Bounded native action execution contracts and sequential execution engine.

The engine itself has no implicit executors and fails closed for unknown step
types. The application service explicitly registers reviewed invocation-local
Core operations and separately guarded provider executors.
"""
from __future__ import annotations

import json
import logging
import math
import random
import re
import threading
from datetime import datetime, timezone
import time
from dataclasses import dataclass, field
from enum import Enum
from itertools import islice
from typing import Any, Callable, Mapping

from execution_variables import ExecutionArgumentStack, ExecutionVariableScope, VariableLookup, resolve_value

MAX_EXECUTION_STEPS = 500
MAX_EXECUTION_DEPTH = 12
MAX_EXECUTION_SECONDS = 60.0


class ActionExecutionStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    UNSUPPORTED = "unsupported"
    NOT_ENABLED = "not_enabled"


class StepExecutionStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    UNSUPPORTED = "unsupported"
    SKIPPED = "skipped"


@dataclass
class ExecutionBudget:
    """Shared limits for a root action and all nested action invocations."""

    deadline: float
    max_steps: int
    max_depth: int
    counter: list[int] = field(default_factory=lambda: [0])
    action_stack: list[str] = field(default_factory=list)


@dataclass
class ExecutionContext:
    """Typed values scoped to one invocation; child contexts inherit explicitly."""

    arguments: ExecutionArgumentStack = field(default_factory=ExecutionArgumentStack)
    variables: ExecutionVariableScope = field(default_factory=ExecutionVariableScope)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.arguments, Mapping):
            self.arguments = ExecutionArgumentStack(self.arguments)
        if isinstance(self.variables, Mapping):
            self.variables = ExecutionVariableScope(self.variables)
        if not isinstance(self.arguments, ExecutionArgumentStack) or not isinstance(self.variables, ExecutionVariableScope):
            raise ValueError("Execution context requires typed argument and variable scopes.")
        if not isinstance(self.metadata, dict):
            raise ValueError("Execution metadata must be an object.")

    def lookup(self, name: str) -> VariableLookup:
        return resolve_value(name, self.arguments, self.variables)

    def child(self, arguments: Mapping[str, Any] | None = None) -> "ExecutionContext":
        child_arguments = ExecutionArgumentStack(self.arguments.snapshot())
        if arguments is not None:
            child_arguments.push(arguments)
        # Nested actions share the root execution budget and authorization/
        # telemetry hooks, but control-flow state belongs to one invocation.
        # In particular, a nested flow.stop must not stop its caller, and a
        # nested loop-break must never target a caller's active While frame.
        child_metadata = {
            key: value for key, value in self.metadata.items()
            if key not in {
                "_native_action_stop_requested", "_native_action_loop_frames",
                "_native_action_regex_capture_names",
            }
        }
        child_metadata["_native_action_loop_frames"] = []
        return ExecutionContext(
            arguments=child_arguments,
            variables=self.variables.child(),
            metadata=child_metadata,
        )


@dataclass(frozen=True)
class StepExecutionRecord:
    step_id: str
    step_type: str
    status: StepExecutionStatus
    started_at: float
    finished_at: float
    error: str | None = None

    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.finished_at - self.started_at)


@dataclass(frozen=True)
class ActionExecutionResult:
    action_id: str
    status: ActionExecutionStatus
    started_at: float
    finished_at: float
    steps: tuple[StepExecutionRecord, ...]
    error: str | None = None

    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.finished_at - self.started_at)


@dataclass(frozen=True)
class StepExecutionOutcome:
    """Executor return value; errors are sanitized before entering history.

    Successful executors may publish a bounded JSON result for later steps.
    Results are opt-in so existing executors retain their original behavior.
    """

    error: str | None = None
    result: Any = None
    has_result: bool = False


StepExecutor = Callable[[Mapping[str, Any], ExecutionContext, threading.Event], StepExecutionOutcome | None]


class SubActionExecutorRegistry:
    """Explicit allowlist of native executors keyed by sub-action type."""

    def __init__(self) -> None:
        self._executors: dict[str, StepExecutor] = {}
        self._lock = threading.RLock()

    def register(self, step_type: str, executor: StepExecutor) -> None:
        if not isinstance(step_type, str) or not step_type.strip() or not callable(executor):
            raise ValueError("A valid sub-action type and callable executor are required.")
        with self._lock:
            if step_type in self._executors:
                raise ValueError("An executor is already registered for this sub-action type.")
            self._executors[step_type] = executor

    def get(self, step_type: str) -> StepExecutor | None:
        with self._lock:
            return self._executors.get(step_type)

    def supported_types(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._executors))


def register_core_scope_executors(registry: SubActionExecutorRegistry) -> None:
    """Register safe, in-memory Core scope operations.

    These operations are deliberately limited to the invocation context; they
    do not perform provider, filesystem, network, or process side effects.
    """
    def set_argument(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "value"}:
            return StepExecutionOutcome("Set Argument configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        try:
            context.arguments.set(name, config["value"])
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument value is invalid.")
        return None

    def delete_argument(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Delete Argument configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        try:
            context.arguments.delete(name)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument name is invalid.")
        return None

    def clear_arguments(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or config:
            return StepExecutionOutcome("Clear Arguments configuration must be empty.")
        try:
            removed = context.arguments.clear_current()
        except (TypeError, ValueError):
            return StepExecutionOutcome("Invocation arguments could not be cleared.")
        return StepExecutionOutcome(result={"operation": "clear_current_frame", "removed": removed}, has_result=True)

    def copy_argument(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Copy Argument configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source argument name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target argument name must be 1-64 characters.")
        try:
            source = context.arguments.lookup(source_name)
            context.arguments.set(target_name, source.value if source.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument copy is invalid.")
        return StepExecutionOutcome(result={
            "source_name": source_name, "target_name": target_name,
            "copied": source.found,
        }, has_result=True)

    def get_argument(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Get Argument configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            found = context.arguments.lookup(name)
            # A missing lookup must clear a previous result from an earlier
            # step/invocation frame rather than leave stale data observable.
            context.variables.set(variable_name, found.value if found.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument lookup result is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "found": found.found,
            "value": found.value if found.found else None,
        }, has_result=True)

    def variable_exists(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Variable Exists configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            found = context.variables.lookup(name).found
            context.variables.set(variable_name, found)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable existence lookup is invalid.")
        return StepExecutionOutcome(result={"name": name, "exists": found}, has_result=True)

    def get_variable_type(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Get Variable Type configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            lookup = context.variables.lookup(name)
            value = lookup.value if lookup.found else None
            if not lookup.found:
                value_type = "missing"
            elif value is None:
                value_type = "null"
            elif isinstance(value, bool):
                value_type = "boolean"
            elif isinstance(value, (int, float)):
                value_type = "number"
            elif isinstance(value, str):
                value_type = "string"
            elif isinstance(value, list):
                value_type = "array"
            elif isinstance(value, Mapping):
                value_type = "object"
            else:
                value_type = "other"
            context.variables.set(variable_name, value_type)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable type lookup is invalid.")
        return StepExecutionOutcome(result={"name": name, "found": lookup.found, "type": value_type}, has_result=True)

    def get_variable(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Get Variable configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            found = context.variables.lookup(name)
            # Keep the destination deterministic when the source is absent.
            context.variables.set(variable_name, found.value if found.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable lookup result is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "found": found.found,
            "value": found.value if found.found else None,
        }, has_result=True)

    def copy_variable(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Copy Variable configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            context.variables.set(target_name, source.value if source.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable copy is invalid.")
        return StepExecutionOutcome(result={
            "source_name": source_name, "target_name": target_name,
            "copied": source.found,
        }, has_result=True)

    def append_array_item(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "value"}:
            return StepExecutionOutcome("Append Array Item configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            updated = [*source.value, config["value"]]
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array append value is invalid.")
        return StepExecutionOutcome(result={
            "source_name": source_name, "target_name": target_name,
            "length": len(updated),
        }, has_result=True)

    def get_object_keys(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Get Object Keys configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        keys = []
        for key in source.value:
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            if not isinstance(key, str):
                return StepExecutionOutcome("Source object contains a non-string key.")
            keys.append(key)
        try:
            encoded = json.dumps(keys, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Object keys exceed the supported size.")
            context.variables.set(target_name, keys)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object keys are invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "keys": keys, "count": len(keys), "listed": True}, has_result=True)

    def get_object_values(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Get Object Values configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        values = []
        try:
            for value in source.value.values():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                # Validate each value as JSON before publishing any destination mutation.
                json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                values.append(value)
            encoded = json.dumps(values, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Object values exceed the supported size.")
            context.variables.set(target_name, values)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "values": values, "count": len(values), "listed": True}, has_result=True)

    def get_object_size(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Get Object Size configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        count = 0
        for _ in source.value:
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            count += 1
        try:
            context.variables.set(target_name, count)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Object property count could not be stored.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "count": count, "size": count}, has_result=True)

    def object_has_key(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "key", "target_name"}:
            return StepExecutionOutcome("Object Has Key configuration is invalid.")
        source_name, key, target_name = config.get("source_name"), config.get("key"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(key, str) or len(key) > 256:
            return StepExecutionOutcome("Object key must be a string of at most 256 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        found = key in source.value
        try:
            context.variables.set(target_name, found)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Object key result could not be stored.")
        return StepExecutionOutcome(result={"source_name": source_name, "key": key,
            "target_name": target_name, "found": found}, has_result=True)

    def apply_object_defaults(config: Mapping[str, Any], context: ExecutionContext,
                              cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "defaults_name", "target_name"}:
            return StepExecutionOutcome("Apply Object Defaults configuration is invalid.")
        source_name, defaults_name, target_name = (
            config.get("source_name"), config.get("defaults_name"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Defaults", defaults_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        defaults = context.variables.lookup(defaults_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if not defaults.found or not isinstance(defaults.value, Mapping):
            return StepExecutionOutcome("Defaults variable must contain a JSON object.")
        result = {}
        try:
            for key, value in defaults.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Defaults object contains a non-string key.")
                result[key] = value
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                result[key] = value
            encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Defaulted object exceeds the supported size.")
            context.variables.set(target_name, result)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source objects are not valid bounded JSON.")
        applied = sum(1 for key in defaults.value if key not in source.value)
        return StepExecutionOutcome(result={"source_name": source_name, "defaults_name": defaults_name,
            "target_name": target_name, "object": result, "applied_defaults": applied,
            "count": len(result)}, has_result=True)
    def rename_object_key(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "key", "new_key", "target_name"}:
            return StepExecutionOutcome("Rename Object Key configuration is invalid.")
        source_name, key, new_key, target_name = (
            config.get("source_name"), config.get("key"), config.get("new_key"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(key, str) or not key or len(key) > 256:
            return StepExecutionOutcome("Existing property key must be 1-256 characters.")
        if not isinstance(new_key, str) or not new_key or len(new_key) > 256:
            return StepExecutionOutcome("New property key must be 1-256 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if key not in source.value:
            return StepExecutionOutcome("Source object does not contain the property to rename.")
        if new_key != key and new_key in source.value:
            return StepExecutionOutcome("New property key already exists in the source object.")
        renamed = {}
        try:
            for current_key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(current_key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                renamed[new_key if current_key == key else current_key] = value
            encoded = json.dumps(renamed, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Renamed object exceeds the supported size.")
            context.variables.set(target_name, renamed)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "old_key": key, "new_key": new_key, "object": renamed, "renamed": key != new_key},
            has_result=True)

    def merge_objects(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "overlay_name", "target_name"}:
            return StepExecutionOutcome("Merge Objects configuration is invalid.")
        source_name, overlay_name, target_name = (
            config.get("source_name"), config.get("overlay_name"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Overlay", overlay_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        overlay = context.variables.lookup(overlay_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if not overlay.found or not isinstance(overlay.value, Mapping):
            return StepExecutionOutcome("Overlay variable must contain a JSON object.")
        merged = {}
        try:
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                merged[key] = value
            for key, value in overlay.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Overlay object contains a non-string key.")
                merged[key] = value
            encoded = json.dumps(merged, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Merged object exceeds the supported size.")
            context.variables.set(target_name, merged)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source objects are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "overlay_name": overlay_name,
            "target_name": target_name, "merged": True, "count": len(merged)}, has_result=True)

    def omit_object_keys(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "keys_name", "target_name"}:
            return StepExecutionOutcome("Omit Object Keys configuration is invalid.")
        source_name, keys_name, target_name = (
            config.get("source_name"), config.get("keys_name"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Keys", keys_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        requested = context.variables.lookup(keys_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if not requested.found or not isinstance(requested.value, list):
            return StepExecutionOutcome("Keys variable must contain an array of property names.")
        excluded = set()
        for key in requested.value:
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            if not isinstance(key, str):
                return StepExecutionOutcome("Keys array must contain only strings.")
            excluded.add(key)
        omitted = {}
        try:
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                if key not in excluded:
                    omitted[key] = value
            encoded = json.dumps(omitted, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Omitted object exceeds the supported size.")
            context.variables.set(target_name, omitted)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "keys_name": keys_name,
            "target_name": target_name, "object": omitted, "count": len(omitted)}, has_result=True)
    def pick_object_keys(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "keys_name", "target_name"}:
            return StepExecutionOutcome("Pick Object Keys configuration is invalid.")
        source_name, keys_name, target_name = (
            config.get("source_name"), config.get("keys_name"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Keys", keys_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        requested = context.variables.lookup(keys_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        if not requested.found or not isinstance(requested.value, list):
            return StepExecutionOutcome("Keys variable must contain an array of property names.")
        selected = set()
        for key in requested.value:
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            if not isinstance(key, str):
                return StepExecutionOutcome("Keys array must contain only strings.")
            selected.add(key)
        picked = {}
        try:
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                if key in selected:
                    picked[key] = value
            encoded = json.dumps(picked, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Picked object exceeds the supported size.")
            context.variables.set(target_name, picked)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "keys_name": keys_name,
            "target_name": target_name, "object": picked, "count": len(picked)}, has_result=True)

    def object_from_entries(config: Mapping[str, Any], context: ExecutionContext,
                            cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Object From Entries configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, list):
            return StepExecutionOutcome("Source variable must contain an array of key/value pairs.")
        result_object = {}
        try:
            for pair in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[0], str):
                    return StepExecutionOutcome("Each entry must be a two-item array with a string key.")
                key, value = pair
                if key in result_object:
                    return StepExecutionOutcome("Source entries contain a duplicate property key.")
                result_object[key] = value
            encoded = json.dumps(result_object, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Reconstructed object exceeds the supported size.")
            context.variables.set(target_name, result_object)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source entries are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "object": result_object, "count": len(result_object), "created": True}, has_result=True)

    def object_values(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Object Values configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        values = []
        try:
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                values.append(value)
            encoded = json.dumps(values, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Object values exceed the supported size.")
            context.variables.set(target_name, values)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "values": values, "count": len(values), "listed": True}, has_result=True)

    def object_entries(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Object Entries configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, Mapping):
            return StepExecutionOutcome("Source variable must contain a JSON object.")
        entries = []
        try:
            for key, value in source.value.items():
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(key, str):
                    return StepExecutionOutcome("Source object contains a non-string key.")
                entries.append([key, value])
            encoded = json.dumps(entries, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Object entries exceed the supported size.")
            context.variables.set(target_name, entries)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source object values are not valid bounded JSON.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "entries": entries, "count": len(entries), "listed": True}, has_result=True)

    def parse_json_path(path: Any) -> list[str] | None:
        """Accept legacy dotted paths and RFC 6901-style slash paths."""
        if not isinstance(path, str) or len(path) > 256:
            return None
        # RFC 6901 defines the empty pointer as the document root. Dotted
        # paths remain non-empty to avoid treating a typo as a root lookup.
        if path == "":
            return []
        if path.startswith("/"):
            raw_parts = path[1:].split("/")
            if len(raw_parts) > 32:
                return None
            parts = []
            for part in raw_parts:
                decoded = []
                index = 0
                while index < len(part):
                    if part[index] != "~":
                        decoded.append(part[index])
                        index += 1
                        continue
                    if index + 1 >= len(part) or part[index + 1] not in "01":
                        return None
                    decoded.append("~" if part[index + 1] == "0" else "/")
                    index += 2
                parts.append("".join(decoded))
            return parts
        parts = path.split(".")
        return parts if len(parts) <= 32 and all(parts) else None
    def get_object_path(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "path", "variable_name"}:
            return StepExecutionOutcome("Get Object Path configuration is invalid.")
        source_name, path, variable_name = config.get("source_name"), config.get("path"), config.get("variable_name")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        parts = parse_json_path(path)
        if parts is None:
            return StepExecutionOutcome("Object path must contain 1-32 valid segments.")
        try:
            source = context.variables.lookup(source_name)
            value = source.value if source.found else None
            found = source.found
            if found:
                for part in parts:
                    if isinstance(value, Mapping) and part in value:
                        value = value[part]
                    elif isinstance(value, list) and (part.isascii() and part.isdigit()) and (part == "0" or not part.startswith("0")):
                        index = int(part)
                        if index >= len(value):
                            found = False
                            break
                        value = value[index]
                    else:
                        found = False
                        break
            # A missing path is a non-destructive lookup: preserve any
            # existing destination value while reporting found=False below.
            if found:
                context.variables.set(variable_name, value)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Object path lookup is invalid.")
        return StepExecutionOutcome(result={
            "source_name": source_name, "path": path,
            "variable_name": variable_name, "found": found,
            "value": value if found else None,
        }, has_result=True)

    def set_object_path(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "path", "value", "target_name"}:
            return StepExecutionOutcome("Set Object Path configuration is invalid.")
        source_name, target_name, path = config.get("source_name"), config.get("target_name"), config.get("path")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        parts = parse_json_path(path)
        if parts is None:
            return StepExecutionOutcome("Object path must contain 1-32 valid segments.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found:
                return StepExecutionOutcome("Source variable does not exist.")
            if not parts:
                encoded = json.dumps(config["value"], ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                if len(encoded.encode("utf-8")) > 16_384:
                    return StepExecutionOutcome("Updated JSON value exceeds the supported size.")
                context.variables.set(target_name, config["value"])
                return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
                    "path": path, "updated": True}, has_result=True)
            if not isinstance(source.value, (Mapping, list)):
                return StepExecutionOutcome("Non-root paths require a JSON object or array.")
            updated = json.loads(json.dumps(source.value, ensure_ascii=False, allow_nan=False))
            current = updated
            for part in parts[:-1]:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if isinstance(current, dict):
                    if part not in current:
                        current[part] = {}
                    current = current[part]
                elif isinstance(current, list) and (part.isascii() and part.isdigit()) and (part == "0" or not part.startswith("0")):
                    index = int(part)
                    if index >= len(current):
                        return StepExecutionOutcome("Array path index is out of range.")
                    current = current[index]
                else:
                    return StepExecutionOutcome("Every parent path segment must identify an object or array.")
                if not isinstance(current, (dict, list)):
                    return StepExecutionOutcome("Every parent path segment must be an object or array.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            leaf = parts[-1]
            if isinstance(current, dict):
                current[leaf] = config["value"]
            elif isinstance(current, list) and (leaf.isascii() and leaf.isdigit()) and (leaf == "0" or not leaf.startswith("0")):
                index = int(leaf)
                if index >= len(current):
                    return StepExecutionOutcome("Array path index is out of range.")
                current[index] = config["value"]
            else:
                return StepExecutionOutcome("Object path does not identify an object key or existing array index.")
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON value exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Object path update is invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "path": path, "updated": True}, has_result=True)

    def delete_object_path(config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "path", "target_name"}:
            return StepExecutionOutcome("Delete Object Path configuration is invalid.")
        source_name, target_name, path = config.get("source_name"), config.get("target_name"), config.get("path")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        parts = parse_json_path(path)
        if parts is None:
            return StepExecutionOutcome("Object path must contain 1-32 valid segments.")
        if not parts:
            return StepExecutionOutcome("The document root cannot be deleted.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, (Mapping, list)):
                return StepExecutionOutcome("Source variable must contain a JSON object or array.")
            updated = json.loads(json.dumps(source.value, ensure_ascii=False, allow_nan=False))
            current = updated
            for part in parts[:-1]:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if isinstance(current, dict) and part in current:
                    current = current[part]
                elif isinstance(current, list) and (part.isascii() and part.isdigit()) and (part == "0" or not part.startswith("0")) and int(part) < len(current):
                    current = current[int(part)]
                else:
                    return StepExecutionOutcome("Object path does not exist.")
                if not isinstance(current, (dict, list)):
                    return StepExecutionOutcome("Object path parent must be an object or array.")
            leaf = parts[-1]
            if isinstance(current, dict):
                if leaf not in current:
                    return StepExecutionOutcome("Object path does not exist.")
                del current[leaf]
            elif isinstance(current, list) and (leaf.isascii() and leaf.isdigit()) and (leaf == "0" or not leaf.startswith("0")) and int(leaf) < len(current):
                current.pop(int(leaf))
            else:
                return StepExecutionOutcome("Object path does not identify an existing object key or array index.")
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON value exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Object path deletion is invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "path": path, "deleted": True}, has_result=True)

    def replace_array_item(config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "index", "value"}:
            return StepExecutionOutcome("Replace Array Item configuration is invalid.")
        source_name, target_name, index = config.get("source_name"), config.get("target_name"), config.get("index")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            return StepExecutionOutcome("Array replacement index must be a non-negative integer.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            if index >= len(source.value):
                return StepExecutionOutcome("Array replacement index is out of range.")
            updated = list(source.value)
            updated[index] = config["value"]
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array replacement value is invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "index": index, "length": len(updated), "replaced": True}, has_result=True)

    def unique_array(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Unique Array configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            updated = []
            for item in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                json.dumps(item, ensure_ascii=False, allow_nan=False)
                if not any(json_values_equal(item, existing) for existing in updated):
                    updated.append(item)
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Unique JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "length": len(updated), "removed_duplicates": len(source.value) - len(updated),
            "unique": True}, has_result=True)

    def array_index_of(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "value", "target_name"}:
            return StepExecutionOutcome("Array Index Of configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            json.dumps(config["value"], ensure_ascii=False, allow_nan=False)
            index = -1
            for position, item in enumerate(source.value):
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                json.dumps(item, ensure_ascii=False, allow_nan=False)
                if json_values_equal(item, config["value"]):
                    index = position
                    break
            context.variables.set(target_name, index)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "index": index, "found": index >= 0, "searched": True}, has_result=True)

    def array_count(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "value", "target_name"}:
            return StepExecutionOutcome("Array Count configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            json.dumps(config["value"], ensure_ascii=False, allow_nan=False)
            count = 0
            for item in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                json.dumps(item, ensure_ascii=False, allow_nan=False)
                if json_values_equal(item, config["value"]):
                    count += 1
            context.variables.set(target_name, count)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "count": count, "counted": True}, has_result=True)

    def json_values_equal(left: Any, right: Any) -> bool:
        """Compare JSON values structurally, treating integer and decimal numbers equally."""
        if isinstance(left, bool) or isinstance(right, bool):
            return type(left) is bool and type(right) is bool and left is right
        if isinstance(left, (int, float)) and isinstance(right, (int, float)):
            return left == right
        if isinstance(left, dict) and isinstance(right, dict):
            return left.keys() == right.keys() and all(
                json_values_equal(left[key], right[key]) for key in left
            )
        if isinstance(left, list) and isinstance(right, list):
            return len(left) == len(right) and all(
                json_values_equal(a, b) for a, b in zip(left, right)
            )
        return type(left) is type(right) and left == right

    def array_contains(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "value", "target_name"}:
            return StepExecutionOutcome("Array Contains configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            json.dumps(config["value"], ensure_ascii=False, allow_nan=False)
            found = False
            for item in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                json.dumps(item, ensure_ascii=False, allow_nan=False)
                if json_values_equal(item, config["value"]):
                    found = True
                    break
            context.variables.set(target_name, found)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "found": found, "contains": True}, has_result=True)

    def filter_array(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "match_value", "keep_matches"}:
            return StepExecutionOutcome("Filter Array configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        keep_matches = config.get("keep_matches")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(keep_matches, bool):
            return StepExecutionOutcome("Keep matches must be a boolean.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            json.dumps(config["match_value"], ensure_ascii=False, allow_nan=False)
            updated = []
            for item in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                json.dumps(item, ensure_ascii=False, allow_nan=False)
                matches = json_values_equal(item, config["match_value"])
                if matches == keep_matches:
                    updated.append(item)
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Filtered JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "keep_matches": keep_matches, "length": len(updated), "filtered": True}, has_result=True)

    def sort_array(config: Mapping[str, Any], context: ExecutionContext,
                    cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "order"}:
            return StepExecutionOutcome("Sort Array configuration is invalid.")
        source_name, target_name, order = config.get("source_name"), config.get("target_name"), config.get("order")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if order not in ("ascending", "descending"):
            return StepExecutionOutcome("Sort order must be ascending or descending.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            values = list(source.value)
            if values:
                if all(isinstance(item, str) for item in values):
                    pass
                elif all(isinstance(item, (int, float)) and not isinstance(item, bool)
                         and (not isinstance(item, float) or math.isfinite(item))
                         for item in values):
                    pass
                else:
                    return StepExecutionOutcome("Array sorting supports homogeneous strings or finite numbers only.")
            updated = sorted(values, reverse=order == "descending")
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Sorted JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source array cannot be sorted.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "order": order, "length": len(updated), "sorted": True}, has_result=True)

    def reverse_array(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name"}:
            return StepExecutionOutcome("Reverse Array configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            updated = list(reversed(source.value))
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Reversed JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "length": len(updated), "reversed": True}, has_result=True)

    def flatten_array(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "depth"}:
            return StepExecutionOutcome("Flatten Array configuration is invalid.")
        source_name, target_name, depth = config.get("source_name"), config.get("target_name"), config.get("depth")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if type(depth) is not int or not 1 <= depth <= 16:
            return StepExecutionOutcome("Flatten depth must be an integer from 1 to 16.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            flattened = []
            pending = [(item, 1) for item in reversed(source.value)]
            while pending:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                item, level = pending.pop()
                if isinstance(item, list) and level <= depth:
                    pending.extend((child, level + 1) for child in reversed(item))
                else:
                    json.dumps(item, ensure_ascii=False, allow_nan=False)
                    flattened.append(item)
                    if len(flattened) > 4096:
                        return StepExecutionOutcome("Flattened JSON array exceeds the supported item count.")
            encoded = json.dumps(flattened, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Flattened JSON array exceeds the supported size.")
            context.variables.set(target_name, flattened)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "depth": depth, "length": len(flattened), "flattened": True}, has_result=True)
    def slice_array(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "start", "end"}:
            return StepExecutionOutcome("Slice Array configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        start, end = config.get("start"), config.get("end")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if isinstance(start, bool) or not isinstance(start, int) or start < 0:
            return StepExecutionOutcome("Array slice start must be a non-negative integer.")
        if isinstance(end, bool) or not isinstance(end, int) or end < 0 or end < start:
            return StepExecutionOutcome("Array slice end must be an integer greater than or equal to start.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            if end > len(source.value):
                return StepExecutionOutcome("Array slice end is out of range.")
            updated = list(source.value[start:end])
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Sliced JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source array contains unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "start": start, "end": end, "length": len(updated), "sliced": True}, has_result=True)

    def concatenate_arrays(config: Mapping[str, Any], context: ExecutionContext,
                            cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "other_source_name", "target_name"}:
            return StepExecutionOutcome("Concatenate Arrays configuration is invalid.")
        source_name, other_name, target_name = (
            config.get("source_name"), config.get("other_source_name"), config.get("target_name")
        )
        for label, name in (("Source", source_name), ("Second source", other_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        try:
            first = context.variables.lookup(source_name)
            second = context.variables.lookup(other_name)
            if not first.found or not isinstance(first.value, list):
                return StepExecutionOutcome("First source variable must contain an array.")
            if not second.found or not isinstance(second.value, list):
                return StepExecutionOutcome("Second source variable must contain an array.")
            updated = list(first.value) + list(second.value)
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Concatenated JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Source arrays contain unsupported JSON values.")
        return StepExecutionOutcome(result={"source_name": source_name, "other_source_name": other_name,
            "target_name": target_name, "length": len(updated), "concatenated": True}, has_result=True)

    def remove_array_item(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "index"}:
            return StepExecutionOutcome("Remove Array Item configuration is invalid.")
        source_name, target_name, index = config.get("source_name"), config.get("target_name"), config.get("index")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            return StepExecutionOutcome("Array removal index must be a non-negative integer.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            if index >= len(source.value):
                return StepExecutionOutcome("Array removal index is out of range.")
            updated = list(source.value)
            removed = updated.pop(index)
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array removal value is invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "index": index, "length": len(updated), "removed": True}, has_result=True)

    def insert_array_item(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "index", "value"}:
            return StepExecutionOutcome("Insert Array Item configuration is invalid.")
        source_name, target_name, index = config.get("source_name"), config.get("target_name"), config.get("index")
        if not isinstance(source_name, str) or not source_name or len(source_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(target_name, str) or not target_name or len(target_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            return StepExecutionOutcome("Array insertion index must be a non-negative integer.")
        try:
            source = context.variables.lookup(source_name)
            if not source.found or not isinstance(source.value, list):
                return StepExecutionOutcome("Source variable must contain an array.")
            if index > len(source.value):
                return StepExecutionOutcome("Array insertion index is out of range.")
            updated = list(source.value)
            updated.insert(index, config["value"])
            encoded = json.dumps(updated, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Updated JSON array exceeds the supported size.")
            context.variables.set(target_name, updated)
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return StepExecutionOutcome("Array insertion value is invalid.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "index": index, "length": len(updated), "inserted": True}, has_result=True)

    def set_variable(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "value"}:
            return StepExecutionOutcome("Set Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            context.variables.set(name, config["value"])
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable value is invalid.")
        return None

    def increment_variable(config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return StepExecutionOutcome("Increment Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount", 1)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            context.variables.increment(name, amount)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable increment is invalid.")
        return None

    def decrement_variable(config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return StepExecutionOutcome("Decrement Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount", 1)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome("Decrement amount must be numeric.")
        try:
            context.variables.increment(name, -amount)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable decrement is invalid.")
        return None

    def multiply_variable(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return StepExecutionOutcome("Multiply Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount", 1)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome("Multiply amount must be numeric.")
        try:
            current = context.variables.lookup(name)
            if current.found and (isinstance(current.value, bool) or not isinstance(current.value, (int, float))):
                raise ValueError("Only numeric variables can be multiplied.")
            context.variables.set(name, (current.value if current.found else 0) * amount)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable multiplication is invalid.")
        return None

    def divide_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return StepExecutionOutcome("Divide Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount", 1)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome("Division amount must be numeric.")
        if amount == 0:
            return StepExecutionOutcome("Division by zero is not allowed.")
        try:
            current = context.variables.lookup(name)
            if current.found and (isinstance(current.value, bool) or not isinstance(current.value, (int, float))):
                raise ValueError("Only numeric variables can be divided.")
            result = (current.value if current.found else 0) / amount
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            return StepExecutionOutcome("Variable division is invalid.")
        return None

    def modulo_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return StepExecutionOutcome("Modulo Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount", 1)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome("Modulo divisor must be numeric.")
        if isinstance(amount, float) and not math.isfinite(amount):
            return StepExecutionOutcome("Modulo divisor must be finite.")
        if amount == 0:
            return StepExecutionOutcome("Modulo by zero is not allowed.")
        try:
            current = context.variables.lookup(name)
            if current.found and (isinstance(current.value, bool) or not isinstance(current.value, (int, float))):
                raise ValueError("Only numeric variables can use modulo.")
            if current.found and isinstance(current.value, float) and not math.isfinite(current.value):
                raise ValueError("Current variable value must be finite.")
            result = (current.value if current.found else 0) % amount
            if isinstance(result, float) and not math.isfinite(result):
                raise ValueError("Modulo result must be finite.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            return StepExecutionOutcome("Variable modulo operation is invalid.")
        return None

    def absolute_variable(config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Absolute Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            if isinstance(current.value, bool) or not isinstance(current.value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(current.value, float) and not math.isfinite(current.value):
                return StepExecutionOutcome("Variable value must be finite.")
            result = abs(current.value)
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Absolute value operation is invalid.")
        return None

    def power_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        def reject(code: str, message: str) -> StepExecutionOutcome:
            logging.getLogger("native_actions.execution").warning(
                "Variable power operation rejected (%s).", code,
            )
            return StepExecutionOutcome(message)

        if cancellation.is_set():
            return reject("cancelled", "Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or "name" not in config:
            return reject("configuration", "Power Variable configuration is invalid.")
        name = config.get("name")
        exponent = config.get("amount", 2)
        if not isinstance(name, str) or not name or len(name) > 64:
            return reject("name", "Variable name must be 1-64 characters.")
        if isinstance(exponent, bool) or not isinstance(exponent, (int, float)):
            return reject("exponent_type", "Power exponent must be numeric.")
        if isinstance(exponent, float) and not math.isfinite(exponent):
            return reject("exponent_finite", "Power exponent must be finite.")
        if abs(exponent) > 1024:
            return reject("exponent_limit", "Power exponent exceeds the supported limit.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return reject("missing_variable", "Variable does not exist.")
            base = current.value
            if isinstance(base, bool) or not isinstance(base, (int, float)):
                return reject("variable_type", "Variable must contain a numeric value.")
            if isinstance(base, float) and not math.isfinite(base):
                return reject("variable_finite", "Variable value must be finite.")
            if isinstance(base, int) and base.bit_length() > 65536:
                return reject("integer_size", "Variable integer exceeds the supported size.")
            result = pow(base, exponent)
            if isinstance(result, complex):
                return reject("complex_result", "Power operation produced a complex value.")
            if isinstance(result, float) and not math.isfinite(result):
                return reject("result_finite", "Power result must be finite.")
            if isinstance(result, int) and result.bit_length() > 1048576:
                return reject("result_size", "Power result exceeds the supported size.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError, ZeroDivisionError) as exc:
            # Keep exception messages private: they can contain variable data.
            # The exception class is sufficient to diagnose numeric/runtime
            # incompatibilities without leaking execution-context contents.
            logging.getLogger("native_actions.execution").warning(
                "Variable power operation rejected (%s).", type(exc).__name__,
            )
            return StepExecutionOutcome("Variable power operation is invalid.")
        return None

    def round_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "digits"} or "name" not in config:
            return StepExecutionOutcome("Round Variable configuration is invalid.")
        name = config.get("name")
        digits = config.get("digits", 0)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(digits, bool) or not isinstance(digits, int) or not -15 <= digits <= 15:
            return StepExecutionOutcome("Rounding digits must be an integer from -15 to 15.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            if isinstance(value, int) and value.bit_length() > 65536:
                return StepExecutionOutcome("Variable integer exceeds the supported size.")
            result = round(value, digits)
            if isinstance(result, float) and not math.isfinite(result):
                return StepExecutionOutcome("Rounded value must be finite.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable rounding is invalid.")
        return None

    def integral_rounding_variable(config: Mapping[str, Any], context: ExecutionContext,
                                   cancellation: threading.Event, *, mode: str) -> StepExecutionOutcome | None:
        operation = {"floor": "Floor", "ceiling": "Ceiling"}[mode]
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome(f"{operation} Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            if isinstance(value, int) and value.bit_length() > 65536:
                return StepExecutionOutcome("Variable integer exceeds the supported size.")
            result = math.floor(value) if mode == "floor" else math.ceil(value)
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome(f"Variable {operation.lower()} operation is invalid.")
        return None

    def floor_variable(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        return integral_rounding_variable(config, context, cancellation, mode="floor")

    def ceiling_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        return integral_rounding_variable(config, context, cancellation, mode="ceiling")

    def truncate_variable(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Truncate Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            if isinstance(value, int) and value.bit_length() > 65536:
                return StepExecutionOutcome("Variable integer exceeds the supported size.")
            result = math.trunc(value)
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable truncation is invalid.")
        return None

    def clamp_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "minimum", "maximum"} or not {"name", "minimum", "maximum"}.issubset(config):
            return StepExecutionOutcome("Clamp Variable configuration is invalid.")
        name = config.get("name")
        minimum = config.get("minimum")
        maximum = config.get("maximum")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        for label, bound in (("Minimum", minimum), ("Maximum", maximum)):
            if isinstance(bound, bool) or not isinstance(bound, (int, float)):
                return StepExecutionOutcome(f"{label} bound must be numeric.")
            if isinstance(bound, float) and not math.isfinite(bound):
                return StepExecutionOutcome(f"{label} bound must be finite.")
        try:
            if minimum > maximum:
                return StepExecutionOutcome("Minimum bound cannot exceed maximum bound.")
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            result = min(max(value, minimum), maximum)
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable clamp operation is invalid.")
        return None

    def minmax_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event, *, choose_minimum: bool) -> StepExecutionOutcome | None:
        operation = "Minimum" if choose_minimum else "Maximum"
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "amount"} or not {"name", "amount"}.issubset(config):
            return StepExecutionOutcome(f"{operation} Variable configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome(f"{operation} comparison value must be numeric.")
        if isinstance(amount, float) and not math.isfinite(amount):
            return StepExecutionOutcome(f"{operation} comparison value must be finite.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            result = min(value, amount) if choose_minimum else max(value, amount)
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome(f"Variable {operation.lower()} operation is invalid.")
        return None

    def minimum_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        return minmax_variable(config, context, cancellation, choose_minimum=True)

    def maximum_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        return minmax_variable(config, context, cancellation, choose_minimum=False)

    def random_variable(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) - {"name", "minimum", "maximum", "integer"} or not {"name", "minimum", "maximum"}.issubset(config):
            return StepExecutionOutcome("Random Variable configuration is invalid.")
        name = config.get("name")
        minimum = config.get("minimum")
        maximum = config.get("maximum")
        integer = config.get("integer", False)
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if type(integer) is not bool:
            return StepExecutionOutcome("Random result mode must be boolean.")
        for label, bound in (("Minimum", minimum), ("Maximum", maximum)):
            if isinstance(bound, bool) or not isinstance(bound, (int, float)):
                return StepExecutionOutcome(f"{label} bound must be numeric.")
            if isinstance(bound, float) and not math.isfinite(bound):
                return StepExecutionOutcome(f"{label} bound must be finite.")
        try:
            if minimum > maximum:
                return StepExecutionOutcome("Minimum bound cannot exceed maximum bound.")
            if integer:
                if type(minimum) is not int or type(maximum) is not int:
                    return StepExecutionOutcome("Integer mode requires integer bounds.")
                if minimum.bit_length() > 65536 or maximum.bit_length() > 65536:
                    return StepExecutionOutcome("Integer bounds exceed the supported size.")
                result = random.randint(minimum, maximum)
            else:
                result = random.uniform(minimum, maximum)
                if not math.isfinite(result):
                    return StepExecutionOutcome("Random result must be finite.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable random operation is invalid.")
        return StepExecutionOutcome(result={"name": name, "value": result}, has_result=True)

    def percentage_variable(config: Mapping[str, Any], context: ExecutionContext,
                            cancellation: threading.Event, *, increase: bool) -> StepExecutionOutcome | None:
        operation = "Increase" if increase else "Decrease"
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "amount"}:
            return StepExecutionOutcome(f"{operation} Percentage configuration is invalid.")
        name = config.get("name")
        amount = config.get("amount")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return StepExecutionOutcome("Percentage amount must be numeric.")
        if isinstance(amount, float) and not math.isfinite(amount):
            return StepExecutionOutcome("Percentage amount must be finite.")
        if amount < 0 or amount > 1000000:
            return StepExecutionOutcome("Percentage amount must be between 0 and 1,000,000.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            factor = 1 + amount / 100 if increase else 1 - amount / 100
            result = value * factor
            if isinstance(result, float) and not math.isfinite(result):
                return StepExecutionOutcome("Percentage result must be finite.")
            if isinstance(result, int) and result.bit_length() > 1048576:
                return StepExecutionOutcome("Percentage result exceeds the supported size.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable percentage operation is invalid.")
        return None

    def increase_percentage_variable(config: Mapping[str, Any], context: ExecutionContext,
                                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        return percentage_variable(config, context, cancellation, increase=True)

    def decrease_percentage_variable(config: Mapping[str, Any], context: ExecutionContext,
                                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        return percentage_variable(config, context, cancellation, increase=False)

    def percentage_of_variable(config: Mapping[str, Any], context: ExecutionContext,
                               cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        allowed = {"name", "percent", "reference", "reference_variable"}
        if not isinstance(config, Mapping) or set(config) - allowed or not {"name", "percent"}.issubset(config):
            return StepExecutionOutcome("Percentage Of configuration is invalid.")
        if ("reference" in config) == ("reference_variable" in config):
            return StepExecutionOutcome("Provide exactly one numeric reference or reference variable.")
        name = config.get("name")
        percent = config.get("percent")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Destination variable name must be 1-64 characters.")
        if isinstance(percent, bool) or not isinstance(percent, (int, float)):
            return StepExecutionOutcome("Percentage must be numeric.")
        if isinstance(percent, float) and not math.isfinite(percent):
            return StepExecutionOutcome("Percentage must be finite.")
        if percent < 0 or percent > 1000000:
            return StepExecutionOutcome("Percentage must be between 0 and 1,000,000.")
        try:
            if "reference_variable" in config:
                reference_name = config.get("reference_variable")
                if not isinstance(reference_name, str) or not reference_name or len(reference_name) > 64:
                    return StepExecutionOutcome("Reference variable name must be 1-64 characters.")
                reference_result = context.variables.lookup(reference_name)
                if not reference_result.found:
                    return StepExecutionOutcome("Reference variable does not exist.")
                reference = reference_result.value
            else:
                reference = config.get("reference")
            if isinstance(reference, bool) or not isinstance(reference, (int, float)):
                return StepExecutionOutcome("Reference value must be numeric.")
            if isinstance(reference, float) and not math.isfinite(reference):
                return StepExecutionOutcome("Reference value must be finite.")
            result = reference * (percent / 100)
            if isinstance(result, float) and not math.isfinite(result):
                return StepExecutionOutcome("Percentage result must be finite.")
            if isinstance(result, int) and result.bit_length() > 1048576:
                return StepExecutionOutcome("Percentage result exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Percentage Of operation is invalid.")
        return None

    def unary_numeric_variable(config: Mapping[str, Any], context: ExecutionContext,
                               cancellation: threading.Event, *, absolute: bool) -> StepExecutionOutcome | None:
        operation = "Absolute Value" if absolute else "Negate"
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome(f"{operation} configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            result = abs(value) if absolute else -value
            if isinstance(result, float) and not math.isfinite(result):
                return StepExecutionOutcome(f"{operation} result must be finite.")
            if isinstance(result, int) and result.bit_length() > 1048576:
                return StepExecutionOutcome(f"{operation} result exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome(f"Variable {operation.lower()} operation is invalid.")
        return None

    def absolute_variable(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event) -> StepExecutionOutcome | None:
        return unary_numeric_variable(config, context, cancellation, absolute=True)

    def negate_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        return unary_numeric_variable(config, context, cancellation, absolute=False)

    def power_variable(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "exponent"}:
            return StepExecutionOutcome("Power configuration is invalid.")
        name, exponent = config.get("name"), config.get("exponent")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if isinstance(exponent, bool) or not isinstance(exponent, (int, float)):
            return StepExecutionOutcome("Exponent must be numeric.")
        if isinstance(exponent, float) and not math.isfinite(exponent):
            return StepExecutionOutcome("Exponent must be finite.")
        if abs(exponent) > 10000:
            return StepExecutionOutcome("Exponent magnitude exceeds 10,000.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            if isinstance(value, int) and isinstance(exponent, int) and exponent > 1 and abs(value) > 1:
                if value.bit_length() * exponent > 1048576:
                    return StepExecutionOutcome("Power result exceeds the supported size.")
            result = value ** exponent
            if isinstance(result, complex):
                return StepExecutionOutcome("Power operation cannot produce a complex result.")
            if isinstance(result, float) and not math.isfinite(result):
                return StepExecutionOutcome("Power result must be finite.")
            if isinstance(result, int) and result.bit_length() > 1048576:
                return StepExecutionOutcome("Power result exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            return StepExecutionOutcome("Variable power operation is invalid.")
        return None

    def square_root_variable(config: Mapping[str, Any], context: ExecutionContext,
                             cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Square Root configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if not current.found:
                return StepExecutionOutcome("Variable does not exist.")
            value = current.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return StepExecutionOutcome("Variable must contain a numeric value.")
            if isinstance(value, float) and not math.isfinite(value):
                return StepExecutionOutcome("Variable value must be finite.")
            if value < 0:
                return StepExecutionOutcome("Square root requires a non-negative value.")
            result = math.sqrt(value)
            if not math.isfinite(result):
                return StepExecutionOutcome("Square root result must be finite.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            context.variables.set(name, result)
        except (TypeError, ValueError, OverflowError):
            return StepExecutionOutcome("Variable square root operation is invalid.")
        return None

    def toggle_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Toggle Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            current = context.variables.lookup(name)
            if current.found and type(current.value) is not bool:
                return StepExecutionOutcome("Only boolean variables can be toggled.")
            value = not current.value if current.found else True
            context.variables.set(name, value)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable toggle is invalid.")
        return StepExecutionOutcome(result={"name": name, "value": value}, has_result=True)

    def clear_variables(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or config:
            return StepExecutionOutcome("Clear Variables configuration must be empty.")
        try:
            removed = context.variables.clear()
        except (TypeError, ValueError):
            return StepExecutionOutcome("Execution variables could not be cleared.")
        return StepExecutionOutcome(result={"operation": "clear", "removed": removed}, has_result=True)

    def delete_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Delete Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            context.variables.delete(name)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable name is invalid.")
        return None

    def transform_text(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"source_name", "target_name", "operation"}:
            return StepExecutionOutcome("Text Transform configuration is invalid.")
        source_name, target_name, operation = config.get("source_name"), config.get("target_name"), config.get("operation")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(operation, str) or operation not in {"trim", "lower", "upper", "title", "capitalize", "reverse"}:
            return StepExecutionOutcome("Text Transform operation is unsupported.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        if len(source.value.encode("utf-8")) > 16_384:
            return StepExecutionOutcome("Source text exceeds the supported size.")
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        transforms = {
            "trim": str.strip, "lower": str.lower, "upper": str.upper,
            "title": str.title, "capitalize": str.capitalize,
            "reverse": lambda value: value[::-1],
        }
        try:
            value = transforms[operation](source.value)
            if len(value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Transformed text exceeds the supported size.")
            context.variables.set(target_name, value)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Transform could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "operation": operation, "length": len(value)}, has_result=True)

    def replace_text(config: Mapping[str, Any], context: ExecutionContext,
                     cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "search", "replacement", "replace_all", "case_sensitive"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Replace configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        search, replacement = config.get("search"), config.get("replacement")
        replace_all, case_sensitive = config.get("replace_all"), config.get("case_sensitive")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(search, str) or not search or len(search.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Search text must contain 1-4096 UTF-8 bytes.")
        if not isinstance(replacement, str) or len(replacement.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Replacement text exceeds the supported size.")
        if not isinstance(replace_all, bool) or not isinstance(case_sensitive, bool):
            return StepExecutionOutcome("Text Replace options must be booleans.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        if len(source.value.encode("utf-8")) > 16_384:
            return StepExecutionOutcome("Source text exceeds the supported size.")
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        try:
            if case_sensitive:
                match_count = source.value.count(search)
                value = source.value.replace(search, replacement, -1 if replace_all else 1)
            else:
                # Match on full Unicode case-folded text, but only accept
                # matches aligned to original-character boundaries. This
                # handles expansions such as sharp-s to ss without allowing a
                # one-character search to replace half of that expansion.
                folded_parts = []
                boundaries = {0: 0}
                folded_length = 0
                for source_index, character in enumerate(source.value):
                    folded_character = character.casefold()
                    folded_parts.append(folded_character)
                    folded_length += len(folded_character)
                    boundaries[folded_length] = source_index + 1
                folded_source = "".join(folded_parts)
                folded_search = search.casefold()
                matches = []
                cursor = 0
                while cursor <= len(folded_source) - len(folded_search):
                    position = folded_source.find(folded_search, cursor)
                    if position < 0:
                        break
                    end_position = position + len(folded_search)
                    if position in boundaries and end_position in boundaries:
                        matches.append((boundaries[position], boundaries[end_position]))
                        cursor = end_position
                        if not replace_all:
                            break
                    else:
                        cursor = position + 1
                if matches:
                    pieces = []
                    source_cursor = 0
                    for start, end in matches:
                        pieces.extend((source.value[source_cursor:start], replacement))
                        source_cursor = end
                    pieces.append(source.value[source_cursor:])
                    value = "".join(pieces)
                else:
                    value = source.value
                match_count = len(matches)
            replacements_made = match_count
            if len(value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Replaced text exceeds the supported size.")
            context.variables.set(target_name, value)
        except (TypeError, ValueError, UnicodeError, re.error):
            return StepExecutionOutcome("Text Replace could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "replacements": replacements_made}, has_result=True)

    registry.register("core.text.transform", transform_text)
    def split_text(config: Mapping[str, Any], context: ExecutionContext,
                   cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "delimiter", "max_parts"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Split configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        delimiter, max_parts = config.get("delimiter"), config.get("max_parts")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(delimiter, str) or not delimiter or len(delimiter.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Delimiter must contain 1-4096 UTF-8 bytes.")
        if isinstance(max_parts, bool) or not isinstance(max_parts, int) or not 1 <= max_parts <= 256:
            return StepExecutionOutcome("Maximum parts must be an integer from 1 to 256.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        if len(source.value.encode("utf-8")) > 16_384:
            return StepExecutionOutcome("Source text exceeds the supported size.")
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        try:
            parts = source.value.split(delimiter, max_parts - 1)
            encoded = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(encoded) > 16_384:
                return StepExecutionOutcome("Split result exceeds the supported size.")
            context.variables.set(target_name, parts)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Split could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "parts": len(parts)}, has_result=True)

    def pad_text(config: Mapping[str, Any], context: ExecutionContext,
                  cancellation: threading.Event) -> StepExecutionOutcome | None:
        """Pad an invocation text variable to a target character width."""
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "width", "side", "pad_character"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Pad configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        width, side, pad_character = config.get("width"), config.get("side"), config.get("pad_character")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if isinstance(width, bool) or not isinstance(width, int) or not 0 <= width <= 4096:
            return StepExecutionOutcome("Target width must be an integer from 0 to 4096.")
        if side not in {"left", "right"}:
            return StepExecutionOutcome("Padding side must be left or right.")
        if (not isinstance(pad_character, str) or len(pad_character) != 1
                or 0xD800 <= ord(pad_character) <= 0xDFFF):
            return StepExecutionOutcome("Pad character must be exactly one Unicode character.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            if len(source.value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            missing = max(0, width - len(source.value))
            result = (pad_character * missing + source.value if side == "left"
                      else source.value + pad_character * missing)
            if len(result.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Padded text exceeds the supported size.")
            context.variables.set(target_name, result)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Pad could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "width": width, "side": side, "length": len(result)}, has_result=True)

    def casefold_text_match(source: str, search: str, mode: str) -> bool:
        folded_parts = []
        boundaries = {0}
        folded_length = 0
        for character in source:
            folded_character = character.casefold()
            folded_parts.append(folded_character)
            folded_length += len(folded_character)
            boundaries.add(folded_length)
        folded_source = "".join(folded_parts)
        folded_search = search.casefold()
        if mode == "starts":
            return folded_source.startswith(folded_search) and len(folded_search) in boundaries
        if mode == "ends":
            start = len(folded_source) - len(folded_search)
            return start in boundaries and folded_source.endswith(folded_search)
        cursor = 0
        while cursor <= len(folded_source) - len(folded_search):
            position = folded_source.find(folded_search, cursor)
            if position < 0:
                return False
            end = position + len(folded_search)
            if position in boundaries and end in boundaries:
                return True
            cursor = position + 1
        return False
    def ends_with_text(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "suffix", "case_sensitive"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Ends With configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        suffix, case_sensitive = config.get("suffix"), config.get("case_sensitive")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(suffix, str) or not suffix or len(suffix.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Suffix must contain 1-4096 UTF-8 bytes.")
        if not isinstance(case_sensitive, bool):
            return StepExecutionOutcome("Case-sensitive option must be a boolean.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            if len(source.value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            matched = source.value.endswith(suffix) if case_sensitive else casefold_text_match(source.value, suffix, "ends")
            context.variables.set(target_name, matched)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Ends With could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "ends_with": matched}, has_result=True)

    def starts_with_text(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "prefix", "case_sensitive"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Starts With configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        prefix, case_sensitive = config.get("prefix"), config.get("case_sensitive")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(prefix, str) or not prefix or len(prefix.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Prefix must contain 1-4096 UTF-8 bytes.")
        if not isinstance(case_sensitive, bool):
            return StepExecutionOutcome("Case-sensitive option must be a boolean.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            if len(source.value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            matched = source.value.startswith(prefix) if case_sensitive else casefold_text_match(source.value, prefix, "starts")
            context.variables.set(target_name, matched)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Starts With could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "starts_with": matched}, has_result=True)

    def slice_text(config: Mapping[str, Any], context: ExecutionContext,
                   cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "start", "end"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Slice configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        start, end = config.get("start"), config.get("end")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        for label, index in (("Start", start), ("End", end)):
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 16_384:
                return StepExecutionOutcome(f"{label} index must be an integer from 0 to 16384.")
        if end < start:
            return StepExecutionOutcome("End index must be greater than or equal to start index.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            if len(source.value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            value = source.value[start:end]
            context.variables.set(target_name, value)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Slice could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "start": start, "end": end, "length": len(value)}, has_result=True)

    def text_length(config: Mapping[str, Any], context: ExecutionContext,
                    cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "unit"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Length configuration is invalid.")
        source_name, target_name, unit = config.get("source_name"), config.get("target_name"), config.get("unit")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if unit not in {"characters", "bytes"}:
            return StepExecutionOutcome("Length unit must be characters or bytes.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            encoded = source.value.encode("utf-8")
            if len(encoded) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            length = len(source.value) if unit == "characters" else len(encoded)
            context.variables.set(target_name, length)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Length could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "unit": unit, "length": length}, has_result=True)

    def contains_text(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "search", "case_sensitive"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Contains configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        search, case_sensitive = config.get("search"), config.get("case_sensitive")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(search, str) or not search or len(search.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Search text must contain 1-4096 UTF-8 bytes.")
        if not isinstance(case_sensitive, bool):
            return StepExecutionOutcome("Case-sensitive option must be a boolean.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, str):
            return StepExecutionOutcome("Source variable must contain text.")
        try:
            if len(source.value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Source text exceeds the supported size.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution was cancelled.")
            found = search in source.value if case_sensitive else casefold_text_match(source.value, search, "contains")
            context.variables.set(target_name, found)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Contains could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "contains": found}, has_result=True)

    def join_text(config: Mapping[str, Any], context: ExecutionContext,
                  cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        required = {"source_name", "target_name", "delimiter", "skip_empty"}
        if not isinstance(config, Mapping) or set(config) != required:
            return StepExecutionOutcome("Text Join configuration is invalid.")
        source_name, target_name = config.get("source_name"), config.get("target_name")
        delimiter, skip_empty = config.get("delimiter"), config.get("skip_empty")
        for label, name in (("Source", source_name), ("Target", target_name)):
            if not isinstance(name, str) or not name or len(name) > 64:
                return StepExecutionOutcome(f"{label} variable name must be 1-64 characters.")
        if not isinstance(delimiter, str) or len(delimiter.encode("utf-8")) > 4096:
            return StepExecutionOutcome("Delimiter must be no more than 4096 UTF-8 bytes.")
        if not isinstance(skip_empty, bool):
            return StepExecutionOutcome("Skip empty items must be a boolean.")
        source = context.variables.lookup(source_name)
        if not source.found or not isinstance(source.value, list):
            return StepExecutionOutcome("Source variable must contain an array.")
        if len(source.value) > 256:
            return StepExecutionOutcome("Source array cannot contain more than 256 items.")
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        try:
            values = []
            for item in source.value:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution was cancelled.")
                if not isinstance(item, str):
                    return StepExecutionOutcome("Every source array item must be text.")
                if len(item.encode("utf-8")) > 16_384:
                    return StepExecutionOutcome("A source item exceeds the supported size.")
                if not (skip_empty and item == ""):
                    values.append(item)
            value = delimiter.join(values)
            if len(value.encode("utf-8")) > 16_384:
                return StepExecutionOutcome("Joined text exceeds the supported size.")
            context.variables.set(target_name, value)
        except (TypeError, ValueError, UnicodeError):
            return StepExecutionOutcome("Text Join could not update the destination.")
        return StepExecutionOutcome(result={"source_name": source_name, "target_name": target_name,
            "items": len(values), "length": len(value)}, has_result=True)

    registry.register("core.text.replace", replace_text)
    registry.register("core.text.split", split_text)
    registry.register("core.text.join", join_text)
    registry.register("core.text.contains", contains_text)
    registry.register("core.text.length", text_length)
    registry.register("core.text.slice", slice_text)
    registry.register("core.text.starts-with", starts_with_text)
    registry.register("core.text.ends-with", ends_with_text)
    registry.register("core.text.pad", pad_text)
    def argument_get_or_empty(config: Mapping[str, Any], context: ExecutionContext,
                              cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Get Argument Or Empty configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            lookup = context.arguments.lookup(name)
            value = lookup.value if lookup.found else ""
            context.variables.set(variable_name, value)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument empty fallback lookup is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "variable_name": variable_name, "found": lookup.found,
            "used_default": not lookup.found,
        }, has_result=True)

    def argument_copy_or_default(config: Mapping[str, Any], context: ExecutionContext,
                                 cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name", "default_value"}:
            return StepExecutionOutcome("Copy Argument Or Default configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            lookup = context.arguments.lookup(name)
            value = lookup.value if lookup.found else config["default_value"]
            context.variables.set(variable_name, value)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument copy/default value is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "variable_name": variable_name, "found": lookup.found,
            "used_default": not lookup.found, "value": value,
        }, has_result=True)

    def argument_exists(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Argument Exists configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            found = context.arguments.lookup(name).found
            context.variables.set(variable_name, found)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument existence lookup is invalid.")
        return StepExecutionOutcome(result={"name": name, "exists": found}, has_result=True)

    def argument_type(config: Mapping[str, Any], context: ExecutionContext,
                       cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Get Argument Type configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            lookup = context.arguments.lookup(name)
            value = lookup.value if lookup.found else None
            if not lookup.found:
                value_type = "missing"
            elif value is None:
                value_type = "null"
            elif isinstance(value, bool):
                value_type = "boolean"
            elif isinstance(value, (int, float)):
                value_type = "number"
            elif isinstance(value, str):
                value_type = "string"
            elif isinstance(value, list):
                value_type = "array"
            elif isinstance(value, Mapping):
                value_type = "object"
            else:
                value_type = "other"
            context.variables.set(variable_name, value_type)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument type lookup is invalid.")
        return StepExecutionOutcome(result={"name": name, "found": lookup.found, "type": value_type}, has_result=True)

    def argument_copy_to_variable(config: Mapping[str, Any], context: ExecutionContext,
                                  cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name"}:
            return StepExecutionOutcome("Copy Argument To Variable configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Target variable name must be 1-64 characters.")
        try:
            lookup = context.arguments.lookup(name)
            context.variables.set(variable_name, lookup.value if lookup.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument copy to variable is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "variable_name": variable_name, "found": lookup.found,
            "value": lookup.value if lookup.found else None,
        }, has_result=True)

    def argument_get_or_default(config: Mapping[str, Any], context: ExecutionContext,
                                cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "variable_name", "default_value"}:
            return StepExecutionOutcome("Get Argument Or Default configuration is invalid.")
        name, variable_name = config.get("name"), config.get("variable_name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Argument name must be 1-64 characters.")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Result variable name must be 1-64 characters.")
        try:
            lookup = context.arguments.lookup(name)
            value = lookup.value if lookup.found else config["default_value"]
            context.variables.set(variable_name, value)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Argument default lookup result is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "found": lookup.found, "used_default": not lookup.found,
            "value": value,
        }, has_result=True)

    def variable_to_argument(config: Mapping[str, Any], context: ExecutionContext,
                             cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"variable_name", "name"}:
            return StepExecutionOutcome("Set Argument From Variable configuration is invalid.")
        variable_name, name = config.get("variable_name"), config.get("name")
        if not isinstance(variable_name, str) or not variable_name or len(variable_name) > 64:
            return StepExecutionOutcome("Source variable name must be 1-64 characters.")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Target argument name must be 1-64 characters.")
        try:
            lookup = context.variables.lookup(variable_name)
            context.arguments.set(name, lookup.value if lookup.found else "")
        except (TypeError, ValueError):
            return StepExecutionOutcome("Set Argument From Variable value is invalid.")
        return StepExecutionOutcome(result={
            "variable_name": variable_name, "name": name, "found": lookup.found,
            "value": lookup.value if lookup.found else None,
        }, has_result=True)

    def variable_get_or_default(config: Mapping[str, Any], context: ExecutionContext,
                                cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name", "destination", "default_value"}:
            return StepExecutionOutcome("Get Variable Or Default configuration is invalid.")
        name, destination = config.get("name"), config.get("destination")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        if not isinstance(destination, str) or not destination or len(destination) > 64:
            return StepExecutionOutcome("Destination variable name must be 1-64 characters.")
        try:
            lookup = context.variables.lookup(name)
            value = lookup.value if lookup.found else config["default_value"]
            context.variables.set(destination, value)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable default lookup result is invalid.")
        return StepExecutionOutcome(result={
            "name": name, "destination": destination, "found": lookup.found,
            "used_default": not lookup.found, "value": value,
        }, has_result=True)

    registry.register("core.arguments.get-argument", get_argument)
    registry.register("core.variables.to-argument", variable_to_argument)
    registry.register("core.arguments.get-or-empty", argument_get_or_empty)
    registry.register("core.arguments.copy-or-default", argument_copy_or_default)
    registry.register("core.variables.get-or-default", variable_get_or_default)
    registry.register("core.arguments.get-or-default", argument_get_or_default)
    registry.register("core.arguments.to-variable", argument_copy_to_variable)
    registry.register("core.arguments.get-type", argument_type)
    registry.register("core.arguments.exists", argument_exists)
    registry.register("core.arguments.copy-argument", copy_argument)
    registry.register("core.arguments.clear-arguments", clear_arguments)
    registry.register("core.arguments.set-argument", set_argument)
    registry.register("core.arguments.delete-argument", delete_argument)
    registry.register("core.variables.get", get_variable)
    registry.register("core.variables.get-type", get_variable_type);
    registry.register("core.variables.exists", variable_exists);
    def delete_variable(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event) -> StepExecutionOutcome | None:
        if cancellation.is_set():
            return StepExecutionOutcome("Execution was cancelled.")
        if not isinstance(config, Mapping) or set(config) != {"name"}:
            return StepExecutionOutcome("Delete Variable configuration is invalid.")
        name = config.get("name")
        if not isinstance(name, str) or not name or len(name) > 64:
            return StepExecutionOutcome("Variable name must be 1-64 characters.")
        try:
            deleted = context.variables.delete(name)
        except (TypeError, ValueError):
            return StepExecutionOutcome("Variable deletion is invalid.")
        return StepExecutionOutcome(result={"name": name, "deleted": deleted}, has_result=True)

    registry.register("core.variables.copy", copy_variable)
    registry.register("core.json.object-keys", get_object_keys)
    registry.register("core.json.object-size", get_object_size)
    registry.register("core.json.object-has-key", object_has_key)
    registry.register("core.json.object-merge", merge_objects)
    registry.register("core.json.object-defaults", apply_object_defaults)
    registry.register("core.json.object-rename", rename_object_key)
    registry.register("core.json.object-pick", pick_object_keys)
    registry.register("core.json.object-omit", omit_object_keys)
    registry.register("core.json.object-from-entries", object_from_entries)
    registry.register("core.json.object-entries", object_entries)
    registry.register("core.json.object-values", get_object_values)
    registry.register("core.json.get-path", get_object_path)
    registry.register("core.json.set-path", set_object_path)
    registry.register("core.json.delete-path", delete_object_path)
    registry.register("core.json.array-append", append_array_item)
    registry.register("core.json.array-insert", insert_array_item)
    registry.register("core.json.array-replace", replace_array_item)
    registry.register("core.json.array-remove", remove_array_item)
    registry.register("core.json.array-concat", concatenate_arrays)
    registry.register("core.json.array-slice", slice_array)
    registry.register("core.json.array-reverse", reverse_array)
    registry.register("core.json.array-flatten", flatten_array)
    registry.register("core.json.array-sort", sort_array)
    registry.register("core.json.array-filter", filter_array)
    registry.register("core.json.array-contains", array_contains)
    registry.register("core.json.array-index-of", array_index_of)
    registry.register("core.json.array-count", array_count)
    registry.register("core.json.array-unique", unique_array)
    registry.register("core.variables.toggle", toggle_variable)
    registry.register("core.variables.set", set_variable)
    registry.register("core.variables.increment", increment_variable)
    registry.register("core.variables.decrement", decrement_variable)
    registry.register("core.variables.multiply", multiply_variable)
    registry.register("core.variables.divide", divide_variable)
    registry.register("core.variables.modulo", modulo_variable)
    registry.register("core.variables.absolute", absolute_variable)
    registry.register("core.variables.negate", negate_variable)
    registry.register("core.variables.power", power_variable)
    registry.register("core.variables.square-root", square_root_variable)
    registry.register("core.variables.round", round_variable)
    registry.register("core.variables.truncate", truncate_variable)
    registry.register("core.variables.floor", floor_variable)
    registry.register("core.variables.ceiling", ceiling_variable)
    registry.register("core.variables.clamp", clamp_variable)
    registry.register("core.variables.minimum", minimum_variable)
    registry.register("core.variables.maximum", maximum_variable)
    registry.register("core.variables.random", random_variable)
    registry.register("core.variables.increase-percentage", increase_percentage_variable)
    registry.register("core.variables.decrease-percentage", decrease_percentage_variable)
    registry.register("core.variables.percentage-of", percentage_of_variable)
    registry.register("core.variables.delete", delete_variable)
    registry.register("core.variables.clear", clear_variables)


class ActionExecutionEngine:
    """Sequential fail-closed runner with cancellation and strict resource bounds.

    The engine is intentionally not wired to HTTP, provider events, queues, or
    chat output. Only explicitly registered executors can perform work.
    """

    def __init__(
        self,
        registry: SubActionExecutorRegistry,
        *,
        max_steps: int = MAX_EXECUTION_STEPS,
        max_depth: int = MAX_EXECUTION_DEPTH,
        max_seconds: float = MAX_EXECUTION_SECONDS,
        history_store: Any | None = None,
    ) -> None:
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or not 1 <= max_steps <= MAX_EXECUTION_STEPS:
            raise ValueError("max_steps is outside the supported bound.")
        if isinstance(max_depth, bool) or not isinstance(max_depth, int) or not 1 <= max_depth <= MAX_EXECUTION_DEPTH:
            raise ValueError("max_depth is outside the supported bound.")
        if isinstance(max_seconds, bool) or not isinstance(max_seconds, (int, float)):
            raise ValueError("max_seconds is outside the supported bound.")
        try:
            numeric_max_seconds = float(max_seconds)
        except (OverflowError, TypeError, ValueError):
            raise ValueError("max_seconds is outside the supported bound.") from None
        if not math.isfinite(numeric_max_seconds) or not 0 < numeric_max_seconds <= MAX_EXECUTION_SECONDS:
            raise ValueError("max_seconds is outside the supported bound.")
        self.registry = registry
        self.max_steps = max_steps
        self.max_depth = max_depth
        self.max_seconds = numeric_max_seconds
        if history_store is not None and not callable(getattr(history_store, "append", None)):
            raise ValueError("history_store must provide an append(result) method.")
        self.history_store = history_store
        self._history_health_lock = threading.RLock()
        self._history_write_attempts = 0
        self._history_write_failures = 0
        self._history_last_success_at: str | None = None
        self._history_last_failure_at: str | None = None
        self._history_last_failure_category: str | None = None

    @staticmethod
    def _health_timestamp() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def history_health(self) -> dict[str, Any]:
        with self._history_health_lock:
            if self.history_store is None:
                status = "not_configured"
            elif self._history_write_attempts == 0:
                status = "not_checked"
            elif self._history_last_failure_at and (
                self._history_last_success_at is None
                or self._history_last_failure_at > self._history_last_success_at
            ):
                status = "degraded"
            else:
                status = "healthy"
            snapshot = {
                "status": status,
                "write_attempts": self._history_write_attempts,
                "write_failures": self._history_write_failures,
                "last_success_at": self._history_last_success_at,
                "last_failure_at": self._history_last_failure_at,
                "last_failure_category": self._history_last_failure_category,
                "storage": {"status": "not_configured" if self.history_store is None else "unknown",
                            "category": None},
            }
            try:
                storage_health = getattr(self.history_store, "storage_health", None)
            except BaseException as exc:
                storage_health = None
                snapshot["storage"] = {
                    "status": "degraded", "category": type(exc).__name__[:64],
                }
        # Storage diagnostics are extension code: never invoke them while
        # holding the history-health lock or let a broken diagnostic provider
        # take down the dashboard/status endpoint.
        if callable(storage_health):
            try:
                storage = storage_health()
                if isinstance(storage, Mapping):
                    storage_status = storage.get("status")
                    category = storage.get("category")
                    snapshot["storage"] = {
                        "status": storage_status if isinstance(storage_status, str) else "unknown",
                        "category": category[:64] if isinstance(category, str) else None,
                    }
                else:
                    snapshot["storage"] = {"status": "unknown", "category": "invalid_snapshot"}
            except BaseException as exc:
                snapshot["storage"] = {
                    "status": "degraded", "category": type(exc).__name__[:64],
                }
        return snapshot

    def _append_history_safely(self, result: ActionExecutionResult) -> None:
        """History persistence must never disguise or reverse an action's real outcome."""
        if self.history_store is None:
            return
        with self._history_health_lock:
            self._history_write_attempts += 1
        try:
            self.history_store.append(result)
        except BaseException as exc:
            # History is ancillary to the already-determined action outcome.
            # Even fatal storage/extension failures must not terminate a queue
            # worker or disguise the action result. Never log exception text.
            with self._history_health_lock:
                self._history_write_failures += 1
                self._history_last_failure_at = self._health_timestamp()
                self._history_last_failure_category = type(exc).__name__[:64]
            logging.getLogger("native_actions.history").warning(
                "Action history persistence failed (%s); execution outcome is unchanged.",
                type(exc).__name__[:64],
            )
        else:
            with self._history_health_lock:
                self._history_last_success_at = self._health_timestamp()

    @staticmethod
    def _valid_execution_budget(budget: ExecutionBudget) -> bool:
        """Validate mutable shared budget state before trusting nested execution."""
        if (not isinstance(budget, ExecutionBudget)
                or type(budget.deadline) is not float
                or not math.isfinite(budget.deadline)
                or type(budget.max_steps) is not int
                or not 1 <= budget.max_steps <= MAX_EXECUTION_STEPS
                or type(budget.max_depth) is not int
                or not 1 <= budget.max_depth <= MAX_EXECUTION_DEPTH
                or type(budget.counter) is not list
                or len(budget.counter) != 1
                or type(budget.counter[0]) is not int
                or not 0 <= budget.counter[0] <= budget.max_steps
                or type(budget.action_stack) is not list
                or len(budget.action_stack) > budget.max_depth):
            return False
        return all(
            isinstance(action_id, str) and 0 < len(action_id) <= 128
            for action_id in budget.action_stack
        )

    def execute(
        self,
        action: Mapping[str, Any],
        context: ExecutionContext | None = None,
        cancellation: threading.Event | None = None,
    ) -> ActionExecutionResult:
        started = time.monotonic()
        records: list[StepExecutionRecord] = []
        if not isinstance(action, Mapping):
            result = ActionExecutionResult(
                "", ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                "Action definition must be an object.",
            )
            self._append_history_safely(result)
            return result
        raw_action_id = action.get("id", "")
        action_id = raw_action_id if isinstance(raw_action_id, str) else ""
        options = action.get("options")
        if not isinstance(options, Mapping):
            result = ActionExecutionResult(
                action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                "Action options must be an object.",
            )
            self._append_history_safely(result)
            return result
        if action.get("enabled") is not True or options.get("enabled") is not True:
            result = ActionExecutionResult(action_id, ActionExecutionStatus.NOT_ENABLED, started, time.monotonic(), ())
            self._append_history_safely(result)
            return result
        if context is None:
            context = ExecutionContext()
        if cancellation is None:
            cancellation = threading.Event()
        budget_key = "_native_action_execution_budget"
        budget_present = budget_key in context.metadata
        budget = context.metadata.get(budget_key)
        if budget_present and not self._valid_execution_budget(budget):
            result = ActionExecutionResult(
                action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                "Nested execution budget is invalid.",
            )
            self._append_history_safely(result)
            return result
        owns_budget = not budget_present
        if owns_budget:
            context.metadata.pop("_native_action_stop_requested", None)
            # A root invocation owns its loop-control frames. Never inherit
            # stale frames from a prior/aborted run on a reusable context.
            context.metadata["_native_action_loop_frames"] = []
            budget = ExecutionBudget(
                deadline=started + self.max_seconds,
                max_steps=self.max_steps,
                max_depth=self.max_depth,
            )
            context.metadata[budget_key] = budget
        try:
            if not action_id or action_id in budget.action_stack:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                    "Nested action cycle detected.",
                )
            elif len(budget.action_stack) >= budget.max_depth:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                    "Maximum nested action depth exceeded.",
                )
            elif time.monotonic() >= budget.deadline:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.TIMED_OUT, started, time.monotonic(), (),
                    "Execution time limit exceeded.",
                )
            else:
                # Keep the caller's stack frame intact even if an executor or
                # nested extension mutates the shared metadata while running.
                stack_ref = budget.action_stack
                parent_stack = list(stack_ref)
                stack_ref.append(action_id)
                try:
                    status, error = self._run_sequence(
                        action.get("subactions", []), context, cancellation, budget.deadline,
                        budget.counter, records, depth=len(parent_stack),
                    )
                    if not self._valid_execution_budget(budget):
                        status, error = ActionExecutionStatus.FAILED, "Nested execution budget was corrupted."
                    result = ActionExecutionResult(
                        action_id, status, started, time.monotonic(), tuple(records), error,
                    )
                finally:
                    stack_ref[:] = parent_stack
                    budget.action_stack = stack_ref
    
        except Exception as exc:
            # Report only the exception class: exception text can contain
            # provider payloads, user content, or other sensitive values.
            logging.getLogger("native_actions.execution").warning(
                "Action execution failed unexpectedly (%s).", type(exc).__name__,
            )
            # Always return a bounded outcome and release root-owned metadata,
            # even if malformed extension state escapes the step boundary.
            result = ActionExecutionResult(
                action_id, ActionExecutionStatus.FAILED, started, time.monotonic(),
                tuple(records), "Action execution failed unexpectedly.",
            )
        finally:
            if owns_budget:
                context.metadata.pop("_native_action_stop_requested", None)
                context.metadata.pop("_native_action_loop_frames", None)
                context.metadata.pop(budget_key, None)
        self._append_history_safely(result)
        return result

    def _run_sequence(
        self,
        steps: Any,
        context: ExecutionContext,
        cancellation: threading.Event,
        deadline: float,
        counter: list[int],
        records: list[StepExecutionRecord],
        *,
        depth: int,
    ) -> tuple[ActionExecutionStatus, str | None]:
        if depth > self.max_depth:
            return ActionExecutionStatus.FAILED, "Maximum nested group depth exceeded."
        if not isinstance(steps, list):
            return ActionExecutionStatus.FAILED, "Sub-actions must be an ordered list."
        def record_skipped(items: Any, start_index: int = 0) -> None:
            # Iterator frames avoid copying abandoned branches. A separate visit
            # budget also bounds comment-only or malformed cyclic structures.
            pending = [iter(islice(items, start_index, None))]
            visited = 0
            recorded = 0
            # Executed steps already have records, so subtracting both the
            # execution counter and record count double-charges the same work.
            # Keep traversal and output budgets separate: comments consume visits,
            # while only emitted skipped records consume the result-record budget.
            visit_budget = max(0, self.max_steps - counter[0])
            record_budget = max(0, self.max_steps - len(records))
            while pending and visited < visit_budget and recorded < record_budget:
                try:
                    item = next(pending[-1])
                except StopIteration:
                    pending.pop()
                    continue
                visited += 1
                if not isinstance(item, Mapping):
                    continue
                if item.get("type") != "comment":
                    skipped_at = time.monotonic()
                    step_id = item.get("id", "")
                    step_type = item.get("type", "")
                    records.append(StepExecutionRecord(
                        step_id if isinstance(step_id, str) else "",
                        step_type if isinstance(step_type, str) else "",
                        StepExecutionStatus.SKIPPED, skipped_at, skipped_at,
                    ))
                    recorded += 1
                for branch_name in ("else_children", "children"):
                    nested = item.get(branch_name)
                    if isinstance(nested, list) and nested:
                        pending.append(iter(nested))

        for step_index, step in enumerate(steps):
            if context.metadata.get("_native_action_stop_requested") is True:
                record_skipped(steps, step_index)
                return ActionExecutionStatus.COMPLETED, None
            loop_frames = context.metadata.get("_native_action_loop_frames")
            active_loop_frame = loop_frames[-1] if isinstance(loop_frames, list) and loop_frames else None
            if isinstance(active_loop_frame, Mapping) and active_loop_frame.get("signal") in {"break", "continue"}:
                record_skipped(steps, step_index)
                return ActionExecutionStatus.COMPLETED, None
            if cancellation.is_set():
                return ActionExecutionStatus.CANCELLED, "Execution was cancelled."
            # Revalidate runtime authorization at every step boundary. This
            # stops queued or long-running actions promptly after Stop, even
            # when the next step is a computation rather than a provider write.
            safety_check = context.metadata.get("_native_action_safety_check")
            if callable(safety_check):
                try:
                    authorized = safety_check() is True
                except Exception:
                    authorized = False
                if not authorized:
                    return ActionExecutionStatus.CANCELLED, "Runtime authorization was revoked."
            if time.monotonic() >= deadline:
                return ActionExecutionStatus.TIMED_OUT, "Execution time limit exceeded."
            if not isinstance(step, Mapping):
                return ActionExecutionStatus.FAILED, "Malformed sub-action definition."
            if step.get("enabled", True) is not True:
                continue
            step_type = step.get("type")
            if not isinstance(step_type, str) or not step_type or len(step_type) > 128:
                return ActionExecutionStatus.FAILED, "Sub-action type must be a non-empty bounded string."
            if step_type == "comment":
                # Editor annotations are persisted with definitions but are not executable work.
                continue
            counter[0] += 1
            if counter[0] > self.max_steps:
                return ActionExecutionStatus.FAILED, "Maximum sub-action count exceeded."
            raw_step_id = step.get("id", "")
            step_id = raw_step_id[:128] if isinstance(raw_step_id, str) else ""
            raw_step_name = step.get("name", "")
            step_name = raw_step_name[:100] if isinstance(raw_step_name, str) else ""
            step_started = time.monotonic()
            progress_callback = context.metadata.get("_native_action_progress")
            budget = context.metadata.get("_native_action_execution_budget")
            action_stack = list(budget.action_stack) if isinstance(budget, ExecutionBudget) else []
            raw_action_id = action_stack[-1] if action_stack else ""
            action_id = raw_action_id[:128] if isinstance(raw_action_id, str) else ""
            progress = {"step_id": step_id, "step_type": step_type[:64],
                        "step_name": step_name, "state": "running",
                        "action_id": action_id,
                        "depth": max(0, len(action_stack) - 1),
                        "step_started_at_monotonic": step_started, "error": None}
            if callable(progress_callback):
                try:
                    progress_callback(progress)
                except BaseException:
                    # Progress observers are optional UI/telemetry hooks. They
                    # must never terminate an execution worker.
                    logging.getLogger("native_actions.progress").debug("Progress observer unavailable.")
            if step_type in {"flow.stop", "logic.break"}:
                if step.get("config", {}) != {}:
                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Stop-flow step configuration is invalid."
                else:
                    context.metadata["_native_action_stop_requested"] = True
                    outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
            elif step_type in {"logic.loop-break", "logic.loop-continue"}:
                frames = context.metadata.get("_native_action_loop_frames")
                if (step.get("config", {}) != {} or not isinstance(frames, list)
                        or not frames or not isinstance(frames[-1], dict)):
                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Loop control is only valid inside a While loop and accepts no configuration."
                else:
                    frames[-1]["signal"] = "break" if step_type == "logic.loop-break" else "continue"
                    outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
            elif step_type == "logic.switch":
                config = step.get("config", {})
                branches = step.get("children", [])
                source, name = (config.get("source"), config.get("name")) if isinstance(config, Mapping) else (None, None)
                if (not isinstance(config, Mapping) or set(config) != {"source", "name"}
                        or not isinstance(source, str) or source not in {"variable", "argument"}
                        or not isinstance(name, str) or not name.strip() or name != name.strip()
                        or len(name) > 64 or not isinstance(branches, list) or not branches):
                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Switch configuration is invalid."
                else:
                    lookup = context.variables.lookup(name) if source == "variable" else context.arguments.lookup(name)
                    if not lookup.found:
                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Switch input is missing."
                    else:
                        selected_branch = None
                        default_branch = None
                        default_index = None
                        case_values = []
                        valid_branches = True
                        for branch_index, branch in enumerate(branches):
                            if (not isinstance(branch, Mapping)
                                    or set(branch) - {"id", "type", "enabled", "name", "config", "weight", "children"}
                                    or "else_children" in branch
                                    or not isinstance(branch.get("id"), str)
                                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:_-]{0,127}", branch["id"])
                                    or not isinstance(branch.get("type"), str)
                                    or branch.get("type") not in {"logic.case", "logic.default"}
                                    or not isinstance(branch.get("children"), list)
                                    or not isinstance(branch.get("enabled", True), bool)
                                    or not isinstance(branch.get("name", branch.get("type")), str)
                                    or len(branch.get("name", branch.get("type"))) > 160
                                    or not branch.get("name", branch.get("type")).strip()
                                    or branch.get("name", branch.get("type")) != branch.get("name", branch.get("type")).strip()
                                    or type(branch.get("weight", 1)) is not int
                                    or not 1 <= branch.get("weight", 1) <= 1_000_000):
                                valid_branches = False
                                break
                            branch_config = branch.get("config", {})
                            if not isinstance(branch_config, Mapping):
                                valid_branches = False
                                break
                            if branch.get("type") == "logic.default":
                                if branch_config or default_index is not None:
                                    valid_branches = False
                                    break
                                if branch.get("enabled", True) is True:
                                    default_branch = branch
                                default_index = branch_index
                            elif set(branch_config) == {"value"}:
                                candidate = branch_config["value"]
                                if (isinstance(candidate, (Mapping, list))
                                        or not (candidate is None or type(candidate) in {str, bool, int, float})
                                        or (isinstance(candidate, float) and not math.isfinite(candidate))):
                                    valid_branches = False
                                    break
                                if any(type(candidate) is type(previous) and candidate == previous
                                       for previous in case_values):
                                    valid_branches = False
                                    break
                                case_values.append(candidate)
                                if (branch.get("enabled", True) is True
                                        and type(candidate) is type(lookup.value)
                                        and candidate == lookup.value and selected_branch is None):
                                    selected_branch = branch
                            else:
                                valid_branches = False
                                break
                        if default_index is not None and default_index != len(branches) - 1:
                            valid_branches = False
                        if not valid_branches:
                            outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Switch branch definition is invalid."
                        else:
                            selected_branch = selected_branch or default_branch
                            outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
                            record_skipped(
                                branch for branch in branches if branch is not selected_branch
                            )
                            if selected_branch is not None:
                                branch_started = time.monotonic()
                                records.append(StepExecutionRecord(
                                    str(selected_branch.get("id", "")), str(selected_branch.get("type", "")),
                                    StepExecutionStatus.COMPLETED, branch_started, branch_started,
                                ))
                                outcome_status, outcome_error = self._run_sequence(
                                    selected_branch["children"], context, cancellation, deadline,
                                    counter, records, depth=depth + 1,
                                )
            elif step_type in {"logic.case", "logic.default"}:
                outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Switch branches can only execute inside a Switch."
            elif step_type in {"group", "condition", "logic.while"}:
                config = step.get("config", {})
                children = step.get("children", [])
                if not isinstance(config, Mapping) or not isinstance(children, list):
                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Malformed group configuration."
                elif step_type == "logic.while":
                    source, name = config.get("source"), config.get("name")
                    operator, expected = config.get("operator"), config.get("value")
                    maximum = config.get("max_iterations", 100)
                    ignore_case = config.get("ignore_case", False)
                    if (not isinstance(source, str) or source not in {"variable", "argument"}
                            or not isinstance(name, str) or not name.strip() or len(name) > 64
                            or not isinstance(operator, str)
                            or operator not in {"equals", "not_equals", "less_than", "greater_than"}
                            or "value" not in config
                            or set(config) - {"source", "name", "operator", "value", "max_iterations", "ignore_case"}
                            or type(ignore_case) is not bool):
                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While condition configuration is invalid."
                    elif type(maximum) is not int or not 1 <= maximum <= 1000:
                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While iteration limit must be an integer from 1 to 1000."
                    else:
                        outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
                    frames = context.metadata.setdefault("_native_action_loop_frames", [])
                    frame = {"signal": None}
                    if outcome_status is not ActionExecutionStatus.COMPLETED:
                        pass
                    elif not isinstance(frames, list):
                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Loop frame state is invalid."
                    else:
                        frames.append(frame)
                    for iteration in range(maximum if outcome_status is ActionExecutionStatus.COMPLETED else 0):
                        lookup = context.variables.lookup(name) if source == "variable" else context.arguments.lookup(name)
                        if not lookup.found:
                            outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While input is missing."
                            break
                        actual = lookup.value
                        try:
                            left, right = actual, expected
                            if ignore_case:
                                if not isinstance(left, str) or not isinstance(right, str):
                                    raise TypeError("Ignore-case comparison requires text.")
                                left, right = left.casefold(), right.casefold()
                            if operator in {"less_than", "greater_than"}:
                                if not ((isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool)) or (isinstance(left, str) and isinstance(right, str))):
                                    raise TypeError("While values are not comparable.")
                                matched = left < right if operator == "less_than" else left > right
                            else:
                                equal = type(left) is type(right) and left == right
                                matched = equal if operator == "equals" else not equal
                        except (TypeError, ValueError):
                            outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While comparison is invalid."
                            break
                        if not matched:
                            break
                        if cancellation.is_set():
                            outcome_status, outcome_error = ActionExecutionStatus.CANCELLED, "Execution was cancelled."
                            break
                        safety_check = context.metadata.get("_native_action_safety_check")
                        if callable(safety_check):
                            try:
                                authorized = safety_check() is True
                            except Exception:
                                authorized = False
                            if not authorized:
                                outcome_status, outcome_error = ActionExecutionStatus.CANCELLED, "Runtime authorization was revoked."
                                break
                        if time.monotonic() >= deadline:
                            outcome_status, outcome_error = ActionExecutionStatus.TIMED_OUT, "Execution time limit exceeded."
                            break
                        outcome_status, outcome_error = self._run_sequence(children, context, cancellation, deadline, counter, records, depth=depth + 1)
                        if outcome_status is not ActionExecutionStatus.COMPLETED or context.metadata.get("_native_action_stop_requested") is True:
                            break
                        signal = frame.get("signal")
                        frame["signal"] = None
                        if signal == "break":
                            break
                        if signal == "continue":
                            continue
                    else:
                        # The loop exhausted its configured iteration budget.
                        if outcome_status is ActionExecutionStatus.COMPLETED:
                            # Re-evaluate with the exact same comparison semantics as
                            # the loop body (including ignore_case and strict equality)
                            # before deciding whether the limit was actually reached.
                            lookup = context.variables.lookup(name) if source == "variable" else context.arguments.lookup(name)
                            if lookup.found:
                                try:
                                    left, right = lookup.value, expected
                                    if ignore_case:
                                        if not isinstance(left, str) or not isinstance(right, str):
                                            raise TypeError("Ignore-case comparison requires text.")
                                        left, right = left.casefold(), right.casefold()
                                    if operator in {"less_than", "greater_than"}:
                                        if not ((isinstance(left, (int, float)) and not isinstance(left, bool)
                                                 and isinstance(right, (int, float)) and not isinstance(right, bool))
                                                or (isinstance(left, str) and isinstance(right, str))):
                                            raise TypeError("While values are not comparable.")
                                        still_true = left < right if operator == "less_than" else left > right
                                    else:
                                        equal = type(left) is type(right) and left == right
                                        still_true = equal if operator == "equals" else not equal
                                except (TypeError, ValueError):
                                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While comparison is invalid."
                                else:
                                    if still_true:
                                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "While iteration limit exceeded."
                    if isinstance(frames, list) and frames and frames[-1] is frame:
                        frames.pop()
                elif step_type == "condition":
                    # Every valid condition path must start from a deterministic
                    # success state; invalid configuration below overrides it.
                    outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
                    source = config.get("source")
                    name = config.get("name")
                    operator = config.get("operator")
                    auto_type_option = config.get("auto_type", True)
                    if (not isinstance(operator, str) or not operator
                            or type(auto_type_option) is not bool):
                        outcome_status, outcome_error = (
                            ActionExecutionStatus.FAILED,
                            "Condition configuration is invalid.",
                        )
                        # Keep subsequent dispatch operations on safe, hashable values.
                        operator = operator if isinstance(operator, str) else ""
                    # Accept percent-wrapped input names while retaining the
                    # native explicit variable/argument selector.
                    if isinstance(name, str) and len(name) >= 3 and name.startswith("%") and name.endswith("%"):
                        name = name[1:-1]
                    global_resolver = context.metadata.get("_native_action_persisted_global_resolver")
                    is_global_input = isinstance(name, str) and len(name) >= 3 and name.startswith("~") and name.endswith("~")
                    if is_global_input:
                        global_name = name[1:-1]
                        try:
                            resolved_global = global_resolver(global_name) if callable(global_resolver) else VariableLookup(False)
                        except Exception:
                            resolved_global = VariableLookup(False)
                    if source == "membership_group":
                        resolver = context.metadata.get("_native_action_membership_group_resolver")
                        group_id = config.get("group_id")
                        try:
                            if not callable(resolver) or not isinstance(group_id, str) or not group_id:
                                raise ValueError("Membership group lookup is unavailable.")
                            member = resolver(group_id, context.arguments.snapshot())
                            if type(member) is not bool:
                                raise ValueError("Membership group lookup returned an invalid result.")
                            lookup = VariableLookup(True, member)
                        except Exception:
                            # Operational lookup failures fail closed, but process-
                            # control exceptions (KeyboardInterrupt/SystemExit) must
                            # remain observable by the runtime.
                            lookup = VariableLookup(False)
                    elif is_global_input:
                        lookup = resolved_global
                    elif not isinstance(name, str):
                        lookup = VariableLookup(False)
                    elif source == "variable":
                        lookup = context.variables.lookup(name)
                    elif source == "argument":
                        lookup = context.arguments.lookup(name)
                    else:
                        lookup = VariableLookup(False)
                    membership_operator_invalid = (
                        source == "membership_group"
                        and operator not in {"is_member", "is_not_member"}
                    )
                    if operator in {"exists", "not_exists"}:
                        lookup = VariableLookup(True, lookup.found)
                    # Membership lookups have a closed operator set. In particular,
                    # exists/not_exists must not turn a failed resolver lookup into
                    # a successful boolean comparison.
                    if membership_operator_invalid:
                        lookup = VariableLookup(False)
                    if not lookup.found:
                        outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Condition value is missing or invalid."
                    else:
                        actual = lookup.value
                        expected = config.get("value")
                        # Parse embedded argument/variable and persisted-global tokens.
                        # This deliberately does not evaluate external inline-function syntax.
                        if isinstance(expected, (str, list)):
                            token_pattern = re.compile(r"%([A-Za-z0-9_.\[\]-]{1,64})%|~([A-Za-z0-9_.\[\]-]{1,64})~")
                            resolution_failed = False
                            def replace_condition_token(token_match: re.Match[str]) -> str:
                                nonlocal resolution_failed
                                argument_or_variable = token_match.group(1)
                                global_name = token_match.group(2)
                                if argument_or_variable is not None:
                                    referenced = resolve_value(argument_or_variable, context.arguments, context.variables)
                                else:
                                    resolver = context.metadata.get("_native_action_persisted_global_resolver")
                                    try:
                                        referenced = resolver(global_name) if callable(resolver) else VariableLookup(False)
                                    except Exception:
                                        referenced = VariableLookup(False)
                                if not referenced.found:
                                    resolution_failed = True
                                    return ""
                                value = referenced.value
                                if value is None:
                                    return ""
                                if isinstance(value, bool):
                                    return "true" if value else "false"
                                if isinstance(value, (str, int, float)):
                                    return str(value)
                                resolution_failed = True
                                return ""

                            def expand_condition_tokens(value: Any) -> Any:
                                if not isinstance(value, str) or ("%" not in value and "~" not in value):
                                    return value
                                return token_pattern.sub(replace_condition_token, value)

                            if isinstance(expected, str):
                                expected = expand_condition_tokens(expected)
                            elif isinstance(expected, list):
                                expected = [expand_condition_tokens(item) for item in expected]
                            if resolution_failed:
                                outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Condition comparison value contains a missing or unsupported reference."
                        matched = False
                        try:
                            if outcome_status == ActionExecutionStatus.FAILED:
                                raise ValueError("Condition comparison value is missing.")
                            raw_value_operator = operator in {"truthy", "falsy", "is_empty", "null_or_empty", "is_not_empty", "exists", "not_exists"}
                            if raw_value_operator:
                                # These operators inspect native values, not their textual representation.
                                pass
                            elif config.get("auto_type", True) is True:
                                def auto_type(value: Any) -> Any:
                                    if not isinstance(value, str):
                                        return value
                                    text_value = value.strip()
                                    if text_value.casefold() == "true":
                                        return True
                                    if text_value.casefold() == "false":
                                        return False
                                    if re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)", text_value):
                                        try:
                                            return int(text_value)
                                        except ValueError:
                                            return value
                                    if re.fullmatch(r"[+-]?(?:(?:[0-9]+\.[0-9]*)|(?:\.[0-9]+))(?:[eE][+-]?[0-9]+)?|[+-]?[0-9]+[eE][+-]?[0-9]+", text_value):
                                        try:
                                            number = float(text_value)
                                            return number if math.isfinite(number) else value
                                        except ValueError:
                                            return value
                                    return value
                                if operator == "contains" and isinstance(actual, list):
                                    actual = [
                                        auto_type(item) if isinstance(item, str) else item
                                        for item in actual
                                    ]
                                else:
                                    actual = auto_type(actual)
                                if operator in {"one_of", "not_one_of"} and isinstance(expected, list):
                                    expected = [auto_type(item) for item in expected]
                                else:
                                    expected = auto_type(expected)
                            else:
                                # List Contains is a collection operation: preserve
                                # the native collection and stringify only its scalar
                                # search value when automatic typing is disabled.
                                if operator == "contains" and isinstance(actual, list):
                                    # Disabled auto-type mode compares textual scalar values,
                                    # including collection items.
                                    actual = [
                                        item if isinstance(item, (str, list, dict)) else str(item)
                                        for item in actual
                                    ]
                                else:
                                    actual = actual if isinstance(actual, str) else str(actual)
                                if operator in {"one_of", "not_one_of"} and isinstance(expected, list):
                                    expected = [item if isinstance(item, str) else str(item) for item in expected]
                                else:
                                    expected = expected if isinstance(expected, str) else str(expected)
                            if operator == "is_member":
                                if source != "membership_group" or type(actual) is not bool:
                                    raise TypeError("Membership group condition is invalid.")
                                matched = actual is True
                            elif operator == "is_not_member":
                                if source != "membership_group" or type(actual) is not bool:
                                    raise TypeError("Membership group condition is invalid.")
                                matched = actual is False
                            elif operator == "exists":
                                matched = actual is True
                            elif operator == "not_exists":
                                matched = actual is False
                            elif operator in {"equals", "not_equals"}:
                                equal = type(actual) is type(expected) and actual == expected
                                matched = equal if operator == "equals" else not equal
                            elif operator == "regex_match":
                                if not isinstance(actual, str) or not isinstance(expected, str):
                                    raise TypeError("Regex Match requires text input and a text pattern.")
                                if len(actual) > 4096 or len(expected) > 256:
                                    raise ValueError("Regex Match input exceeds its safety limit.")
                                # Restrict constructs that can trigger unbounded backtracking.
                                angle_named_groups = re.findall(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", expected)
                                quote_named_groups = re.findall(r"\(\?'([A-Za-z_][A-Za-z0-9_]*)'", expected)
                                if angle_named_groups and quote_named_groups:
                                    raise ValueError("Regex Match cannot mix .NET named capture syntaxes.")
                                if re.search(r"\\[1-9]|\(\?(?:[=!]|<[=!])|\(\?>|\(\?\(", expected):
                                    raise ValueError("Regex construct is outside the supported safe subset.")
                                if re.search(r"\)(?:[*+?]|\{[0-9])", expected):
                                    raise ValueError("Quantified regex groups are not supported.")
                                pattern = re.sub(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", expected)
                                pattern = re.sub(r"\(\?'([A-Za-z_][A-Za-z0-9_]*)'", r"(?P<\1>", pattern)
                                compiled = re.compile(pattern)
                                if compiled.groups > 32:
                                    raise ValueError("Regex Match supports at most 32 capture groups.")
                                found_match = compiled.search(actual)
                                matched = found_match is not None
                                previous_capture_names = context.metadata.get("_native_action_regex_capture_names", [])
                                if not isinstance(previous_capture_names, list):
                                    previous_capture_names = []
                                current_capture_names = ["match.count", "match[0]"]
                                current_capture_names.extend(
                                    f"match[{capture_index}]"
                                    for capture_index in range(1, compiled.groups + 1)
                                )
                                current_capture_names.extend(compiled.groupindex)
                                # Clear captures left by an earlier, wider pattern so
                                # later conditions cannot accidentally consume stale data.
                                for stale_name in set(previous_capture_names) - set(current_capture_names):
                                    if isinstance(stale_name, str):
                                        context.variables.set(stale_name, "")
                                context.variables.set("match.count", compiled.groups + 1 if found_match else 0)
                                context.variables.set("match[0]", found_match.group(0) if found_match else "")
                                for capture_index in range(1, compiled.groups + 1):
                                    context.variables.set(f"match[{capture_index}]", (found_match.group(capture_index) or "") if found_match else "")
                                for capture_name in compiled.groupindex:
                                    context.variables.set(capture_name, (found_match.group(capture_name) or "") if found_match else "")
                                context.metadata["_native_action_regex_capture_names"] = current_capture_names
                            elif operator in {"equals_ignore_case", "not_equals_ignore_case"}:
                                if not isinstance(actual, str) or not isinstance(expected, str):
                                    raise TypeError("Case-insensitive equality requires text values.")
                                equal = actual.casefold() == expected.casefold()
                                matched = equal if operator == "equals_ignore_case" else not equal
                            elif operator in {"one_of", "not_one_of"}:
                                if not isinstance(expected, list):
                                    raise TypeError("Membership condition requires a list.")
                                found = any(type(actual) is type(item) and actual == item for item in expected)
                                matched = found if operator == "one_of" else not found
                            elif operator in {"one_of_ignore_case", "not_one_of_ignore_case"}:
                                if not isinstance(actual, str) or not isinstance(expected, list) or any(not isinstance(item, str) for item in expected):
                                    raise TypeError("Case-insensitive membership requires text and a list of text values.")
                                found = any(actual.casefold() == item.casefold() for item in expected)
                                matched = found if operator == "one_of_ignore_case" else not found
                            elif operator in {"contains", "contains_ignore_case"}:
                                if operator == "contains_ignore_case":
                                    if not isinstance(actual, str) or not isinstance(expected, str):
                                        raise TypeError("Case-insensitive Contains requires text values.")
                                    if not expected:
                                        raise ValueError("Case-insensitive Contains requires a non-empty search value.")
                                    matched = casefold_text_match(actual, expected, "contains")
                                else:
                                    matched = ((isinstance(actual, str) and isinstance(expected, str)
                                                and expected in actual)
                                               or (isinstance(actual, list) and any(type(item) is type(expected) and item == expected for item in actual)))
                            elif operator in {"starts_with", "ends_with", "starts_with_ignore_case", "ends_with_ignore_case"}:
                                if not isinstance(actual, str) or not isinstance(expected, str):
                                    raise TypeError("String condition requires text values.")
                                if operator.endswith("_ignore_case"):
                                    if not expected:
                                        raise ValueError("Case-insensitive string conditions require a non-empty search value.")
                                    mode = "starts" if operator.startswith("starts") else "ends"
                                    matched = casefold_text_match(actual, expected, mode)
                                else:
                                    matched = actual.startswith(expected) if operator == "starts_with" else actual.endswith(expected)
                            elif operator in {"greater_than", "greater_or_equal", "less_than", "less_or_equal"}:
                                comparable = (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                                              and isinstance(expected, (int, float)) and not isinstance(expected, bool))
                                if not comparable and not (isinstance(actual, str) and isinstance(expected, str)):
                                    raise TypeError("Condition values are not comparable.")
                                if operator == "greater_than": matched = actual > expected
                                elif operator == "greater_or_equal": matched = actual >= expected
                                elif operator == "less_than": matched = actual < expected
                                else: matched = actual <= expected
                            elif operator in {"is_empty", "null_or_empty", "is_not_empty"}:
                                empty = actual is None or actual == "" or actual == [] or actual == {}
                                matched = empty if operator in {"is_empty", "null_or_empty"} else not empty
                            elif operator == "truthy":
                                matched = bool(actual)
                            elif operator == "falsy":
                                matched = not bool(actual)
                            else:
                                raise ValueError("Unsupported condition operator.")
                        except (TypeError, ValueError):
                            outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Condition comparison is invalid."
                        else:
                            def record_skipped(items: list[Any]) -> None:
                                # Bound visits as well as records: comment-only
                                # branches otherwise bypass the telemetry cap.
                                pending = [iter(items)]
                                visited = 0
                                recorded = 0
                                remaining = max(0, self.max_steps - counter[0] - len(records))
                                while pending and visited < remaining and recorded < remaining:
                                    try:
                                        child = next(pending[-1])
                                    except StopIteration:
                                        pending.pop()
                                        continue
                                    visited += 1
                                    if not isinstance(child, Mapping):
                                        continue
                                    if child.get("type") != "comment":
                                        skipped_at = time.monotonic()
                                        child_id = child.get("id", "")
                                        child_type = child.get("type", "")
                                        records.append(StepExecutionRecord(
                                            child_id if isinstance(child_id, str) else "",
                                            child_type if isinstance(child_type, str) else "",
                                            StepExecutionStatus.SKIPPED, skipped_at, skipped_at,
                                        ))
                                        recorded += 1
                                    for branch_name in ("else_children", "children"):
                                        nested = child.get(branch_name)
                                        if isinstance(nested, list) and nested:
                                            pending.append(iter(nested))
                            else_children = step.get("else_children", [])
                            if matched:
                                if isinstance(else_children, list):
                                    record_skipped(else_children)
                                outcome_status, outcome_error = self._run_sequence(
                                    children, context, cancellation, deadline,
                                    counter, records, depth=depth + 1,
                                )
                            else:
                                record_skipped(children)
                                if isinstance(else_children, list):
                                    outcome_status, outcome_error = self._run_sequence(
                                        else_children, context, cancellation, deadline,
                                        counter, records, depth=depth + 1,
                                    )
                                else:
                                    outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
                elif config.get("random", False) is True:
                    # Validate every branch before filtering. A malformed enabled
                    # flag must not silently turn a branch off or hide bad weights.
                    if any(not isinstance(child, Mapping)
                           or type(child.get("enabled", True)) is not bool
                           for child in children):
                        outcome_status, outcome_error = (
                            ActionExecutionStatus.FAILED,
                            "Random group contains an invalid branch definition.",
                        )
                    else:
                        eligible = [child for child in children if child.get("enabled", True)]
                    if outcome_status is not ActionExecutionStatus.COMPLETED:
                        pass
                    elif not eligible:
                        outcome_status, outcome_error = ActionExecutionStatus.COMPLETED, None
                    else:
                        weights = [child.get("weight", 1) for child in eligible]
                        if any(isinstance(weight, bool) or not isinstance(weight, int)
                               or not 1 <= weight <= 1_000_000 for weight in weights):
                            outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Random group contains an invalid weight."
                        else:
                            random_source = context.metadata.get("_native_action_random")
                            if random_source is None:
                                random_source = random.SystemRandom()
                            chooser = getattr(random_source, "choices", None)
                            if not callable(chooser):
                                outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Random group selection source is unavailable."
                            else:
                                try:
                                    selection = chooser(eligible, weights=weights, k=1)
                                    if type(selection) is not list or len(selection) != 1:
                                        raise ValueError("Random group selection returned an invalid result.")
                                    selected = selection[0]
                                    if not any(selected is candidate for candidate in eligible):
                                        raise ValueError("Random group selection returned an unknown branch.")
                                except Exception:
                                    outcome_status, outcome_error = (
                                        ActionExecutionStatus.FAILED,
                                        "Random group selection failed safely.",
                                    )
                                else:
                                    record_skipped(
                                        child for child in children if child is not selected
                                    )
                                    outcome_status, outcome_error = self._run_sequence(
                                        [selected], context, cancellation, deadline,
                                        counter, records, depth=depth + 1,
                                    )
                elif config.get("random", False) is False:
                    if any(not isinstance(child, Mapping)
                           or type(child.get("enabled", True)) is not bool
                           for child in children):
                        outcome_status, outcome_error = (
                            ActionExecutionStatus.FAILED,
                            "Group contains an invalid branch definition.",
                        )
                    else:
                        outcome_status, outcome_error = self._run_sequence(
                        children, context, cancellation, deadline,
                        counter, records, depth=depth + 1,
                    )
                else:
                    outcome_status, outcome_error = ActionExecutionStatus.FAILED, "Malformed group selection mode."
                step_finished = time.monotonic()
                records.append(StepExecutionRecord(
                    step_id, str(step_type), self._step_status(outcome_status),
                    step_started, step_finished, outcome_error,
                ))
                if callable(progress_callback):
                    try:
                        progress_callback({
                            **progress,
                            "state": "completed" if outcome_status is ActionExecutionStatus.COMPLETED else outcome_status.value,
                            "error": outcome_error,
                        })
                    except BaseException:
                        logging.getLogger("native_actions.progress").debug("Progress observer unavailable.")
                if outcome_status is not ActionExecutionStatus.COMPLETED:
                    return outcome_status, outcome_error
                continue
            executor = self.registry.get(str(step_type))
            if executor is None:
                finished = time.monotonic()
                records.append(StepExecutionRecord(
                    step_id, str(step_type), StepExecutionStatus.UNSUPPORTED,
                    step_started, finished, "No native executor is registered.",
                ))
                unsupported_error = "No native executor is registered for this sub-action."
                if callable(progress_callback):
                    try:
                        progress_callback({**progress, "state": "unsupported", "error": unsupported_error})
                    except BaseException:
                        logging.getLogger("native_actions.progress").debug("Progress observer unavailable.")
                return ActionExecutionStatus.UNSUPPORTED, unsupported_error
            try:
                outcome = executor(step.get("config", {}), context, cancellation)
                if cancellation.is_set():
                    status, message = ActionExecutionStatus.CANCELLED, "Execution was cancelled."
                elif time.monotonic() >= deadline:
                    status, message = ActionExecutionStatus.TIMED_OUT, "Execution time limit exceeded."
                elif outcome is not None and not isinstance(outcome, StepExecutionOutcome):
                    status, message = ActionExecutionStatus.FAILED, "Executor returned an invalid result."
                elif (outcome is not None
                      and (type(outcome.has_result) is not bool
                           or (outcome.error is not None and not isinstance(outcome.error, str)))):
                    status, message = ActionExecutionStatus.FAILED, "Executor returned an invalid result."
                elif outcome is not None and outcome.error:
                    status, message = ActionExecutionStatus.FAILED, "Sub-action execution failed."
                elif outcome is not None and outcome.has_result:
                    try:
                        # Keep result data in the invocation-local variable
                        # scope, making it available to subsequent steps and
                        # nested workflows without adding a global side channel.
                        published = {"last_result": outcome.result}
                        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", step_id):
                            published[f"step.{step_id}.result"] = outcome.result
                        context.variables.set_many(published)
                    except (TypeError, ValueError, RecursionError):
                        # Cyclic/deep containers can exhaust Python recursion
                        # during JSON validation; treat them as invalid data,
                        # not as an executor crash.
                        status, message = ActionExecutionStatus.FAILED, "Sub-action returned an invalid result value."
                    else:
                        status, message = ActionExecutionStatus.COMPLETED, None
                else:
                    status, message = ActionExecutionStatus.COMPLETED, None
            except BaseException:
                # Third-party/native executors run inside a bounded worker.
                # Convert fatal callback failures to a safe failed-step result
                # rather than allowing SystemExit-like exceptions to kill the worker.
                status, message = ActionExecutionStatus.FAILED, "Sub-action executor raised an exception."
            finished = time.monotonic()
            records.append(StepExecutionRecord(
                step_id, str(step_type), self._step_status(status),
                step_started, finished, message,
            ))
            if callable(progress_callback):
                try:
                    progress_callback({**progress, "state": status.value, "error": message})
                except BaseException:
                    # Progress observers are non-authoritative; even fatal callback
                    # failures must not escape and terminate the action worker.
                    logging.getLogger("native_actions.progress").debug("Progress observer unavailable.")
            if status is not ActionExecutionStatus.COMPLETED:
                return status, message
        return ActionExecutionStatus.COMPLETED, None

    @staticmethod
    def _step_status(status: ActionExecutionStatus) -> StepExecutionStatus:
        return {
            ActionExecutionStatus.COMPLETED: StepExecutionStatus.COMPLETED,
            ActionExecutionStatus.FAILED: StepExecutionStatus.FAILED,
            ActionExecutionStatus.CANCELLED: StepExecutionStatus.CANCELLED,
            ActionExecutionStatus.TIMED_OUT: StepExecutionStatus.TIMED_OUT,
            ActionExecutionStatus.UNSUPPORTED: StepExecutionStatus.UNSUPPORTED,
            ActionExecutionStatus.NOT_ENABLED: StepExecutionStatus.SKIPPED,
        }[status]
