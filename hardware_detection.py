"""Hardware discovery and validated llama.cpp runtime configuration."""
from __future__ import annotations

import json
import math
import os
import re
import stat
import tempfile
from pathlib import Path
from datetime import datetime, timezone
import threading


SCHEMA_VERSION = 1
HOST_SYSTEM_TELEMETRY_GRACE_SECONDS = 5.0
_HOST_SYSTEM_TELEMETRY_CACHE = {}
_HOST_SYSTEM_TELEMETRY_CACHE_LOCK = threading.Lock()


def _cached_host_system_telemetry(cache_key: str) -> dict:
    """Return a five-second, explicitly stale fallback for host CPU/memory."""
    now = datetime.now(timezone.utc)
    result = {
        "source": "host /proc", "cpu_utilization_pct": None,
        "memory_utilization_pct": None, "memory_used_mb": None,
        "memory_total_mb": None, "metrics": {},
    }
    for key, value_key in (("cpu", "cpu_utilization_pct"), ("memory", "memory_utilization_pct")):
        with _HOST_SYSTEM_TELEMETRY_CACHE_LOCK:
            sample = _HOST_SYSTEM_TELEMETRY_CACHE.get((cache_key, key))
        metric = {"status": "unavailable", "age_seconds": None}
        if sample:
            try:
                captured = datetime.fromisoformat(sample["captured_at"])
                age = (now - captured.astimezone(timezone.utc)).total_seconds()
            except (KeyError, TypeError, ValueError, OverflowError):
                age = HOST_SYSTEM_TELEMETRY_GRACE_SECONDS + 1
            if 0 <= age <= HOST_SYSTEM_TELEMETRY_GRACE_SECONDS:
                metric = {"status": "stale", "captured_at": captured.isoformat(), "age_seconds": round(age, 1)}
                result[value_key] = sample["value"]
                if key == "memory":
                    result["memory_used_mb"] = sample.get("used_mb")
                    result["memory_total_mb"] = sample.get("total_mb")
        result["metrics"][key] = metric
    return result


def _read_int(path: Path) -> int | None:
    try:
        value = path.read_text(encoding="ascii").strip()
        return int(value) if value.isdigit() else None
    except (OSError, ValueError):
        return None



MAX_HOST_GPU_JSON_BYTES = 1_048_576


