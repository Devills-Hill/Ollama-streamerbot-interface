"""Narrow Twitch moderation transport for explicit, authorized timeouts."""
from __future__ import annotations

from urllib.parse import urlencode
import requests
from provider_contracts import DeliveryResult
from twitch_credentials import read_twitch_credentials

BANS_URL = "https://api.twitch.tv/helix/moderation/bans"
MODERATION_SCOPE = "moderator:manage:banned_users"
_TIMEOUT = (5, 15)
_MAX_ACKNOWLEDGEMENT_BYTES = 16 * 1024


class TwitchModerationClient:
    def __init__(self, data_dir, broadcaster_user_id: str, oauth_client, *, session=None):
        if not isinstance(broadcaster_user_id, str) or not broadcaster_user_id.strip():
            raise ValueError("A verified broadcaster ID is required.")
        if not callable(getattr(oauth_client, "get_valid_access_token", None)):
            raise ValueError("A dedicated moderation OAuth client is required.")
        self.data_dir = data_dir
        self.broadcaster_user_id = broadcaster_user_id.strip()
        self.oauth = oauth_client
        self.session = session or requests.Session()

    def timeout_user(self, user_id: str, duration_seconds: int, reason: str = "") -> DeliveryResult:
        if (not isinstance(user_id, str) or not user_id.strip() or len(user_id) > 256
                or any(ord(char) < 32 for char in user_id)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A verified target user ID is required.")
        if (isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int)
                or not 1 <= duration_seconds <= 1_209_600):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Timeout duration is outside the supported range.")
        if not isinstance(reason, str) or len(reason) > 500:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Timeout reason is invalid.")
        status = self.oauth.store.status()
        if status.get("connected") is not True or MODERATION_SCOPE not in status.get("scopes", []):
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderation authorization is missing.")
        moderator_id = status.get("user_id")
        if not isinstance(moderator_id, str) or not moderator_id:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Authorized moderator identity is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        try:
            token = self.oauth.get_valid_access_token()
            response = self.session.post(
                BANS_URL + "?" + urlencode({"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id}),
                headers={"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"],
                         "Content-Type": "application/json"},
                json={"data": {"user_id": user_id.strip(), "duration": duration_seconds, "reason": reason}},
                timeout=_TIMEOUT,
            )
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Timeout result is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation request outcome is unknown.")
        if response.status_code == 200:
            try:
                raw = getattr(response, "content", None)
                if isinstance(raw, (bytes, bytearray)) and len(raw) > _MAX_ACKNOWLEDGEMENT_BYTES:
                    raise ValueError("oversized acknowledgement")
                payload = response.json()
                records = payload.get("data") if isinstance(payload, dict) else None
                if (not isinstance(records, list) or len(records) != 1
                        or not isinstance(records[0], dict)
                        or records[0].get("broadcaster_id") != self.broadcaster_user_id
                        or records[0].get("moderator_id") != moderator_id
                        or records[0].get("user_id") != user_id.strip()):
                    raise ValueError("ack")
            except (ValueError, TypeError):
                return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation acknowledgement could not be verified.")
            return DeliveryResult("twitch", "twitch", "sent", detail="Timeout confirmed by Twitch.")
        if response.status_code in (401, 403):
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator authorization or channel permissions.")
        if response.status_code in (400, 404):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the moderation target or request.")
        if response.status_code in (409, 429) or response.status_code >= 500:
            return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch moderation service is temporarily unavailable.")
        return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the moderation request.")


    def ban_user(self, user_id: str, reason: str = "") -> DeliveryResult:
        return self._permanent_ban_operation("ban", user_id, reason)

    def unban_user(self, user_id: str) -> DeliveryResult:
        return self._permanent_ban_operation("unban", user_id, "")

    def _permanent_ban_operation(self, operation: str, user_id: str, reason: str) -> DeliveryResult:
        if operation not in {"ban", "unban"}:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Unsupported moderation operation.")
        if (not isinstance(user_id, str) or not user_id.strip() or len(user_id) > 256
                or any(ord(char) < 32 for char in user_id)):
            return DeliveryResult("twitch", "twitch", "rejected", detail="A verified target user ID is required.")
        if not isinstance(reason, str) or len(reason) > 500:
            return DeliveryResult("twitch", "twitch", "rejected", detail="Moderation reason is invalid.")
        status = self.oauth.store.status()
        if status.get("connected") is not True or MODERATION_SCOPE not in status.get("scopes", []):
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated moderation authorization is missing.")
        moderator_id = status.get("user_id")
        if not isinstance(moderator_id, str) or not moderator_id:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Authorized moderator identity is unavailable.")
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch application credentials are unavailable.")
        url = BANS_URL + "?" + urlencode({
            "broadcaster_id": self.broadcaster_user_id,
            "moderator_id": moderator_id,
            "user_id": user_id.strip(),
        })
        try:
            token = self.oauth.get_valid_access_token()
            headers = {"Authorization": "Bearer " + token, "Client-Id": credentials["client_id"]}
            if operation == "ban":
                response = self.session.post(
                    BANS_URL + "?" + urlencode({"broadcaster_id": self.broadcaster_user_id, "moderator_id": moderator_id}),
                    headers={**headers, "Content-Type": "application/json"},
                    json={"data": {"user_id": user_id.strip(), "reason": reason}},
                    timeout=_TIMEOUT,
                )
            else:
                response = self.session.delete(url, headers=headers, timeout=_TIMEOUT)
        except requests.Timeout:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation result is unknown; automatic retry is unsafe.")
        except requests.RequestException:
            return DeliveryResult("twitch", "twitch", "unknown", detail="Moderation request outcome is unknown.")
        if operation == "unban" and response.status_code == 204:
            return DeliveryResult("twitch", "twitch", "sent", detail="Unban confirmed by Twitch.")
        if operation == "ban" and response.status_code == 200:
            try:
                raw = getattr(response, "content", None)
                if isinstance(raw, (bytes, bytearray)) and len(raw) > _MAX_ACKNOWLEDGEMENT_BYTES:
                    raise ValueError("oversized acknowledgement")
                payload = response.json()
                records = payload.get("data") if isinstance(payload, dict) else None
                if (not isinstance(records, list) or len(records) != 1
                        or not isinstance(records[0], dict)
                        or records[0].get("broadcaster_id") != self.broadcaster_user_id
                        or records[0].get("moderator_id") != moderator_id
                        or records[0].get("user_id") != user_id.strip()):
                    raise ValueError("ack")
            except (ValueError, TypeError):
                return DeliveryResult("twitch", "twitch", "unknown", detail="Ban acknowledgement could not be verified.")
            return DeliveryResult("twitch", "twitch", "sent", detail="Permanent ban confirmed by Twitch.")
        if response.status_code in (401, 403):
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected moderator authorization or channel permissions.")
        if response.status_code in (400, 404):
            return DeliveryResult("twitch", "twitch", "rejected", detail="Twitch rejected the moderation target or request.")
        if response.status_code in (409, 429) or response.status_code >= 500:
            return DeliveryResult("twitch", "twitch", "retryable_failure", detail="Twitch moderation service is temporarily unavailable.")
        return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch rejected the moderation request.")
