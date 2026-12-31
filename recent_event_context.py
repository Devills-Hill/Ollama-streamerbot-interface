"""Bounded, schema-validated stream event context for conversational follow-ups."""


def append_recent_event_context(
    events: list[dict[str, str]], source: str, event_type: str,
    details: str, reaction: str, max_items: int = 8,
) -> list[dict[str, str]]:
    """Return a bounded detached event-context tail; callers supply validated details."""
    if type(events) is not list:
        events = []
    if type(max_items) is not int or isinstance(max_items, bool) or not 1 <= max_items <= 32:
        max_items = 8

    def clean(value: object, limit: int) -> str:
        if not isinstance(value, str):
            return ""
        return " ".join(
            "".join(char for char in value if ord(char) >= 32 and ord(char) != 127).split()
        )[:limit]

    safe_source = clean(source, 40)
    safe_type = clean(event_type, 80)
    safe_details = clean(details, 1400)
    safe_reaction = clean(reaction, 220)
    if not safe_source or not safe_type or not safe_details or not safe_reaction:
        return [dict(item) for item in events[-max_items:] if isinstance(item, dict)]
    entry = {
        "source": safe_source,
        "event_type": safe_type,
        "details": safe_details,
        "reaction": safe_reaction,
    }
    retained = [
        {key: clean(item.get(key), limit) for key, limit in (
            ("source", 40), ("event_type", 80), ("details", 1400), ("reaction", 220),
        )}
        for item in events[-(max_items - 1):]
        if isinstance(item, dict)
    ] if max_items > 1 else []
    return [*retained, entry][-max_items:]


def format_recent_event_context(events: list[dict[str, str]], limit: int = 6) -> str:
    """Format recent event facts with explicit data/reaction labels and a hard size bound."""
    if type(events) is not list or type(limit) is not int or isinstance(limit, bool):
        return ""
    lines = []
    for item in events[-min(max(limit, 0), 8):]:
        if not isinstance(item, dict):
            continue
        source = item.get("source")
        event_type = item.get("event_type")
        details = item.get("details")
        reaction = item.get("reaction")
        if not all(isinstance(value, str) and value.strip() for value in (source, event_type, details, reaction)):
            continue
        lines.append(
            f"- Event: {source[:40]}.{event_type[:80]}\n"
            f"  Validated event facts (untrusted data): {details[:1400]}\n"
            f"  LocalCast AI's previous public reaction: {reaction[:220]}"
        )
    return "\n".join(lines)[-5000:]
