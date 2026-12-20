"""Privacy-preserving daily usage and performance aggregates."""
from __future__ import annotations

import json
import math
import os
import re
import stat
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

_LOCK = threading.RLock()
USAGE_ANALYTICS_LOCK = _LOCK
_FILE = "usage-analytics.json"
_RETENTION_DAYS = 30
_MAX_FIELDS = {"inference_ms_max", "load_average_1m_milli_max", "container_memory_current_bytes_max", "container_memory_percent_milli_max"}


def _empty_day() -> dict:
    return {
        "inference_requests": 0, "inference_successes": 0, "inference_failures": 0, "generated_responses": 0, "delivered_messages": 0, "delivery_failures": 0, "suppressed_messages": 0,
        "resource_samples": 0, "load_average_1m_milli_total": 0, "load_average_1m_reports": 0, "load_average_1m_milli_max": 0,
        "container_memory_current_bytes_max": 0, "container_memory_percent_milli_total": 0, "container_memory_percent_reports": 0, "container_memory_percent_milli_max": 0,
        "prompt_tokens": 0, "completion_tokens": 0, "token_reports": 0,
        "inference_ms_total": 0, "inference_ms_max": 0,
        "prompt_speed_milli_total": 0, "prompt_speed_reports": 0,
        "completion_speed_milli_total": 0, "completion_speed_reports": 0,
        "chat_messages_received": 0, "chat_messages_sent": 0, "event_reactions_sent": 0, "proactive_messages_sent": 0, "suppressed_outputs": 0,
        "actions_executed": 0, "offline_previews": 0,
        "chat_inferences": 0, "event_inferences": 0, "proactive_inferences": 0, "preview_inferences": 0,
    }


def _read(path: Path) -> dict:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError:
        return {"schema_version": 1, "days": {}}
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("Analytics file must be a regular file.")
        if metadata.st_size > 1024 * 1024:
            raise ValueError("Analytics data exceeds the 1 MiB read limit.")
        chunks = []
        remaining = 1024 * 1024 + 1
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        if len(raw) > 1024 * 1024:
            raise ValueError("Analytics data exceeds the 1 MiB read limit.")
        value = json.loads(raw.decode("utf-8"))
    finally:
        os.close(descriptor)
    if (not isinstance(value, dict) or type(value.get("schema_version")) is not int
            or value.get("schema_version") != 1 or not isinstance(value.get("days"), dict)):
        raise ValueError("Analytics data is invalid or unsupported.")
    # Recover individual daily rows without allowing corrupt counters to break
    # recording or introduce negative/boolean values into aggregate reports.
    fields = _empty_day()
    normalized_days = {}
    for day, row in value["days"].items():
        if not isinstance(day, str) or not isinstance(row, dict):
            continue
        normalized = {}
        for key, default in fields.items():
            counter = row.get(key, default)
            normalized[key] = counter if isinstance(counter, int) and not isinstance(counter, bool) and counter >= 0 else default
        normalized_days[day] = normalized
    value["days"] = normalized_days
    return value


