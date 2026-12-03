"""UI-independent Streamer.bot event catalog and handshake protocol helpers."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

@dataclass(frozen=True)
class NormalizedEvent:
    """Consistent representation of a Streamer.bot event envelope."""
    timestamp: Any
    parsed_timestamp: datetime | None
    source: str
    event_type: str
    data: dict[str, Any]
    raw: dict[str, Any]


class StreamerBotProtocol:
    @staticmethod
    def parse_subscriptions(raw: str) -> dict[str, list[str]]:
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"Event subscriptions must be valid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError("Event subscriptions must be a JSON object of categories and event-name lists.")
        cleaned: dict[str, list[str]] = {}
        for category, names in value.items():
            if not isinstance(category, str) or not category.strip():
                raise ValueError("Every event category must have a non-empty name.")
            if not isinstance(names, list) or any(not isinstance(name, str) or not name.strip() for name in names):
                raise ValueError(f"Events for category {category!r} must be a list of non-empty names.")
            unique = list(dict.fromkeys(name.strip() for name in names))
            if unique:
                cleaned[category.strip()] = unique
        if not cleaned:
            raise ValueError("Choose at least one Streamer.bot event subscription.")
        return cleaned

    @staticmethod
    def validate_subscriptions_against_catalog(
        subscriptions: dict[str, list[str]], catalog: Any
    ) -> None:
        """Reject unknown event names when a usable GetEvents catalog is available."""
        if not isinstance(catalog, dict) or not catalog:
            # Older/limited Streamer.bot versions may not expose GetEvents.
            # Leave final validation to Subscribe in that case.
            return
        normalized: dict[str, set[str]] = {}
        for category, entries in catalog.items():
            if not isinstance(category, str) or not isinstance(entries, list):
                continue
            names: set[str] = set()
            for entry in entries:
                if isinstance(entry, str) and entry.strip():
                    names.add(entry.strip().casefold())
                elif isinstance(entry, dict) and isinstance(entry.get("name"), str):
                    names.add(entry["name"].strip().casefold())
            normalized[category.casefold()] = names

        unknown_categories = [
            category for category in subscriptions
            if category.casefold() not in normalized
        ]
        if unknown_categories:
            raise ValueError(
                "Unknown Streamer.bot event category/categories from GetEvents: "
                + ", ".join(unknown_categories)
            )
        unknown_events = []
        for category, names in subscriptions.items():
            supported = normalized[category.casefold()]
            unknown_events.extend(
                f"{category}.{name}" for name in names
                if name.casefold() not in supported
            )
        if unknown_events:
            raise ValueError(
                "Unsupported Streamer.bot event(s) from GetEvents: "
                + ", ".join(unknown_events)
            )

    @staticmethod
    def build_event_preset(preset: str, catalog: Any) -> dict[str, list[str]]:
        """Build a conservative event preset using only names in GetEvents."""
        if preset not in {"Chat Only", "Community", "Stream Awareness", "OBS Awareness"}:
            raise ValueError(f"Unknown event preset: {preset}")
        if not isinstance(catalog, dict) or not catalog:
            raise ValueError("Refresh capabilities first so presets can use your instance's GetEvents catalog.")
        # Presets are deliberately broad but still instance-driven: only event names
        # actually returned by GetEvents can enter the resulting subscription set.
        wanted = {
            "Chat Only": {"twitch": {"chatmessage", "streamonline", "streamoffline"}},
            "Community": {"twitch": {
                "chatmessage", "chatmessagedeleted", "follow", "cheer", "sub", "resub",
                "giftsub", "giftbomb", "raid", "whisper", "botwhisper", "firstword",
                "viewercountupdate", "presentviewers", "shoutoutcreated",
                "shoutoutreceived", "shoutoutsent", "moderation",
                "channelpointredeemed", "rewardredemption",
            }},
            "Stream Awareness": {"twitch": {
                "streamonline", "streamoffline", "streamupdate", "broadcastupdate",
                "viewercountupdate", "adbreakbegin", "adbreakend", "adstarted",
                "hypetrainstart", "hypetrainend", "hypetrainprogress",
                "rewardredemption", "pollbegin", "pollprogress", "pollend",
                "predictionbegin", "predictionprogress", "predictionlock",
                "predictionend", "goalbegin", "goalprogress", "goalend",
                "charitydonation", "charitycampaignstart", "charitycampaignprogress",
                "charitycampaignstop",
            }},
            "OBS Awareness": {},
        }[preset]
        # Integrations expose different event names, but many use a shared
        # vocabulary. Match these candidates across known non-OBS platform
        # categories, while still requiring an exact GetEvents catalog match.
        shared_platform_events = {
            "Community": {
                "chatmessage", "messagereceived", "message", "follow", "cheer",
                "sub", "resub", "subscription", "giftsub", "giftbomb", "raid",
                "donation", "tip", "member", "membership", "shoutout",
                "rewardredemption",
            },
            "Stream Awareness": {
                "streamonline", "streamoffline", "streamstarted", "streamended",
                "streamupdate", "broadcastupdate", "titlechanged", "categorychanged",
                "gamechanged", "adbreakbegin", "adbreakend", "adstarted",
            },
        }.get(preset, set())
        platform_categories = {
            "twitch", "youtube", "kick", "streamlabs", "streamelements",
            "patreon", "kofi", "tipee", "tipeeestream", "treatstream",
        }
        selected: dict[str, list[str]] = {}
        for category, entries in catalog.items():
            if not isinstance(category, str) or not isinstance(entries, list):
                continue
            category_key = re.sub(r"[^a-z0-9]+", "", category.casefold())
            include_all = preset == "OBS Awareness" and "obs" in category_key
            requested = set(wanted.get(category_key, set()))
            normalized_platform_categories = {re.sub(r"[^a-z0-9]+", "", item) for item in platform_categories}
            if category_key in normalized_platform_categories:
                requested.update(shared_platform_events)
            matches = []
            for entry in entries:
                name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
                if isinstance(name, str) and name.strip() and (include_all or name.strip().casefold() in requested):
                    matches.append(name.strip())
            if matches:
                selected[category] = list(dict.fromkeys(matches))
        if not selected:
            raise ValueError(f"No events for the {preset} preset were found in this instance's GetEvents catalog.")
        return selected

    @staticmethod
    def event_catalog_rows(catalog: Any) -> list[tuple[str, str]]:
        """Return safe (category, event name) pairs from a GetEvents catalog."""
        rows: list[tuple[str, str]] = []
        if not isinstance(catalog, dict):
            return rows
        for category, entries in catalog.items():
            if not isinstance(category, str) or not category.strip() or not isinstance(entries, list):
                continue
            for entry in entries:
                name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
                if isinstance(name, str) and name.strip():
                    rows.append((category.strip(), name.strip()))
        return list(dict.fromkeys(rows))

    @staticmethod
    def normalize_event(packet: dict[str, Any]) -> NormalizedEvent:
        """Normalize Streamer.bot's standard event envelope without discarding its raw data."""
        if not isinstance(packet, dict):
            raise TypeError("event packet must be an object")
        metadata = packet.get("event") or {}
        if isinstance(metadata, dict):
            source = str(metadata.get("source") or "").strip()
            event_type = str(metadata.get("type") or "").strip()
        elif isinstance(metadata, str):
            # Retain compatibility with older/non-standard event packets.
            source, event_type = "", metadata.strip()
        else:
            raise TypeError("event metadata must be an object or string")

        data = packet.get("data")
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise TypeError("event data must be an object")

        raw_timestamp = packet.get("timeStamp", packet.get("timestamp"))
        parsed_timestamp = None
        try:
            if isinstance(raw_timestamp, (int, float)) and not isinstance(raw_timestamp, bool):
                parsed_timestamp = datetime.fromtimestamp(raw_timestamp, tz=timezone.utc)
            elif isinstance(raw_timestamp, str) and raw_timestamp.strip():
                parsed_timestamp = datetime.fromisoformat(
                    raw_timestamp.strip().replace("Z", "+00:00")
                )
        except (OverflowError, OSError, TypeError, ValueError):
            # Keep the original timestamp even when its format is unfamiliar.
            parsed_timestamp = None

        return NormalizedEvent(
            timestamp=raw_timestamp,
            parsed_timestamp=parsed_timestamp,
            source=source,
            event_type=event_type,
            data=data,
            raw=packet,
        )

    @staticmethod

    @staticmethod
    def validate_hello_packet(packet: Any) -> tuple[dict[str, Any], dict[str, str]]:
        """Validate the initial WebSocket Hello packet before using instance/auth data."""
        if not isinstance(packet, dict) or packet.get("request") != "Hello":
            raise RuntimeError("Streamer.bot did not send the expected Hello handshake.")
        info = packet.get("info")
        if not isinstance(info, dict):
            raise RuntimeError("Streamer.bot Hello packet did not contain valid instance information.")
        clean_info: dict[str, Any] = {}
        for key in ("name", "version"):
            value = info.get(key)
            if value is not None:
                if not isinstance(value, str) or not value.strip() or len(value) > 200:
                    raise RuntimeError(f"Streamer.bot Hello packet contains an invalid {key} value.")
                clean_info[key] = value.strip()
        authentication = packet.get("authentication")
        if authentication is None:
            authentication = {}
        if not isinstance(authentication, dict):
            raise RuntimeError("Streamer.bot Hello packet contains invalid authentication metadata.")
        clean_auth: dict[str, str] = {}
        if authentication:
            for key in ("salt", "challenge"):
                value = authentication.get(key)
                if not isinstance(value, str) or not value or len(value) > 4096:
                    raise RuntimeError(f"Streamer.bot Hello authentication metadata is missing a valid {key}.")
                clean_auth[key] = value
        return clean_info, clean_auth

    @staticmethod
    def authentication_mode(authentication: dict[str, str], password: str) -> str:
        """Choose the documented optional-auth mode without assuming auth is globally enforced."""
        if not authentication:
            return "disabled"
        return "authenticated" if isinstance(password, str) and bool(password) else "privileged-only"