def _read_host_gpu_json(path: Path) -> object:
    """Read a bounded JSON file without following links or blocking on special files."""
    flags = (
        os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Host GPU data is not a regular file.")
        raw = stream.read(MAX_HOST_GPU_JSON_BYTES + 1)
    if len(raw) > MAX_HOST_GPU_JSON_BYTES:
        raise ValueError("Host GPU data exceeds the supported size limit.")
    return json.loads(raw.decode("utf-8"))


def detect_host_gpus(inventory_path: Path | None = None) -> list[dict]:
    """Read host GPU inventory, falling back to fresh read-only GPU telemetry."""
    path = inventory_path or Path(os.environ.get("HOST_GPU_INVENTORY_FILE", "/host-runtime/gpu-inventory.json"))

    def normalise(items: object) -> list[dict]:
        result, seen = [], set()
        if not isinstance(items, list):
            return result
        for item in items:
            if not isinstance(item, dict):
                continue
            uuid, name = item.get("uuid"), item.get("name")
            total, free = item.get("memory_total_mb"), item.get("memory_free_mb")
            if not isinstance(uuid, str) or not re.fullmatch(r"GPU-[A-Za-z0-9-]+", uuid):
                continue
            if uuid in seen or not isinstance(name, str) or not name.strip():
                continue
            if isinstance(total, bool) or not isinstance(total, (int, float)) or not math.isfinite(total) or total < 0:
                continue
            if isinstance(free, bool) or not isinstance(free, (int, float)) or not math.isfinite(free) or free < 0:
                continue
            seen.add(uuid)
            result.append({"uuid": uuid, "name": name[:120], "memory_mb": int(total), "memory_free_mb": int(free)})
        return result

    try:
        payload = _read_host_gpu_json(path)
        result = normalise(payload.get("gpus", []) if isinstance(payload, dict) else [])
        if result:
            return result
    except (OSError, ValueError, TypeError, UnicodeError):
        pass

    # The GPU monitor already publishes UUID, name and VRAM every few seconds.
    # Reuse only fresh, schema-valid samples so the selector works without a
    # separate manual inventory-refresh command.
    telemetry_path = Path(os.environ.get("HOST_GPU_TELEMETRY_FILE", "/host-runtime/gpu-telemetry.json"))
    try:
        telemetry = _read_host_gpu_json(telemetry_path)
        if (not isinstance(telemetry, dict)
                or type(telemetry.get("schema_version")) is not int
                or telemetry.get("schema_version") != SCHEMA_VERSION
                or telemetry.get("status") != "live"):
            return []
        captured = datetime.fromisoformat(str(telemetry.get("captured_at", "")).replace("Z", "+00:00"))
        if captured.tzinfo is None:
            return []
        age = (datetime.now(timezone.utc) - captured.astimezone(timezone.utc)).total_seconds()
        if age < -5 or age > 15:
            return []
        items = []
        raw_gpus = telemetry.get("gpus", [])
        if isinstance(raw_gpus, list):
            for item in raw_gpus:
                if not isinstance(item, dict):
                    continue
                total, used = item.get("memory_total_mb"), item.get("memory_used_mb")
                if isinstance(total, bool) or not isinstance(total, (int, float)) or not math.isfinite(total) or total < 0:
                    continue
                if isinstance(used, bool) or not isinstance(used, (int, float)) or not math.isfinite(used) or used < 0:
                    continue
                items.append({
                    "uuid": item.get("uuid"), "name": item.get("name"),
                    "memory_total_mb": int(total),
                    "memory_free_mb": max(0, int(total - used)),
                })
        return normalise(items)
    except (OSError, ValueError, TypeError, OverflowError):
        return []


def read_host_gpu_telemetry(
    telemetry_path: Path | None = None,
    inventory: list[dict] | None = None,
    *,
    stale_after_seconds: int = 15,
) -> dict:
    """Read host-collected, read-only GPU telemetry and retain every inventory GPU."""
    path = telemetry_path or Path(os.environ.get("HOST_GPU_TELEMETRY_FILE", "/host-runtime/gpu-telemetry.json"))
    devices = inventory if inventory is not None else detect_host_gpus()
    known = {
        item.get("uuid"): item for item in devices
        if isinstance(item, dict) and isinstance(item.get("uuid"), str)
    }
    unavailable = {
        "status": "unavailable", "captured_at": None, "age_seconds": None,
        "system": _cached_host_system_telemetry(os.path.abspath(os.fspath(path))),
        "gpus": [
            {"uuid": uuid, "name": str(item.get("name", ""))[:120],
             "utilization_gpu_pct": None, "memory_used_mb": None,
             "memory_total_mb": item.get("memory_mb"), "temperature_c": None,
             "power_draw_w": None, "power_limit_w": None, "telemetry_status": "unavailable"}
            for uuid, item in known.items()
        ],
    }
    try:
        # Pin the telemetry inode before reading it. A pathname symlink check
        # followed by Path.read_text() leaves a swap window in which a replaced
        # path could redirect this privileged host-data read.
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return {**unavailable, "error": "Telemetry file is not a regular file."}
            raw_payload = stream.read(1_048_577)
        if len(raw_payload) > 1_048_576:
            return {**unavailable, "error": "GPU telemetry file exceeds the supported size limit."}
        payload = json.loads(raw_payload.decode("utf-8"))
    except FileNotFoundError:
        return {**unavailable, "error": "GPU telemetry monitor has not published data yet."}
    except (OSError, ValueError, TypeError):
        return {**unavailable, "error": "GPU telemetry data is unavailable or invalid."}
    if (not isinstance(payload, dict)
            or type(payload.get("schema_version")) is not int
            or payload.get("schema_version") != 1):
        return {**unavailable, "error": "GPU telemetry schema is unsupported."}
    captured_at = payload.get("captured_at")
    try:
        captured = datetime.fromisoformat(str(captured_at).replace("Z", "+00:00"))
        if captured.tzinfo is None:
            raise ValueError("timestamp must include timezone")
        age = (datetime.now(timezone.utc) - captured.astimezone(timezone.utc)).total_seconds()
    except (TypeError, ValueError, OverflowError):
        return {**unavailable, "error": "GPU telemetry timestamp is invalid."}
    if age < -5:
        return {**unavailable, "error": "GPU telemetry timestamp is in the future."}
    age = max(0.0, age)

    is_live = payload.get("status") == "live" and age <= stale_after_seconds
    samples = {}
    raw_items = payload.get("gpus", [])
    if isinstance(raw_items, list):
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            uuid = item.get("uuid")
            if uuid in known and uuid not in samples:
                samples[uuid] = item

    metrics = []
    for uuid, device in known.items():
        sample = samples.get(uuid) if is_live else None

        def numeric(key: str, *, maximum: float | None = None):
            value = sample.get(key) if sample else None
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                return None
            try:
                value = float(value)
            except (OverflowError, ValueError):
                return None
            if not math.isfinite(value):
                return None
            return min(value, maximum) if maximum is not None else value

        total = device.get("memory_mb")
        if not isinstance(total, (int, float)) or isinstance(total, bool) or total < 0:
            total = numeric("memory_total_mb")
        else:
            total = float(total)
        used = numeric("memory_used_mb", maximum=total)
        metrics.append({
            "uuid": uuid,
            "name": str(device.get("name", ""))[:120],
            "utilization_gpu_pct": numeric("utilization_gpu_pct", maximum=100),
            "memory_used_mb": used,
            "memory_total_mb": total,
            "temperature_c": numeric("temperature_c", maximum=150),
            "power_draw_w": numeric("power_draw_w"),
            "power_limit_w": numeric("power_limit_w"),
            "telemetry_status": ("live" if sample else "missing") if is_live else ("stale" if payload.get("status") == "live" else "unavailable"),
        })

    status = "live" if is_live else ("stale" if payload.get("status") == "live" else "unavailable")
    error = None if is_live else (
        "GPU telemetry is stale." if status == "stale"
        else "GPU telemetry monitor reported unavailable data."
    )
    raw_system = payload.get("system")
    raw_system = raw_system if isinstance(raw_system, dict) else {}
    raw_metrics = raw_system.get("metrics")
    raw_metrics = raw_metrics if isinstance(raw_metrics, dict) else {}
    system = {"source": "host /proc", "metrics": {}}
    telemetry_cache_key = os.path.abspath(os.fspath(path))
    cached_memory_pair = None
    for key, value_key in (("cpu", "cpu_utilization_pct"), ("memory", "memory_utilization_pct")):
        raw_metric = raw_metrics.get(key)
        raw_metric = raw_metric if isinstance(raw_metric, dict) else {}
        raw_status = raw_metric.get("status")
        metric_status = raw_status if isinstance(raw_status, str) and raw_status in {"live", "stale", "warming_up", "unavailable"} else "unavailable"
        value = raw_system.get(value_key)
        valid_value = (
            not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value) and 0 <= value <= 100
        )
        if metric_status in {"live", "stale"} and not valid_value:
            metric_status = "unavailable"

        metric = {"status": metric_status}
        raw_captured = raw_metric.get("captured_at")
        parsed_metric_time = None
        if isinstance(raw_captured, str) and len(raw_captured) <= 64:
            try:
                parsed_metric_time = datetime.fromisoformat(raw_captured.replace("Z", "+00:00"))
                if parsed_metric_time.tzinfo is None:
                    parsed_metric_time = None
            except ValueError:
                parsed_metric_time = None

        if metric_status == "live":
            if parsed_metric_time is None:
                metric_status = "unavailable"
            else:
                metric_age = (datetime.now(timezone.utc) - parsed_metric_time.astimezone(timezone.utc)).total_seconds()
                if metric_age < -5:
                    metric_status = "unavailable"
                elif metric_age > stale_after_seconds:
                    metric_status = "stale"
                metric["age_seconds"] = round(max(0.0, metric_age), 1) if metric_status in {"live", "stale"} else None
        else:
            raw_age = raw_metric.get("age_seconds")
            if (not isinstance(raw_age, bool) and isinstance(raw_age, (int, float))
                    and math.isfinite(raw_age) and raw_age >= 0):
                metric["age_seconds"] = round(min(float(raw_age), 604800.0), 1)
            else:
                metric["age_seconds"] = None

        # Keep only genuinely fresh, validated samples. If the host collector
        # briefly omits a metric, reuse its last sample for at most five seconds
        # and explicitly label it stale with its real sample age.
        now = datetime.now(timezone.utc)
        sample_age = None
        if parsed_metric_time is not None:
            sample_age = (now - parsed_metric_time.astimezone(timezone.utc)).total_seconds()
            if sample_age < -5:
                metric_status = "unavailable"
                sample_age = None
            else:
                sample_age = max(0.0, sample_age)

        memory_pair_valid = (
            not isinstance(raw_system.get("memory_used_mb"), bool)
            and isinstance(raw_system.get("memory_used_mb"), (int, float))
            and math.isfinite(raw_system.get("memory_used_mb"))
            and 0 <= raw_system.get("memory_used_mb") <= 2147483647
            and not isinstance(raw_system.get("memory_total_mb"), bool)
            and isinstance(raw_system.get("memory_total_mb"), (int, float))
            and math.isfinite(raw_system.get("memory_total_mb"))
            and 0 < raw_system.get("memory_total_mb") <= 2147483647
            and raw_system.get("memory_used_mb") <= raw_system.get("memory_total_mb")
        ) if key == "memory" else True

        if (metric_status == "live" and valid_value and sample_age is not None
                and sample_age <= stale_after_seconds and memory_pair_valid):
            cached_sample = {
                "value": float(value),
                "captured_at": parsed_metric_time.isoformat(),
            }
            if key == "memory":
                cached_sample["used_mb"] = float(raw_system["memory_used_mb"])
                cached_sample["total_mb"] = float(raw_system["memory_total_mb"])
            with _HOST_SYSTEM_TELEMETRY_CACHE_LOCK:
                _HOST_SYSTEM_TELEMETRY_CACHE[(telemetry_cache_key, key)] = cached_sample

        if metric_status in {"unavailable", "warming_up"}:
            with _HOST_SYSTEM_TELEMETRY_CACHE_LOCK:
                cached_sample = _HOST_SYSTEM_TELEMETRY_CACHE.get((telemetry_cache_key, key))
            if cached_sample:
                try:
                    cached_time = datetime.fromisoformat(cached_sample["captured_at"])
                    cached_age = (now - cached_time.astimezone(timezone.utc)).total_seconds()
                except (KeyError, TypeError, ValueError, OverflowError):
                    cached_age = HOST_SYSTEM_TELEMETRY_GRACE_SECONDS + 1
                if 0 <= cached_age <= HOST_SYSTEM_TELEMETRY_GRACE_SECONDS:
                    value = cached_sample["value"]
                    valid_value = True
                    metric_status = "stale"
                    parsed_metric_time = cached_time
                    sample_age = cached_age
                    if key == "memory":
                        cached_memory_pair = (cached_sample.get("used_mb"), cached_sample.get("total_mb"))

        if parsed_metric_time is not None:
            metric["captured_at"] = parsed_metric_time.isoformat()
        if sample_age is None and metric_status == "stale":
            sample_age = metric.get("age_seconds")
        metric["age_seconds"] = round(sample_age, 1) if sample_age is not None and metric_status in {"live", "stale"} else None
        metric["status"] = metric_status
        system[value_key] = float(value) if valid_value and metric_status in {"live", "stale"} else None
        system["metrics"][key] = metric

    memory_status = system["metrics"]["memory"]["status"]
    raw_used, raw_total = (
        cached_memory_pair if cached_memory_pair is not None
        else (raw_system.get("memory_used_mb"), raw_system.get("memory_total_mb"))
    )
    valid_memory_pair = (
        memory_status in {"live", "stale"}
        and not isinstance(raw_used, bool) and isinstance(raw_used, (int, float))
        and math.isfinite(raw_used) and 0 <= raw_used <= 2147483647
        and not isinstance(raw_total, bool) and isinstance(raw_total, (int, float))
        and math.isfinite(raw_total) and 0 < raw_total <= 2147483647
        and raw_used <= raw_total
    )
    system["memory_used_mb"] = float(raw_used) if valid_memory_pair else None
    system["memory_total_mb"] = float(raw_total) if valid_memory_pair else None

    return {
        "status": status,
        "captured_at": captured.isoformat(),
        "age_seconds": round(age, 1),
        "gpus": metrics,
        "system": system,
        "error": error,
    }

