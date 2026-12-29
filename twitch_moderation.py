"""Narrow Twitch moderation transport for explicit, authorized timeouts."""
from __future__ import annotations

from urllib.parse import urlencode
import json
import requests
from provider_contracts import DeliveryResult
from twitch_credentials import read_twitch_credentials
from twitch_user_oauth import TwitchUserOAuthTransientError

BANS_URL = "https://api.twitch.tv/helix/moderation/bans"
MODERATION_SCOPE = "moderator:manage:banned_users"
_TIMEOUT = (5, 15)
_MAX_ACKNOWLEDGEMENT_BYTES = 16 * 1024

_ACKNOWLEDGEMENT_CHUNK_BYTES = 4096


def _valid_twitch_user_id(value: object) -> bool:
    return (isinstance(value, str) and value.isascii() and value.isdecimal()
            and 1 <= len(value) <= 32 and any(ch != "0" for ch in value))


def _authorized_moderator_id(oauth_client) -> str | None:
    """Return the dedicated moderator identity only for a valid scoped grant."""
    try:
        status = oauth_client.store.status()
    except Exception:
        # Credential-store/plugin failures must never escape into an action invocation.
        return None
    if not isinstance(status, dict):
        return None
    scopes = status.get("scopes")
    moderator_id = status.get("user_id")
    if (status.get("connected") is not True or not isinstance(scopes, list)
            or MODERATION_SCOPE not in scopes or not _valid_twitch_user_id(moderator_id)):
        return None
    return moderator_id

def _authorized_moderator_id_for_scope(oauth_client, required_scope: str | tuple[str, ...]) -> str | None:
    """Return the connected moderator identity for one of the requested grants."""
    try:
        status = oauth_client.store.status()
    except Exception:
        return None
    if not isinstance(status, dict):
        return None
    scopes = status.get("scopes")
    moderator_id = status.get("user_id")
    required = (required_scope,) if isinstance(required_scope, str) else required_scope
    if (status.get("connected") is not True or not isinstance(scopes, list)
            or not any(scope in scopes for scope in required)
            or not _valid_twitch_user_id(moderator_id)):
        return None
    return moderator_id


class _ModerationTokenTransientError(RuntimeError):
    """The moderator OAuth grant is temporarily unavailable before HTTP dispatch."""


def _moderation_access_token(oauth_client) -> str | None:
    """Acquire a usable token before issuing any moderation side effect."""
    try:
        token = oauth_client.get_valid_access_token()
    except TwitchUserOAuthTransientError:
        raise _ModerationTokenTransientError from None
    except Exception:
        return None
    return token if isinstance(token, str) and token.strip() else None


def _close_response(response) -> None:
    """Best-effort cleanup must not mask a classified moderation outcome."""
    try:
        response.close()
    except Exception:
        pass


def _read_bounded_acknowledgement(response) -> bytes:
    """Consume no more than the acknowledgement limit plus one byte."""
    body = bytearray()
    for chunk in response.iter_content(chunk_size=_ACKNOWLEDGEMENT_CHUNK_BYTES):
        if not chunk:
            continue
        if not isinstance(chunk, (bytes, bytearray)):
            raise ValueError("invalid acknowledgement stream")
        remaining = _MAX_ACKNOWLEDGEMENT_BYTES + 1 - len(body)
        body.extend(chunk[:remaining])
        if len(body) > _MAX_ACKNOWLEDGEMENT_BYTES:
            raise ValueError("oversized acknowledgement")
    return bytes(body)


def _verified_acknowledgement(response, broadcaster_id: str, moderator_id: str, user_id: str) -> bool:
    payload = json.loads(_read_bounded_acknowledgement(response))
    records = payload.get("data") if isinstance(payload, dict) else None
    return (isinstance(records, list) and len(records) == 1
            and isinstance(records[0], dict)
            and records[0].get("broadcaster_id") == broadcaster_id
            and records[0].get("moderator_id") == moderator_id
            and records[0].get("user_id") == user_id)



