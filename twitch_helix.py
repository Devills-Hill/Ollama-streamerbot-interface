"""Native Twitch Helix user lookup using application access tokens."""
from __future__ import annotations

from typing import Any, Iterable

import requests

from provider_contracts import ViewerIdentity
from twitch_app_token import TwitchAppTokenProvider, TwitchTokenError

USERS_URL = "https://api.twitch.tv/helix/users"
_TIMEOUT = (5, 15)
_MAX_LOOKUPS = 100
_MAX_RESPONSE_BYTES = 1_048_576


class TwitchHelixError(RuntimeError):
    """Sanitized Helix API failure."""


class TwitchHelixAuthenticationError(TwitchHelixError):
    pass


class TwitchHelixRateLimitError(TwitchHelixError):
    pass


class TwitchHelixTransientError(TwitchHelixError):
    pass


class TwitchHelixRequestError(TwitchHelixError):
    pass


class TwitchHelixClient:
    def __init__(self, client_id: str, token_provider: TwitchAppTokenProvider, *, session=None):
        if not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 256:
            raise ValueError("A valid Twitch client ID is required.")
        self._client_id = client_id.strip()
        self._tokens = token_provider
        self._session = session or requests.Session()

    @staticmethod
    def _values(values: Iterable[str] | None, label: str) -> list[str]:
        if values is None:
            return []
        result = []
        for value in values:
            if not isinstance(value, str) or not value.strip() or len(value) > 256:
                raise ValueError(f"{label} values must be non-empty bounded strings.")
            result.append(value.strip())
        return result

    def get_users(self, *, logins: Iterable[str] | None = None,
                  user_ids: Iterable[str] | None = None) -> list[ViewerIdentity]:
        login_values = self._values(logins, "login")
        id_values = self._values(user_ids, "user ID")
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
            )
        except TwitchTokenError:
            raise
        except requests.RequestException:
            raise TwitchHelixTransientError("Twitch user lookup could not reach the API.") from None

        status = response.status_code
        if status == 401:
            self._tokens.invalidate()
            raise TwitchHelixAuthenticationError("Twitch application authorization was rejected.")
        if status == 429:
            raise TwitchHelixRateLimitError("Twitch user lookup is rate limited.")
        if status >= 500:
            raise TwitchHelixTransientError("Twitch user lookup is temporarily unavailable.")
        if status != 200:
            raise TwitchHelixRequestError("Twitch user lookup was rejected.")

        content = getattr(response, "content", None)
        if isinstance(content, (bytes, bytearray)) and len(content) > _MAX_RESPONSE_BYTES:
            raise TwitchHelixRequestError("Twitch user lookup returned an oversized response.")
        try:
            payload: Any = response.json()
        except (ValueError, TypeError):
            raise TwitchHelixRequestError("Twitch user lookup returned invalid JSON.") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise TwitchHelixRequestError("Twitch user lookup returned an invalid response.")
        if len(payload["data"]) > _MAX_LOOKUPS:
            raise TwitchHelixRequestError("Twitch user lookup returned too many records.")

        users = []
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise TwitchHelixRequestError("Twitch user lookup returned an invalid user record.")
            try:
                user_id = item["id"]
                login = item["login"]
                display_name = item["display_name"]
                users.append(ViewerIdentity(
                    provider="twitch-helix",
                    platform="twitch",
                    user_id=user_id,
                    login=login,
                    display_name=display_name,
                ))
            except (KeyError, TypeError, ValueError):
                raise TwitchHelixRequestError("Twitch user lookup returned an invalid user record.") from None
        return users

    def resolve_viewer(self, login: str) -> ViewerIdentity | None:
        if not isinstance(login, str) or not login.strip():
            raise ValueError("A Twitch login is required.")
        users = self.get_users(logins=[login.strip()])
        if not users:
            return None
        if len(users) != 1:
            raise TwitchHelixRequestError("Twitch returned an ambiguous user lookup.")
        return users[0]