def detect_hardware() -> dict:
    cpu_model = ""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith(("model name", "hardware")) and ":" in line:
                cpu_model = line.split(":", 1)[1].strip()[:120]
                if cpu_model: break
    except OSError: pass
    total_ram = None
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if line.startswith("MemTotal:"):
                total_ram = int(line.split()[1]) * 1024
                break
    except (OSError, ValueError, IndexError): pass
    cgroup_limit = _read_int(Path("/sys/fs/cgroup/memory.max"))
    cgroup_current = _read_int(Path("/sys/fs/cgroup/memory.current"))
    if cgroup_limit is not None and total_ram is not None: total_ram = min(total_ram, cgroup_limit)
    cores = max(1, int(os.cpu_count() or 1))
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text(encoding="ascii").split()[:2]
        if quota != "max": cores = max(1, min(cores, math.ceil(int(quota) / int(period))))
    except (OSError, ValueError, ZeroDivisionError): pass
    gpus = detect_host_gpus()
    first = gpus[0] if gpus else {}
    return {"cpu":{"model":cpu_model or "Unknown CPU","logical_cores":cores},
      "memory":{"total_bytes":total_ram,"container_limit_bytes":cgroup_limit,"container_current_bytes":cgroup_current},
      "gpus":gpus,
      "gpu":{"available":bool(gpus),"name":first.get("name","No host GPU inventory available"),"uuid":first.get("uuid",""),
             "memory_mb":first.get("memory_mb"),"source":"read-only host nvidia-smi inventory" if gpus else "run bash docker-detect-gpus.sh"},
      "recommendations":{"backend_mode":"cpu","cpu_threads":max(1,min(cores,8)),"gpu_layers":0,"context_size":4096,"parallel":1,
                         "reason":"CPU-only is the safe default until an operator explicitly selects one or more host GPUs."}}


