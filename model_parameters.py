"""Per-model inference overrides, separate from global runtime defaults."""
from __future__ import annotations

import json
import os
import stat
import tempfile
import threading
from pathlib import Path, PurePosixPath

PARAMETER_BOUNDS = {
    "temperature": (0.0, 2.0),
    "top_p": (0.000001, 1.0),
    "top_k": (0, 1000),
    "repeat_penalty": (0.5, 2.0),
    "num_ctx": (256, 131072),
    "num_predict": (1, 8192),
    "inference_timeout": (5, 120),
}
PARAMETER_TYPES = {
    "temperature": (int, float), "top_p": (int, float), "top_k": int,
    "repeat_penalty": (int, float), "num_ctx": int, "num_predict": int,
    "inference_timeout": (int, float),
}
_FILE = "model-parameters.json"
_STORE_LOCK = threading.RLock()


class ModelParametersConflict(Exception):
    """Saved overrides changed after the editor loaded its baseline."""



def _model_key(value: object) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("A relative GGUF model path is required.")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.suffix.casefold() != ".gguf":
        raise ValueError("Model parameter key must be a relative GGUF path.")
    return path.as_posix()


def validate_model_parameters(payload: object, context_limit: int | None = None) -> dict:
    if not isinstance(payload, dict) or set(payload) - set(PARAMETER_BOUNDS):
        raise ValueError("Model-specific parameters contain unsupported fields.")
    clean = {}
    for key, value in payload.items():
        expected = PARAMETER_TYPES[key]
        if isinstance(value, bool) or not isinstance(value, expected):
            raise ValueError(f"{key} has the wrong value type.")
        low, high = PARAMETER_BOUNDS[key]
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}.")
        clean[key] = value
    if context_limit and "num_ctx" in clean and clean["num_ctx"] > context_limit:
        raise ValueError(f"num_ctx exceeds this model's declared context limit of {context_limit}.")
    return clean


def _read_json_file(path: Path, label: str):
    """Read one JSON metadata file from a pinned, no-follow regular-file descriptor."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise ValueError(f"{label} must be a regular file and must not be a symbolic link.") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError(f"{label} must be a regular file.")
        with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
            descriptor = -1
            return json.load(handle)
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _read_all(data_dir: Path) -> dict:
    path = Path(data_dir) / _FILE
    try:
        payload = _read_json_file(path, "Model parameter store")
    except FileNotFoundError:
        return {}
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int or payload.get("schema_version") != 1 or not isinstance(payload.get("models"), dict):
        raise ValueError("Model parameter store is invalid or unsupported.")
    result = {}
    for model, parameters in payload["models"].items():
        key = _model_key(model)
        if key in result:
            raise ValueError("Model parameter store contains duplicate normalized model paths.")
        result[key] = validate_model_parameters(parameters)
    return result


def read_model_parameters(data_dir: Path, model_path: str) -> dict:
    key = _model_key(model_path)
    return _read_all(data_dir).get(key, {})


def save_model_parameters(data_dir: Path, model_path: str, parameters: object,
                          context_limit: int | None = None,
                          expected_parameters: object | None = None) -> dict:
    key = _model_key(model_path)
    clean = validate_model_parameters(parameters, context_limit)
    expected = validate_model_parameters(expected_parameters) if expected_parameters is not None else None
    root = Path(data_dir)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / _FILE
    if path.is_symlink():
        raise ValueError("Model parameter store must not be a symbolic link.")
    with _STORE_LOCK:
        models = _read_all(root)
        if expected is not None and models.get(key, {}) != expected:
            raise ModelParametersConflict(
                "Model-specific overrides changed after this editor loaded them. Refresh the saved overrides and review your draft."
            )
        if clean:
            models[key] = clean
        else:
            models.pop(key, None)
        fd, temporary = tempfile.mkstemp(prefix=".model-parameters-", dir=root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                os.fchmod(handle.fileno(), 0o600)
                json.dump({"schema_version": 1, "models": models}, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    return clean


def selected_model_path(data_dir: Path, fallback: str = "") -> str:
    path = Path(data_dir) / "model-selection.json"
    try:
        payload = _read_json_file(path, "Model selection file")
    except FileNotFoundError:
        return _model_key(fallback) if fallback else ""
    if not isinstance(payload, dict) or not isinstance(payload.get("path"), str):
        raise ValueError("Model selection file is invalid.")
    return _model_key(payload["path"])


def apply_model_parameters(settings: dict, data_dir: Path, fallback_model: str = "") -> dict:
    model = selected_model_path(data_dir, fallback_model)
    if not model:
        return dict(settings)
    return {**settings, **read_model_parameters(data_dir, model)}


def export_all_model_parameters(data_dir: Path) -> dict:
    return _read_all(data_dir)


def validate_model_parameter_bundle(payload: object) -> dict:
    if not isinstance(payload, dict) or len(payload) > 1000:
        raise ValueError("Model parameter bundle must be an object with at most 1000 model entries.")
    clean = {}
    for model, parameters in payload.items():
        key = _model_key(model)
        if key in clean:
            raise ValueError("Model parameter bundle contains duplicate normalized model paths.")
        clean[key] = validate_model_parameters(parameters)
    return clean


def replace_all_model_parameters(data_dir: Path, payload: object) -> dict:
    clean = validate_model_parameter_bundle(payload)
    root = Path(data_dir)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / _FILE
    if path.is_symlink():
        raise ValueError("Model parameter store must not be a symbolic link.")
    with _STORE_LOCK:
        fd, temporary = tempfile.mkstemp(prefix=".model-parameters-", dir=root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                os.fchmod(handle.fileno(), 0o600)
                json.dump({"schema_version": 1, "models": clean}, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    return clean
