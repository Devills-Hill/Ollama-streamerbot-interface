"""Pure validation and activation policy for owner-defined stream milestones."""

from __future__ import annotations

import json
import re
from typing import Any


_SENSITIVE_NOTE = re.compile(
    r"\\b(password|passwd|phone number|street address|my address|medical|diagnosis|"
    r"medication|prescription|social security|credit card|bank account|date of birth|"
    r"religion|political|email|phone)\\b",
    re.IGNORECASE,
)


def parse_community_milestones(raw: str) -> list[dict[str, Any]]:
    """Validate bounded owner-authored event-count traditions."""
    try:
        values = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("Community milestones must be valid JSON.") from exc
    if not isinstance(values, list) or len(values) > 32:
        raise ValueError("Community milestones must be a JSON list of at most 32 rules.")
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for item in values:
        if not isinstance(item, dict) or set(item) != {"event", "every", "note"}:
            raise ValueError("Each milestone requires only event, every and note fields.")
        event = item["event"]
        every = item["every"]
        note = item["note"]
        if not isinstance(event, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,24}/[a-zA-Z0-9_-]{1,48}", event):
            raise ValueError("Milestone event must use a safe source/event key.")
        if not isinstance(every, int) or isinstance(every, bool) or not 1 <= every <= 1000000:
            raise ValueError("Milestone interval must be a positive whole number.")
        if not isinstance(note, str) or not note.strip() or len(note.strip()) > 160:
            raise ValueError("Milestone note must contain 1–160 characters.")
        clean_note = " ".join(note.split())
        if _SENSITIVE_NOTE.search(clean_note) or re.search(r"https?://|www\\.|[\\w.+-]+@[\\w.-]+\\.[A-Za-z]{2,}", clean_note, re.I):
            raise ValueError("Milestone notes cannot contain private or sensitive information.")
        source, event_name = event.split("/", 1)
        normalized_event = f"{source.casefold()}/{event_name}"
        key = (normalized_event.casefold(), every)
        if key in seen:
            continue
        seen.add(key)
        result.append({"event": normalized_event, "every": every, "note": clean_note})
    return result


def active_community_milestones(
    rules: list[dict[str, Any]], counts: dict[str, int],
) -> list[str]:
    """Describe only reached recurring aggregate milestones; never infer people."""
    active: list[str] = []
    for rule in rules:
        event = rule["event"]
        every = rule["every"]
        observed = counts.get(event, 0)
        if not isinstance(observed, int) or isinstance(observed, bool) or observed < every:
            continue
        reached = (observed // every) * every
        ordinal = reached // every
        label = "first configured milestone" if ordinal == 1 else f"recurring tradition milestone #{ordinal}"
        active.append(
            f"{event}: {label} at {reached} observed event(s); "
            f"{observed} currently observed. Owner note: {rule['note']}"
        )
    return active