class TwitchModerationClient:
    def __init__(self, data_dir, broadcaster_user_id: str, oauth_client, *, session=None):
        if not _valid_twitch_user_id(broadcaster_user_id):
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if not callable(getattr(oauth_client, "get_valid_access_token", None)):
            raise ValueError("A dedicated moderation OAuth client is required.")
        self.data_dir = data_dir
        self.broadcaster_user_id = broadcaster_user_id
        self.oauth = oauth_client
        self.session = session or requests.Session()

    def timeout_user(self, user_id: str, duration_seconds: int, reason: str = "") -> DeliveryResult:
        if not _valid_twitch_user_id(user_id):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A numeric Twitch target user ID is required.")
        if (isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int)
                or not 1 <= duration_seconds <= 1_209_600):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Timeout duration is outside the supported range.")
        if (not isinstance(reason, str) or len(reason) > 500
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in reason)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Timeout reason is invalid.")
        moderator_id = _authorized_moderator_id(self.oauth)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.post(
                BANS_URL + "?" + urlencode({"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id}),
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"],
                         "Content-Type": "application/json"},
                json={"data": {"user_id": user_id.strip(), "duration": duration_seconds, "reason": reason}},
                timeout=_TIMEOUT,
                stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Timeout result is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation request outcome is unknown.")

        try:
            if response.status_code == 200:
                try:
                    if not _verified_acknowledgement(response, self.broadcaster_user_id, moderator_id, user_id.strip()):
                        raise ValueError("ack")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation acknowledgement could not be verified.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation acknowledgement stream was interrupted.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Timeout confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator authorization or channel permissions.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the moderation target or request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch moderation rate limit was reached.")
            if response.status_code == 409:
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch reported a moderation conflict.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Twitch moderation outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the moderation request.")
        finally:
            _close_response(response)


    def create_shoutout(self, target_user_id: str) -> DeliveryResult:
        """Send a Twitch shoutout using the dedicated moderator grant."""
        scope = "moderator:manage:shoutouts"
        if not _valid_twitch_user_id(target_user_id):
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="A numeric Twitch shoutout target ID is required.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Moderator shoutout permission is not granted.")
        if target_user_id == self.broadcaster_user_id:
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="A channel cannot shout itself out.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Dedicated moderator access token is unavailable.")
            response = self.session.post(
                "https://api.twitch.tv/helix/chat/shoutouts",
                params={"from_broadcaster_id": self.broadcaster_user_id,
                        "to_broadcaster_id": target_user_id,
                        "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Shoutout outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Shoutout request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Shoutout returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Shoutout acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Shoutout acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Shoutout confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch rejected moderator shoutout authorization.")
            if response.status_code in (400, 404, 422):
                return DeliveryResult("twitch", "twitch", "rejected",
                                      detail="Twitch rejected the shoutout target or request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure",
                                      detail="Twitch shoutout cooldown or rate limit is active.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown",
                                      detail="Shoutout outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch rejected the shoutout request.")
        finally:
            _close_response(response)




    def create_raid(self, target_user_id: str) -> DeliveryResult:
        """Queue a raid using the broadcaster's own channel:manage:raids grant."""
        if not _valid_twitch_user_id(target_user_id):
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="A numeric Twitch raid target ID is required.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if (not isinstance(status, dict) or status.get("connected") is not True
                or status.get("user_id") != self.broadcaster_user_id
                or not isinstance(scopes, list) or "channel:manage:raids" not in scopes):
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="The active broadcaster OAuth grant with channel:manage:raids is required.")
        if target_user_id == self.broadcaster_user_id:
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="A channel cannot raid itself.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Broadcaster access token is unavailable.")
            response = self.session.post(
                "https://api.twitch.tv/helix/raids",
                params={"from_broadcaster_id": self.broadcaster_user_id,
                        "to_broadcaster_id": target_user_id},
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Raid request outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown",
                                  detail="Raid request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 200:
                try:
                    payload = json.loads(_read_bounded_acknowledgement(response))
                    records = payload.get("data") if isinstance(payload, dict) else None
                    if (not isinstance(records, list) or len(records) != 1
                            or not isinstance(records[0], dict)
                            or not isinstance(records[0].get("created_at"), str)
                            or not records[0]["created_at"].strip()
                            or len(records[0]["created_at"]) > 64
                            or not isinstance(records[0].get("is_mature"), bool)):
                        raise ValueError("malformed raid acknowledgement")
                except (ValueError, TypeError, RecursionError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Raid acceptance could not be verified; automatic retry is unsafe.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Raid acknowledgement was interrupted; automatic retry is unsafe.")
                return DeliveryResult("twitch", "twitch", "sent",
                                      detail="Twitch accepted the raid request; the broadcaster must confirm it in Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch rejected broadcaster raid authorization.")
            if response.status_code in (400, 404, 409, 422):
                return DeliveryResult("twitch", "twitch", "rejected",
                                      detail="Twitch rejected the raid target or current raid state.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure",
                                      detail="Twitch raid rate limit is active.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown",
                                      detail="Raid request outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch rejected the raid request.")
        finally:
            _close_response(response)


    def cancel_raid(self) -> DeliveryResult:
        """Cancel the active broadcaster's pending outgoing raid request."""
        try: status = self.oauth.store.status()
        except Exception: status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(status, dict) or status.get("connected") is not True or status.get("user_id") != self.broadcaster_user_id or not isinstance(scopes, list) or "channel:manage:raids" not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="The active broadcaster OAuth grant with channel:manage:raids is required.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None: return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None: return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Broadcaster access token is unavailable.")
            response = self.session.delete("https://api.twitch.tv/helix/raids", params={"broadcaster_id": self.broadcaster_user_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]}, timeout=_TIMEOUT, stream=True)
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout: return DeliveryResult("twitch", "twitch", "unknown", detail="Raid cancellation outcome is unknown; check Twitch before retrying.")
        except requests.RequestException: return DeliveryResult("twitch", "twitch", "unknown", detail="Raid cancellation outcome is unknown; check Twitch before retrying.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Raid cancellation returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Raid cancellation response could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Raid cancellation response was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Pending Twitch raid request cancelled.")
            if response.status_code in (401, 403): return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected broadcaster raid cancellation authorization.")
            if response.status_code == 404: return DeliveryResult("twitch", "twitch", "rejected", detail="No cancellable pending raid was found; check whether the raid has already started.")
            if response.status_code == 429: return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch raid cancellation rate limit is active.")
            if response.status_code in (408, 425) or response.status_code >= 500: return DeliveryResult("twitch", "twitch", "unknown", detail="Raid cancellation outcome is unknown; check Twitch before retrying.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the raid cancellation request.")
        finally: _close_response(response)


    def send_announcement(self, message: str, color: str = "primary") -> DeliveryResult:
        """Publish a moderator announcement to the active Twitch channel."""
        scope = "moderator:manage:announcements"
        if not isinstance(message, str) or not message.strip() or len(message) > 500:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Announcement text must contain 1–500 characters.")
        if color not in {"primary", "blue", "green", "orange", "purple"}:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Announcement color is invalid.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator announcement permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.post(
                "https://api.twitch.tv/helix/chat/announcements",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json={"message": message.strip(), "color": color}, timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Announcement outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Announcement request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Announcement returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Announcement acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Announcement acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Announcement confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator announcement authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the announcement request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch announcement rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Announcement outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the announcement request.")
        finally:
            _close_response(response)

    def delete_chat_message(self, message_id: str) -> DeliveryResult:
        """Delete one explicitly identified chat message using moderator OAuth."""
        scope = "moderator:manage:chat_messages"
        if not _valid_twitch_user_id(message_id):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A numeric Twitch chat message ID is required.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator chat-message management permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.delete(
                "https://api.twitch.tv/helix/moderation/chat",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id, "message_id": message_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat deletion outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat deletion request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Chat deletion returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Chat deletion acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Chat deletion acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Chat message deletion confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator chat-deletion authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the chat message ID or request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch chat moderation rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Chat deletion outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the chat deletion request.")
        finally:
            _close_response(response)

    def clear_chat(self) -> DeliveryResult:
        """Clear all visible channel chat messages with explicit moderator authorization."""
        scope = "moderator:manage:chat_messages"
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator chat-message management permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.delete(
                "https://api.twitch.tv/helix/moderation/chat",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat clear outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat clear request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Chat clear returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Chat clear acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Chat clear acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Twitch confirmed that chat was cleared.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator chat-clear authorization.")
            if response.status_code in (400, 404, 422):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the chat-clear request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rate-limited chat clearing; check channel state before running again.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Chat clear outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the chat-clear request.")
        finally:
            _close_response(response)

    def get_pinned_chat_message(self) -> dict | DeliveryResult:
        """Read the current channel pin; an empty data array is a successful no-pin result."""
        required_scopes = ("moderator:read:chat_messages", "moderator:manage:chat_messages")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, required_scopes)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator identity or pinned-message read permission is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.get(
                "https://api.twitch.tv/helix/chat/pins",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Pinned-message read timed out.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Pinned-message read failed due to a transport error.")
        try:
            if response.status_code != 200:
                if response.status_code in (401, 403):
                    return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected pinned-message read authorization.")
                if response.status_code in (408, 425, 429) or response.status_code >= 500:
                    return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch could not complete the pinned-message read.")
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the pinned-message read.")
            try:
                payload = json.loads(_read_bounded_acknowledgement(response))
            except requests.RequestException:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Pinned-message response stream was interrupted; retry the read.")
            except (ValueError, TypeError, RecursionError):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned an invalid pinned-message response.")
            records = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(records, list) or len(records) > 1:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned an invalid pinned-message collection.")
            if not records:
                return {"found": False, "broadcaster_id": self.broadcaster_user_id}
            item = records[0]
            if (not isinstance(item, dict) or item.get("broadcaster_id") != self.broadcaster_user_id
                    or not isinstance(item.get("message_id"), str) or not 1 <= len(item["message_id"]) <= 256
                    or not item["message_id"].isascii()
                    or any(ord(ch) < 33 or ord(ch) == 127 for ch in item["message_id"])):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message identity.")
            message = item.get("message")
            if message is not None and (not isinstance(message, dict)
                    or not isinstance(message.get("text"), str) or len(message["text"]) > 5000
                    or any(ord(ch) < 32 and ch not in "\\t\\n\\r" for ch in message["text"])):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message content.")
            fragments = message.get("fragments", []) if isinstance(message, dict) else []
            if not isinstance(fragments, list) or len(fragments) > 100:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message fragments.")
            normalized_fragments = []
            for fragment in fragments:
                if (not isinstance(fragment, dict) or fragment.get("type") not in {"text", "emote", "cheermote", "mention"}
                        or not isinstance(fragment.get("text"), str) or len(fragment["text"]) > 1000):
                    return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned a malformed pinned-message fragment.")
                normalized_fragments.append({"type": fragment["type"], "text": fragment["text"]})
            result = {
                "found": True, "message_id": item["message_id"],
                "broadcaster_id": item["broadcaster_id"],
                "sender_user_id": item.get("sender_user_id"),
                "sender_user_login": item.get("sender_user_login"),
                "sender_user_name": item.get("sender_user_name"),
                "pinned_by_user_id": item.get("pinned_by_user_id"),
                "pinned_by_user_login": item.get("pinned_by_user_login"),
                "pinned_by_user_name": item.get("pinned_by_user_name"),
                "message_text": message.get("text") if isinstance(message, dict) else None,
                "fragments": normalized_fragments,
                "starts_at": item.get("starts_at"),
                "ends_at": item.get("ends_at"),
                "updated_at": item.get("updated_at"),
            }
            for key in ("sender_user_id", "pinned_by_user_id"):
                value = result[key]
                if value is not None and (not isinstance(value, str) or not value.isascii() or not value.isdecimal() or len(value) > 32):
                    return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message user identity.")
            for key in ("sender_user_login", "sender_user_name", "pinned_by_user_login", "pinned_by_user_name"):
                value = result[key]
                if value is not None and (not isinstance(value, str) or len(value) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)):
                    return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message user text.")
            for key in ("starts_at", "updated_at"):
                value = result[key]
                if not isinstance(value, str) or len(value) > 64:
                    return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message timestamps.")
            value = result["ends_at"]
            if value is not None and (not isinstance(value, str) or len(value) > 64):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch returned malformed pinned-message expiry.")
            return result
        finally:
            _close_response(response)

    def pin_chat_message(self, message_id: str, duration_seconds: int | None = None) -> DeliveryResult:
        return self._change_pinned_chat_message("put", message_id, duration_seconds)

    def update_pinned_chat_message(self, message_id: str, duration_seconds: int | None = None) -> DeliveryResult:
        return self._change_pinned_chat_message("patch", message_id, duration_seconds)

    def unpin_chat_message(self, message_id: str) -> DeliveryResult:
        return self._change_pinned_chat_message("delete", message_id, None)

    def _change_pinned_chat_message(
        self, method: str, message_id: str, duration_seconds: int | None,
    ) -> DeliveryResult:
        """Apply one explicitly requested pinned-message mutation via Twitch Helix."""
        if method not in {"put", "patch", "delete"}:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Unsupported pinned-message operation.")
        if (not isinstance(message_id, str) or not message_id.isascii()
                or not message_id.strip() or len(message_id) > 256
                or any(ord(char) < 33 or ord(char) == 127 for char in message_id)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A valid Twitch chat message ID is required.")
        if method == "delete" and duration_seconds is not None:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Unpin does not accept a duration.")
        if duration_seconds is not None and (
            isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int)
            or not 30 <= duration_seconds <= 1800
        ):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Pinned-message duration must be between 30 and 1800 seconds.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, "moderator:manage:chat_messages")
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or "moderator:manage:chat_messages" not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator chat-message management permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        params = {
            "broadcaster_id": self.broadcaster_user_id,
            "moderator_id": moderator_id,
            "message_id": message_id.strip(),
        }
        if duration_seconds is not None:
            params["duration_seconds"] = duration_seconds
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = getattr(self.session, method)(
                "https://api.twitch.tv/helix/chat/pins",
                params=params,
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Pinned-message mutation outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Pinned-message mutation outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Pinned-message mutation returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Pinned-message acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Pinned-message acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Twitch confirmed the pinned-message update.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator authorization or channel permissions.")
            if response.status_code in (400, 404, 409, 422):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the pinned-message request or its target.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rate-limited the pinned-message operation; inspect current pin state before retrying.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Pinned-message mutation outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the pinned-message operation.")
        finally:
            _close_response(response)

    def add_blocked_term(self, term: str) -> DeliveryResult:
        """Add a broadcaster blocked term using the dedicated moderator grant."""
        return self._change_blocked_term("add", term)

    def remove_blocked_term(self, term_id: str) -> DeliveryResult:
        """Remove a broadcaster blocked term by its Twitch term ID."""
        return self._change_blocked_term("remove", term_id)

    def _change_blocked_term(self, operation: str, value: str) -> DeliveryResult:
        scope = "moderator:manage:blocked_terms"
        if operation not in ("add", "remove"):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Blocked term operation is invalid.")
        if operation == "remove":
            if (not isinstance(value, str) or not value.isascii()
                    or not 1 <= len(value) <= 64 or not value.isdecimal()):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Blocked term ID is invalid.")
        elif (not isinstance(value, str) or not value.strip() or len(value) > 500
              or any(ord(char) < 32 or ord(char) == 127 for char in value)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Blocked term text is invalid.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator blocked-terms permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            params = {"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id}
            if operation == "remove":
                params["id"] = value
                response = self.session.delete(
                    "https://api.twitch.tv/helix/moderation/blocked_terms", params=params,
                    headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                    timeout=_TIMEOUT, stream=True,
                )
            else:
                response = self.session.post(
                    "https://api.twitch.tv/helix/moderation/blocked_terms", params=params,
                    headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                    json={"text": value}, timeout=_TIMEOUT, stream=True,
                )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term update outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204 and operation == "remove":
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="Blocked term removal returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Blocked term removal acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="Blocked term removal acknowledgement was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Blocked term removal confirmed by Twitch.")
            if response.status_code == 200 and operation == "remove":
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term removal returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError, requests.RequestException):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term removal acknowledgement could not be verified.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Blocked term removal confirmed by Twitch.")
            if response.status_code == 200 and operation == "add":
                try:
                    payload = json.loads(_read_bounded_acknowledgement(response))
                    records = payload.get("data") if isinstance(payload, dict) else None
                    if not (isinstance(records, list) and len(records) == 1
                            and isinstance(records[0], dict)
                            and records[0].get("text") == value
                            and isinstance(records[0].get("id"), str)
                            and 1 <= len(records[0]["id"]) <= 64
                            and records[0]["id"].isascii()
                            and all(ch.isalnum() or ch in "_-" for ch in records[0]["id"])):
                        raise ValueError("ack")
                except (ValueError, TypeError, RecursionError, requests.RequestException):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term creation acknowledgement could not be verified.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Blocked term added and confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator blocked-terms authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the blocked term request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch blocked-terms rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Blocked term update outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the blocked term request.")
        finally:
            _close_response(response)

    def manage_automod_message(self, message_id: str, action: str) -> DeliveryResult:
        """Approve or deny a held AutoMod message using the moderator grant."""
        if (not isinstance(message_id, str) or not message_id.isascii()
                or not 1 <= len(message_id) <= 256
                or any(ord(char) < 33 or ord(char) == 127 for char in message_id)
                or not isinstance(action, str) or action not in ("ALLOW", "DENY")):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Held message ID or AutoMod decision is invalid.")
        scope = "moderator:manage:automod"
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator AutoMod message permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.post(
                "https://api.twitch.tv/helix/moderation/automod/message",
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json={"user_id": moderator_id, "msg_id": message_id, "action": action},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod decision outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod decision request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown",
                                              detail="AutoMod decision returned an unexpected response body; check message state before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="AutoMod decision acknowledgement could not be verified; check message state before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown",
                                          detail="AutoMod decision acknowledgement was interrupted; check message state before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail=f"AutoMod message {action.lower()} confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator AutoMod authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the AutoMod decision; the message may have expired or already been reviewed.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch AutoMod decision rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod decision outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the AutoMod decision.")
        finally:
            _close_response(response)

    def set_automod_settings(self, settings: dict) -> DeliveryResult:
        """Update Twitch AutoMod settings using the dedicated moderator grant."""
        scope = "moderator:manage:automod_settings"
        fields = {"overall_level", "disability", "aggression", "sexuality_sex_or_gender",
                  "misogyny", "bullying", "swearing", "race_ethnicity_or_religion", "sex_based_terms"}
        if not isinstance(settings, dict) or not settings or set(settings) - fields:
            return DeliveryResult("twitch", "twitch", "rejected", detail="AutoMod settings must contain supported setting fields.")
        if any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4 for value in settings.values()):
            return DeliveryResult("twitch", "twitch", "rejected", detail="AutoMod levels must be integers from 0 through 4.")
        category_fields = fields - {"overall_level"}
        if (("overall_level" in settings and len(settings) != 1)
                or ("overall_level" not in settings and set(settings) != category_fields)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Set one overall level or provide every individual AutoMod category to avoid resetting omitted categories.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator AutoMod settings permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.put(
                "https://api.twitch.tv/helix/moderation/automod/settings",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json=settings, timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod settings outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod settings request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 200:
                try:
                    payload = json.loads(_read_bounded_acknowledgement(response))
                    records = payload.get("data") if isinstance(payload, dict) else None
                    if not (isinstance(records, list) and len(records) == 1 and isinstance(records[0], dict)
                            and records[0].get("broadcaster_id") == self.broadcaster_user_id
                            and records[0].get("moderator_id") == moderator_id
                            and all(records[0].get(key) == value for key, value in settings.items())):
                        raise ValueError("ack")
                except (ValueError, TypeError, RecursionError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod settings acknowledgement could not be verified.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod settings acknowledgement stream was interrupted.")
                return DeliveryResult("twitch", "twitch", "sent", detail="AutoMod settings confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator AutoMod authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the AutoMod settings request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch AutoMod settings rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="AutoMod settings outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the AutoMod settings request.")
        finally:
            _close_response(response)

    def set_shield_mode(self, enabled: bool) -> DeliveryResult:
        """Activate or deactivate Twitch Shield Mode with the moderator grant."""
        scope = "moderator:manage:shield_mode"
        if not isinstance(enabled, bool):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Shield Mode enabled must be a boolean.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator Shield Mode permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.put(
                "https://api.twitch.tv/helix/moderation/shield_mode",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json={"is_active": enabled}, timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Shield Mode update outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Shield Mode request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 200:
                try:
                    payload = json.loads(_read_bounded_acknowledgement(response))
                    records = payload.get("data") if isinstance(payload, dict) else None
                    if not (isinstance(records, list) and len(records) == 1
                            and isinstance(records[0], dict)
                            and records[0].get("is_active") is enabled):
                        raise ValueError("ack")
                except (ValueError, TypeError, RecursionError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Shield Mode acknowledgement could not be verified.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Shield Mode acknowledgement stream was interrupted.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Shield Mode state confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator Shield Mode authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the Shield Mode request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch Shield Mode rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Shield Mode outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the Shield Mode request.")
        finally:
            _close_response(response)

    def set_slow_mode(self, enabled: bool, wait_time: int = 30) -> DeliveryResult:
        """Update channel slow mode using the dedicated moderator grant."""
        scope = "moderator:manage:chat_settings"
        if not isinstance(enabled, bool):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Slow mode enabled must be a boolean.")
        if isinstance(wait_time, bool) or not isinstance(wait_time, int) or not 3 <= wait_time <= 120:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Slow mode wait time must be between 3 and 120 seconds.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, scope)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or scope not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator chat-settings permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.patch(
                "https://api.twitch.tv/helix/chat/settings",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json={"slow_mode": enabled, **({"slow_mode_wait_time": wait_time} if enabled else {})},
                timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode update outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode update request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode update returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode acknowledgement stream was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Twitch confirmed the slow mode update.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator chat-settings authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the slow mode settings.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch chat-settings rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Slow mode update outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the slow mode update.")
        finally:
            _close_response(response)

    def set_chat_color(self, color: str) -> DeliveryResult:
        """Set the connected moderator account's own Twitch chat name color."""
        named_colors = {
            "blue", "blue_violet", "cadet_blue", "chocolate", "coral",
            "dodger_blue", "firebrick", "golden_rod", "green", "hot_pink",
            "orange_red", "red", "sea_green", "spring_green", "yellow_green",
        }
        if not isinstance(color, str) or color not in named_colors:
            return DeliveryResult("twitch", "twitch", "rejected", detail="A supported Twitch named chat color is required.")
        user_id = _authorized_moderator_id_for_scope(self.oauth, "user:manage:chat_color")
        if user_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch user authorization, identity, or chat-color permission is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch user access token is unavailable.")
            response = self.session.put(
                "https://api.twitch.tv/helix/chat/color",
                params={"user_id": user_id, "color": color},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color update outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color update request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color update returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color acknowledgement stream was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Twitch confirmed the chat color update.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected chat-color authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the chat color.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch chat-color rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Chat color update outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the chat color update.")
        finally:
            _close_response(response)

    def set_chat_mode(self, mode: str, enabled: bool, duration: int = 0) -> DeliveryResult:
        """Toggle follower-only or subscriber-only mode with moderator authorization."""
        fields = {"follower": "follower_mode", "subscriber": "subscriber_mode", "emote": "emote_mode", "unique_chat": "unique_chat_mode", "non_moderator_delay": "non_moderator_chat_delay"}
        if not isinstance(mode, str) or mode not in fields or not isinstance(enabled, bool):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Chat mode or enabled flag is invalid.")
        if mode == "follower" and (isinstance(duration, bool) or not isinstance(duration, int) or not 0 <= duration <= 129600):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Follower-only duration must be between 0 and 129600 minutes.")
        if mode == "non_moderator_delay" and (isinstance(duration, bool) or not isinstance(duration, int) or duration not in (2, 4, 6)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Non-moderator chat delay must be 2, 4 or 6 seconds.")
        moderator_id = _authorized_moderator_id_for_scope(self.oauth, "moderator:manage:chat_settings")
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if not isinstance(scopes, list) or "moderator:manage:chat_settings" not in scopes:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Moderator chat-settings permission is not granted.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        payload = {fields[mode]: enabled}
        if mode == "follower" and enabled:
            payload["follower_mode_duration"] = duration
        if mode == "non_moderator_delay" and enabled:
            payload["non_moderator_chat_delay_duration"] = duration
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            response = self.session.patch(
                "https://api.twitch.tv/helix/chat/settings",
                params={"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id},
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                json=payload, timeout=_TIMEOUT, stream=True,
            )
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode update outcome is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode update request outcome is unknown; automatic retry is unsafe.")
        try:
            if response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode update returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode acknowledgement stream was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail=f"Twitch confirmed {mode}-only mode update.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator chat-settings authorization.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the chat mode settings.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch chat-settings rate limit was reached.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Chat mode update outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the chat mode update.")
        finally:
            _close_response(response)

    def ban_user(self, user_id: str, reason: str = "") -> DeliveryResult:
        return self._permanent_ban_operation("ban", user_id, reason)

    def unban_user(self, user_id: str) -> DeliveryResult:
        return self._permanent_ban_operation("unban", user_id, "")

    def _permanent_ban_operation(self, operation: str, user_id: str, reason: str) -> DeliveryResult:
        if operation not in {"ban", "unban"}:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Unsupported moderation operation.")
        if not _valid_twitch_user_id(user_id):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A numeric Twitch target user ID is required.")
        if not isinstance(reason, str) or len(reason) > 500:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Moderation reason is invalid.")
        moderator_id = _authorized_moderator_id(self.oauth)
        if moderator_id is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator authorization or identity is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        url = BANS_URL + "?" + urlencode({
            "broadcaster_id": self.broadcaster_user_id,
            "moderator_id": moderator_id,
            "user_id": user_id.strip(),
        })
        try:
            token = _moderation_access_token(self.oauth)
            if token is None:
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderator access token is unavailable.")
            headers = {"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]}
            if operation == "ban":
                response = self.session.post(
                    BANS_URL + "?" + urlencode({"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id}),
                    headers={**headers, "Content-Type": "application/json"},
                    json={"data": {"user_id": user_id.strip(), "reason": reason}},
                    timeout=_TIMEOUT,
                    stream=True,
                )
            else:
                response = self.session.delete(url, headers=headers, timeout=_TIMEOUT, stream=True)
        except _ModerationTokenTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure",
                                  detail="Twitch moderator authorization is temporarily unavailable.")
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation result is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation request outcome is unknown.")

        try:
            if operation == "unban" and response.status_code == 204:
                try:
                    if _read_bounded_acknowledgement(response):
                        return DeliveryResult("twitch", "twitch", "unknown", detail="Unban returned an unexpected response body; check Twitch before retrying.")
                except (ValueError, TypeError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Unban acknowledgement could not be verified; check Twitch before retrying.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Unban acknowledgement stream was interrupted; check Twitch before retrying.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Unban confirmed by Twitch.")
            if operation == "ban" and response.status_code == 200:
                try:
                    if not _verified_acknowledgement(response, self.broadcaster_user_id, moderator_id, user_id.strip()):
                        raise ValueError("ack")
                except (ValueError, TypeError, RecursionError):
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Ban acknowledgement could not be verified.")
                except requests.RequestException:
                    return DeliveryResult("twitch", "twitch", "unknown", detail="Ban acknowledgement stream was interrupted.")
                return DeliveryResult("twitch", "twitch", "sent", detail="Permanent ban confirmed by Twitch.")
            if response.status_code in (401, 403):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator authorization or channel permissions.")
            if response.status_code in (400, 404):
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the moderation target or request.")
            if response.status_code == 429:
                return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch moderation rate limit was reached.")
            if response.status_code == 409:
                return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch reported a moderation conflict.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                return DeliveryResult("twitch", "twitch", "unknown", detail="Twitch moderation outcome is unknown; automatic retry is unsafe.")
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the moderation request.")
        finally:
            _close_response(response)