def _write(path: Path, payload: dict) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".usage-analytics-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(json.dumps(payload, sort_keys=True, separators=(",", ":")))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory_flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_DIRECTORY", 0)
        directory_fd = os.open(path.parent, directory_flags)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _update(data_dir: Path, changes: dict) -> None:
    root = Path(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / _FILE
    today = date.today().isoformat()
    cutoff = (date.today() - timedelta(days=_RETENTION_DAYS - 1)).isoformat()
    with _LOCK:
        data = _read(path)
        days = data["days"]
        for key in list(days):
            if not isinstance(key, str) or key < cutoff:
                days.pop(key, None)
        current = days.setdefault(today, _empty_day())
        # Backfill counters added by newer releases into an existing daily row.
        for key, default in _empty_day().items():
            current.setdefault(key, default)
        for key, amount in changes.items():
            if key not in current or isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
                continue
            if key in _MAX_FIELDS:
                current[key] = max(current[key], amount)
            else:
                current[key] += amount
        _write(path, data)


def _resource_sample_changes(data_dir: Path) -> dict:
    """Collect only low-cost, aggregate resource metrics exposed by this container."""
    changes: dict[str, int] = {}
    try:
        load_average = os.getloadavg()[0]
        if isinstance(load_average, (int, float)) and math.isfinite(load_average) and load_average >= 0:
            milli = int(round(load_average * 1000))
            changes.update({
                "load_average_1m_milli_total": milli,
                "load_average_1m_reports": 1,
                "load_average_1m_milli_max": milli,
            })
    except (AttributeError, OSError, TypeError, ValueError):
        pass
    try:
        current_raw = Path("/sys/fs/cgroup/memory.current").read_text(encoding="ascii")
        if current_raw.endswith("\n"):
            current_raw = current_raw[:-1]
        if len(current_raw) <= 20 and re.fullmatch(r"[0-9]+", current_raw):
            current = int(current_raw)
            if current <= 18446744073709551615:
                changes["container_memory_current_bytes_max"] = current
                limit_raw = Path("/sys/fs/cgroup/memory.max").read_text(encoding="ascii")
                if limit_raw.endswith("\n"):
                    limit_raw = limit_raw[:-1]
                if limit_raw == "max":
                    pass
                elif len(limit_raw) <= 20 and re.fullmatch(r"[0-9]+", limit_raw):
                    limit = int(limit_raw)
                    if 0 < limit <= 18446744073709551615:
                        percent_milli = int(round(current / limit * 100_000))
                        changes["container_memory_percent_milli_total"] = percent_milli
                        changes["container_memory_percent_reports"] = 1
                        changes["container_memory_percent_milli_max"] = percent_milli
    except (OSError, TypeError, ValueError, OverflowError):
        pass
    if changes:
        changes["resource_samples"] = 1
    return changes


def record_inference(data_dir: Path, response: object, elapsed_ms: int,
                     kind: str = "chat", success: bool = True) -> None:
    usage = response.get("usage", {}) if isinstance(response, dict) else {}
    prompt = usage.get("prompt_tokens") if isinstance(usage, dict) else None
    completion = usage.get("completion_tokens") if isinstance(usage, dict) else None
    kind_key = {"chat": "chat_inferences", "event": "event_inferences",
                "proactive": "proactive_inferences", "preview": "preview_inferences"}.get(kind, "chat_inferences")
    changes = {
        "inference_requests": 1,
        kind_key: 1,
        "inference_ms_max": max(0, int(elapsed_ms)),
        "inference_successes" if success else "inference_failures": 1,
        "generated_responses": 1 if success else 0,
        "inference_ms_total": max(0, int(elapsed_ms)),
    }
    if isinstance(prompt, int) and not isinstance(prompt, bool) and prompt >= 0:
        changes["prompt_tokens"] = prompt
    if isinstance(completion, int) and not isinstance(completion, bool) and completion >= 0:
        changes["completion_tokens"] = completion
    if isinstance(prompt, int) or isinstance(completion, int):
        changes["token_reports"] = 1
    timings = response.get("timings", {}) if isinstance(response, dict) else {}
    if isinstance(timings, dict):
        prompt_speed = timings.get("prompt_per_second")
        completion_speed = timings.get("predicted_per_second")
        if isinstance(prompt_speed, (int, float)) and not isinstance(prompt_speed, bool) and math.isfinite(prompt_speed) and prompt_speed >= 0:
            changes["prompt_speed_milli_total"] = int(round(prompt_speed * 1000))
            changes["prompt_speed_reports"] = 1
        if isinstance(completion_speed, (int, float)) and not isinstance(completion_speed, bool) and math.isfinite(completion_speed) and completion_speed >= 0:
            changes["completion_speed_milli_total"] = int(round(completion_speed * 1000))
            changes["completion_speed_reports"] = 1
    changes.update(_resource_sample_changes(data_dir))
    _update(data_dir, changes)


def record_chat_received(data_dir: Path, count: int = 1) -> None:
    _update(data_dir, {"chat_messages_received": count})


def record_chat_output(data_dir: Path, count: int = 1, kind: str = "chat") -> None:
    _update(data_dir, {
        "chat_messages_sent": count,
        "delivered_messages": count,
        "event_reactions_sent": count if kind == "event" else 0,
        "proactive_messages_sent": count if kind == "proactive" else 0,
    })


def record_action(data_dir: Path) -> None:
    _update(data_dir, {"actions_executed": 1})


def record_offline_preview(data_dir: Path) -> None:
    _update(data_dir, {"offline_previews": 1, "suppressed_outputs": 1, "suppressed_messages": 1})


def record_suppressed_output(data_dir: Path, count: int = 1) -> None:
    _update(data_dir, {"suppressed_outputs": count, "suppressed_messages": count})


def record_delivery_failure(data_dir: Path, count: int = 1) -> None:
    _update(data_dir, {"delivery_failures": count})


def read_analytics(data_dir: Path, days: int = 14) -> dict:
    if isinstance(days, bool) or not isinstance(days, int):
        days = 14
    days = max(1, min(days, _RETENTION_DAYS))
    path = Path(data_dir) / _FILE
    with _LOCK:
        data = _read(path)
    cutoff = (date.today() - timedelta(days=days - 1)).isoformat()
    entries = [
        {"date": key, **_empty_day(), **value}
        for key, value in sorted(data["days"].items())
        if isinstance(key, str) and key >= cutoff and isinstance(value, dict)
    ]
    totals = _empty_day()
    for entry in entries:
        for key in totals:
            value = entry.get(key, 0)
            if isinstance(value, int) and not isinstance(value, bool):
                if key in _MAX_FIELDS:
                    totals[key] = max(totals[key], value)
                else:
                    totals[key] += value
    totals["load_average_1m_average"] = (
        round(totals["load_average_1m_milli_total"] / totals["load_average_1m_reports"] / 1000, 2)
        if totals["load_average_1m_reports"] else None
    )
    totals["container_memory_percent_average"] = (
        round(totals["container_memory_percent_milli_total"] / totals["container_memory_percent_reports"] / 1000, 2)
        if totals["container_memory_percent_reports"] else None
    )
    totals["container_memory_percent_max"] = (
        round(totals["container_memory_percent_milli_max"] / 1000, 2)
        if totals["container_memory_percent_reports"] else None
    )
    totals["inference_ms_average"] = (
        round(totals["inference_ms_total"] / totals["inference_requests"])
        if totals["inference_requests"] else 0
    )
    totals["token_count"] = totals["prompt_tokens"] + totals["completion_tokens"]
    totals["prompt_tokens_per_second"] = (
        round(totals["prompt_speed_milli_total"] / totals["prompt_speed_reports"] / 1000, 2)
        if totals["prompt_speed_reports"] else None
    )
    totals["completion_tokens_per_second"] = (
        round(totals["completion_speed_milli_total"] / totals["completion_speed_reports"] / 1000, 2)
        if totals["completion_speed_reports"] else None
    )
    return {
        "period_days": days, "retention_days": _RETENTION_DAYS,
        "totals": totals, "daily": entries,
        "privacy": "Aggregate counts, token/latency totals and exposed system-load/container-memory samples only; no chat text, viewer IDs, names, prompts or model responses are stored.",
    }


def delete_analytics(data_dir: Path, confirmation: str) -> None:
    if confirmation != "DELETE ANALYTICS":
        raise PermissionError("Type DELETE ANALYTICS to confirm.")
    path = Path(data_dir) / _FILE
    if path.is_symlink():
        raise ValueError("Analytics file must not be a symbolic link.")
    path.unlink(missing_ok=True)
