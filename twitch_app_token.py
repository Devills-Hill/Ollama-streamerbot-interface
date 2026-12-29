"""In-memory Twitch application access-token lifecycle.

Uses the Client Credentials grant for server-to-server Helix calls. Tokens are
never persisted or returned in diagnostics. A cached token is reused only
until a safety-adjusted monotonic expiry; failures expose no response body.
"""
from __future__ import annotations

import math
import re
import threading
import time
from typing import Callable, Any

import requests

from twitch_credentials import read_twitch_credentials
from twitch_http import read_bounded_json

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
_TOKEN_TIMEOUT = (5, 15)
_EXPIRY_SKEW_SECONDS = 60
_MAX_TOKEN_LIFETIME_SECONDS = 31_536_000
_BEARER_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9._~+/-]+=*")


class TwitchTokenError(RuntimeError):
    """Sanitized token acquisition failure."""


class TwitchTokenTransientError(TwitchTokenError):
    """Token acquisition failed temporarily and may succeed on a later request."""


class TwitchAppTokenProvider:
    def __init__(
        self,
        data_dir,
        *,
        session=None,
        environ: dict[str, str] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._data_dir = data_dir
        self._session = session or requests.Session()
        self._environ = environ
        self._clock = clock
        self._lock = threading.Lock()
        self._token: str | None = None
        self._expires_at = 0.0
        self._credential_fingerprint: tuple[str, str] | None = None

    def invalidate(self, rejected_token: str | None = None) -> None:
        """Invalidate the cache, optionally only when it still holds a rejected token.

        A delayed 401 for an older request must not evict a newer token acquired
        concurrently by another request. Omitting the argument retains the
        unconditional administrative invalidation behavior.
        """
        with self._lock:
            if rejected_token is not None and self._token != rejected_token:
                return
            self._token = None
            self._expires_at = 0.0
            self._credential_fingerprint = None

    def get_access_token(self) -> str:
        # Keep acquisition serialized so simultaneous Helix requests do not
        # trigger a burst of identical token requests.
        with self._lock:
            credentials = read_twitch_credentials(self._data_dir, environ=self._environ)
            if credentials is None:
                raise TwitchTokenError("Twitch application credentials are not configured.")
            fingerprint = (credentials["client_id"], credentials["client_secret"])
            try:
                now = self._clock()
                if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
                    raise ValueError("Invalid monotonic clock value.")
                now = float(now)
            except Exception:
                raise TwitchTokenError("Twitch token cache clock is unavailable.") from None
            if (self._token and self._credential_fingerprint == fingerprint
                    and now < self._expires_at):
                return self._token

            self._token = None
            self._expires_at = 0.0
            try:
                response = self._session.post(
                    TOKEN_URL,
                    data={
                        "client_id": credentials["client_id"],
                        "client_secret": credentials["client_secret"],
                        "grant_type": "client_credentials",
                    },
                    timeout=_TOKEN_TIMEOUT,
                    stream=True,
                )
                try:
                    if response.status_code in (408, 425, 429) or response.status_code >= 500:
                        raise TwitchTokenTransientError("Twitch token service is temporarily unavailable.")
                    if response.status_code != 200:
                        raise TwitchTokenError("Twitch token endpoint rejected the application credentials.")
                    payload: Any = read_bounded_json(response, 32 * 1024)
                finally:
                    response.close()
            except TwitchTokenError:
                raise
            except requests.RequestException:
                raise TwitchTokenTransientError("Twitch token service could not be reached.") from None
            except (ValueError, TypeError):
                raise TwitchTokenError("Twitch token acquisition failed.") from None

            if not isinstance(payload, dict):
                raise TwitchTokenError("Twitch token endpoint returned an invalid response.")
            token = payload.get("access_token")
            expires_in = payload.get("expires_in")
            token_type = payload.get("token_type")
            if (not isinstance(token, str) or not token or len(token) > 8192
                    or _BEARER_TOKEN_PATTERN.fullmatch(token) is None
                    or not isinstance(expires_in, int) or isinstance(expires_in, bool)
                    or not _EXPIRY_SKEW_SECONDS < expires_in <= _MAX_TOKEN_LIFETIME_SECONDS
                    or not isinstance(token_type, str) or token_type.casefold() != "bearer"):
                raise TwitchTokenError("Twitch token endpoint returned an invalid response.")

            self._token = token
            # Anchor expiry to the timestamp sampled before the HTTP request. A
            # second injected-clock read could fail after Twitch has issued a token.
            # Anchoring earlier is conservative by the duration of the request.
            self._expires_at = now + expires_in - _EXPIRY_SKEW_SECONDS
            self._credential_fingerprint = fingerprint
            return token
