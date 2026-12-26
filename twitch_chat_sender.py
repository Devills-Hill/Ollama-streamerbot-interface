"""Native Twitch Helix chat delivery using the authorized bot user token."""
from __future__ import annotations

from typing import Any

import requests

from provider_contracts import DeliveryResult, OutboundMessage
from twitch_user_oauth import TwitchUserOAuthError, TwitchUserOAuthTransientError
from twitch_http import read_bounded_json

SEND_CHAT_URL = "https://api.twitch.tv/helix/chat/messages"
_TIMEOUT = (5, 15)
_MAX_RESPONSE_BYTES = 64 * 1024
_MAX_MESSAGE_LENGTH = 500


class TwitchChatSendError(RuntimeError):
    """Sanitized native chat delivery failure."""


class TwitchChatSender:
    """Transport-only Helix sender; runtime policy gates remain authoritative."""

    def __init__(self, client_id: str, token_provider: Any, broadcaster_user_id: str, *, session=None):
        values = (client_id, broadcaster_user_id)
        if any(not isinstance(value, str) or not value.strip() or len(value) > 256 for value in values):
            raise ValueError("A valid Twitch client ID and broadcaster ID are required.")
        if not callable(getattr(token_provider, "get_valid_access_token", None)):
            raise ValueError("A Twitch user-token provider is required.")
        self.client_id = client_id.strip()
        self.token_provider = token_provider
        self.broadcaster_user_id = broadcaster_user_id.strip()
        self.session = session or requests.Session()

    def send_chat(self, message: OutboundMessage) -> DeliveryResult:
        if not isinstance(message, OutboundMessage):
            raise TypeError("message must be an OutboundMessage.")
        if message.platform.casefold() != "twitch":
            return DeliveryResult("twitch", message.platform, "permanent_failure",
                                  detail="Native Twitch sender only supports Twitch chat.")
        if len(message.message) > _MAX_MESSAGE_LENGTH:
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="Twitch chat message exceeds the platform limit.")
        try:
            status = self.token_provider.store.status()
            if not isinstance(status, dict):
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch bot authorization metadata is unavailable.")
            bot_user_id = status.get("user_id")
            scopes = status.get("scopes")
            if (status.get("connected") is not True
                    or not isinstance(bot_user_id, str)
                    or not bot_user_id.strip()
                    or len(bot_user_id) > 256):
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="The Twitch bot account is not connected.")
            # Do not let malformed metadata (for example a string containing
            # the scope name) satisfy the permission check.
            if (not isinstance(scopes, (list, tuple))
                    or any(not isinstance(scope, str) for scope in scopes)
                    or "user:write:chat" not in scopes):
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="The Twitch bot account lacks chat-send permission.")
            token = self.token_provider.get_valid_access_token()
            if not isinstance(token, str) or not token.strip():
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch bot authorization returned an unusable access token.")
        except TwitchUserOAuthTransientError:
            # No chat request has been sent yet, so retrying token acquisition is safe.
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch bot authorization is temporarily unavailable.")
        except TwitchUserOAuthError:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch bot authorization is unavailable.")
        except (OSError, ValueError):
            # Local token-store read/validation failures happen before HTTP;
            # surface a safe terminal result instead of leaking storage errors.
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch bot authorization storage is unavailable or invalid.")
        except Exception:
            # Unexpected provider/store failures are also contained at this
            # pre-send boundary. No chat request has been attempted, and
            # internal exception details must never escape into delivery logs.
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch bot authorization could not be validated.")
        try:
            response = self.session.post(
                SEND_CHAT_URL,
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                json={
                    "broadcaster_id": self.broadcaster_user_id,
                    "sender_id": bot_user_id,
                    "message": message.message,
                    **({"reply_parent_message_id": message.reply_parent_message_id}
                       if message.reply_parent_message_id is not None else {}),
                },
                timeout=_TIMEOUT,
                stream=True,
            )
        except requests.Timeout:
            # The request may have reached Twitch; automatic retry could duplicate a public message.
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch chat send timed out; delivery outcome is unknown.")
        except requests.RequestException:
            # Once the HTTP send has been attempted, a connection-level failure
            # cannot prove that Twitch did not accept the message. Treat every
            # transport exception as ambiguous; retrying could publish a duplicate.
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch chat transport failed after send began; delivery outcome is unknown.")
        except Exception:
            # Custom sessions/adapters may raise outside requests' exception
            # hierarchy. The POST may already have reached Twitch, so contain
            # the error as ambiguous rather than inviting a duplicate retry.
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch chat transport failed after send began; delivery outcome is unknown.")

        try:
            status_code = response.status_code
            if status_code == 401:
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch rejected the bot authorization.")
            if status_code == 403 or status_code in (400, 422):
                return DeliveryResult("twitch", "twitch", "rejected",
                                      detail="Twitch rejected the chat message.")
            if status_code == 429:
                # An explicit rate-limit response rejects this request; retrying
                # later cannot duplicate a message accepted by this response.
                return DeliveryResult("twitch", "twitch", "retryable_failure",
                                      detail="Twitch chat rate limit was reached.")
            if status_code >= 500:
                # A server error does not prove that the send was not committed.
                # Keep the result ambiguous to prevent automatic duplicate posts.
                return DeliveryResult("twitch", "twitch", "unknown",
                                      detail="Twitch chat service failed after the send began; delivery outcome is unknown.")
            if status_code != 200:
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch chat send request was rejected.")
            try:
                payload: Any = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                return DeliveryResult("twitch", "twitch", "unknown",
                                      detail="Twitch returned an invalid or oversized delivery acknowledgement.")
        except requests.RequestException:
            # The send may have succeeded; never retry an ambiguous acknowledgement automatically.
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch chat acknowledgement was interrupted; delivery outcome is unknown.")
        except Exception:
            # Custom response objects and adapters can fail outside requests'
            # exception hierarchy while exposing status/body data. The POST
            # already began, so the acknowledgement is ambiguous and unsafe
            # to retry. Keep this boundary sanitized like transport failures.
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch chat acknowledgement could not be read; delivery outcome is unknown.")
        finally:
            # Response cleanup is best-effort. A close failure after Twitch has
            # acknowledged a send must not replace the delivery result and make
            # the caller treat a confirmed public message as an exception.
            try:
                response.close()
            except Exception:
                pass
        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Twitch returned an invalid delivery acknowledgement.")
        result = records[0]
        if result.get("is_sent") is True:
            delivery_id = result.get("message_id")
            if not isinstance(delivery_id, str) or not delivery_id or len(delivery_id) > 256:
                delivery_id = None
            return DeliveryResult("twitch", "twitch", "sent", delivery_id=delivery_id)
        if result.get("is_sent") is False:
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="Twitch did not send the chat message.")
        return DeliveryResult("twitch", "twitch", "unknown",
                              detail="Twitch delivery acknowledgement did not confirm the outcome.")
