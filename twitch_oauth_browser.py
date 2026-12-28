"""Strict browser-boundary primitives for the Twitch OAuth callback.

No HTTP framework or application configuration is imported here. Route handlers
must supply a redirect URI from trusted configuration and enforce the existing
local-Host/authentication/origin checks before using these helpers.
"""
from __future__ import annotations

import http.cookies
import ipaddress
import re
import secrets
from urllib.parse import parse_qs, urlsplit, urlunsplit

SESSION_COOKIE_NAME = "twitch_oauth_session"
SESSION_COOKIE_PATH = "/api/v1/twitch/oauth"
SESSION_COOKIE_MAX_AGE = 900
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
_STATE_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
_CODE_RE = re.compile(r"^[\x21-\x7e]{1,2048}$")
_ERROR_RE = re.compile(r"^[a-zA-Z0-9_.-]{1,128}$")
_SCOPE_RE = re.compile(r"^[A-Za-z0-9:_-]*(?: [A-Za-z0-9:_-]+)*$")


class TwitchOAuthBrowserError(ValueError):
    """Malformed or unsafe browser OAuth request."""


def new_session_binding() -> str:
    """Return a 256-bit opaque value suitable for an HttpOnly cookie."""
    return secrets.token_urlsafe(32)


def validate_session_binding(value: object) -> str:
    if not isinstance(value, str) or not _SESSION_RE.fullmatch(value):
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.")
    return value


def session_cookie_header(value: str, *, secure: bool = False, max_age: int = SESSION_COOKIE_MAX_AGE) -> str:
    validate_session_binding(value)
    if not isinstance(secure, bool):
        raise ValueError("Cookie Secure policy must be explicitly configured.")
    if not isinstance(max_age, int) or isinstance(max_age, bool) or not 60 <= max_age <= 900:
        raise ValueError("OAuth session cookie lifetime is outside the permitted range.")
    parts = [
        f"{SESSION_COOKIE_NAME}={value}",
        f"Path={SESSION_COOKIE_PATH}",
        f"Max-Age={max_age}",
        "HttpOnly",
        "SameSite=Lax",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def clear_session_cookie_header(*, secure: bool = False) -> str:
    if not isinstance(secure, bool):
        raise ValueError("Cookie Secure policy must be explicitly configured.")
    parts = [
        f"{SESSION_COOKIE_NAME}=",
        f"Path={SESSION_COOKIE_PATH}",
        "Max-Age=0",
        "HttpOnly",
        "SameSite=Lax",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def read_session_binding(cookie_headers: object) -> str:
    """Read exactly one session cookie; duplicate Cookie headers/names fail closed."""
    if isinstance(cookie_headers, str):
        headers = [cookie_headers]
    elif isinstance(cookie_headers, (list, tuple)) and all(isinstance(v, str) for v in cookie_headers):
        headers = list(cookie_headers)
    else:
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.")
    if len(headers) != 1 or len(headers[0]) > 8192:
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.")
    cookie_parts = [part.strip() for part in headers[0].split(";")]
    named_parts = [part for part in cookie_parts if part.split("=", 1)[0].strip() == SESSION_COOKIE_NAME]
    if len(named_parts) != 1:
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.")
    parsed = http.cookies.SimpleCookie()
    try:
        parsed.load(headers[0])
    except http.cookies.CookieError:
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.") from None
    if SESSION_COOKIE_NAME not in parsed:
        raise TwitchOAuthBrowserError("Twitch OAuth browser session is missing or invalid.")
    return validate_session_binding(parsed[SESSION_COOKIE_NAME].value)


def resolve_redirect_uri(configured: object, origin: object) -> str:
    """Use configured callback, or infer a localhost callback for a local dashboard."""
    if isinstance(configured, str) and configured.strip():
        return validate_redirect_uri(configured.strip())
    if not isinstance(origin, str) or len(origin) > 512:
        raise TwitchOAuthBrowserError("Twitch OAuth callback is not configured. Open the dashboard on the Docker host using http://localhost:8000.")
    try:
        parsed = urlsplit(origin)
        hostname = (parsed.hostname or "").rstrip(".").casefold()
        port = parsed.port
    except ValueError:
        raise TwitchOAuthBrowserError("Twitch OAuth dashboard origin is invalid.") from None
    if (parsed.scheme != "http" or not hostname or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)):
        raise TwitchOAuthBrowserError("Automatic Twitch OAuth requires the dashboard to be opened at http://localhost:8000 on the Docker host.")
    try:
        address = ipaddress.ip_address(hostname)
        is_loopback = address.is_loopback
    except ValueError:
        is_loopback = hostname == "localhost"
    if not is_loopback:
        raise TwitchOAuthBrowserError("Automatic Twitch OAuth only works when this browser opens the dashboard on the Docker host at localhost. For another device, configure a supported HTTPS callback or use the dashboard on the Docker host.")
    netloc = parsed.netloc
    return validate_redirect_uri(urlunsplit(("http", netloc, "/api/v1/twitch/oauth/callback", "", "")))


def validate_redirect_uri(value: object) -> str:
    """Validate a fixed local callback URI; caller must retain/use this exact value."""
    if not isinstance(value, str) or len(value) > 512:
        raise TwitchOAuthBrowserError("Configured Twitch OAuth redirect URI is invalid.")
    try:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").rstrip(".").casefold()
        port = parsed.port
    except ValueError:
        raise TwitchOAuthBrowserError("Configured Twitch OAuth redirect URI is invalid.") from None
    if (parsed.scheme not in {"http", "https"} or not hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path != "/api/v1/twitch/oauth/callback"
            or (port is not None and not 1 <= port <= 65535)):
        raise TwitchOAuthBrowserError("Configured Twitch OAuth redirect URI is invalid.")
    if hostname not in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}:
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            raise TwitchOAuthBrowserError(
                "Twitch OAuth redirect URI must use localhost, a private LAN IP, or the configured Docker host."
            ) from None
        if not (address.is_private or address.is_loopback):
            raise TwitchOAuthBrowserError(
                "Twitch OAuth redirect URI must use a private LAN or loopback address."
            )
    return value


