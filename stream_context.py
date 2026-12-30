"""Privacy-conscious, content-minimising stream context helpers.

These functions retain only bounded topic tokens and aggregate thread metadata.
They deliberately reject likely personal/sensitive content before tokenisation.
"""
from __future__ import annotations

import math
import re
from typing import Any

from provider_contracts import NormalizedEvent


def classify_stream_event(normalized: NormalizedEvent) -> str:
    """Map known event families to conservative, privacy-neutral awareness categories."""
    event_name = re.sub(r"[_\-\s]", "", normalized.event_type.casefold())
    source = normalized.provider.casefold()
    if source == "application":
        return "application"
    for prefix in ("twitch", "youtube", "kick", "streamlabs", "streamelements"):
        if event_name.startswith(prefix):
            event_name = event_name[len(prefix):]
            break
    obs_events = (
        "scenechange", "scenechanged", "obsconnected", "obsdisconnected",
        "recordingstarted", "recordingstopped", "streamingstarted", "streamingstopped",
    )
    if source == "obs" or any(token in event_name for token in obs_events):
        return "obs"
    stream_events = (
        "streamonline", "streamoffline", "streamupdate", "broadcastupdate",
        "viewercount", "channelupdate", "streamstart", "streamend",
        "livestreamstarted", "livestreamended",
    )
    if any(token in event_name for token in stream_events):
        return "stream"
    community_events = (
        "follow", "cheer", "bits", "superchat", "supersticker", "sub",
        "resub", "giftsub", "giftbomb", "giftmembership", "newmember",
        "newsponsor", "membership", "raid", "shoutout", "whisper",
        "firstword", "rewardredemption", "moderation", "ban", "timeout",
        "unban", "chatmessagedeleted", "presentviewers",
    )
    if any(token in event_name for token in community_events):
        return "community"
    milestone_events = (
        "poll", "prediction", "hypetrain", "goal", "charity", "powerup",
        "adrun", "communitygoal", "membermilestone", "milestone",
    )
    if any(token in event_name for token in milestone_events):
        return "milestone"
    application_events = (
        "actionadded", "actionupdated", "actiondeleted", "actioncreated",
        "commandadded", "commandupdated", "commanddeleted", "commandcreated",
        "custom", "rawaction", "rawsubaction", "applicationstarted",
        "applicationstopped", "applicationclosing", "applicationclosed",
        "applicationupdated", "applicationupdateavailable",
    )
    if any(token in event_name for token in application_events):
        return "application"
    if source == "application" and any(
        token in event_name for token in ("started", "stopped", "updated", "added", "deleted")
    ):
        return "application"
    return "other"


def event_context_summary(normalized: NormalizedEvent) -> str:
    """Summarize event metadata and numeric allowlisted fields; exclude free text and identities."""
    source = normalized.provider.title() if normalized.provider else "Unknown provider"
    event_type = normalized.event_type or "Event"
    if "chatmessage" in event_type.casefold():
        return ""
    category = classify_stream_event(normalized)
    numeric_keys = (
        "amount", "count", "viewers", "viewerCount", "viewersCount", "tier",
        "progress", "duration", "bits", "months", "streak", "current",
        "total", "goal", "points", "multiplier", "giftCount",
    )
    details = []
    for key in numeric_keys:
        value = normalized.data.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int) or (isinstance(value, float) and math.isfinite(value)):
            details.append(f"{key}={value}")
        if len(details) >= 4:
            break
    detail_text = ("; metrics " + ", ".join(details)) if details else ""
    stamp = normalized.occurred_at
    if isinstance(stamp, str):
        try:
            from datetime import datetime
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            when = parsed.isoformat(timespec="seconds")
        except (ValueError, TypeError):
            when = "timestamp unavailable"
    else:
        when = "timestamp unavailable"
    return f"[{category}] {when} — {source}/{event_type}{detail_text}"


def extract_stream_topics(message: str) -> list[str]:
    """Extract generic topic tokens only; never retain raw chat text or identifiers."""
    text = str(message or "")
    if (re.search(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", text)
            or re.search(r"(?:https?://|www\.)\S+", text, re.IGNORECASE)
            or re.search(r"\b(?:password|passwd|phone number|street address|my address|email me|medical|diagnosis)\b",
                         text, re.IGNORECASE)
            or re.search(r"(?<!\w)(?:\+?\d[\d .()/-]{7,}\d)(?!\w)", text)):
        return []
    stopwords = {
        "about", "after", "again", "also", "because", "before", "being", "could",
        "does", "doing", "from", "have", "hello", "here", "just", "like", "make",
        "maybe", "more", "much", "need", "only", "please", "really", "should",
        "something", "still", "that", "their", "there", "these", "they", "thing",
        "think", "this", "those", "today", "want", "what", "when", "where", "which",
        "with", "would", "your", "youre", "yeah", "about", "number", "five", "fascinating", "evolving",
        "keep", "interesting", "amazing", "wonderful", "great", "cool", "nice",
    }
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{3,}", text.lower())
    return list(dict.fromkeys(token for token in tokens if token not in stopwords))[:8]


def summarize_stream_threads(
    threads: dict[str, dict[str, int]], current_turn: int, limit: int = 6,
) -> list[dict[str, Any]]:
    """Classify keyword threads by addressed-turn freshness; omit stale threads from prompt context."""
    summaries = []
    for topic, details in threads.items():
        last_turn = int(details.get("last_turn", 0))
        age = max(0, int(current_turn) - last_turn)
        if age > 12:
            status = "dormant"
        elif age >= 6:
            status = "cooling"
        elif age > 2:
            status = "recent"
        else:
            status = "active"
        summaries.append({
            "topic": topic,
            "mentions": max(0, int(details.get("mentions", 0))),
            "last_turn": last_turn,
            "age_turns": age,
            "status": status,
        })
    status_rank = {"active": 0, "recent": 1, "cooling": 2, "dormant": 3}
    summaries.sort(key=lambda item: (
        status_rank[item["status"]], item["age_turns"], -item["mentions"], item["topic"]
    ))
    return summaries[:max(0, int(limit))]


def is_question_like(message: str) -> bool:
    text = str(message or "").strip().casefold()
    if not text:
        return False
    return text.endswith("?") or bool(re.match(
        r"^(?:what|why|how|when|where|who|which|can|could|would|should|is|are|am|do|does|did|will|has|have)\b",
        text,
    )) or any(cue in text for cue in ("anyone know", "can someone explain", "i wonder if"))


def summarize_question_threads(
    threads: dict[str, dict[str, int]], current_turn: int, limit: int = 4,
) -> list[dict[str, Any]]:
    """Summarize recent question themes without claiming they remain unanswered."""
    summaries = []
    for topic, details in threads.items():
        age = max(0, int(current_turn) - int(details.get("last_turn", 0)))
        if age > 6:
            continue
        summaries.append({
            "topic": topic,
            "occurrences": max(0, int(details.get("occurrences", 0))),
            "age_turns": age,
            "status": "active" if age <= 2 else "recent",
        })
    summaries.sort(key=lambda item: (
        0 if item["status"] == "active" else 1, item["age_turns"],
        -item["occurrences"], item["topic"],
    ))
    return summaries[:max(0, int(limit))]
