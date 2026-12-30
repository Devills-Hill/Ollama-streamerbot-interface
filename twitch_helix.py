"""Native Twitch Helix user lookup using application access tokens."""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import math
import threading
import time
import re
from urllib.parse import urlsplit
from typing import Any, Iterable

import requests

from provider_contracts import ViewerIdentity
from twitch_app_token import TwitchAppTokenProvider, TwitchTokenError, TwitchTokenTransientError
from twitch_http import read_bounded_json

USERS_URL = "https://api.twitch.tv/helix/users"
STREAMS_URL = "https://api.twitch.tv/helix/streams"
GAMES_URL = "https://api.twitch.tv/helix/games"
CHANNELS_URL = "https://api.twitch.tv/helix/channels"
CUSTOM_REWARDS_URL = "https://api.twitch.tv/helix/channel_points/custom_rewards"
_TIMEOUT = (5, 15)
_MAX_LOOKUPS = 100
_MAX_RESPONSE_BYTES = 1_048_576


class TwitchHelixError(RuntimeError):
    """Sanitized Helix API failure."""


class TwitchHelixAuthenticationError(TwitchHelixError):
    pass


class TwitchHelixAuthorizationError(TwitchHelixError):
    """Twitch rejected the application for authorization reasons (HTTP 403)."""


class TwitchHelixRateLimitError(TwitchHelixError):
    pass


class TwitchHelixTransientError(TwitchHelixError):
    pass


class TwitchHelixRequestError(TwitchHelixError):
    pass


class TwitchHelixMutationUnknownError(TwitchHelixTransientError):
    """A mutation was submitted but its final remote outcome is unknown."""

    outcome_unknown = True




@dataclass(frozen=True)
class TwitchUserProfile:
    """Minimized public profile returned by Helix Get Users (never includes email/view_count)."""

    user_id: str
    login: str
    display_name: str
    broadcaster_type: str
    description: str
    profile_image_url: str
    offline_image_url: str
    created_at: str

    def __post_init__(self) -> None:
        for field, maximum in (("user_id", 256), ("login", 64), ("display_name", 128),
                               ("broadcaster_type", 32), ("description", 300),
                               ("profile_image_url", 2048), ("offline_image_url", 2048),
                               ("created_at", 80)):
            value = getattr(self, field)
            if not isinstance(value, str) or len(value) > maximum or any(
                ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF
                for char in value
            ):
                raise ValueError("Twitch user profile contains an invalid field.")
        if (re.fullmatch(r"[0-9]{1,32}", self.user_id) is None
                or re.fullmatch(r"[a-zA-Z0-9_]{1,25}", self.login) is None
                or not self.display_name):
            raise ValueError("Twitch user profile identity is incomplete or malformed.")
        if self.broadcaster_type not in {"", "affiliate", "partner"}:
            raise ValueError("Twitch user profile broadcaster type is invalid.")
        if self.created_at:
            try:
                parsed = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("Twitch user profile creation timestamp is invalid.") from None
            if parsed.tzinfo is None:
                raise ValueError("Twitch user profile creation timestamp must include a timezone.")


@dataclass(frozen=True)
class TwitchChannelInfo:
    """Minimized public channel metadata returned by Helix Get Channel Information."""

    broadcaster_id: str
    broadcaster_name: str
    broadcaster_language: str
    game_id: str
    game_name: str
    title: str
    delay: int
    tags: tuple[str, ...]
    content_classification_labels: tuple[str, ...]
    is_branded_content: bool

    def __post_init__(self) -> None:
        for field, maximum in (
            ("broadcaster_id", 256), ("broadcaster_name", 128),
            ("broadcaster_language", 32), ("game_id", 256),
            ("game_name", 128), ("title", 500),
        ):
            value = getattr(self, field)
            if not isinstance(value, str) or len(value) > maximum or any(
                ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF
                for ch in value
            ):
                raise ValueError("Twitch channel information contains an invalid field.")
        if (re.fullmatch(r"[0-9]{1,32}", self.broadcaster_id) is None
                or not self.broadcaster_name.strip()):
            raise ValueError("Twitch channel identity is incomplete or malformed.")
        if (self.game_id and re.fullmatch(r"[0-9]{1,32}", self.game_id) is None):
            raise ValueError("Twitch channel category ID is invalid.")
        if bool(self.game_id) != bool(self.game_name.strip()):
            raise ValueError("Twitch channel category ID and name must be supplied together.")
        if type(self.delay) is not int or not 0 <= self.delay <= 900:
            raise ValueError("Twitch channel delay is invalid.")
        if (not isinstance(self.tags, tuple) or len(self.tags) > 100
                or any(not isinstance(x, str) or len(x) > 64
                       or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in x)
                       for x in self.tags)):
            raise ValueError("Twitch channel tags are invalid.")
        if (not isinstance(self.content_classification_labels, tuple)
                or len(self.content_classification_labels) > 100
                or any(not isinstance(x, str) or len(x) > 64
                       or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in x)
                       for x in self.content_classification_labels)):
            raise ValueError("Twitch channel classification labels are invalid.")
        if type(self.is_branded_content) is not bool:
            raise ValueError("Twitch branded-content flag is invalid.")


