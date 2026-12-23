"""Twitch EventSub WebSocket protocol and chat subscription boundary.

The module is transport-independent at its parsing boundary so fixtures can
exercise Twitch frames without a live socket or account authorization.
"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlsplit

import requests

from provider_contracts import NormalizedEvent

EVENTSUB_URL = "wss://eventsub.wss.twitch.tv/ws"
SUBSCRIPTIONS_URL = "https://api.twitch.tv/helix/eventsub/subscriptions"
CHAT_MESSAGE_TYPE = "channel.chat.message"
CHAT_MESSAGE_VERSION = "1"
_TIMEOUT = (5, 15)
_MAX_FRAME_BYTES = 256 * 1024
_MAX_KEEPALIVE_SECONDS = 600


class TwitchEventSubError(RuntimeError):
    """Sanitized EventSub protocol or subscription failure."""


class TwitchEventSubAuthenticationError(TwitchEventSubError):
    pass


class TwitchEventSubTransientError(TwitchEventSubError):
    pass


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TwitchEventSubError(f"EventSub {label} is invalid.")
    return value


def parse_eventsub_frame(raw: str | bytes) -> dict[str, Any]:
    if isinstance(raw, bytes):
        if len(raw) > _MAX_FRAME_BYTES:
            raise TwitchEventSubError("EventSub frame exceeds the size limit.")
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise TwitchEventSubError("EventSub frame is not valid UTF-8.") from None
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > _MAX_FRAME_BYTES:
        raise TwitchEventSubError("EventSub frame exceeds the size limit.")
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        raise TwitchEventSubError("EventSub frame is not valid JSON.") from None
    frame = _object(payload, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    message_type = metadata.get("message_type")
    if not isinstance(message_type, str) or len(message_type) > 64:
        raise TwitchEventSubError("EventSub message type is invalid.")
    if message_type in {"notification", "session_welcome", "session_reconnect", "revocation"}:
        message_id = metadata.get("message_id")
        if not isinstance(message_id, str) or not message_id or len(message_id) > 256:
            raise TwitchEventSubError("EventSub message identity is missing.")
    return frame


def build_chat_message_subscription(*, broadcaster_user_id: str, bot_user_id: str,
                                     session_id: str) -> dict[str, Any]:
    values = (broadcaster_user_id, bot_user_id, session_id)
    if any(not isinstance(value, str) or not value.strip() or len(value) > 256
           or any(ord(char) < 32 for char in value) for value in values):
        raise ValueError("Verified Twitch broadcaster, bot and session IDs are required.")
    return {
        "type": CHAT_MESSAGE_TYPE,
        "version": CHAT_MESSAGE_VERSION,
        "condition": {
            "broadcaster_user_id": broadcaster_user_id.strip(),
            "user_id": bot_user_id.strip(),
        },
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def normalize_chat_notification(frame: dict[str, Any], *,
                                broadcaster_user_id: str,
                                bot_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("message_type") != "notification" or metadata.get("subscription_type") != CHAT_MESSAGE_TYPE:
        raise TwitchEventSubError("EventSub notification is not a chat message.")
    delivery_id = metadata.get("message_id")
    if not isinstance(delivery_id, str) or not delivery_id.strip() or len(delivery_id) > 256:
        raise TwitchEventSubError("EventSub delivery identity is missing.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "chat event")
    if event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub chat notification is for a different broadcaster.")
    if event.get("chatter_user_id") is None or event.get("message") is None:
        raise TwitchEventSubError("EventSub chat event is incomplete.")
    message = _object(event["message"], "message")
    text = message.get("text")
    if not isinstance(text, str) or len(text) > 4096:
        raise TwitchEventSubError("EventSub chat text is invalid.")
    actor_id = event.get("chatter_user_id")
    login = event.get("chatter_user_login")
    display_name = event.get("chatter_user_name")
    if not isinstance(actor_id, str) or not actor_id or len(actor_id) > 256:
        raise TwitchEventSubError("EventSub chatter identity is invalid.")
    for value in (login, display_name):
        if value is not None and (not isinstance(value, str) or len(value) > 256):
            raise TwitchEventSubError("EventSub chatter profile is invalid.")
    timestamp = metadata.get("message_timestamp")
    if timestamp is not None and (not isinstance(timestamp, str) or len(timestamp) > 80):
        raise TwitchEventSubError("EventSub timestamp is invalid.")
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=CHAT_MESSAGE_TYPE,
        channel_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=timestamp, delivery_id=delivery_id,
        data={
            "message": text,
            "user": login or display_name or actor_id,
            "user_id": actor_id,
            "user_login": login,
            "user_name": display_name,
            "broadcaster_user_id": broadcaster_user_id,
            "bot_user_id": bot_user_id,
            "message_type": "chat",
        },
    )


class TwitchEventSubSubscriptionClient:
    """Create the initial chat subscription using the bot's user access token."""

    def __init__(self, client_id: str, token_provider, *, session=None):
        if not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 256:
            raise ValueError("A valid Twitch application client ID is required.")
        if not callable(getattr(token_provider, "get_valid_access_token", None)):
            raise ValueError("A Twitch user-token provider is required.")
        self.client_id = client_id.strip()
        self.token_provider = token_provider
        self.session = session or requests.Session()

    def subscribe_chat_messages(self, *, broadcaster_user_id: str, bot_user_id: str,
                                session_id: str) -> dict[str, str]:
        body = build_chat_message_subscription(
            broadcaster_user_id=broadcaster_user_id,
            bot_user_id=bot_user_id, session_id=session_id,
        )
        token = self.token_provider.get_valid_access_token()
        try:
            response = self.session.post(
                SUBSCRIPTIONS_URL, json=body,
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": self.client_id, "Content-Type": "application/json"},
                timeout=_TIMEOUT,
            )
        except requests.RequestException:
            raise TwitchEventSubTransientError("Twitch EventSub subscription request failed.") from None
        if response.status_code == 401:
            raise TwitchEventSubAuthenticationError("Twitch rejected the bot account authorization.")
        if response.status_code == 429 or response.status_code >= 500:
            raise TwitchEventSubTransientError("Twitch EventSub subscription service is temporarily unavailable.")
        if response.status_code != 202:
            raise TwitchEventSubError("Twitch rejected the chat subscription.")
        try:
            payload = response.json()
            records = payload["data"]
            record = records[0]
            subscription_id = record["id"]
            status = record["status"]
            kind = record["type"]
            transport = record["transport"]
            accepted_session = transport["session_id"]
        except (ValueError, TypeError, KeyError, IndexError):
            raise TwitchEventSubError("Twitch returned an invalid subscription response.") from None
        if (not isinstance(subscription_id, str) or not subscription_id
                or status != "enabled" or kind != CHAT_MESSAGE_TYPE
                or accepted_session != session_id):
            raise TwitchEventSubError("Twitch did not enable the requested chat subscription.")
        return {"subscription_id": subscription_id, "status": status, "session_id": accepted_session}