def recommend_for_selected_model(
    hardware: dict, model: dict, selected_gpu_uuids: list[str] | None = None
) -> dict:
    """Return a conservative, explainable recommendation for one inspected GGUF.

    Layer offload is an estimate based on GGUF file size and a reserved VRAM
    budget; it is not a guarantee of successful loading. When assignments are
    supplied, estimate against only those GPUs. Multiple selected devices
    contribute their individual post-reserve VRAM budgets.
    """
    recommendations = dict(hardware.get("recommendations", {}))
    context_limit = model.get("context_length")
    if isinstance(context_limit, int) and not isinstance(context_limit, bool):
        if context_limit >= 512:
            recommendations["context_size"] = max(
                512, min(int(recommendations.get("context_size", 4096)), (context_limit // 256) * 256)
            )
        else:
            recommendations["context_size"] = 512

    gpu = hardware.get("gpu", {}) if isinstance(hardware, dict) else {}
    file_size = model.get("size_bytes")
    block_count = model.get("block_count")
    selected_ids = selected_gpu_uuids if isinstance(selected_gpu_uuids, list) else None
    if selected_ids is None:
        selected_devices = [gpu] if isinstance(gpu, dict) and gpu.get("available") is True else []
    else:
        selected_set = {uuid for uuid in selected_ids if isinstance(uuid, str)}
        selected_devices = [item for item in hardware.get("gpus", []) if item.get("uuid") in selected_set]
    selected_vram = [item.get("memory_mb") for item in selected_devices]
    has_vram_inventory = bool(selected_devices) and all(isinstance(value, int) and not isinstance(value, bool) and value > 0 for value in selected_vram)
    if (
        has_vram_inventory
        and isinstance(file_size, int) and file_size > 0
        and isinstance(block_count, int) and block_count > 0
    ):
        reserved_mb = sum(max(1536, int(value * 0.20)) for value in selected_vram)
        weight_budget_mb = sum(max(0, value - max(1536, int(value * 0.20))) for value in selected_vram)
        estimated_layers = int(block_count * weight_budget_mb / (file_size / (1024 * 1024)))
        recommendations["gpu_layers"] = min(99, block_count, max(0, estimated_layers))
        recommendations["backend_mode"] = "cuda" if recommendations["gpu_layers"] > 0 else "auto"
        fit_reason = (
            f"Selected GGUF: {model.get('name', model.get('filename', 'model'))}; "
            f"estimated GPU offload {recommendations['gpu_layers']}/{block_count} layers "
            f"across {len(selected_devices)} selected GPU(s), with {reserved_mb} MiB reserved in total. This is an estimate; first-load validation is still required."
        )
    else:
        recommendations["gpu_layers"] = 0
        recommendations["backend_mode"] = "auto"
        fit_reason = "Selected model or VRAM metadata is incomplete; conservative recommendation uses no forced GPU layers."
    if isinstance(context_limit, int):
        fit_reason += f" Model context limit: {context_limit} tokens; recommended context: {recommendations['context_size']}."
    recommendations["reason"] = fit_reason
    return recommendations


def validate_hardware_settings(payload: object, hardware: dict | None = None) -> dict:
    if not isinstance(payload, dict) or set(payload) not in ({"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}, {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel", "inference_gpu_uuids"}):
        raise ValueError("Hardware settings require tuning_mode, backend_mode, cpu_threads, gpu_layers, context_size and parallel.")
    hardware = hardware or detect_hardware()
    payload = {**payload, "inference_gpu_uuids": payload.get("inference_gpu_uuids", [])}
    if not isinstance(payload["inference_gpu_uuids"], list) or any(not isinstance(x, str) or not re.fullmatch(r"GPU-[A-Za-z0-9-]+", x) for x in payload["inference_gpu_uuids"]): raise ValueError("inference_gpu_uuids must be a list of valid GPU UUIDs.")
    if len(set(payload["inference_gpu_uuids"])) != len(payload["inference_gpu_uuids"]): raise ValueError("GPU selections must not contain duplicates.")
    detected = {gpu["uuid"] for gpu in hardware.get("gpus", [])}
    if any(uuid not in detected for uuid in payload["inference_gpu_uuids"]): raise ValueError("A selected GPU is no longer present in the host GPU inventory.")
    if payload["tuning_mode"] not in {"automatic", "manual"}:
        raise ValueError("tuning_mode must be automatic or manual.")
    if payload["tuning_mode"] == "automatic":
        recommendations = dict(hardware["recommendations"])
        if not payload["inference_gpu_uuids"]:
            recommendations["backend_mode"] = "cpu"
            recommendations["gpu_layers"] = 0
        else:
            # An explicit GPU assignment must never silently remain CPU-only.
            # Model-aware recommendations may already estimate a safe layer
            # count; without model metadata, use llama.cpp's conventional
            # full-offload value and let the operator choose Manual for tuning.
            recommendations["backend_mode"] = "cuda"
            if not isinstance(recommendations.get("gpu_layers"), int) or recommendations["gpu_layers"] <= 0:
                recommendations["gpu_layers"] = 99
        return {
            "tuning_mode": "automatic",
            **{key: recommendations[key] for key in ("backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")},
            "inference_gpu_uuids": list(payload["inference_gpu_uuids"]),
        }
    cores = int(hardware.get("cpu", {}).get("logical_cores", 1))
    if payload["backend_mode"] not in {"auto", "cpu", "cuda"}:
        raise ValueError("backend_mode must be auto, cpu or cuda.")
    for key, minimum, maximum in (
        ("cpu_threads", 1, max(1, cores)),
        ("gpu_layers", 0, 99),
        ("context_size", 512, 131072),
        ("parallel", 1, 4),
    ):
        value = payload[key]
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise ValueError(f"{key} must be between {minimum} and {maximum}.")
    if payload["backend_mode"] == "cpu" and payload["gpu_layers"] != 0:
        raise ValueError("CPU mode requires gpu_layers=0.")
    if payload["backend_mode"] == "cuda" and not payload["inference_gpu_uuids"]:
        raise ValueError("CUDA mode requires at least one explicitly selected GPU.")
    if payload["backend_mode"] == "cuda" and payload["gpu_layers"] == 0:
        raise ValueError("CUDA mode requires at least one GPU offload layer.")
    if payload["backend_mode"] == "auto" and not hardware.get("gpu", {}).get("available") and payload["gpu_layers"] != 0:
        raise ValueError("Without a detected GPU, automatic mode must use gpu_layers=0.")
    return dict(payload)


def _read_config(path: Path) -> dict | None:
    if path.is_symlink():
        raise ValueError("Hardware configuration must not be a symbolic link.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(value, dict) or value.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Hardware configuration schema is invalid or unsupported.")
    return value


def _validate_persisted_settings(payload: object, hardware: dict, *, fallback_to_current_recommendation: bool = False) -> dict:
    if isinstance(payload, dict) and "parallel" not in payload and set(payload) == {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size"}:
        payload = {**payload, "parallel": 1}
    if isinstance(payload, dict) and "inference_gpu_uuids" not in payload: payload = {**payload, "inference_gpu_uuids": []}
    if isinstance(payload, dict) and payload.get("tuning_mode") == "automatic":
        # Automatic values are resolved when the owner saves them against the
        # selected model. Preserve that resolved snapshot for the host apply
        # helper instead of silently replacing it with generic hardware defaults.
        candidate = dict(payload)
        candidate["tuning_mode"] = "manual"
        try:
            validated = validate_hardware_settings(candidate, hardware)
        except ValueError:
            if not fallback_to_current_recommendation:
                raise
            return validate_hardware_settings({
                "tuning_mode": "automatic",
                **{key: hardware["recommendations"][key] for key in ("backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")},
            }, hardware)
        validated["tuning_mode"] = "automatic"
        return validated
    return validate_hardware_settings(payload, hardware)


def read_hardware_settings(data_dir: Path, hardware: dict | None = None) -> dict:
    hardware = hardware or detect_hardware()
    stored = _read_config(Path(data_dir) / "inference-hardware.json")
    if stored is None:
        recommendations = hardware["recommendations"]
        defaults = {"tuning_mode": "automatic", **{
            key: recommendations[key] for key in ("backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")
        }}
        return validate_hardware_settings(defaults, hardware)
    try:
        return _validate_persisted_settings(stored.get("settings"), hardware, fallback_to_current_recommendation=True)
    except ValueError:
        # A manually selected device may have been removed or its UUID changed.
        # Keep the dashboard available and fail closed to CPU-only without
        # rewriting the stored file; the owner can select current devices.
        recommendations = dict(hardware["recommendations"])
        recommendations.update({"backend_mode": "cpu", "gpu_layers": 0})
        return validate_hardware_settings({"tuning_mode": "manual", "backend_mode": "cpu",
            "cpu_threads": recommendations["cpu_threads"], "gpu_layers": 0,
            "context_size": recommendations["context_size"], "parallel": recommendations["parallel"],
            "inference_gpu_uuids": []}, hardware)


def save_hardware_settings(data_dir: Path, payload: object, hardware: dict | None = None) -> dict:
    hardware = hardware or detect_hardware()
    clean = validate_hardware_settings(payload, hardware)
    root = Path(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "inference-hardware.json"
    if path.is_symlink():
        raise PermissionError("Hardware configuration must not be a symbolic link.")
    fd, temporary = tempfile.mkstemp(prefix=".inference-hardware-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"schema_version": SCHEMA_VERSION, "settings": clean}, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return clean


def mark_hardware_applied(data_dir: Path, settings: dict, hardware: dict | None = None) -> None:
    root = Path(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "inference-hardware-applied.json"
    if path.is_symlink():
        raise PermissionError("Applied hardware marker must not be a symbolic link.")
    fd, temporary = tempfile.mkstemp(prefix=".inference-hardware-applied-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"schema_version": SCHEMA_VERSION, "settings": _validate_persisted_settings(settings, hardware or detect_hardware())}, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_applied_hardware_settings(data_dir: Path, hardware: dict | None = None) -> dict | None:
    hardware = hardware or detect_hardware()
    applied_payload = _read_config(Path(data_dir) / "inference-hardware-applied.json")
    if applied_payload is None:
        return None
    try:
        return _validate_persisted_settings(applied_payload.get("settings"), hardware)
    except ValueError:
        # A previously applied configuration may no longer fit newly detected
        # hardware. Report it as unknown so the dashboard shows a restart/apply
        # difference rather than treating stale values as current.
        return None


def hardware_snapshot(data_dir: Path, hardware: dict | None = None) -> dict:
    hardware = hardware or detect_hardware()
    desired = read_hardware_settings(data_dir, hardware)
    applied = read_applied_hardware_settings(data_dir, hardware)
    warnings = []
    selected_gpu_ids = set(desired.get("inference_gpu_uuids", []))
    selected_gpu_memory = [
        item.get("memory_mb") for item in hardware.get("gpus", [])
        if item.get("uuid") in selected_gpu_ids
        and isinstance(item.get("memory_mb"), int)
        and not isinstance(item.get("memory_mb"), bool)
        and item.get("memory_mb") > 0
    ]
    gpu_memory = sum(selected_gpu_memory) if len(selected_gpu_memory) == len(selected_gpu_ids) and selected_gpu_ids else 0
    ram_bytes = hardware.get("memory", {}).get("total_bytes") or 0
    if desired["backend_mode"] != "cpu" and gpu_memory:
        if desired["gpu_layers"] >= 80 and gpu_memory < 8192:
            warnings.append("High GPU offload with less than 8 GiB combined assigned VRAM may leave insufficient memory for the selected model and context.")
        if desired["context_size"] > 8192 and gpu_memory <= 8192:
            warnings.append("Context above 8192 tokens can significantly increase VRAM use across the assigned GPUs; reduce context or GPU offload if llama.cpp fails to load.")
    if desired["context_size"] > 16384 and ram_bytes and ram_bytes < 16 * 1024**3:
        warnings.append("Large context with less than 16 GiB visible memory may cause memory pressure.")
    if desired["parallel"] > 1:
        warnings.append("Parallel slots above 1 increase concurrent KV-cache and memory use; 1 is the conservative default.")
    if desired["backend_mode"] == "cpu":
        warnings.append("CPU inference exposes no NVIDIA devices to llama.cpp; host GPU assignments remain untouched.")
    return {
        "hardware": hardware,
        "desired": desired,
        "applied": applied,
        "restart_required": applied != desired if applied is not None else None,
        "warnings": warnings,
        "apply_command": "bash docker-apply-inference.sh",
        "scope": "llama.cpp inference container only; backend and persistent volumes are not restarted or modified by saving settings",
    }