class TwitchHelixClient:
    def __init__(self, client_id: str, token_provider: TwitchAppTokenProvider, *, session=None,
                 profile_cache_ttl: float = 30.0, profile_cache_max_entries: int = 256,
                 monotonic_clock=None):
        if (not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 256
                or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF
                       for char in client_id)):
            raise ValueError("A valid Twitch client ID is required.")
        try:
            valid_profile_cache_ttl = (
                not isinstance(profile_cache_ttl, bool)
                and isinstance(profile_cache_ttl, (int, float))
                and math.isfinite(profile_cache_ttl)
                and profile_cache_ttl >= 0
            )
        except OverflowError:
            valid_profile_cache_ttl = False
        if not valid_profile_cache_ttl:
            raise ValueError("Profile cache TTL must be a finite non-negative number.")
        if (type(profile_cache_max_entries) is not int
                or not 1 <= profile_cache_max_entries <= 10_000):
            raise ValueError("Profile cache capacity must be between 1 and 10000 entries.")
        if monotonic_clock is not None and not callable(monotonic_clock):
            raise ValueError("Profile cache clock must be callable.")
        self._client_id = client_id.strip()
        self._tokens = token_provider
        self._session = session or requests.Session()
        self._profile_cache_ttl = float(profile_cache_ttl)
        self._profile_cache_max_entries = profile_cache_max_entries
        self._profile_cache_clock = monotonic_clock or time.monotonic
        self._profile_cache_lock = threading.RLock()
        self._profile_cache: OrderedDict[str, tuple[float, TwitchUserProfile | None]] = OrderedDict()
        self._profile_cache_revision = 0

    @staticmethod
    def _values(values: Iterable[str] | None, label: str) -> list[str]:
        if values is None:
            return []
        if isinstance(values, (str, bytes, bytearray, Mapping)):
            raise ValueError(f"{label} values must be supplied as a non-mapping iterable of strings.")
        try:
            iterator = iter(values)
        except TypeError:
            raise ValueError(f"{label} values must be supplied as an iterable of strings.") from None
        result = []
        seen = set()
        for value in iterator:
            if (not isinstance(value, str) or not value.strip() or len(value) > 256
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                raise ValueError(f"{label} values must be non-empty bounded strings without control characters.")
            normalized = value.strip()
            identity_key = normalized.casefold() if label == "login" else normalized
            if identity_key in seen:
                raise ValueError(f"Duplicate {label} values are not allowed.")
            seen.add(identity_key)
            result.append(normalized)
            if len(result) > _MAX_LOOKUPS:
                raise ValueError(f"A maximum of {_MAX_LOOKUPS} {label} values may be requested at once.")
        return result

    def get_users(self, *, logins: Iterable[str] | None = None,
                  user_ids: Iterable[str] | None = None) -> list[ViewerIdentity]:
        login_values = self._values(logins, "login")
        id_values = self._values(user_ids, "user ID")
        if (any(re.fullmatch(r"[A-Za-z0-9_]{1,25}", value) is None for value in login_values)
                or any(re.fullmatch(r"[0-9]{1,32}", value) is None for value in id_values)):
            raise ValueError("Twitch user lookup requires valid logins and numeric user IDs.")
        if not login_values and not id_values:
            raise ValueError("At least one login or user ID is required.")
        if len(login_values) + len(id_values) > _MAX_LOOKUPS:
            raise ValueError("A maximum of 100 Twitch users may be requested at once.")

        try:
            token = self._tokens.get_access_token()
            params = [("login", value) for value in login_values]
            params.extend(("id", value) for value in id_values)
            response = self._session.get(
                USERS_URL,
                params=params,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Client-Id": self._client_id,
                },
                timeout=_TIMEOUT,
                stream=True,
            )
        except TwitchTokenTransientError:
            raise TwitchHelixTransientError("Twitch application token service is temporarily unavailable.") from None
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch user lookup could not reach the API.") from None

        try:
            status = response.status_code
            if status == 401:
                self._tokens.invalidate(token)
                raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("Twitch application is not authorized to look up users.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch user lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch user lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch user lookup was rejected.")
            try:
                payload: Any = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch user lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch user lookup response was interrupted.") from None
        finally:
            response.close()
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise TwitchHelixRequestError("Twitch user lookup returned an invalid response.")
        if len(payload["data"]) > min(_MAX_LOOKUPS, len(login_values) + len(id_values)):
            raise TwitchHelixRequestError("Twitch user lookup returned too many records.")

        requested_logins = {value.casefold() for value in login_values}
        requested_ids = set(id_values)
        seen_user_ids = set()
        seen_user_logins = set()
        users = []
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch user lookup returned an invalid user record.")
            try:
                raw_user_id, raw_login = item["id"], item["login"]
                if (not isinstance(raw_user_id, str)
                        or re.fullmatch(r"[0-9]{1,32}", raw_user_id) is None
                        or not isinstance(raw_login, str)
                        or re.fullmatch(r"[a-zA-Z0-9_]{1,25}", raw_login) is None):
                    raise ValueError("Malformed Twitch user identity.")
                user = ViewerIdentity(
                    provider="twitch",
                    platform="twitch",
                    user_id=raw_user_id,
                    login=raw_login,
                    display_name=item["display_name"],
                )
            except (KeyError, TypeError, ValueError):
                raise TwitchHelixRequestError("Twitch user lookup returned an invalid user record.") from None
            if (user.login is None or user.display_name is None
                    or user.user_id in seen_user_ids
                    or user.login.casefold() in seen_user_logins
                    or (user.user_id not in requested_ids and user.login.casefold() not in requested_logins)):
                raise TwitchHelixRequestError("Twitch user lookup returned an unexpected or duplicate user.")
            seen_user_ids.add(user.user_id)
            seen_user_logins.add(user.login.casefold())
            users.append(user)
        return users



    def get_custom_rewards(self, broadcaster_id: str, access_token: str, *,
                           only_manageable_rewards: bool = False) -> list[dict[str, Any]]:
        """Read a broadcaster's Channel Points rewards with their user grant."""
        ids = self._values([broadcaster_id], "user ID")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip()
                or len(access_token) > 8192
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        if type(only_manageable_rewards) is not bool:
            raise ValueError("The manageable-rewards filter must be a boolean.")
        try:
            response = self._session.get(
                CUSTOM_REWARDS_URL,
                params=[("broadcaster_id", ids[0]),
                        ("only_manageable_rewards", str(only_manageable_rewards).lower())],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True,
            )
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch custom reward lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("The broadcaster grant lacks Channel Points reward-read access.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch custom reward lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch custom reward lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch custom reward lookup was rejected.")
            try:
                payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch custom reward lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch custom reward response was interrupted.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) > 50:
            raise TwitchHelixRequestError("Twitch custom reward response has an invalid data list.")
        rewards, seen = [], set()
        for item in records:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch custom reward response contains an invalid record.")
            reward_id, title = item.get("id"), item.get("title")
            prompt, cost = item.get("prompt", ""), item.get("cost")
            if (not isinstance(reward_id, str) or not reward_id or len(reward_id) > 128
                    or any(ord(ch) < 33 or ord(ch) > 126 or 0xD800 <= ord(ch) <= 0xDFFF for ch in reward_id)
                    or reward_id in seen or item.get("broadcaster_id") != ids[0]
                    or not isinstance(title, str) or not 1 <= len(title) <= 45
                    or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in title)
                    or not isinstance(prompt, str) or len(prompt) > 200
                    or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in prompt)
                    or type(cost) is not int or not 1 <= cost <= 1_000_000_000):
                raise TwitchHelixRequestError("Twitch custom reward response contains invalid identity or text fields.")
            boolean_fields = ("is_enabled", "is_paused", "is_in_stock", "is_user_input_required",
                              "should_redemptions_skip_request_queue", "is_max_per_stream_enabled",
                              "is_max_per_user_per_stream_enabled", "is_global_cooldown_enabled")
            if any(type(item.get(field)) is not bool for field in boolean_fields):
                raise TwitchHelixRequestError("Twitch custom reward response contains invalid state flags.")
            color = item.get("background_color")
            if not isinstance(color, str) or re.fullmatch(r"#[0-9A-Fa-f]{6}", color) is None:
                raise TwitchHelixRequestError("Twitch custom reward response contains an invalid background color.")
            limits = {}
            for field, maximum in (("max_per_stream", 100_000_000),
                                   ("max_per_user_per_stream", 100_000_000),
                                   ("global_cooldown_seconds", 31_536_000)):
                value = item.get(field, 0)
                if type(value) is not int or not 0 <= value <= maximum:
                    raise TwitchHelixRequestError("Twitch custom reward response contains invalid numeric settings.")
                limits[field] = value
            redeemed = item.get("redemptions_redeemed_current_stream")
            if redeemed is not None and (type(redeemed) is not int or not 0 <= redeemed <= 100_000_000):
                raise TwitchHelixRequestError("Twitch custom reward response contains an invalid redemption count.")
            cooldown_expires_at = item.get("cooldown_expires_at")
            if cooldown_expires_at is not None:
                if not isinstance(cooldown_expires_at, str) or len(cooldown_expires_at) > 80:
                    raise TwitchHelixRequestError("Twitch custom reward response contains an invalid cooldown timestamp.")
                try:
                    parsed_cooldown = datetime.fromisoformat(cooldown_expires_at.replace("Z", "+00:00"))
                    if parsed_cooldown.tzinfo is None or parsed_cooldown.utcoffset() is None:
                        raise ValueError
                except (ValueError, OverflowError):
                    raise TwitchHelixRequestError("Twitch custom reward response contains an invalid cooldown timestamp.") from None
            seen.add(reward_id)
            rewards.append({
                "id": reward_id, "broadcaster_id": ids[0], "title": title,
                "prompt": prompt, "cost": cost, "background_color": color,
                **{field: item[field] for field in boolean_fields},
                **limits,
                "redemptions_redeemed_current_stream": redeemed,
                "cooldown_expires_at": cooldown_expires_at,
            })
        return rewards

    def create_custom_reward(
        self, broadcaster_id: str, access_token: str, reward: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Create one broadcaster-owned Channel Points reward without retrying ambiguity."""
        ids = self._values([broadcaster_id], "broadcaster identity")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip()
                or len(access_token) > 8192
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        allowed = {"title", "cost", "prompt", "background_color", "is_enabled",
                   "is_user_input_required", "is_max_per_stream_enabled", "max_per_stream",
                   "is_max_per_user_per_stream_enabled", "max_per_user_per_stream",
                   "is_global_cooldown_enabled", "global_cooldown_seconds"}
        if not isinstance(reward, Mapping) or set(reward) - allowed or not {"title", "cost"} <= set(reward):
            raise ValueError("Reward creation requires a title and cost and only supported fields.")
        payload = dict(reward)
        title = payload["title"]
        if (not isinstance(title, str) or not 1 <= len(title) <= 45
                or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in title)):
            raise ValueError("Custom reward title is invalid.")
        if type(payload["cost"]) is not int or not 1 <= payload["cost"] <= 1_000_000_000:
            raise ValueError("Custom reward cost must be a positive integer.")
        if "prompt" in payload and (not isinstance(payload["prompt"], str) or len(payload["prompt"]) > 200
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in payload["prompt"])):
            raise ValueError("Custom reward prompt is invalid.")
        if "background_color" in payload and (
            not isinstance(payload["background_color"], str)
            or re.fullmatch(r"#[0-9A-Fa-f]{6}", payload["background_color"]) is None):
            raise ValueError("Custom reward background color must be a six-digit hex color.")
        for key in ("is_enabled", "is_user_input_required", "is_max_per_stream_enabled",
                    "is_max_per_user_per_stream_enabled", "is_global_cooldown_enabled"):
            if key in payload and type(payload[key]) is not bool:
                raise ValueError(f"Custom reward {key} must be boolean.")
        for key in ("max_per_stream", "max_per_user_per_stream", "global_cooldown_seconds"):
            if key in payload and (type(payload[key]) is not int or not 0 <= payload[key] <= 31_536_000):
                raise ValueError(f"Custom reward {key} is outside its supported range.")
        try:
            response = self._session.post(
                CUSTOM_REWARDS_URL, params=[("broadcaster_id", ids[0])], json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have created the custom reward; verify before retrying."
            ) from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:redemptions.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch reward creation is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have created the reward; verify before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected custom reward creation.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixMutationUnknownError("Twitch may have created the reward but its acknowledgement was unreadable.") from None
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have created the reward; verify before retrying.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have created the reward but returned no usable acknowledgement.")
        item = records[0]
        if item.get("broadcaster_id") != ids[0] or not isinstance(item.get("id"), str) or not item["id"]:
            raise TwitchHelixMutationUnknownError("Twitch returned mismatched reward identity after creation.")
        return {"id": item["id"], "broadcaster_id": ids[0], **{
            key: item[key] for key in allowed if key in item
        }}

    def update_custom_reward(
        self, broadcaster_id: str, reward_id: str, access_token: str,
        updates: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Update a broadcaster-owned Channel Points reward exactly once."""
        ids = self._values([broadcaster_id, reward_id], "reward identity")
        if (len(ids) != 2 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None
                or not ids[1] or len(ids[1]) > 128):
            raise ValueError("Valid broadcaster and reward IDs are required.")
        if (not isinstance(access_token, str) or not access_token.strip()
                or len(access_token) > 8192
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        allowed = {
            "title", "prompt", "cost", "background_color", "is_enabled", "is_paused",
            "is_user_input_required", "should_redemptions_skip_request_queue",
            "is_max_per_stream_enabled", "max_per_stream",
            "is_max_per_user_per_stream_enabled", "max_per_user_per_stream",
            "is_global_cooldown_enabled", "global_cooldown_seconds",
        }
        if not isinstance(updates, Mapping) or not updates or set(updates) - allowed:
            raise ValueError("At least one supported custom reward field is required.")
        payload = dict(updates)
        for key in ("title", "prompt"):
            if key in payload:
                value, limit = payload[key], 45 if key == "title" else 200
                if (not isinstance(value, str) or not 1 <= len(value) <= limit
                        or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in value)):
                    raise ValueError(f"Custom reward {key} is invalid.")
        if "cost" in payload and (type(payload["cost"]) is not int or not 1 <= payload["cost"] <= 1_000_000_000):
            raise ValueError("Custom reward cost must be a positive integer.")
        if "background_color" in payload and (
            not isinstance(payload["background_color"], str)
            or re.fullmatch(r"#[0-9A-Fa-f]{6}", payload["background_color"]) is None
        ):
            raise ValueError("Custom reward background color must be a six-digit hex color.")
        for key in allowed - {"title", "prompt", "cost", "background_color"}:
            if key in payload:
                value = payload[key]
                if key.startswith("is_") or key == "should_redemptions_skip_request_queue":
                    if type(value) is not bool:
                        raise ValueError(f"Custom reward {key} must be boolean.")
                elif type(value) is not int or not 0 <= value <= (100_000_000 if key != "global_cooldown_seconds" else 31_536_000):
                    raise ValueError(f"Custom reward {key} is outside its supported range.")
        try:
            response = self._session.patch(
                CUSTOM_REWARDS_URL,
                params=[("broadcaster_id", ids[0]), ("id", ids[1])],
                json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have updated the custom reward; verify its state before retrying."
            ) from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:redemptions.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch reward update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have updated the reward; verify before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected the custom reward update.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixMutationUnknownError("Twitch may have updated the reward but its acknowledgement was unreadable.") from None
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have updated the reward; verify before retrying.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have updated the reward but returned no usable acknowledgement.")
        item = records[0]
        if item.get("id") != ids[1] or item.get("broadcaster_id") != ids[0]:
            raise TwitchHelixMutationUnknownError("Twitch returned mismatched reward identity after update.")
        return {"id": ids[1], "broadcaster_id": ids[0], **{
            key: item[key] for key in allowed if key in item
        }}

    def delete_custom_reward(
        self, broadcaster_id: str, reward_id: str, access_token: str,
    ) -> dict[str, str]:
        """Delete one broadcaster-owned Channel Points reward exactly once."""
        ids = self._values([broadcaster_id, reward_id], "reward identity")
        if (len(ids) != 2 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None
                or not ids[1] or len(ids[1]) > 128):
            raise ValueError("Valid broadcaster and reward IDs are required.")
        if (not isinstance(access_token, str) or not access_token.strip()
                or len(access_token) > 8192
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.delete(
                CUSTOM_REWARDS_URL,
                params=[("broadcaster_id", ids[0]), ("id", ids[1])],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have deleted the custom reward; verify its state before retrying."
            ) from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:redemptions.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch reward deletion is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have deleted the reward; verify before retrying.")
            if status != 204: raise TwitchHelixRequestError("Twitch rejected the custom reward deletion.")
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have deleted the reward; verify before retrying.") from None
        finally:
            response.close()
        return {"id": ids[1], "broadcaster_id": ids[0], "deleted": "true"}

    def update_custom_reward_redemption(
        self, broadcaster_id: str, reward_id: str, redemption_id: str,
        status: str, access_token: str,
    ) -> dict[str, str]:
        """Fulfil or cancel one redemption; never retry an ambiguous mutation."""
        ids = self._values([broadcaster_id, reward_id, redemption_id], "redemption identity")
        if (len(ids) != 3 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None
                or any(not value or len(value) > 128 for value in ids[1:])):
            raise ValueError("Valid broadcaster, reward and redemption IDs are required.")
        if not isinstance(status, str) or status not in {"FULFILLED", "CANCELED"}:
            raise ValueError("Redemption status must be FULFILLED or CANCELED.")
        if (not isinstance(access_token, str) or not access_token.strip()
                or len(access_token) > 8192
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        url = CUSTOM_REWARDS_URL + "/redemptions"
        try:
            response = self._session.patch(
                url, params=[("broadcaster_id", ids[0]), ("reward_id", ids[1]), ("id", ids[2])],
                json={"status": status},
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have changed the redemption; inspect its status before retrying."
            ) from None
        try:
            code = response.status_code
            if code == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if code == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:redemptions.")
            if code == 429: raise TwitchHelixRateLimitError("Twitch redemption update is rate limited; no automatic retry was made.")
            if code in (408, 425) or code >= 500: raise TwitchHelixMutationUnknownError("Twitch may have changed the redemption; inspect before retrying.")
            if code != 200: raise TwitchHelixRequestError("Twitch rejected the redemption status update.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixMutationUnknownError("Twitch may have changed the redemption but its acknowledgement was unreadable.") from None
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have changed the redemption; inspect before retrying.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have changed the redemption but returned no usable acknowledgement.")
        item = records[0]
        if (item.get("id") != ids[2] or item.get("broadcaster_id") != ids[0]
                or item.get("reward", {}).get("id") != ids[1]
                or item.get("status") != status):
            raise TwitchHelixMutationUnknownError("Twitch returned mismatched redemption acknowledgement.")
        return {"id": ids[2], "reward_id": ids[1], "broadcaster_id": ids[0], "status": status}

    def get_charity_campaign(self, broadcaster_id: str, access_token: str) -> dict[str, Any] | None:
        """Read the broadcaster's active charity campaign using channel:read:charity."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.get(
                "https://api.twitch.tv/helix/charity/campaigns",
                params=[("broadcaster_id", ids[0])],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True,
            )
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch charity campaign lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:read:charity.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch charity campaign lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch charity campaign is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch charity campaign lookup was rejected.")
            try:
                payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch charity campaign response is invalid or oversized.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch charity campaign response was interrupted.") from None
        finally:
            response.close()

        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) > 1:
            raise TwitchHelixRequestError("Twitch charity campaign response has an invalid data list.")
        if not records:
            return None
        item = records[0]
        if not isinstance(item, dict) or item.get("broadcaster_id") != ids[0]:
            raise TwitchHelixRequestError("Twitch charity campaign belongs to an unexpected broadcaster.")

        def bounded_text(key: str, maximum: int, *, required: bool = True) -> str:
            value = item.get(key)
            if (not isinstance(value, str) or len(value) > maximum
                    or (required and not value.strip())
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                raise TwitchHelixRequestError("Twitch charity campaign contains invalid text fields.")
            return value

        campaign_id = bounded_text("id", 256)
        broadcaster_login = bounded_text("broadcaster_login", 64)
        broadcaster_name = bounded_text("broadcaster_name", 128)
        charity_name = bounded_text("charity_name", 256)
        charity_description = bounded_text("charity_description", 2000, required=False)
        charity_logo = bounded_text("charity_logo", 2048)
        charity_website = bounded_text("charity_website", 2048)
        for key, value in (("charity_logo", charity_logo), ("charity_website", charity_website)):
            try:
                parts = urlsplit(value)
                port = parts.port
            except ValueError:
                raise TwitchHelixRequestError("Twitch charity campaign contains an invalid URL.") from None
            if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                    or parts.password is not None or parts.fragment or port not in (None, 443)):
                raise TwitchHelixRequestError("Twitch charity campaign contains an unsafe URL.")

        def amount(key: str) -> dict[str, Any]:
            value = item.get(key)
            if not isinstance(value, dict):
                raise TwitchHelixRequestError("Twitch charity campaign contains invalid amount metadata.")
            minor = value.get("value")
            places = value.get("decimal_places")
            currency = value.get("currency")
            if (type(minor) is not int or not 0 <= minor <= 2_147_483_647
                    or type(places) is not int or not 0 <= places <= 4
                    or not isinstance(currency, str) or re.fullmatch(r"[A-Z]{3}", currency) is None):
                raise TwitchHelixRequestError("Twitch charity campaign contains invalid amount metadata.")
            return {"value": minor, "decimal_places": places, "currency": currency}

        return {
            "id": campaign_id, "broadcaster_id": ids[0],
            "broadcaster_login": broadcaster_login, "broadcaster_name": broadcaster_name,
            "charity_name": charity_name, "charity_description": charity_description,
            "charity_logo": charity_logo, "charity_website": charity_website,
            "current_amount": amount("current_amount"), "target_amount": amount("target_amount"),
        }

    def get_creator_goals(self, broadcaster_id: str, access_token: str) -> list[dict[str, Any]]:
        """Read active creator goals with the broadcaster's channel:read:goals grant."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.get(
                "https://api.twitch.tv/helix/goals", params=[("broadcaster_id", ids[0])],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True,
            )
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch creator goals lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:read:goals.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch creator goals lookup is rate limited.")
            if status in (408, 425) or status >= 500: raise TwitchHelixTransientError("Twitch creator goals are temporarily unavailable.")
            if status != 200: raise TwitchHelixRequestError("Twitch creator goals lookup was rejected.")
            try: payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch creator goals response is invalid or oversized.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch creator goals response was interrupted.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) > 100:
            raise TwitchHelixRequestError("Twitch creator goals response has an invalid data list.")
        goals, seen = [], set()
        for item in records:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch creator goals response contains an invalid goal.")
            goal_id, kind = item.get("id"), item.get("type")
            description, current, target = item.get("description", ""), item.get("current_amount"), item.get("target_amount")
            created_at = item.get("created_at")
            if (not isinstance(goal_id, str) or not goal_id or len(goal_id) > 128
                    or any(ord(char) < 33 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in goal_id)
                    or goal_id in seen or item.get("broadcaster_id") != ids[0]
                    or kind not in {"follower", "subscription", "subscription_count", "new_subscription"}
                    or not isinstance(description, str) or len(description) > 256
                    or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in description)
                    or type(current) is not int or not 0 <= current <= 2_147_483_647
                    or type(target) is not int or not 1 <= target <= 2_147_483_647
                    or not isinstance(created_at, str) or len(created_at) > 80):
                raise TwitchHelixRequestError("Twitch creator goals response contains invalid fields.")
            try:
                created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                if created.tzinfo is None or created.utcoffset() is None:
                    raise ValueError
            except (ValueError, OverflowError):
                raise TwitchHelixRequestError("Twitch creator goals response contains an invalid creation timestamp.") from None
            seen.add(goal_id)
            goals.append({"id": goal_id, "type": kind, "description": description,
                          "current_amount": current, "target_amount": target, "created_at": created_at})
        return goals

    def get_ad_schedule(self, broadcaster_id: str, access_token: str) -> dict[str, int]:
        """Read the broadcaster's next scheduled ad using channel:read:ads."""
        ids = self._values([broadcaster_id], "user ID")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.get(
                "https://api.twitch.tv/helix/channels/ads",
                params=[("broadcaster_id", ids[0])],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True,
            )
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch ad schedule lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:read:ads.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch ad schedule lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch ad schedule is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch ad schedule lookup was rejected.")
            try:
                payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch ad schedule response is invalid or oversized.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch ad schedule response was interrupted.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixRequestError("Twitch ad schedule response contains invalid data.")
        item = records[0]
        result = {}
        for field in ("next_ad_at", "last_ad_at", "snooze_refresh_at", "duration",
                      "preroll_free_time", "snooze_count"):
            value = item.get(field, 0)
            if type(value) is not int or value < 0 or value > 4_102_444_800:
                raise TwitchHelixRequestError("Twitch ad schedule response contains invalid timing data.")
            result[field] = value
        return result

    def get_stream_schedule(self, broadcaster_id: str, access_token: str, cursor: str | None = None) -> dict[str, Any]:
        """Read a broadcaster schedule using channel:read:stream_schedule."""
        ids = self._values([broadcaster_id], "user ID")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None: raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        if cursor is not None and (not isinstance(cursor, str) or not cursor or len(cursor) > 512 or any(ord(c) < 33 or ord(c) > 126 for c in cursor)):
            raise ValueError("A valid Twitch schedule pagination cursor is required.")
        params = [("broadcaster_id", ids[0])]
        if cursor is not None: params.append(("after", cursor))
        try:
            response = self._session.get("https://api.twitch.tv/helix/schedule", params=params,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id}, timeout=_TIMEOUT, stream=True)
        except requests.RequestException: raise TwitchHelixTransientError("Twitch stream schedule lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:read:stream_schedule.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch stream schedule lookup is rate limited.")
            if status in (408, 425) or status >= 500: raise TwitchHelixTransientError("Twitch stream schedule is temporarily unavailable.")
            if status != 200: raise TwitchHelixRequestError("Twitch stream schedule lookup was rejected.")
            try: payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError): raise TwitchHelixRequestError("Twitch stream schedule response is invalid or oversized.") from None
        except requests.RequestException: raise TwitchHelixTransientError("Twitch stream schedule response was interrupted.") from None
        finally: response.close()
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or data.get("broadcaster_id") != ids[0]: raise TwitchHelixRequestError("Twitch stream schedule response has an unexpected broadcaster.")
        name, segments = data.get("broadcaster_name"), data.get("segments")
        if not isinstance(name, str) or not name or len(name) > 128 or not isinstance(segments, list) or len(segments) > 100: raise TwitchHelixRequestError("Twitch stream schedule response contains invalid data.")
        vacation = data.get("vacation") or {}
        if not isinstance(vacation, dict) or type(vacation.get("is_vacation", False)) is not bool: raise TwitchHelixRequestError("Twitch stream schedule vacation data is invalid.")
        def clean(value, maximum, label):
            if value is None: return None
            if not isinstance(value, str) or len(value) > maximum or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in value): raise TwitchHelixRequestError(f"Invalid schedule {label}.")
            return value
        def stamp(value, label):
            value=clean(value,80,label)
            if value is not None:
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if parsed.tzinfo is None or parsed.utcoffset() is None:
                        raise ValueError
                except (ValueError, OverflowError):
                    raise TwitchHelixRequestError(f"Invalid timezone-aware schedule {label}.") from None
            return value
        result=[];seen=set()
        for item in segments:
            if not isinstance(item,dict): raise TwitchHelixRequestError("Invalid schedule segment.")
            sid=item.get("id"); start=stamp(item.get("start_time"),"start time"); end=stamp(item.get("end_time"),"end time")
            title=clean(item.get("title",""),140,"title"); category=item.get("category") or {}
            if (not isinstance(sid, str) or not sid or len(sid) > 128
                    or any(ord(char) < 33 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in sid)
                    or sid in seen or start is None or end is None or title is None or not isinstance(category, dict)):
                raise TwitchHelixRequestError("Invalid schedule segment fields.")
            if datetime.fromisoformat(start.replace("Z", "+00:00")) >= datetime.fromisoformat(end.replace("Z", "+00:00")):
                raise TwitchHelixRequestError("Schedule segment end must be after its start.")
            cid=clean(category.get("id"),32,"category ID"); cname=clean(category.get("name"),128,"category name")
            if bool(cid)!=bool(cname) or (cid and re.fullmatch(r"[0-9]{1,32}",cid) is None): raise TwitchHelixRequestError("Invalid schedule category.")
            recurring=item.get("is_recurring",False)
            if type(recurring) is not bool: raise TwitchHelixRequestError("Invalid recurring flag.")
            seen.add(sid);result.append({"id":sid,"start_time":start,"end_time":end,"title":title,"is_recurring":recurring,"category_id":cid or "","category_name":cname or "","canceled_until":stamp(item.get("canceled_until"),"cancellation time")})
        pagination=payload.get("pagination",{})
        if not isinstance(pagination,dict): raise TwitchHelixRequestError("Invalid schedule pagination.")
        vacation_start = stamp(vacation.get("start_time"), "vacation start")
        vacation_end = stamp(vacation.get("end_time"), "vacation end")
        if (vacation_start is None) != (vacation_end is None):
            raise TwitchHelixRequestError("Schedule vacation window must include both start and end.")
        if vacation_start is not None and datetime.fromisoformat(vacation_start.replace("Z", "+00:00")) >= datetime.fromisoformat(vacation_end.replace("Z", "+00:00")):
            raise TwitchHelixRequestError("Schedule vacation end must be after its start.")
        next_cursor = clean(pagination.get("cursor"), 512, "cursor")
        if next_cursor is not None and any(ord(char) < 33 or ord(char) > 126 for char in next_cursor):
            raise TwitchHelixRequestError("Schedule pagination cursor is invalid.")
        return {"broadcaster_id":ids[0],"broadcaster_name":name,"is_vacation":vacation.get("is_vacation",False),
            "vacation_start_time":vacation_start,"vacation_end_time":vacation_end,
            "segments":result,"cursor":next_cursor}

    def get_channel_info(self, broadcaster_id: str) -> TwitchChannelInfo | None:
        """Fetch public metadata for one Twitch channel using an app access token."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        try:
            token = self._tokens.get_access_token()
            response = self._session.get(
                CHANNELS_URL,
                params=[("broadcaster_id", ids[0])],
                headers={"Authorization": f"Bearer {token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT,
                stream=True,
            )
        except TwitchTokenTransientError:
            raise TwitchHelixTransientError("Twitch application token service is temporarily unavailable.") from None
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch channel lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                self._tokens.invalidate(token)
                raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("Twitch application is not authorized to look up channel information.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch channel lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch channel lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch channel lookup was rejected.")
            try:
                payload: Any = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch channel lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch channel lookup response was interrupted.") from None
        finally:
            response.close()
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list) or len(payload["data"]) > 1:
            raise TwitchHelixRequestError("Twitch channel lookup returned an invalid response.")
        if not payload["data"]:
            return None
        item = payload["data"][0]
        if not isinstance(item, dict) or item.get("broadcaster_id") != ids[0]:
            raise TwitchHelixRequestError("Twitch channel lookup returned an unexpected channel.")
        tags, raw_labels = item.get("tags", []), item.get("content_classification_labels", [])
        if (not isinstance(tags, list) or not isinstance(raw_labels, list)
                or len(tags) > 100 or len(raw_labels) > 100
                or any(not isinstance(x, str) or not x.strip() or len(x) > 64
                       or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in x)
                       for x in tags)
                or len(set(tags)) != len(tags)):
            raise TwitchHelixRequestError("Twitch channel lookup returned invalid or duplicate tag metadata.")
        # Helix returns ContentClassificationLabel objects (id/name), not strings.
        # Older cached/test payloads may contain IDs directly; normalize both forms
        # to stable IDs so Native Actions can reliably reconcile a prior label update.
        labels = []
        seen_labels = set()
        for label in raw_labels:
            if isinstance(label, str):
                label_id = label
            elif isinstance(label, dict):
                label_id = label.get("id")
                label_name = label.get("name", "")
                if (not isinstance(label_name, str) or not label_name.strip() or len(label_name) > 128
                        or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF
                               for ch in label_name)):
                    raise TwitchHelixRequestError("Twitch channel lookup returned invalid classification metadata.")
            else:
                raise TwitchHelixRequestError("Twitch channel lookup returned invalid classification metadata.")
            if (not isinstance(label_id, str) or not label_id.strip() or len(label_id) > 64
                    or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in label_id)
                    or label_id in seen_labels):
                raise TwitchHelixRequestError("Twitch channel lookup returned invalid classification metadata.")
            seen_labels.add(label_id)
            labels.append(label_id)
        try:
            return TwitchChannelInfo(
                broadcaster_id=item["broadcaster_id"],
                broadcaster_name=item["broadcaster_name"],
                broadcaster_language=item.get("broadcaster_language", ""),
                game_id=item.get("game_id", ""), game_name=item.get("game_name", ""),
                title=item.get("title", ""), delay=item.get("delay", 0),
                tags=tuple(tags), content_classification_labels=tuple(labels),
                is_branded_content=item.get("is_branded_content", False),
            )
        except (KeyError, TypeError, ValueError):
            raise TwitchHelixRequestError("Twitch channel lookup returned an invalid record.") from None


    def resolve_game_id(self, game_name: str) -> dict[str, str]:
        """Resolve one exact category name without guessing between matches."""
        if (not isinstance(game_name, str) or not game_name.strip() or len(game_name) > 100
                or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF
                       for char in game_name)):
            raise ValueError("A valid Twitch category name is required.")
        requested_name = game_name.strip()
        try:
            token = self._tokens.get_access_token()
            response = self._session.get(
                GAMES_URL,
                params=[("name", requested_name)],
                headers={"Authorization": f"Bearer {token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT,
                stream=True,
            )
        except TwitchTokenTransientError:
            raise TwitchHelixTransientError("Twitch application token service is temporarily unavailable.") from None
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch category lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                self._tokens.invalidate(token)
                raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("Twitch application is not authorized to look up categories.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch category lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch category lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch category lookup was rejected.")
            try:
                payload = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch category lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch category lookup response was interrupted.") from None
        finally:
            response.close()

        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list) or len(payload["data"]) > 100:
            raise TwitchHelixRequestError("Twitch category lookup returned an invalid response.")
        matches = []
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch category lookup returned an invalid record.")
            game_id, name = item.get("id"), item.get("name")
            if (not isinstance(game_id, str) or re.fullmatch(r"[0-9]{1,32}", game_id) is None
                    or not isinstance(name, str) or not name or len(name) > 100
                    or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF
                           for char in name)):
                raise TwitchHelixRequestError("Twitch category lookup returned an invalid record.")
            if name.casefold() == requested_name.casefold():
                matches.append({"game_id": game_id, "game_name": name})
        if len(matches) != 1:
            raise LookupError("Twitch category name was not found uniquely; use its canonical game ID.")
        return matches[0]


    def create_clip(self,broadcaster_id: str,access_token: str,*,has_delay: bool=False)->dict[str,str]:
        """Create one Twitch clip; never retry a potentially accepted request."""
        ids=self._values([broadcaster_id],"user ID")
        if len(ids)!=1 or re.fullmatch(r"[0-9]{1,32}",ids[0]) is None: raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        if not isinstance(has_delay,bool): raise ValueError("Clip delay must be a boolean.")
        try:
            response=self._session.post("https://api.twitch.tv/helix/clips",params=[("broadcaster_id",ids[0]),("has_delay","true" if has_delay else "false")],headers={"Authorization":f"Bearer {access_token}","Client-Id":self._client_id},timeout=_TIMEOUT,stream=True,allow_redirects=False)
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have accepted the clip request; check your Clips dashboard before trying again.") from None
        try:
            status=response.status_code
            if status==401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status==403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks clips:edit.")
            if status==429: raise TwitchHelixRateLimitError("Twitch clip creation is rate limited; no automatic retry was made.")
            if status in (408, 425) or status>=500: raise TwitchHelixMutationUnknownError("Twitch may have accepted the clip request; check your Clips dashboard before trying again.")
            if status!=202: raise TwitchHelixRequestError("Twitch rejected the clip creation request.")
            try: payload=read_bounded_json(response,max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError,TypeError): raise TwitchHelixMutationUnknownError("Twitch accepted a clip request but its acknowledgement was unreadable; check your Clips dashboard.") from None
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have accepted the clip request; check your Clips dashboard.") from None
        finally: response.close()
        data=payload.get("data") if isinstance(payload,dict) else None
        if not isinstance(data,list) or len(data)!=1 or not isinstance(data[0],dict):
            raise TwitchHelixMutationUnknownError("Twitch accepted a clip request but returned no usable clip identity; check your Clips dashboard.")
        item=data[0]; clip_id=item.get("id"); edit_url=item.get("edit_url")
        valid_edit_url = False
        if isinstance(edit_url, str) and len(edit_url) <= 2048 and isinstance(clip_id, str):
            try:
                parsed_url = urlsplit(edit_url)
                valid_edit_url = (
                    parsed_url.scheme == "https"
                    and parsed_url.netloc == "clips.twitch.tv"
                    and parsed_url.path == f"/{clip_id}/edit"
                    and not parsed_url.query
                    and not parsed_url.fragment
                )
            except ValueError:
                valid_edit_url = False
        if not isinstance(clip_id,str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}",clip_id) is None or not valid_edit_url:
            raise TwitchHelixMutationUnknownError("Twitch accepted a clip request but returned an invalid clip identity; check your Clips dashboard.")
        return {"clip_id":clip_id,"edit_url":edit_url,"broadcaster_id":ids[0]}


    def create_stream_marker(self,broadcaster_id: str,access_token: str,description: str="")->dict[str,Any]:
        """Create one stream marker; never retry a potentially accepted request."""
        ids=self._values([broadcaster_id],"user ID")
        if len(ids)!=1 or re.fullmatch(r"[0-9]{1,32}",ids[0]) is None: raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        if not isinstance(description,str) or len(description)>140 or any(ord(c)<32 or ord(c)==127 for c in description): raise ValueError("Marker description must be at most 140 characters without control characters.")
        payload={"user_id":ids[0]}
        if description: payload["description"]=description
        try:
            response=self._session.post("https://api.twitch.tv/helix/streams/markers",json=payload,headers={"Authorization":f"Bearer {access_token}","Client-Id":self._client_id},timeout=_TIMEOUT,stream=True,allow_redirects=False)
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have created the stream marker; inspect VOD markers before retrying.") from None
        try:
            status=response.status_code
            if status==401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status==403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:broadcast.")
            if status==429: raise TwitchHelixRateLimitError("Twitch marker creation is rate limited; no automatic retry was made.")
            if status in (408, 425) or status>=500: raise TwitchHelixMutationUnknownError("Twitch may have created the stream marker; inspect VOD markers before retrying.")
            if status!=200: raise TwitchHelixRequestError("Twitch rejected stream marker creation.")
            try: data=read_bounded_json(response,max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError,TypeError): raise TwitchHelixMutationUnknownError("Twitch may have created the marker but its acknowledgement was unreadable; inspect VOD markers before retrying.") from None
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have created the stream marker; inspect VOD markers before retrying.") from None
        finally: response.close()
        records=data.get("data") if isinstance(data,dict) else None
        if not isinstance(records,list) or len(records)!=1 or not isinstance(records[0],dict):
            raise TwitchHelixMutationUnknownError("Twitch may have created the marker but returned no usable identity; inspect VOD markers before retrying.")
        item=records[0]; marker_id=item.get("id"); created=item.get("created_at"); position=item.get("position_seconds"); returned_description=item.get("description")
        timestamp_valid = isinstance(created, str) and len(created) <= 64
        if timestamp_valid:
            try:
                parsed_created = datetime.fromisoformat(created.replace("Z", "+00:00"))
                timestamp_valid = parsed_created.tzinfo is not None and parsed_created.utcoffset() is not None
            except (ValueError, OverflowError):
                timestamp_valid = False
        if (not isinstance(marker_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", marker_id) is None
                or not timestamp_valid
                or isinstance(position, bool) or type(position) is not int or not 0 <= position <= 2_147_483_647
                or not isinstance(returned_description, str) or len(returned_description) > 140
                or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF
                       for char in returned_description)):
            raise TwitchHelixMutationUnknownError("Twitch may have created the marker but returned invalid marker metadata; inspect VOD markers before retrying.")
        return {"marker_id":marker_id,"created_at":created,"position_seconds":position,"user_id":ids[0],"description":returned_description}


    def create_prediction(self, broadcaster_id: str, title: str, outcomes: list[str],
                          prediction_window: int, access_token: str) -> dict[str, Any]:
        """Create a Twitch prediction once; ambiguous outcomes must not be retried."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(title, str) or not title.strip() or len(title.strip()) > 45
                or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in title)):
            raise ValueError("Prediction title must contain 1-45 printable characters.")
        if (not isinstance(outcomes, list) or not 2 <= len(outcomes) <= 10
                or any(not isinstance(x, str) or not x.strip() or len(x.strip()) > 25
                       or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in x) for x in outcomes)
                or len({x.strip().casefold() for x in outcomes}) != len(outcomes)):
            raise ValueError("A prediction requires 2-10 distinct outcomes of 1-25 printable characters.")
        if isinstance(prediction_window, bool) or not isinstance(prediction_window, int) or not 30 <= prediction_window <= 1800:
            raise ValueError("Prediction window must be from 30 to 1800 seconds.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        payload = {"broadcaster_id": ids[0], "title": title.strip(),
                   "outcomes": [{"title": x.strip()} for x in outcomes],
                   "prediction_window": prediction_window}
        try:
            response = self._session.post("https://api.twitch.tv/helix/predictions", json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False)
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have created the prediction; check the channel's Predictions dashboard before retrying.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:predictions.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch prediction creation is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have created the prediction; check the Predictions dashboard before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected prediction creation.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError, requests.RequestException):
                raise TwitchHelixMutationUnknownError("Twitch may have created the prediction but its acknowledgement was unreadable.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have created the prediction but returned no usable identity.")
        item = records[0]
        returned = item.get("outcomes")
        if (not isinstance(item.get("id"), str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", item["id"]) is None
                or item.get("broadcaster_id") != ids[0] or item.get("title") != title.strip()
                or not isinstance(returned, list) or len(returned) != len(outcomes)
                or any(not isinstance(x, dict) or x.get("title") != expected
                       for x, expected in zip(returned, outcomes)) or item.get("status") != "ACTIVE"):
            raise TwitchHelixMutationUnknownError("Twitch may have created the prediction but returned invalid metadata.")
        return {"prediction_id": item["id"], "broadcaster_id": ids[0],
                "title": title.strip(), "status": "ACTIVE", "outcomes": returned}

    def resolve_prediction(self, broadcaster_id: str, prediction_id: str,
                           winning_outcome_id: str | None, access_token: str,
                           *, cancel: bool = False) -> dict[str, Any]:
        """Resolve or cancel an active prediction without blind retries."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if not isinstance(prediction_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", prediction_id) is None:
            raise ValueError("A valid Twitch prediction ID is required.")
        if not isinstance(cancel, bool) or (not cancel and (
                not isinstance(winning_outcome_id, str)
                or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", winning_outcome_id) is None)):
            raise ValueError("A valid winning outcome ID is required unless the prediction is canceled.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        payload = {"broadcaster_id": ids[0], "id": prediction_id,
                   "status": "CANCELED" if cancel else "RESOLVED"}
        if not cancel: payload["winning_outcome_id"] = winning_outcome_id
        try:
            response = self._session.patch("https://api.twitch.tv/helix/predictions", json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False)
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have ended the prediction; inspect the Predictions dashboard before retrying.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:predictions.")
            if status == 404: raise TwitchHelixRequestError("The prediction was not found for this broadcaster.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch prediction update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have ended the prediction; inspect the Predictions dashboard before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected the prediction update.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError, requests.RequestException):
                raise TwitchHelixMutationUnknownError("Twitch may have ended the prediction but its acknowledgement was unreadable.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have ended the prediction but returned no usable acknowledgement.")
        item = records[0]
        expected = "CANCELED" if cancel else "RESOLVED"
        if (item.get("id") != prediction_id or item.get("broadcaster_id") != ids[0]
                or item.get("status") != expected):
            raise TwitchHelixMutationUnknownError("Twitch may have ended the prediction but returned mismatched metadata.")
        return {"prediction_id": prediction_id, "broadcaster_id": ids[0], "status": expected}

    def create_poll(self, broadcaster_id: str, title: str, choices: list[str],
                    duration_seconds: int, access_token: str) -> dict[str, Any]:
        """Create a broadcaster poll once; never retry an ambiguous Helix mutation."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 60 or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in title):
            raise ValueError("Poll title must contain 1-60 printable characters.")
        if (not isinstance(choices, list) or not 2 <= len(choices) <= 5
                or any(not isinstance(c, str) or not c.strip() or len(c.strip()) > 25
                       or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in c) for c in choices)
                or len({c.strip().casefold() for c in choices}) != len(choices)):
            raise ValueError("A poll requires 2-5 distinct choices of 1-25 printable characters.")
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 15 <= duration_seconds <= 1800:
            raise ValueError("Poll duration must be from 15 to 1800 seconds.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(c) < 33 or ord(c) > 126 for c in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        payload = {"broadcaster_id": ids[0], "title": title.strip(),
                   "choices": [{"title": choice.strip()} for choice in choices],
                   "duration": duration_seconds}
        try:
            response = self._session.post("https://api.twitch.tv/helix/polls", json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False)
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have created the poll; check the channel's Polls dashboard before retrying.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:polls.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch poll creation is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have created the poll; check the channel's Polls dashboard before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected poll creation.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError): raise TwitchHelixMutationUnknownError("Twitch may have created the poll but its acknowledgement was unreadable; check the Polls dashboard.") from None
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have created the poll; check the Polls dashboard before retrying.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have created the poll but returned no usable poll identity.")
        item = records[0]
        poll_id = item.get("id")
        normalized_choices = [choice.strip() for choice in choices]
        if (not isinstance(poll_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", poll_id) is None
                or item.get("broadcaster_id") != ids[0] or item.get("title") != title.strip()
                or not isinstance(item.get("choices"), list) or len(item["choices"]) != len(normalized_choices)
                or any(not isinstance(choice, dict) or choice.get("title") != expected
                       for choice, expected in zip(item["choices"], normalized_choices))
                or item.get("status") != "ACTIVE"):
            raise TwitchHelixMutationUnknownError("Twitch may have created the poll but returned invalid poll metadata.")
        return {"poll_id": poll_id, "broadcaster_id": ids[0], "title": title.strip(),
                "status": "ACTIVE"}


    def end_poll(self, broadcaster_id: str, poll_id: str, access_token: str) -> dict[str, Any]:
        """Terminate one active poll; ambiguous responses must not be retried blindly."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if not isinstance(poll_id, str) or not poll_id.strip() or len(poll_id) > 128 or any(ord(c) < 33 or ord(c) > 126 or 0xD800 <= ord(c) <= 0xDFFF for c in poll_id):
            raise ValueError("A valid Twitch poll ID is required.")
        if not isinstance(access_token, str) or not access_token or len(access_token) > 8192 or any(ord(c) < 33 or ord(c) > 126 for c in access_token):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.patch("https://api.twitch.tv/helix/polls",
                params=[("broadcaster_id", ids[0]), ("id", poll_id), ("status", "TERMINATED")],
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False)
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have terminated the poll; check the Polls dashboard before retrying.") from None
        try:
            status = response.status_code
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:polls.")
            if status == 404: raise TwitchHelixRequestError("The poll was not found for this broadcaster.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch poll termination is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have terminated the poll; check the Polls dashboard before retrying.")
            if status != 200: raise TwitchHelixRequestError("Twitch rejected poll termination.")
            try: data = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError): raise TwitchHelixMutationUnknownError("Twitch may have terminated the poll but its acknowledgement was unreadable.") from None
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have terminated the poll; check the Polls dashboard before retrying.") from None
        finally:
            response.close()
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise TwitchHelixMutationUnknownError("Twitch may have terminated the poll but returned no usable acknowledgement.")
        item = records[0]
        if item.get("id") != poll_id or item.get("broadcaster_id") != ids[0] or item.get("status") != "TERMINATED":
            raise TwitchHelixMutationUnknownError("Twitch returned an unverified poll termination acknowledgement.")
        return {"poll_id": poll_id, "broadcaster_id": ids[0], "status": "TERMINATED"}


    def update_channel_language(self, broadcaster_id: str, language: str, access_token: str) -> bool:
        """Set the broadcaster language using channel:manage:broadcast."""
        ids = self._values([broadcaster_id], "user ID")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(language, str) or language != language.strip()
                or re.fullmatch(r"[a-z]{2,3}", language) is None):
            raise ValueError("A Twitch broadcaster language must be a 2-3 letter lowercase language code.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.patch(
                CHANNELS_URL, params=[("broadcaster_id", ids[0])],
                json={"broadcaster_language": language.strip()},
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have applied the channel language; verify before retrying.") from None
        try:
            status = response.status_code
            if status == 204: return True
            if status == 401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:broadcast.")
            if status == 429: raise TwitchHelixRateLimitError("Twitch channel language update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500: raise TwitchHelixMutationUnknownError("Twitch may have applied the channel language; verify before retrying.")
            raise TwitchHelixRequestError("Twitch rejected the channel language update.")
        finally:
            response.close()


    def update_channel_tags(self, broadcaster_id: str, tags: Iterable[str], access_token: str) -> bool:
        """Replace broadcaster channel tags using channel:manage:broadcast."""
        ids = self._values([broadcaster_id], "user ID")
        if re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if isinstance(tags, (str, bytes, bytearray, Mapping)):
            raise ValueError("Twitch channel tags must be supplied as a list of strings.")
        try:
            values = list(tags)
        except TypeError:
            raise ValueError("Twitch channel tags must be supplied as a list of strings.") from None
        if len(values) > 10 or any(
            not isinstance(tag, str) or not tag.strip() or len(tag.strip()) > 25
            or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in tag)
            for tag in values
        ):
            raise ValueError("Twitch channel tags must contain at most 10 non-empty strings of up to 25 characters.")
        normalized = [tag.strip() for tag in values]
        if len({tag.casefold() for tag in normalized}) != len(normalized):
            raise ValueError("Duplicate Twitch channel tags are not allowed.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.patch(
                CHANNELS_URL, params=[("broadcaster_id", ids[0])], json={"tags": normalized},
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError("Twitch may have applied the channel tags; verify before retrying.") from None
        try:
            status = response.status_code
            if status == 204:
                return True
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:broadcast.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch channel tag update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixMutationUnknownError("Twitch may have applied the channel tags; verify before retrying.")
            raise TwitchHelixRequestError("Twitch rejected the channel tag update.")
        finally:
            response.close()


    def update_channel_category(self,broadcaster_id: str,game_id: str,access_token: str)->bool:
        """Submit one category mutation; ambiguous outcomes are never retried."""
        ids=self._values([broadcaster_id],"user ID")
        if len(ids)!=1 or re.fullmatch(r"[0-9]{1,32}",ids[0]) is None: raise ValueError("A numeric Twitch broadcaster ID is required.")
        if not isinstance(game_id,str) or re.fullmatch(r"[0-9]{1,32}",game_id) is None: raise ValueError("A canonical numeric Twitch game ID is required.")
        if not isinstance(access_token,str) or not access_token or len(access_token)>8192 or any(ord(c)<33 or ord(c)==127 for c in access_token): raise ValueError("A valid broadcaster access token is required.")
        try:
            response=self._session.patch(CHANNELS_URL,params=[("broadcaster_id",ids[0])],json={"game_id":game_id},headers={"Authorization":f"Bearer {access_token}","Client-Id":self._client_id},timeout=_TIMEOUT,stream=True,allow_redirects=False)
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have applied the category change; verify before retrying.") from None
        try:
            status=response.status_code
            if status==204: return True
            if status==401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status==403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:broadcast.")
            if status==429: raise TwitchHelixRateLimitError("Twitch category update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status>=500: raise TwitchHelixMutationUnknownError("Twitch may have applied the category change; verify before retrying.")
            raise TwitchHelixRequestError("Twitch rejected the category update.")
        finally: response.close()


    def update_channel_branded_content(self,broadcaster_id: str,is_branded_content: bool,access_token: str)->bool:
        """Explicitly enable or disable Twitch's branded-content disclosure."""
        ids=self._values([broadcaster_id],"user ID")
        if len(ids)!=1 or re.fullmatch(r"[0-9]{1,32}",ids[0]) is None: raise ValueError("A numeric Twitch broadcaster ID is required.")
        if type(is_branded_content) is not bool: raise ValueError("Branded-content state must be a boolean.")
        if not isinstance(access_token,str) or not access_token or len(access_token)>8192 or any(ord(c)<33 or ord(c)==127 for c in access_token): raise ValueError("A valid broadcaster access token is required.")
        try:
            response=self._session.patch(CHANNELS_URL,params=[("broadcaster_id",ids[0])],json={"is_branded_content":is_branded_content},headers={"Authorization":f"Bearer {access_token}","Client-Id":self._client_id},timeout=_TIMEOUT,stream=True,allow_redirects=False)
        except requests.RequestException: raise TwitchHelixMutationUnknownError("Twitch may have changed branded-content disclosure; verify the channel state before retrying.") from None
        try:
            status=response.status_code
            if status==204: return True
            if status==401: raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status==403: raise TwitchHelixAuthorizationError("The broadcaster grant lacks channel:manage:broadcast.")
            if status==409: raise TwitchHelixRequestError("Twitch cannot change branded-content disclosure at this time.")
            if status==429: raise TwitchHelixRateLimitError("Twitch branded-content state was changed too frequently; no automatic retry was made.")
            if status in (408, 425) or status>=500: raise TwitchHelixMutationUnknownError("Twitch may have changed branded-content disclosure; verify the channel state before retrying.")
            raise TwitchHelixRequestError("Twitch rejected the branded-content disclosure update.")
        finally: response.close()


    def update_channel_content_classification_labels(
        self, broadcaster_id: str, labels: dict[str, bool], access_token: str
    ) -> bool:
        """Set explicit Twitch content-classification label states in one mutation."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        allowed = {
            "DrugsIntoxication", "SexualThemes", "ViolentGraphic",
            "Gambling", "MatureGame", "Profanity",
        }
        if not isinstance(labels, dict) or not labels or len(labels) > len(allowed):
            raise ValueError("At least one supported content-classification label state is required.")
        if any(key not in allowed or type(value) is not bool for key, value in labels.items()):
            raise ValueError("Content-classification labels must use supported IDs and boolean states.")
        if (not isinstance(access_token, str) or not access_token or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        payload = {"content_classification_labels": [
            {"id": key, "is_enabled": value} for key, value in labels.items()
        ]}
        try:
            response = self._session.patch(
                CHANNELS_URL, params=[("broadcaster_id", ids[0])], json=payload,
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have changed content-classification labels; verify channel state before retrying."
            ) from None
        try:
            status = response.status_code
            if status == 204:
                return True
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError(
                    "The broadcaster grant lacks channel:manage:broadcast."
                )
            if status == 429:
                raise TwitchHelixRateLimitError(
                    "Twitch content-classification update is rate limited; no automatic retry was made."
                )
            if status in (408, 425) or status >= 500:
                raise TwitchHelixMutationUnknownError(
                    "Twitch may have changed content-classification labels; verify channel state before retrying."
                )
            raise TwitchHelixRequestError("Twitch rejected the content-classification label update.")
        finally:
            response.close()


    def update_channel_title(self, broadcaster_id: str, title: str, access_token: str) -> bool:
        """Set a broadcaster title once; transport/5xx failures are explicitly ambiguous."""
        ids = self._values([broadcaster_id], "user ID")
        if len(ids) != 1 or re.fullmatch(r"[0-9]{1,32}", ids[0]) is None:
            raise ValueError("A numeric Twitch broadcaster ID is required.")
        if (not isinstance(title, str) or not title.strip() or len(title) > 140
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in title)):
            raise ValueError("A channel title must contain 1-140 printable characters.")
        if (not isinstance(access_token, str) or not access_token
                or len(access_token) > 8192
                or any(ord(char) < 33 or ord(char) > 126 for char in access_token)):
            raise ValueError("A valid broadcaster access token is required.")
        try:
            response = self._session.patch(
                CHANNELS_URL, params=[("broadcaster_id", ids[0])],
                json={"title": title.strip()},
                headers={"Authorization": f"Bearer {access_token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.RequestException:
            raise TwitchHelixMutationUnknownError(
                "Twitch may have applied the channel title change; verify the channel before retrying."
            ) from None
        try:
            status = response.status_code
            if status == 204:
                return True
            if status == 401:
                raise TwitchHelixAuthenticationError("Twitch broadcaster authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError(
                    "The broadcaster grant lacks channel:manage:broadcast."
                )
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch channel update is rate limited; no automatic retry was made.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixMutationUnknownError(
                    "Twitch may have applied the channel title change; verify the channel before retrying."
                )
            raise TwitchHelixRequestError("Twitch rejected the channel title update.")
        finally:
            response.close()

    def get_streams(self, *, user_ids: Iterable[str]) -> list[dict[str, Any]]:
        """Return the current live streams for the requested broadcaster IDs."""
        ids = self._values(user_ids, "user ID")
        if not ids or len(ids) > 100:
            raise ValueError("Between 1 and 100 Twitch user IDs are required.")
        if any(re.fullmatch(r"[0-9]{1,32}", user_id) is None for user_id in ids):
            raise ValueError("Twitch stream lookup requires numeric broadcaster IDs.")
        try:
            token = self._tokens.get_access_token()
            response = self._session.get(
                STREAMS_URL,
                params=[("user_id", value) for value in ids],
                headers={"Authorization": f"Bearer {token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT,
                stream=True,
                allow_redirects=False,
            )
        except TwitchTokenTransientError:
            raise TwitchHelixTransientError("Twitch application token service is temporarily unavailable.") from None
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch stream lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                self._tokens.invalidate(token)
                raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("Twitch application is not authorized to look up streams.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch stream lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch stream lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch stream lookup was rejected.")
            try:
                payload: Any = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch stream lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch stream lookup response was interrupted.") from None
        finally:
            response.close()
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise TwitchHelixRequestError("Twitch stream lookup returned an invalid response.")
        if len(payload["data"]) > len(ids):
            raise TwitchHelixRequestError("Twitch stream lookup returned too many records.")
        streams = []
        seen_user_ids = set()
        seen_stream_ids = set()
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch stream lookup returned an invalid record.")
            user_id, stream_id, started_at = item.get("user_id"), item.get("id"), item.get("started_at")
            timestamp_valid = (
                isinstance(started_at, str)
                and len(started_at) <= 80
                and re.fullmatch(
                    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",
                    started_at,
                ) is not None
            )
            if timestamp_valid:
                try:
                    parsed_started_at = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                    timestamp_valid = parsed_started_at.tzinfo is not None and parsed_started_at.utcoffset() is not None
                except (ValueError, OverflowError):
                    timestamp_valid = False
            viewer_count = item.get("viewer_count")
            if (not isinstance(user_id, str) or user_id not in ids
                    or user_id in seen_user_ids
                    or not isinstance(stream_id, str)
                    or re.fullmatch(r"[0-9]{1,32}", stream_id) is None
                    or stream_id in seen_stream_ids
                    or not timestamp_valid
                    or type(viewer_count) is not int or not 0 <= viewer_count <= 100_000_000):
                raise TwitchHelixRequestError("Twitch stream lookup returned an invalid record.")
            text_fields = {
                "user_login": (64, True), "user_name": (120, True),
                "game_id": (64, False), "game_name": (120, False),
                "title": (500, False), "language": (32, True),
                "type": (16, True),
            }
            normalized = {}
            for field, (maximum, required) in text_fields.items():
                value = item.get(field, "")
                if (not isinstance(value, str) or len(value) > maximum
                        or any(ord(char) < 32 or ord(char) == 127
                               or 0xD800 <= ord(char) <= 0xDFFF for char in value)
                        or (required and not value.strip())):
                    raise TwitchHelixRequestError("Twitch stream lookup returned invalid metadata.")
                normalized[field] = value
            if (re.fullmatch(r"[a-zA-Z0-9_]{1,25}", normalized["user_login"]) is None
                    or not normalized["user_name"].strip()):
                raise TwitchHelixRequestError("Twitch stream lookup returned invalid broadcaster metadata.")
            if normalized["game_id"] and re.fullmatch(r"[0-9]{1,32}", normalized["game_id"]) is None:
                raise TwitchHelixRequestError("Twitch stream lookup returned invalid category metadata.")
            if bool(normalized["game_id"]) != bool(normalized["game_name"].strip()):
                raise TwitchHelixRequestError("Twitch stream lookup returned inconsistent category metadata.")
            if normalized["type"] != "live":
                raise TwitchHelixRequestError("Twitch stream lookup returned an unsupported stream type.")
            tags = item.get("tags", [])
            is_mature = item.get("is_mature", False)
            if (not isinstance(tags, list) or len(tags) > 100
                    or any(not isinstance(tag, str) or not tag.strip() or len(tag) > 64
                           or any(ord(char) < 32 or ord(char) == 127
                                  or 0xD800 <= ord(char) <= 0xDFFF for char in tag)
                           for tag in tags)
                    or len(set(tags)) != len(tags)
                    or type(is_mature) is not bool):
                raise TwitchHelixRequestError("Twitch stream lookup returned invalid metadata.")
            seen_user_ids.add(user_id)
            seen_stream_ids.add(stream_id)
            streams.append({
                "user_id": user_id, "stream_id": stream_id,
                "started_at": started_at, "viewer_count": viewer_count,
                **normalized, "tags": list(tags), "is_mature": is_mature,
            })
        return streams

    def resolve_viewer(self, login: str) -> ViewerIdentity | None:
        if not isinstance(login, str) or not login.strip():
            raise ValueError("A Twitch login is required.")
        users = self.get_users(logins=[login.strip()])
        if not users:
            return None
        if len(users) != 1:
            raise TwitchHelixRequestError("Twitch returned an ambiguous user lookup.")
        return users[0]


    def get_user_profiles(self, *, logins: Iterable[str] | None = None,
                          user_ids: Iterable[str] | None = None) -> list[TwitchUserProfile]:
        """Fetch public profile fields only; never request or retain email or deprecated view counts."""
        login_values = self._values(logins, "login")
        id_values = self._values(user_ids, "user ID")
        if (any(re.fullmatch(r"[A-Za-z0-9_]{1,25}", value) is None for value in login_values)
                or any(re.fullmatch(r"[0-9]{1,32}", value) is None for value in id_values)):
            raise ValueError("Twitch user profile lookup requires valid logins and numeric user IDs.")
        if not login_values and not id_values:
            raise ValueError("At least one login or user ID is required.")
        if len(login_values) + len(id_values) > _MAX_LOOKUPS:
            raise ValueError("A maximum of 100 Twitch users may be requested at once.")
        try:
            token = self._tokens.get_access_token()
            params = [("login", value) for value in login_values]
            params.extend(("id", value) for value in id_values)
            response = self._session.get(
                USERS_URL, params=params,
                headers={"Authorization": f"Bearer {token}", "Client-Id": self._client_id},
                timeout=_TIMEOUT, stream=True,
            )
        except TwitchTokenTransientError:
            raise TwitchHelixTransientError("Twitch application token service is temporarily unavailable.") from None
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch user profile lookup could not reach the API.") from None
        try:
            status = response.status_code
            if status == 401:
                self._tokens.invalidate(token)
                raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
            if status == 403:
                raise TwitchHelixAuthorizationError("Twitch application is not authorized to look up user profiles.")
            if status == 429:
                raise TwitchHelixRateLimitError("Twitch user profile lookup is rate limited.")
            if status in (408, 425) or status >= 500:
                raise TwitchHelixTransientError("Twitch user profile lookup is temporarily unavailable.")
            if status != 200:
                raise TwitchHelixRequestError("Twitch user profile lookup was rejected.")
            try:
                payload: Any = read_bounded_json(response, max_bytes=_MAX_RESPONSE_BYTES)
            except (ValueError, TypeError):
                raise TwitchHelixRequestError("Twitch user profile lookup returned invalid or oversized JSON.") from None
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch user profile response was interrupted.") from None
        finally:
            response.close()
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise TwitchHelixRequestError("Twitch user profile lookup returned an invalid response.")
        if len(payload["data"]) > len(login_values) + len(id_values):
            raise TwitchHelixRequestError("Twitch user profile lookup returned too many records.")
        requested_logins = {value.casefold() for value in login_values}
        requested_ids = set(id_values)
        seen_ids: set[str] = set()
        seen_logins: set[str] = set()
        profiles: list[TwitchUserProfile] = []
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch user profile lookup returned an invalid record.")
            # Deliberately whitelist public fields; email and deprecated view_count are ignored.
            try:
                profile = TwitchUserProfile(
                    user_id=item["id"], login=item["login"], display_name=item["display_name"],
                    broadcaster_type=item.get("broadcaster_type", ""),
                    description=item.get("description", ""),
                    profile_image_url=item.get("profile_image_url", ""),
                    offline_image_url=item.get("offline_image_url", ""),
                    created_at=item.get("created_at", ""),
                )
            except (KeyError, TypeError, ValueError):
                raise TwitchHelixRequestError("Twitch user profile lookup returned an invalid record.") from None
            if (profile.user_id in seen_ids or profile.login.casefold() in seen_logins
                    or (profile.user_id not in requested_ids
                        and profile.login.casefold() not in requested_logins)):
                raise TwitchHelixRequestError("Twitch user profile lookup returned an unexpected or duplicate record.")
            seen_ids.add(profile.user_id)
            seen_logins.add(profile.login.casefold())
            profiles.append(profile)
        return profiles

    def clear_user_profile_cache(self) -> None:
        """Clear the process-local public-profile cache, for explicit refresh workflows."""
        with self._profile_cache_lock:
            self._profile_cache.clear()
            self._profile_cache_revision += 1

    def _profile_cache_get(self, key: str) -> tuple[bool, TwitchUserProfile | None, int]:
        if self._profile_cache_ttl <= 0:
            with self._profile_cache_lock:
                return False, None, self._profile_cache_revision
        now = self._profile_cache_clock()
        with self._profile_cache_lock:
            entry = self._profile_cache.get(key)
            if entry is None:
                return False, None, self._profile_cache_revision
            expires_at, profile = entry
            if expires_at <= now:
                self._profile_cache.pop(key, None)
                return False, None, self._profile_cache_revision
            self._profile_cache.move_to_end(key)
            return True, profile, self._profile_cache_revision

    def _profile_cache_put(self, keys: Iterable[str], profile: TwitchUserProfile | None,
                           *, ttl: float | None = None, expected_revision: int) -> None:
        lifetime = self._profile_cache_ttl if ttl is None else ttl
        if lifetime <= 0:
            return
        expires_at = self._profile_cache_clock() + lifetime
        with self._profile_cache_lock:
            # Never let a slow earlier request repopulate entries after a newer
            # lookup or an explicit cache clear has already advanced the revision.
            if expected_revision != self._profile_cache_revision:
                return
            if profile is not None:
                # A profile can be renamed or an old login can be reassigned.
                # Remove aliases that conflict with its stable ID or current login.
                conflicting = {
                    cache_key for cache_key, (_, cached_profile) in self._profile_cache.items()
                    if cached_profile is not None and (
                        cached_profile.user_id == profile.user_id
                        or cached_profile.login.casefold() == profile.login.casefold()
                    )
                }
                conflicting.add("login:" + profile.login.casefold())
                for cache_key in conflicting:
                    self._profile_cache.pop(cache_key, None)
            for key in keys:
                self._profile_cache[key] = (expires_at, profile)
                self._profile_cache.move_to_end(key)
            while len(self._profile_cache) > self._profile_cache_max_entries:
                self._profile_cache.popitem(last=False)
            self._profile_cache_revision += 1

    def get_user_profile(self, *, login: str | None = None,
                         user_id: str | None = None) -> TwitchUserProfile | None:
        """Return one public profile with a bounded process-local freshness window.

        Positive results use the configured TTL; not-found results use a shorter
        five-second negative TTL. Failed/malformed/auth-denied requests are never
        cached. The cache is LRU-bounded and can be explicitly cleared.
        """
        if (login is None) == (user_id is None):
            raise ValueError("Supply exactly one Twitch login or user ID.")
        if login is not None:
            normalized = self._values([login], "login")[0]
            key = "login:" + normalized.casefold()
            selector = {"logins": [normalized]}
        else:
            normalized = self._values([user_id], "user ID")[0]
            key = "id:" + normalized
            selector = {"user_ids": [normalized]}
        found, cached, cache_revision = self._profile_cache_get(key)
        if found:
            return cached
        profiles = self.get_user_profiles(**selector)
        if len(profiles) > 1:
            raise TwitchHelixRequestError("Twitch returned an ambiguous user profile lookup.")
        profile = profiles[0] if profiles else None
        cache_keys = [key]
        if profile is not None:
            cache_keys.extend(("id:" + profile.user_id, "login:" + profile.login.casefold()))
            self._profile_cache_put(cache_keys, profile, expected_revision=cache_revision)
        else:
            self._profile_cache_put(
                cache_keys, None, ttl=min(self._profile_cache_ttl, 5.0),
                expected_revision=cache_revision,
            )
        return profile