def parse_callback_query(query: object) -> dict[str, str]:
    """Strictly parse raw URL query before consuming state or exchanging a code."""
    if not isinstance(query, str) or len(query) > 8192:
        raise TwitchOAuthBrowserError("Twitch OAuth callback is invalid.")
    try:
        values = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=5)
    except (ValueError, UnicodeError):
        raise TwitchOAuthBrowserError("Twitch OAuth callback is invalid.") from None
    if set(values) - {"code", "state", "error", "error_description", "scope"}:
        raise TwitchOAuthBrowserError("Twitch OAuth callback contains unsupported parameters.")
    if any(len(items) != 1 for items in values.values()):
        raise TwitchOAuthBrowserError("Twitch OAuth callback contains duplicate parameters.")
    # Twitch includes granted scopes on successful authorization-code callbacks.
    # Validate the browser value, but use the token response as permission authority.
    if "scope" in values:
        scope = values["scope"][0]
        if len(scope) > 2048 or (scope and not _SCOPE_RE.fullmatch(scope)):
            raise TwitchOAuthBrowserError("Twitch OAuth callback scope is invalid.")
    if "state" not in values or not _STATE_RE.fullmatch(values["state"][0]):
        raise TwitchOAuthBrowserError("Twitch OAuth callback state is invalid.")
    if "error" in values:
        if "code" in values or not _ERROR_RE.fullmatch(values["error"][0]):
            raise TwitchOAuthBrowserError("Twitch OAuth callback error response is invalid.")
        description = values.get("error_description", [""])[0]
        if len(description) > 512 or any(ord(ch) < 32 for ch in description):
            raise TwitchOAuthBrowserError("Twitch OAuth callback error response is invalid.")
        # Do not surface provider-supplied descriptions to logs or browser output.
        return {"state": values["state"][0], "error": values["error"][0]}
    if "error_description" in values or "code" not in values or not _CODE_RE.fullmatch(values["code"][0]):
        raise TwitchOAuthBrowserError("Twitch OAuth callback is incomplete.")
    return {"state": values["state"][0], "code": values["code"][0]}
