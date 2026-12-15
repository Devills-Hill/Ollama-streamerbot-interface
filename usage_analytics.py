"""Privacy-preserving daily usage and performance aggregates."""
from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

_LOCK = threading.RLock()
_FILE = "usage-analytics.json"
_RETENTION_DAYS = 30


def _empty_day() -> dict:
    return {
        "inference_requests": 0, "inference_successes": 0, "inference_failures": 0, "generated_responses": 0, "delivered_messages": 0, "delivery_failures": 0, "suppressed_messages": 0,
        "prompt_tokens": 0, "completion_tokens": 0, "token_reports": 0,
        "inference_ms_total": 0, "inference_ms_max": 0,
        "prompt_speed_milli_total": 0, "prompt_speed_reports": 0,
        "completion_speed_milli_total": 0, "completion_speed_reports": 0,
        "chat_messages_received": 0, "chat_messages_sent": 0, "event_reactions_sent": 0, "proactive_messages_sent": 0, "suppressed_outputs": 0,
        "actions_executed": 0, "offline_previews": 0,
        "chat_inferences": 0, "event_inferences": 0, "proactive_inferences": 0, "preview_inferences": 0,
    }


def _read(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError("Analytics file must not be a symbolic link.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema_version": 1, "days": {}}
    if not isinstance(value, dict) or value.get("schema_version") != 1 or not isinstance(value.get("days"), dict):
        raise ValueError("Analytics data is invalid or unsupported.")
    return value


def _write(path: Path, payload: dict) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".usage-analytics-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, sort_keys=True, separators=(",", ":"))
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
            if key == "inference_ms_max":
                current[key] = max(current[key], amount)
            else:
                current[key] += amount
        _write(path, data)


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
        {"date": key, **value}
        for key, value in sorted(data["days"].items())
        if isinstance(key, str) and key >= cutoff and isinstance(value, dict)
    ]
    totals = _empty_day()
    for entry in entries:
        for key in totals:
            value = entry.get(key, 0)
            if isinstance(value, int) and not isinstance(value, bool):
                if key == "inference_ms_max":
                    totals[key] = max(totals[key], value)
                else:
                    totals[key] += value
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
        "privacy": "Aggregate counts and token/latency totals only; no chat text, viewer IDs, names, prompts or model responses are stored.",
    }


def delete_analytics(data_dir: Path, confirmation: str) -> None:
    if confirmation != "DELETE ANALYTICS":
        raise PermissionError("Type DELETE ANALYTICS to confirm.")
    path = Path(data_dir) / _FILE
    if path.is_symlink():
        raise ValueError("Analytics file must not be a symbolic link.")
    path.unlink(missing_ok=True)
