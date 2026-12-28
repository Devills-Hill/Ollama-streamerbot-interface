"""UI-independent Streamer.bot event catalog and handshake protocol helpers."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# GetEvents examples have historically varied in category casing. Subscribe uses
# the canonical event-source names (e.g. Twitch, YouTube), not lowercase keys.
_EVENT_CATEGORY_CANONICAL = {
    "application": "Application",
    "command": "Command",
    "crowdcontrol": "CrowdControl",
    "custom": "Custom",
    "donordrive": "DonorDrive",
    "elgato": "Elgato",
    "filetail": "FileTail",
    "filewatcher": "FileWatcher",
    "fourthwall": "Fourthwall",
    "general": "General",
    "group": "Group",
    "hyperate": "HypeRate",
    "inputs": "Inputs",
    "kick": "Kick",
    "kofi": "Kofi",
    "meldstudio": "MeldStudio",
    "midi": "Midi",
    "misc": "Misc",
    "obs": "OBS",
    "obsbot": "Obsbot",
    "pallygg": "Pallygg",
    "patreon": "Patreon",
    "pulsoid": "Pulsoid",
    "quote": "Quote",
    "raw": "Raw",
    "shopify": "Shopify",
    "speechToText".casefold(): "SpeechToText",
    "streamDeck".casefold(): "StreamDeck",
    "streamElements".casefold(): "StreamElements",
    "streamLoots".casefold(): "StreamLoots",
    "streamerbot": "StreamerBot",
    "streamerbotRemote".casefold(): "StreamerBotRemote",
    "streamlabs": "Streamlabs",
    "streamlabsDesktop".casefold(): "StreamlabsDesktop",
    "system": "System",
    "tipeeeStream".casefold(): "TipeeeStream",
    "treatStream".casefold(): "TreatStream",
    "throne": "Throne",
    "tits": "Tits",
    "twitch": "Twitch",
    "voiceMod".casefold(): "VoiceMod",
    "vtubeStudio".casefold(): "VTubeStudio",
    "websocketClient".casefold(): "WebsocketClient",
    "websocketCustomServer".casefold(): "WebsocketCustomServer",
    "youtube": "YouTube",
}


def _validate_bounded_json(value: Any) -> None:
    """Reject discovery payloads whose otherwise-unvalidated fields are unbounded."""
    pending = [(value, 0)]
    visited = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if visited > 100000 or depth > 8:
            raise ValueError("Streamer.bot discovery response exceeds the supported structure limits.")
        if isinstance(current, dict):
            if len(current) > 256:
                raise ValueError("Streamer.bot discovery response contains an oversized object.")
            for key, child in current.items():
                if not isinstance(key, str) or len(key) > 256:
                    raise ValueError("Streamer.bot discovery response contains an invalid object key.")
                pending.append((child, depth + 1))
        elif isinstance(current, list):
            if len(current) > 20000:
                raise ValueError("Streamer.bot discovery response contains an oversized list.")
            pending.extend((child, depth + 1) for child in current)
        elif isinstance(current, str):
            if len(current) > 4096:
                raise ValueError("Streamer.bot discovery response contains an oversized text value.")
        elif isinstance(current, int) and not isinstance(current, bool):
            if current.bit_length() > 1024:
                raise ValueError("Streamer.bot discovery response contains an oversized integer.")
        elif isinstance(current, float):
            if not math.isfinite(current):
                raise ValueError("Streamer.bot discovery response contains a non-finite number.")
        elif current is not None and not isinstance(current, bool):
            raise ValueError("Streamer.bot discovery response contains an unsupported value.")


NORMALIZED_EVENT_CONTRACT_VERSION = 2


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
    def canonical_event_category(category: str) -> str:
        value = str(category or "").strip()
        if not value:
            return ""
        return _EVENT_CATEGORY_CANONICAL.get(value.casefold(), value[:1].upper() + value[1:])

    @staticmethod
    def parse_subscriptions(raw: str) -> dict[str, list[str]]:
        if not isinstance(raw, str) or len(raw.encode("utf-8", errors="replace")) > 256 * 1024:
            raise ValueError("Event subscriptions must be text no larger than 256 KiB.")
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"Event subscriptions must be valid JSON: {exc}") from exc
        if not isinstance(value, dict) or not 1 <= len(value) <= 100:
            raise ValueError("Event subscriptions must be a JSON object with at most 100 categories.")
        cleaned: dict[str, list[str]] = {}
        total_names = 0
        for category, names in value.items():
            if not isinstance(category, str) or not category.strip() or len(category) > 100:
                raise ValueError("Every event category must have a non-empty name.")
            if (not isinstance(names, list) or len(names) > 1000
                    or any(not isinstance(name, str) or not name.strip() or len(name) > 160 for name in names)):
                raise ValueError(f"Events for category {category!r} must be a bounded list of non-empty event names.")
            total_names += len(names)
            if total_names > 5000:
                raise ValueError("Event subscriptions may contain at most 5000 event names.")
            category_name = StreamerBotProtocol.canonical_event_category(category)
            canonical = next(
                (existing for existing in cleaned if existing.casefold() == category_name.casefold()),
                category_name,
            )
            target = cleaned.setdefault(canonical, [])
            seen = {name.casefold() for name in target}
            for name in names:
                normalized = name.strip()
                if normalized.casefold() not in seen:
                    target.append(normalized)
                    seen.add(normalized.casefold())
        cleaned = {category: names for category, names in cleaned.items() if names}
        if not cleaned:
            raise ValueError("Choose at least one Streamer.bot event subscription.")
        return cleaned

    @staticmethod
    def subscription_events(subscriptions: Any, category: str) -> list[str]:
        """Return the merged event list for a category regardless of API casing."""
        if not isinstance(subscriptions, dict) or not isinstance(category, str):
            return []
        return [
            name
            for key, names in subscriptions.items()
            if isinstance(key, str) and key.casefold() == category.casefold()
            and isinstance(names, list)
            for name in names if isinstance(name, str)
        ]

    @staticmethod
    def validate_subscription_response(
        response: Any, requested: dict[str, list[str]]
    ) -> dict[str, Any]:
        """Validate the documented Subscribe acknowledgement against the request."""
        if not isinstance(response, dict) or response.get("status") != "ok":
            raise ValueError("Streamer.bot Subscribe response was unsuccessful.")
        acknowledged = response.get("events")
        if not isinstance(acknowledged, dict) or not acknowledged:
            raise ValueError("Streamer.bot Subscribe response did not contain its acknowledged events.")
        def normalize(value: Any) -> dict[str, set[str]]:
            if not isinstance(value, dict) or not value:
                raise ValueError("Streamer.bot Subscribe events must be a non-empty object.")
            result: dict[str, set[str]] = {}
            for category, names in value.items():
                if not isinstance(category, str) or not category.strip() or len(category) > 100:
                    raise ValueError("Streamer.bot Subscribe response contains an invalid category.")
                if (not isinstance(names, list) or not names or len(names) > 1000
                        or any(not isinstance(name, str) or not name.strip() or len(name) > 160
                               for name in names)):
                    raise ValueError("Streamer.bot Subscribe response contains an invalid event list.")
                key = category.strip().casefold()
                if key in result:
                    raise ValueError("Streamer.bot Subscribe response contains duplicate categories.")
                result[key] = {name.strip().casefold() for name in names}
            return result
        if normalize(acknowledged) != normalize(requested):
            raise ValueError("Streamer.bot Subscribe acknowledgement does not match requested events.")
        return response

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
        total_catalog_entries = 0
        for category, entries in catalog.items():
            if not isinstance(category, str) or not isinstance(entries, list):
                continue
            total_catalog_entries += len(entries)
            if total_catalog_entries > 20000:
                raise ValueError("Streamer.bot event catalog exceeds the supported entry limit.")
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
            include_all = preset == "OBS Awareness" and category_key in {"obs", "obsstudio"}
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
        total_entries = 0
        for category, entries in catalog.items():
            if not isinstance(category, str) or not category.strip() or not isinstance(entries, list):
                continue
            for entry in entries:
                total_entries += 1
                if total_entries > 20000:
                    return rows
                name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
                if isinstance(name, str) and name.strip():
                    rows.append((category.strip(), name.strip()))
        return list(dict.fromkeys(rows))

    @staticmethod
    def normalize_event(packet: dict[str, Any]) -> NormalizedEvent:
        """Normalize Streamer.bot's standard event envelope without discarding its raw data."""
        if not isinstance(packet, dict):
            raise TypeError("event packet must be an object")
        metadata = packet.get("event")
        if not isinstance(metadata, dict):
            raise TypeError("event metadata must be an object")
        if "source" not in metadata or "type" not in metadata:
            raise ValueError("event metadata must contain source and type fields")
        source_value = metadata["source"]
        type_value = metadata["type"]
        if not isinstance(source_value, str) or not isinstance(type_value, str):
            raise TypeError("event source and type fields must be strings")
        source = source_value.strip()
        event_type = type_value.strip()
        if not source or not event_type or len(source) > 160 or len(event_type) > 160:
            raise ValueError("event metadata must contain non-empty source and type fields no longer than 160 characters")

        # The documentation marks data as an object but does not label it
        # required; absence is therefore an empty object, while explicit null
        # or any other non-object value is malformed.
        data = packet.get("data", {})
        if not isinstance(data, dict):
            raise TypeError("event data must be an object")

        if "timeStamp" not in packet:
            raise ValueError("event packet must contain the required timeStamp field")
        raw_timestamp = packet["timeStamp"]
        if not isinstance(raw_timestamp, str) or not raw_timestamp.strip() or len(raw_timestamp) > 128:
            raise TypeError("event timeStamp must be a non-empty ISO 8601 date-time string")
        try:
            parsed_timestamp = datetime.fromisoformat(
                raw_timestamp.strip().replace("Z", "+00:00")
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("event timeStamp must be a valid ISO 8601 date-time string") from exc

        return NormalizedEvent(
            timestamp=raw_timestamp,
            parsed_timestamp=parsed_timestamp,
            source=source,
            event_type=event_type,
            data=data,
            raw=packet,
        )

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

    @staticmethod
    def validate_discovery_response(request_name: str, response: dict[str, Any]) -> dict[str, Any]:
        """Validate known discovery response shapes before caching or exposing them to the UI."""
        if not isinstance(response, dict) or response.get("status") != "ok":
            raise ValueError(f"Streamer.bot {request_name} returned an unsuccessful response.")
        _validate_bounded_json(response)
        array_fields = {
            "GetActions": "actions",
            "GetCommands": "commands",
            "GetCodeTriggers": "triggers",
        }
        if request_name == "GetInfo":
            info = response.get("info")
            if not isinstance(info, dict):
                raise ValueError("Streamer.bot GetInfo response did not contain valid instance metadata.")
            for key in ("name", "version"):
                value = info.get(key)
                if value is not None and (not isinstance(value, str) or len(value) > 200):
                    raise ValueError(f"Streamer.bot GetInfo response contains an invalid {key} field.")
        elif request_name == "GetEvents":
            events = response.get("events")
            if not isinstance(events, dict) or len(events) > 100:
                raise ValueError("Streamer.bot GetEvents response contains an invalid event catalog.")
            total_events = 0
            for category, entries in events.items():
                if not isinstance(category, str) or not category.strip() or len(category) > 100:
                    raise ValueError("Streamer.bot GetEvents response contains an invalid category.")
                if not isinstance(entries, list) or len(entries) > 5000:
                    raise ValueError("Streamer.bot GetEvents response contains an invalid event list.")
                total_events += len(entries)
                if total_events > 20000:
                    raise ValueError("Streamer.bot GetEvents response exceeds the total event limit.")
                for entry in entries:
                    if isinstance(entry, str):
                        if not entry.strip() or len(entry) > 160:
                            raise ValueError("Streamer.bot GetEvents response contains an invalid event name.")
                    elif isinstance(entry, dict):
                        name = entry.get("name")
                        if not isinstance(name, str) or not name.strip() or len(name) > 160:
                            raise ValueError("Streamer.bot GetEvents response contains an invalid event descriptor.")
                    else:
                        raise ValueError("Streamer.bot GetEvents response contains an invalid event descriptor.")
        elif request_name in array_fields:
            field = array_fields[request_name]
            entries = response.get(field)
            if not isinstance(entries, list) or len(entries) > 10000:
                raise ValueError(f"Streamer.bot {request_name} response contains an invalid {field} list.")
            if any(not isinstance(item, dict) for item in entries):
                raise ValueError(f"Streamer.bot {request_name} response contains an invalid {field} entry.")
            seen_command_ids: set[str] = set()
            for item in entries:
                for key in ("name", "id", "eventName"):
                    value = item.get(key)
                    if value is not None and (not isinstance(value, str) or len(value) > 256):
                        raise ValueError(f"Streamer.bot {request_name} response contains an invalid {key} field.")
                if request_name == "GetCommands":
                    name, provider_id = item.get("name"), item.get("id")
                    if not isinstance(name, str) or not name.strip() or len(name) > 140:
                        raise ValueError("Streamer.bot GetCommands entry requires a valid command name.")
                    if provider_id is not None and (
                        not isinstance(provider_id, str) or not provider_id.strip() or len(provider_id) > 160
                        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:_-"
                               for character in provider_id.strip())
                    ):
                        raise ValueError("Streamer.bot GetCommands entry contains an invalid provider ID.")
                    if isinstance(provider_id, str) and provider_id.strip():
                        folded_id = provider_id.strip().casefold()
                        if folded_id in seen_command_ids:
                            raise ValueError("Streamer.bot GetCommands contains duplicate provider IDs.")
                        seen_command_ids.add(folded_id)
                if request_name == "GetCodeTriggers" and (
                    not isinstance(item.get("eventName"), str) or not item["eventName"].strip()
                ):
                    raise ValueError("Streamer.bot code-trigger entry is missing its eventName identifier.")
        elif request_name == "GetBroadcaster":
            connected = response.get("connected", [])
            platforms = response.get("platforms", {})
            if (not isinstance(connected, list) or len(connected) > 32
                    or any(not isinstance(item, str) or not item.strip() or len(item) > 40
                           for item in connected)):
                raise ValueError("Streamer.bot GetBroadcaster response contains an invalid connected-platform list.")
            if not isinstance(platforms, dict) or len(platforms) > 32:
                raise ValueError("Streamer.bot GetBroadcaster response contains an invalid platforms object.")
            connected_names = {item.casefold() for item in connected}
            for platform, account in platforms.items():
                if (not isinstance(platform, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", platform)
                        or not isinstance(account, dict)):
                    raise ValueError("Streamer.bot GetBroadcaster response contains an invalid platform account.")
                if connected and platform.casefold() not in connected_names:
                    raise ValueError("Streamer.bot GetBroadcaster platforms do not match its connected list.")
                for key, value in account.items():
                    if not isinstance(key, str) or len(key) > 80:
                        raise ValueError("Streamer.bot GetBroadcaster response contains an invalid account field.")
                    if value is not None and not isinstance(value, (str, int, float, bool)):
                        raise ValueError("Streamer.bot GetBroadcaster response contains an invalid account value.")
                    if isinstance(value, float) and not math.isfinite(value):
                        raise ValueError("Streamer.bot GetBroadcaster response contains a non-finite account value.")
                    if isinstance(value, str) and len(value) > 500:
                        raise ValueError("Streamer.bot GetBroadcaster response contains an oversized account value.")
        else:
            raise ValueError(f"No discovery response validator is defined for {request_name}.")
        return response
