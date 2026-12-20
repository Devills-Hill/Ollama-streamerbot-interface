"""Secret-conscious formatting for Streamer.bot capability snapshots."""

import re
from datetime import datetime
from typing import Any


def _safe_label(value: Any, fallback: str = "Unknown", limit: int = 80) -> str:
    """Keep dashboard labels bounded and free of control/URL/key-value syntax."""
    if not isinstance(value, str):
        return fallback
    value = value.strip()
    if not value or len(value) > limit or not re.fullmatch(
        r"[A-Za-z0-9!][A-Za-z0-9! _().-]*", value
    ):
        return fallback
    return value


def format_capability_dashboard(snapshot: dict[str, Any]) -> str:
    """Render a concise, secret-free overview of discovered Streamer.bot capabilities."""
    if not isinstance(snapshot, dict):
        return "No capability information is available."
    lines = [
        "STREAMER.BOT CAPABILITY DASHBOARD",
        f"Connection: {_safe_label(snapshot.get('connection'), 'unknown', 40)}",
    ]
    info = snapshot.get("instance") if isinstance(snapshot.get("instance"), dict) else {}
    instance_name = _safe_label(info.get("name"), "Unknown instance")
    version = _safe_label(info.get("version"), "version not reported", 40)
    lines.extend([f"Instance: {instance_name} ({version})", ""])
    platforms = snapshot.get("connected_platforms", [])
    if isinstance(platforms, list):
        lines.append("Connected platforms: " + (", ".join(_safe_label(value) for value in platforms[:12]) or "none reported"))
    else:
        lines.append("Connected platforms: not discovered")
    lines.append("")
    catalog = snapshot.get("event_catalog", {})
    lines.append("EVENT CATALOG")
    if isinstance(catalog, dict) and catalog:
        categories = sorted(catalog.items(), key=lambda item: _safe_label(item[0]).casefold())
        for category, names in categories[:30]:
            total = len(names) if isinstance(names, list) else 0
            preview = ", ".join(_safe_label(name) for name in names[:12]) if isinstance(names, list) else ""
            suffix = f" (+{total - 12} more)" if total > 12 else ""
            lines.append(f"- {_safe_label(category)}: {total} event(s) — {preview or 'no event names'}{suffix}")
        if len(categories) > 30:
            lines.append(f"- … and {len(categories) - 30} more categories")
    else:
        lines.append("- Not available; connect and refresh capabilities.")
    subscriptions = snapshot.get("subscriptions", {})
    lines.extend(["", "ACTIVE SUBSCRIPTIONS"])
    if isinstance(subscriptions, dict) and subscriptions:
        categories = sorted(subscriptions.items(), key=lambda item: _safe_label(item[0]).casefold())
        for category, names in categories[:30]:
            preview = [_safe_label(name) for name in names[:30]] if isinstance(names, list) else []
            suffix = f" (+{len(names) - 30} more)" if isinstance(names, list) and len(names) > 30 else ""
            lines.append(f"- {_safe_label(category)}: {', '.join(preview) or 'none'}{suffix}")
        if len(categories) > 30:
            lines.append(f"- … and {len(categories) - 30} more categories")
    else:
        lines.append("- None")
    for heading, key, field in (
        ("ACTIONS", "actions", "name"),
        ("CHAT COMMANDS", "commands", None),
        ("CODE TRIGGERS", "code_triggers", None),
    ):
        values = snapshot.get(key, [])
        lines.extend(["", heading])
        if not isinstance(values, list) or not values:
            lines.append("- None discovered")
            continue
        if field:
            names = []
            for item in values[:30]:
                if not isinstance(item, dict):
                    continue
                enabled_value = item.get("enabled")
                enabled_label = (
                    str(enabled_value).lower()
                    if isinstance(enabled_value, bool)
                    else _safe_label(enabled_value, "unknown", 20)
                )
                names.append(
                    f"{_safe_label(item.get(field), 'Unnamed')} "
                    f"[ID: {_safe_label(item.get('id'), 'unknown', 40)}; enabled: {enabled_label}]"
                )
        else:
            names = [_safe_label(item) for item in values[:30]]
        lines.extend(f"- {name}" for name in names[:30])
        if len(values) > 30:
            lines.append(f"- … and {len(values) - 30} more")
    request_capabilities = snapshot.get("request_capabilities", {})
    lines.extend(["", "WEBSOCKET REQUEST CAPABILITIES"])
    if isinstance(request_capabilities, dict) and request_capabilities:
        request_items = sorted(request_capabilities.items(), key=lambda item: str(item[0]).casefold())
        for request_name, capability in request_items[:50]:
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,63}", str(request_name)):
                continue
            state = str(capability).casefold()
            if state not in {"supported", "unsupported", "unauthorized"}:
                state = "unknown"
            lines.append(f"- {request_name}: {state}")
        if len(request_items) > 50:
            lines.append(f"- … and {len(request_items) - 50} more request capabilities")
    else:
        lines.append("- No request support has been confirmed on this connection.")
    raw_error = snapshot.get("last_request_error")
    if raw_error:
        # Exception messages can contain request payloads, URLs, credentials or
        # private filesystem paths. Report only a bounded exception class.
        prefix = raw_error.split(":", 1)[0].strip() if isinstance(raw_error, str) else ""
        error_type = prefix[:80] if re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)", prefix
        ) else "RequestError"
        raw_timestamp = snapshot.get("last_request_error_at")
        timestamp = "time unknown"
        if isinstance(raw_timestamp, str) and len(raw_timestamp) <= 64:
            try:
                parsed = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
                if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                    timestamp = raw_timestamp
            except ValueError:
                pass
        lines.extend(["", f"Last request error ({timestamp}): {error_type}. Details withheld."])
    return "\n".join(lines)
