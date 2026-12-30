"""Validation and parsing for explicitly owner-approved Streamer.bot actions.

The helpers accept only fixed scalar argument values. They never accept model-generated
arguments or decide whether an action may execute; execution remains in the guarded
runtime path after owner allowlisting and confirmation.
"""
from __future__ import annotations

import json
import math
from typing import Any


def parse_action_allowlist(raw: str) -> list[str]:
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Action allowlist must be valid JSON: {exc}") from exc
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError("Action allowlist must be a JSON array of Streamer.bot action IDs.")
    return list(dict.fromkeys(item.strip() for item in value))


def parse_action_argument_defaults(raw: str) -> dict[str, dict[str, Any]]:
    """Parse fixed, user-authored scalar arguments keyed by exact action ID."""
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Action argument defaults must be valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Action argument defaults must be a JSON object keyed by action ID.")
    parsed: dict[str, dict[str, Any]] = {}
    for action_id, args in value.items():
        if not isinstance(action_id, str) or not action_id.strip():
            raise ValueError("Each action argument entry must use a non-empty action ID.")
        if not isinstance(args, dict):
            raise ValueError(f"Arguments for action {action_id!r} must be a JSON object.")
        clean_args: dict[str, Any] = {}
        for name, argument in args.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Action {action_id!r} contains an empty argument name.")
            if isinstance(argument, (dict, list)) or argument is None:
                raise ValueError(f"Argument {name!r} for action {action_id!r} must be a string, number, or boolean.")
            if isinstance(argument, float) and not math.isfinite(argument):
                raise ValueError(f"Argument {name!r} for action {action_id!r} must be finite.")
            clean_args[name] = argument
        parsed[action_id.strip()] = clean_args
    return parsed


def parse_action_argument_schemas(raw: str) -> dict[str, dict[str, dict[str, Any]]]:
    """Validate schemas for fixed action arguments; schemas never accept model-generated values."""
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Action argument schemas must be valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Action argument schemas must be a JSON object keyed by action ID.")
    parsed: dict[str, dict[str, dict[str, Any]]] = {}
    allowed_types = {"string", "integer", "number", "boolean"}
    for action_id, fields in value.items():
        if not isinstance(action_id, str) or not action_id.strip() or not isinstance(fields, dict):
            raise ValueError("Each schema must map a non-empty action ID to an argument object.")
        parsed_fields = {}
        for name, spec in fields.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(spec, dict):
                raise ValueError("Each schema argument must have a name and an object definition.")
            unknown_keys = set(spec) - {"type", "required", "min", "max", "min_length", "max_length", "enum"}
            if unknown_keys:
                raise ValueError(f"Schema {action_id}.{name} has unsupported keys: {', '.join(sorted(unknown_keys))}")
            if spec.get("type") not in allowed_types:
                raise ValueError(f"Schema {action_id}.{name} must use string, integer, number, or boolean.")
            if (("min" in spec or "max" in spec) and spec["type"] not in {"integer", "number"}):
                raise ValueError(f"Schema {action_id}.{name}: min/max are only valid for numeric types.")
            if "required" in spec and not isinstance(spec["required"], bool):
                raise ValueError(f"Schema {action_id}.{name}: required must be boolean.")
            for bound in ("min", "max", "min_length", "max_length"):
                if bound in spec and (isinstance(spec[bound], bool) or not isinstance(spec[bound], (int, float)) or not math.isfinite(spec[bound])):
                    raise ValueError(f"Schema {action_id}.{name}: {bound} must be a finite number.")
            if "min_length" in spec and (spec["type"] != "string" or int(spec["min_length"]) != spec["min_length"] or spec["min_length"] < 0):
                raise ValueError(f"Schema {action_id}.{name}: min_length must be a non-negative integer for strings.")
            if "max_length" in spec and (spec["type"] != "string" or int(spec["max_length"]) != spec["max_length"] or spec["max_length"] < 0):
                raise ValueError(f"Schema {action_id}.{name}: max_length must be a non-negative integer for strings.")
            if "min" in spec and "max" in spec and spec["min"] > spec["max"]:
                raise ValueError(f"Schema {action_id}.{name}: min cannot exceed max.")
            if "enum" in spec:
                choices = spec["enum"]
                if not isinstance(choices, list) or not choices or any(isinstance(v, (dict, list)) or v is None for v in choices):
                    raise ValueError(f"Schema {action_id}.{name}: enum must be a non-empty list of scalar values.")
                for choice in choices:
                    kind = spec["type"]
                    valid_choice = (
                        (kind == "string" and isinstance(choice, str)) or
                        (kind == "boolean" and isinstance(choice, bool)) or
                        (kind == "integer" and isinstance(choice, int) and not isinstance(choice, bool)) or
                        (kind == "number" and isinstance(choice, (int, float)) and not isinstance(choice, bool) and math.isfinite(choice))
                    )
                    if not valid_choice:
                        raise ValueError(f"Schema {action_id}.{name}: every enum choice must match type {kind}.")
            parsed_fields[name] = dict(spec)
        parsed[action_id.strip()] = parsed_fields
    return parsed


def validate_action_argument_values(
    action_id: str, defaults: dict[str, dict[str, Any]],
    schemas: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, Any]:
    values = defaults.get(action_id, {})
    schema = schemas.get(action_id)
    if schema is None:
        return values
    unknown = set(values) - set(schema)
    if unknown:
        raise ValueError(f"Action {action_id}: arguments not defined in its schema: {', '.join(sorted(unknown))}")
    for name, spec in schema.items():
        if spec.get("required", False) and name not in values:
            raise ValueError(f"Action {action_id}: required argument {name!r} has no configured default.")
        if name not in values:
            continue
        value, kind = values[name], spec["type"]
        valid = (
            (kind == "string" and isinstance(value, str)) or
            (kind == "boolean" and isinstance(value, bool)) or
            (kind == "integer" and isinstance(value, int) and not isinstance(value, bool)) or
            (kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))
        )
        if not valid:
            raise ValueError(f"Action {action_id}: argument {name!r} must be {kind}.")
        if kind == "string":
            if "min_length" in spec and len(value) < spec["min_length"]:
                raise ValueError(f"Action {action_id}: argument {name!r} is shorter than min_length.")
            if "max_length" in spec and len(value) > spec["max_length"]:
                raise ValueError(f"Action {action_id}: argument {name!r} exceeds max_length.")
        if kind in {"integer", "number"}:
            if "min" in spec and value < spec["min"]:
                raise ValueError(f"Action {action_id}: argument {name!r} is below its minimum.")
            if "max" in spec and value > spec["max"]:
                raise ValueError(f"Action {action_id}: argument {name!r} exceeds its maximum.")
        if "enum" in spec and value not in spec["enum"]:
            raise ValueError(f"Action {action_id}: argument {name!r} is not one of its allowed values.")
    return values
