"""Secure Twitch user OAuth transaction and token lifecycle primitives.

This module deliberately has no web-server dependency. The HTTP callback and
dashboard integration are a later, separately tested layer.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
import re
import secrets
import stat
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

from twitch_credentials import read_twitch_credentials
from twitch_http import read_bounded_json

AUTHORIZE_URL = "https://id.twitch.tv/oauth2/authorize"
TOKEN_URL = "https://id.twitch.tv/oauth2/token"
REVOKE_URL = "https://id.twitch.tv/oauth2/revoke"
VALIDATE_URL = "https://id.twitch.tv/oauth2/validate"
REQUIRED_CHAT_SCOPES = frozenset({"user:read:chat", "user:write:chat"})
OPTIONAL_FOLLOW_SCOPES = frozenset({"moderator:read:followers"})
REQUESTED_CHAT_SCOPES = REQUIRED_CHAT_SCOPES | OPTIONAL_FOLLOW_SCOPES
REQUIRED_BROADCASTER_SCOPES = frozenset({
    "channel:read:subscriptions", "channel:read:redemptions", "channel:read:vips",
    "channel:manage:redemptions", "moderator:read:followers", "channel:moderate",
})
OPTIONAL_BROADCASTER_SCOPES = frozenset({"moderator:read:shoutouts", "channel:read:ads", "channel:manage:broadcast", "channel:manage:raids", "channel:manage:polls", "channel:manage:predictions", "clips:edit", "bits:read", "channel:read:hype_train", "channel:read:polls", "channel:read:predictions", "channel:read:goals", "channel:read:charity", "channel:read:guest_star", "moderation:read", "moderator:read:shield_mode", "moderator:read:suspicious_users", "moderator:read:unban_requests", "moderator:read:warnings"})
REQUESTED_BROADCASTER_SCOPES = REQUIRED_BROADCASTER_SCOPES | OPTIONAL_BROADCASTER_SCOPES
OPTIONAL_MODERATOR_SCOPES = frozenset({"user:manage:chat_color"})
# Single source of truth for the dashboard and headless runtime moderator grant.
REQUESTED_MODERATOR_SCOPES = frozenset({
    "moderator:manage:banned_users",
    "moderator:read:moderators",
    "moderator:manage:shoutouts",
    "moderator:manage:chat_messages",
    "moderator:read:chat_messages",
    "moderator:manage:announcements",
    "moderator:manage:chat_settings",
    "moderator:manage:shield_mode",
    "moderator:manage:blocked_terms",
    "moderator:manage:automod_settings",
    "moderator:manage:automod",
    # Read grants used by native EventSub subscriptions.
    "moderator:read:automod_settings",
    "moderator:read:shoutouts",
    "moderator:read:shield_mode",
    "moderator:read:suspicious_users",
    "moderator:read:unban_requests",
    "moderator:read:warnings",
    # Manage alternatives accepted by Twitch for these EventSub families.
    "moderator:manage:unban_requests",
    "moderator:manage:warnings",
    "moderator:manage:suspicious_users",
}) | OPTIONAL_MODERATOR_SCOPES
_TIMEOUT = (5, 15)
_MAX_TOKEN_BYTES = 32 * 1024
_MAX_TRANSACTION_BYTES = 16 * 1024
_TRANSACTION_PREFIX = "twitch-oauth-pending-"
_MAX_PENDING_TRANSACTIONS = 16
_TOKEN_FILE = "twitch-user-token.json"


def _close_response(response: Any) -> None:
    """Best-effort cleanup that must not override a completed OAuth response.

    Requests has already delivered the bounded response body before this runs.
    A cleanup exception must not turn a consumed, rotating refresh response
    into a retryable failure that leaves the old refresh token on disk.
    """
    try:
        response.close()
    except Exception:
        pass


def _valid_timeout_value(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return 0 < value <= threading.TIMEOUT_MAX


class TwitchUserOAuthError(RuntimeError):
    """Sanitized user OAuth failure."""


class TwitchUserOAuthTransientError(TwitchUserOAuthError):
    """Retryable OAuth transport or response-stream failure."""


def _atomic_private_json(path: Path, payload: dict[str, Any], max_bytes: int) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("OAuth storage must not be a symbolic link.")
    raw = (json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n").encode()
    if len(raw) > max_bytes:
        raise ValueError("OAuth storage exceeds its size limit.")
    fd, temporary = tempfile.mkstemp(prefix=".twitch-oauth-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        # The file contents are durable after the first fsync, but the rename
        # itself can still be lost on a host crash until the parent directory
        # entry is flushed. The temporary inode already has mode 0600, so avoid
        # a second path-based chmod that could follow a swapped directory entry.
        directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        directory_fd = None
        try:
            directory_fd = os.open(path.parent, directory_flags)
            os.fsync(directory_fd)
        except OSError:
            # Some mounted filesystems do not support directory fsync. Keep the
            # atomic replacement and private file intact on those platforms.
            pass
        finally:
            if directory_fd is not None:
                try:
                    os.close(directory_fd)
                except OSError:
                    # Directory-fd cleanup must not report a failed token
                    # write after the atomic replacement has succeeded.
                    pass
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _reject_oauth_json_constant(value: str):
    raise ValueError("OAuth storage contains a non-standard JSON constant.")


def _unique_oauth_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("OAuth storage contains duplicate JSON keys.")
        result[key] = value
    return result


def _read_private_json(path: Path, max_bytes: int) -> dict[str, Any] | None:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError("OAuth storage must be a regular, non-symlink file.") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > max_bytes:
            raise ValueError("OAuth storage file is invalid.")
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            raw = handle.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError("OAuth storage exceeds its size limit.")
        value = json.loads(
            raw.decode("utf-8"),
            parse_constant=_reject_oauth_json_constant,
            object_pairs_hook=_unique_oauth_json_object,
        )
        if not isinstance(value, dict):
            raise ValueError("OAuth storage has an invalid shape.")
        return value
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise ValueError("OAuth storage is unreadable.") from exc
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                # A read/validation error must remain the primary failure;
                # descriptor cleanup is best-effort just like token writes.
                pass


@contextmanager
def _exclusive_oauth_store_lock(path: Path, *, timeout: float = 5.0):
    """Serialize bounded transaction-store mutations across web workers."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise OSError("OAuth store lock is not a regular file.")
        os.fchmod(fd, 0o600)
    except OSError:
        if "fd" in locals():
            try:
                os.close(fd)
            except OSError:
                pass
        raise TwitchUserOAuthError(
            "Twitch authorization storage is busy or unavailable; retry shortly."
        ) from None
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TwitchUserOAuthError(
                        "Twitch authorization storage is busy; retry shortly."
                    ) from None
                time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
            except OSError:
                raise TwitchUserOAuthError(
                    "Twitch authorization storage lock failed; retry shortly."
                ) from None
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass


class TwitchOAuthTransactionStore:
    """Bounded, per-state, single-use OAuth state and PKCE transaction storage."""

    def __init__(self, data_dir: Path, *, clock=time.time, ttl_seconds: int = 600, prefix: str = _TRANSACTION_PREFIX):
        self.data_dir = Path(data_dir)
        self.clock = clock
        self.ttl_seconds = max(60, min(int(ttl_seconds), 900))
        if not isinstance(prefix, str) or not re.fullmatch(r"[a-z0-9-]{1,48}-", prefix):
            raise ValueError("OAuth transaction namespace is invalid.")
        self.prefix = prefix
        self._lock = threading.Lock()
        self._store_lock_path = self.data_dir / (self.prefix + "store.lock")

    def _path_for_state(self, state: str) -> Path:
        digest = hashlib.sha256(state.encode("utf-8")).hexdigest()
        return self.data_dir / f"{self.prefix}{digest}.json"

    def _validated_now(self, *, maximum: int = 253402300799) -> int:
        try:
            value = self.clock()
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or not 0 <= value <= maximum):
                raise ValueError("invalid clock value")
            return int(value)
        except Exception:
            raise TwitchUserOAuthTransientError(
                "Twitch authorization state expiry could not be checked; retry shortly."
            ) from None

    def _prune_expired_locked(self, now: int) -> list[Path]:
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        active = []
        pattern = re.compile(re.escape(self.prefix) + r"[0-9a-f]{64}\.json")
        wall_now = time.time()
        for claimed in self.data_dir.glob(self.prefix + "*.json.claimed-*"):
            try:
                if wall_now - claimed.stat().st_mtime > 900:
                    claimed.unlink(missing_ok=True)
            except OSError:
                continue
        for path in self.data_dir.glob(self.prefix + "*.json"):
            if not pattern.fullmatch(path.name):
                continue
            try:
                record = _read_private_json(path, _MAX_TRANSACTION_BYTES)
            except ValueError:
                # Pending state is disposable, single-use data. A corrupt or
                # replaced record must not block every future OAuth attempt.
                path.unlink(missing_ok=True)
                continue
            if (not isinstance(record, dict) or not isinstance(record.get("expires_at"), int)
                    or isinstance(record.get("expires_at"), bool)
                    or not 0 < record["expires_at"] <= 253402300799
                    or record["expires_at"] <= now):
                path.unlink(missing_ok=True)
            else:
                active.append(path)
        return active

    def create(self, *, session_binding: str) -> dict[str, str]:
        if not isinstance(session_binding, str) or not 32 <= len(session_binding) <= 256:
            raise ValueError("A strong dashboard session binding is required.")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        with self._lock, _exclusive_oauth_store_lock(self._store_lock_path):
            now = self._validated_now(maximum=253402300799 - self.ttl_seconds)
            active = self._prune_expired_locked(now)
            if len(active) >= _MAX_PENDING_TRANSACTIONS:
                raise TwitchUserOAuthError("Too many pending Twitch authorization attempts. Try again shortly.")
            _atomic_private_json(self._path_for_state(state), {
                "state": state,
                "verifier": verifier,
                "session_binding_hash": hashlib.sha256(session_binding.encode()).hexdigest(),
                "expires_at": now + self.ttl_seconds,
            }, _MAX_TRANSACTION_BYTES)
        return {"state": state, "code_challenge": challenge, "code_challenge_method": "S256"}

    def consume(self, *, state: str, session_binding: str) -> str:
        if (not isinstance(state, str) or not 32 <= len(state) <= 128
                or not isinstance(session_binding, str) or not 32 <= len(session_binding) <= 256):
            raise TwitchUserOAuthError("OAuth callback state is invalid or expired.")
        path = self._path_for_state(state)
        with self._lock, _exclusive_oauth_store_lock(self._store_lock_path):
            now = self._validated_now()
            try:
                record = _read_private_json(path, _MAX_TRANSACTION_BYTES)
            except ValueError:
                path.unlink(missing_ok=True)
                raise TwitchUserOAuthError(
                    "OAuth callback state is invalid or expired."
                ) from None
            if not isinstance(record, dict):
                raise TwitchUserOAuthError("OAuth callback state is invalid or expired.")
            expected_binding = hashlib.sha256(session_binding.encode()).hexdigest()
            stored_state = record.get("state")
            stored_binding = record.get("session_binding_hash")
            if (not isinstance(stored_state, str) or not secrets.compare_digest(stored_state, state)
                    or not isinstance(stored_binding, str)
                    or not secrets.compare_digest(stored_binding, expected_binding)):
                # A cross-session callback must not invalidate another session transaction.
                raise TwitchUserOAuthError("OAuth callback state is invalid or expired.")
            expires_at = record.get("expires_at")
            verifier = record.get("verifier")
            valid_verifier = (
                isinstance(verifier, str) and 43 <= len(verifier) <= 128
                and re.fullmatch(r"[A-Za-z0-9._~-]+", verifier) is not None
            )
            if (set(record) != {"state", "verifier", "session_binding_hash", "expires_at"}
                    or not isinstance(expires_at, int) or isinstance(expires_at, bool)
                    or not 0 < expires_at <= 253402300799
                    or expires_at <= now or not valid_verifier):
                path.unlink(missing_ok=True)
                raise TwitchUserOAuthError("OAuth callback state is invalid or expired.")
            # A process-local lock is insufficient when the web app runs with
            # multiple workers. Atomically rename the transaction out of its
            # public state path so only one worker can claim this callback.
            claimed = path.with_name(
                path.name + ".claimed-" + secrets.token_hex(8)
            )
            try:
                os.rename(path, claimed)
            except OSError:
                raise TwitchUserOAuthError(
                    "OAuth callback state is invalid or expired."
                ) from None
            try:
                return verifier
            finally:
                claimed.unlink(missing_ok=True)


class TwitchUserTokenStore:
    """Private atomic storage for rotating Twitch user access/refresh tokens."""

    def __init__(self, data_dir: Path, *, token_file: str = _TOKEN_FILE,
                 required_scopes: frozenset[str] = REQUIRED_CHAT_SCOPES,
                 authorization_scopes: frozenset[str] | None = None):
        if not isinstance(token_file, str) or not re.fullmatch(r"[a-z0-9-]{1,64}\.json", token_file):
            raise ValueError("Twitch token storage name is invalid.")
        if (not isinstance(required_scopes, frozenset)
                or len(required_scopes) > 64
                or _validated_scope_set(list(required_scopes)) is None):
            raise ValueError("Twitch required scopes are invalid.")
        if (authorization_scopes is not None
                and (not isinstance(authorization_scopes, frozenset)
                     or len(authorization_scopes) > 64
                     or not required_scopes.issubset(authorization_scopes)
                     or _validated_scope_set(list(authorization_scopes)) is None)):
            raise ValueError("Twitch authorization scopes are invalid.")
        self.path = Path(data_dir) / token_file
        self.required_scopes = required_scopes
        self.authorization_scopes = authorization_scopes
        self._lock = threading.RLock()

    def read(self) -> dict[str, Any] | None:
        with self._lock:
            record = _read_private_json(self.path, _MAX_TOKEN_BYTES)
            if record is None:
                return None
            required = {"access_token", "refresh_token", "expires_at", "scopes", "user_id", "login"}
            if (set(record) != required
                    or not all(isinstance(record.get(k), str) and record[k] for k in
                               ("access_token", "refresh_token", "user_id", "login"))
                    or any(len(record[key]) > 8192 for key in ("access_token", "refresh_token"))
                    or any(ord(ch) < 33 for key in
                           ("access_token", "refresh_token", "user_id", "login")
                           for ch in record[key])
                    or not _valid_twitch_identity(record.get("user_id"), record.get("login"))
                    or not isinstance(record.get("expires_at"), int)
                    or isinstance(record.get("expires_at"), bool)
                    or record["expires_at"] <= 0
                    or record["expires_at"] > 253402300799
                    or not isinstance(record.get("scopes"), list)
                    or len(record["scopes"]) > 64
                    or _validated_scope_set(record["scopes"]) is None
                    or record["scopes"] != sorted(set(record["scopes"]))):
                raise ValueError("Twitch user token storage has an invalid format.")
            return record

    def save(self, payload: object) -> None:
        """Persist credentials while excluding refresh/disconnect in all workers."""
        lock_path = self.path.with_name(self.path.name + ".lock")
        with _exclusive_oauth_store_lock(lock_path):
            self._save_locked(payload)

    def _save_locked(self, payload: object) -> None:
        if not isinstance(payload, dict) or set(payload) != {
            "access_token", "refresh_token", "expires_at", "scopes", "user_id", "login"
        }:
            raise ValueError("Twitch user token payload is invalid.")
        # Snapshot mutable caller-owned data before validating or writing it.
        # Otherwise a concurrent mutation of the scopes list or token fields
        # between validation and serialization could persist an unchecked pair.
        snapshot = {
            "access_token": payload.get("access_token"),
            "refresh_token": payload.get("refresh_token"),
            "expires_at": payload.get("expires_at"),
            "scopes": list(payload.get("scopes")) if isinstance(payload.get("scopes"), list) else payload.get("scopes"),
            "user_id": payload.get("user_id"),
            "login": payload.get("login"),
        }
        if any(not isinstance(snapshot.get(key), str) or not snapshot[key] or len(snapshot[key]) > 8192
               for key in ("access_token", "refresh_token")):
            raise ValueError("Twitch user token fields are invalid.")
        if not _valid_twitch_identity(snapshot.get("user_id"), snapshot.get("login")):
            raise ValueError("Twitch user identity fields are invalid.")
        if any(ord(ch) < 33 for key in ("access_token", "refresh_token", "user_id", "login") for ch in snapshot[key]):
            raise ValueError("Twitch user token fields are invalid.")
        if (not isinstance(snapshot.get("expires_at"), int) or isinstance(snapshot["expires_at"], bool)
                or snapshot["expires_at"] <= 0 or snapshot["expires_at"] > 253402300799
                or not isinstance(snapshot.get("scopes"), list)
                or len(snapshot["scopes"]) > 64
                or _validated_scope_set(snapshot["scopes"]) is None
                or snapshot["scopes"] != sorted(set(snapshot["scopes"]))):
            raise ValueError("Twitch user token metadata is invalid.")
        with self._lock:
            _atomic_private_json(self.path, snapshot, _MAX_TOKEN_BYTES)

    def _clear_locked(self) -> None:
        """Clear credentials when the caller already owns the OAuth store lock."""
        with self._lock:
            if self.path.is_symlink():
                raise ValueError("OAuth storage must not be a symbolic link.")
            self.path.unlink(missing_ok=True)

    def clear(self) -> None:
        """Clear credentials while excluding refreshes in every web worker."""
        lock_path = self.path.with_name(self.path.name + ".lock")
        with _exclusive_oauth_store_lock(lock_path):
            self._clear_locked()

    def status(self) -> dict[str, Any]:
        record = self.read()
        if record is None:
            return {"connected": False, "user_id": None, "login": None, "scopes": [],
                    "missing_required_scopes": sorted(self.required_scopes),
                    "missing_authorization_scopes": sorted(self.authorization_scopes or ())}
        return {
            "connected": True,
            "user_id": record["user_id"],
            "login": record["login"],
            "scopes": list(record["scopes"]),
            "missing_chat_scopes": sorted(REQUIRED_CHAT_SCOPES - set(record["scopes"])),
            "missing_required_scopes": sorted(self.required_scopes - set(record["scopes"])),
            "missing_authorization_scopes": sorted((self.authorization_scopes or frozenset()) - set(record["scopes"])),
        }


def _valid_twitch_identity(user_id: Any, login: Any) -> bool:
    return (
        isinstance(user_id, str)
        and re.fullmatch(r"[0-9]{1,32}", user_id) is not None
        and isinstance(login, str)
        and re.fullmatch(r"[A-Za-z0-9_]{1,25}", login) is not None
    )


def _validated_scope_set(value: Any) -> set[str] | None:
    if not isinstance(value, list) or len(value) > 128:
        return None
    result: set[str] = set()
    for scope in value:
        if not isinstance(scope, str) or re.fullmatch(r"[a-z0-9:_-]{1,128}", scope) is None or scope in result:
            return None
        result.add(scope)
    return result


class TwitchUserOAuthClient:
    """Authorization-code exchange, validation, refresh and revocation."""

    def __init__(self, data_dir: Path, *, session=None, clock=time.time,
                 token_file: str = _TOKEN_FILE,
                 required_scopes: frozenset[str] = REQUIRED_CHAT_SCOPES,
                 authorization_scopes: frozenset[str] | None = None):
        self.data_dir = Path(data_dir)
        self.session = session or requests.Session()
        self.clock = clock
        self.required_scopes = required_scopes
        self.authorization_scopes = authorization_scopes if authorization_scopes is not None else (
            REQUESTED_CHAT_SCOPES if required_scopes == REQUIRED_CHAT_SCOPES else required_scopes
        )
        if (not isinstance(required_scopes, frozenset)
                or len(required_scopes) > 64
                or _validated_scope_set(list(required_scopes)) is None
                or not isinstance(self.authorization_scopes, frozenset)
                or len(self.authorization_scopes) > 64
                or not required_scopes.issubset(self.authorization_scopes)
                or _validated_scope_set(list(self.authorization_scopes)) is None):
            raise ValueError("Twitch authorization scopes are invalid.")
        self.store = TwitchUserTokenStore(
            data_dir, token_file=token_file, required_scopes=required_scopes,
            authorization_scopes=self.authorization_scopes,
        )
        self._refresh_lock = threading.Lock()

    def authorization_url(self, *, redirect_uri: str, state: str, code_challenge: str, force_verify: bool = False) -> str:
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise TwitchUserOAuthError("Twitch application credentials are not configured.")
        if not isinstance(redirect_uri, str) or not redirect_uri.startswith(("http://", "https://")):
            raise ValueError("A registered absolute OAuth redirect URI is required.")
        if not isinstance(state, str) or len(state) < 32 or not isinstance(code_challenge, str) or len(code_challenge) != 43:
            raise ValueError("OAuth state and PKCE challenge are invalid.")
        query = urlencode({
            "client_id": credentials["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(sorted(self.authorization_scopes)),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        })
        if force_verify:
            query += "&" + urlencode({"force_verify": "true"})
        return AUTHORIZE_URL + "?" + query

    def exchange_code(self, *, code: str, redirect_uri: str, verifier: str) -> dict[str, Any]:
        # Authorization callbacks also replace the shared rotating token pair.
        # Use the same process- and worker-wide guard as refresh/revocation so
        # a callback cannot resurrect credentials after a disconnect in
        # another worker.
        with self._refresh_guard(_TIMEOUT, None):
            return self._exchange_code_locked(
                code=code, redirect_uri=redirect_uri, verifier=verifier,
            )

    def _exchange_code_locked(self, *, code: str, redirect_uri: str,
                              verifier: str) -> dict[str, Any]:
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise TwitchUserOAuthError("Twitch application credentials are not configured.")
        if not all(isinstance(value, str) and value for value in (code, redirect_uri, verifier)):
            raise ValueError("OAuth authorization response is incomplete.")
        try:
            response = self.session.post(TOKEN_URL, data={
                "client_id": credentials["client_id"], "client_secret": credentials["client_secret"],
                "code": code, "grant_type": "authorization_code", "redirect_uri": redirect_uri,
                "code_verifier": verifier,
            }, timeout=_TIMEOUT, stream=True)
            try:
                if response.status_code in (408, 425, 429) or response.status_code >= 500:
                    raise TwitchUserOAuthTransientError(
                        "Twitch authorization-code exchange is temporarily unavailable; retry the connection."
                    )
                if response.status_code != 200:
                    raise TwitchUserOAuthError("Twitch authorization-code exchange was rejected.")
                payload = read_bounded_json(response, max_bytes=_MAX_TOKEN_BYTES)
            finally:
                _close_response(response)
        except TwitchUserOAuthError:
            raise
        except requests.RequestException:
            raise TwitchUserOAuthTransientError("Twitch authorization-code exchange failed.") from None
        except (ValueError, TypeError, RecursionError):
            raise TwitchUserOAuthError("Twitch authorization-code exchange returned invalid data.") from None
        return self._validate_and_store(payload)

    @staticmethod
    def _request_timeout(timeout, timeout_provider=None):
        value = timeout_provider() if timeout_provider is not None else timeout
        if (not isinstance(value, tuple) or len(value) != 2
                or any(not _valid_timeout_value(item) for item in value)):
            raise ValueError("A positive OAuth HTTP timeout is required.")
        return value

    def _validate_and_store(self, payload: Any, *, timeout=_TIMEOUT,
                            timeout_provider=None, expected_user_id: str | None = None) -> dict[str, Any]:
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None or not isinstance(payload, dict):
            raise TwitchUserOAuthError("Twitch token response is invalid.")
        access = payload.get("access_token")
        refresh = payload.get("refresh_token")
        expires = payload.get("expires_in")
        scopes = payload.get("scope")
        token_scopes = _validated_scope_set(scopes)
        if (not isinstance(access, str) or not access or len(access) > 8192
                or not isinstance(refresh, str) or not refresh or len(refresh) > 8192
                or not isinstance(expires, int) or isinstance(expires, bool) or expires <= 0
                or expires > 31536000 or token_scopes is None):
            raise TwitchUserOAuthError("Twitch token response is invalid.")
        try:
            response = self.session.get(
                VALIDATE_URL, headers={"Authorization": "OAuth " + access},
                timeout=self._request_timeout(timeout, timeout_provider), stream=True,
            )
            try:
                if response.status_code in (408, 425, 429) or response.status_code >= 500:
                    raise TwitchUserOAuthTransientError(
                        "Twitch user token validation is temporarily unavailable."
                    )
                if response.status_code != 200:
                    raise TwitchUserOAuthError("Twitch user token validation failed.")
                validated = read_bounded_json(response, max_bytes=_MAX_TOKEN_BYTES)
            finally:
                _close_response(response)
        except TwitchUserOAuthError:
            raise
        except requests.RequestException:
            raise TwitchUserOAuthTransientError("Twitch user token validation failed.") from None
        except (ValueError, TypeError, RecursionError):
            raise TwitchUserOAuthError("Twitch user token validation returned invalid data.") from None
        validated_scopes = _validated_scope_set(validated.get("scopes")) if isinstance(validated, dict) else None
        if (not isinstance(validated, dict) or validated.get("client_id") != credentials["client_id"]
                or not _valid_twitch_identity(
                    validated.get("user_id"), validated.get("login"),
                )
                or validated_scopes is None
                or not self.required_scopes.issubset(validated_scopes)
                or not self.required_scopes.issubset(token_scopes)):
            raise TwitchUserOAuthError("Twitch account authorization is missing required permissions.")
        if expected_user_id is not None and validated["user_id"] != expected_user_id:
            self.store._clear_locked()
            raise TwitchUserOAuthError(
                "Twitch refreshed a different account; reconnect the bot account."
            )
        try:
            now = self.clock()
            if (isinstance(now, bool) or not isinstance(now, (int, float))
                    or not math.isfinite(now) or now < 0
                    or now > 253402300799 - expires):
                raise ValueError("Invalid OAuth clock value.")
            expires_at = int(now) + expires
        except Exception:
            raise TwitchUserOAuthTransientError(
                "Twitch user token expiry could not be established; retry shortly."
            ) from None
        record = {
            "access_token": access, "refresh_token": refresh,
            "expires_at": expires_at,
            "scopes": sorted(validated_scopes),
            "user_id": validated["user_id"], "login": validated["login"],
        }
        self.store._save_locked(record)
        return self.store.status()

    def get_valid_access_token(self) -> str:
        return self._get_valid_access_token(timeout=_TIMEOUT)

    def get_valid_access_token_with_timeout(self, timeout) -> str:
        """Refresh and validate using a caller-supplied bounded HTTP timeout."""
        if (not isinstance(timeout, tuple) or len(timeout) != 2
                or any(not _valid_timeout_value(value) for value in timeout)):
            raise ValueError("A positive OAuth HTTP timeout is required.")
        return self._get_valid_access_token(timeout=timeout)

    def get_valid_access_token_with_timeout_provider(self, timeout_provider) -> str:
        """Refresh and validate, asking for a fresh bounded timeout per HTTP request."""
        if not callable(timeout_provider):
            raise ValueError("An OAuth HTTP timeout provider is required.")
        return self._get_valid_access_token(timeout_provider=timeout_provider)

    @contextmanager
    def _refresh_guard(self, timeout, timeout_provider):
        # Waiting for another token operation is part of the caller's bounded
        # OAuth budget too. Never let a stalled refresh/revoke serialize every
        # caller indefinitely, including the default token API.
        lock_timeout = min(self._request_timeout(timeout, timeout_provider))
        if not self._refresh_lock.acquire(timeout=lock_timeout):
            raise TwitchUserOAuthTransientError(
                "Twitch user token refresh is busy; retry shortly."
            )
        lock_fd = None
        try:
            try:
                self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            except OSError:
                raise TwitchUserOAuthTransientError(
                    "Twitch user token storage is unavailable; retry shortly."
                ) from None
            lock_path = self.store.path.with_name(self.store.path.name + ".lock")
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0)
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                lock_fd = os.open(lock_path, flags, 0o600)
                lock_stat = os.fstat(lock_fd)
                if not stat.S_ISREG(lock_stat.st_mode):
                    raise OSError("OAuth lock is not a regular file.")
                os.fchmod(lock_fd, 0o600)
            except OSError:
                if lock_fd is not None:
                    try:
                        os.close(lock_fd)
                    except OSError:
                        pass
                    lock_fd = None
                raise TwitchUserOAuthTransientError(
                    "Twitch user token storage is busy or unavailable; retry shortly."
                ) from None
            deadline = time.monotonic() + lock_timeout
            while True:
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TwitchUserOAuthTransientError(
                            "Twitch user token refresh is busy; retry shortly."
                        ) from None
                    time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
                except OSError:
                    raise TwitchUserOAuthTransientError(
                        "Twitch user token storage lock failed; retry shortly."
                    ) from None
            yield
        finally:
            if lock_fd is not None:
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                except OSError:
                    pass
                try:
                    os.close(lock_fd)
                except OSError:
                    # File-descriptor cleanup must never mask a completed
                    # token rotation, revocation, or the primary operation error.
                    pass
            self._refresh_lock.release()

    def _get_valid_access_token(self, *, timeout=_TIMEOUT, timeout_provider=None) -> str:
        with self._refresh_guard(timeout, timeout_provider):
            record = self.store.read()
            if record is None:
                raise TwitchUserOAuthError("A Twitch bot account has not been connected.")
            try:
                now = self.clock()
                if (isinstance(now, bool) or not isinstance(now, (int, float))
                        or not math.isfinite(now) or now < 0 or now > 253402300799):
                    raise ValueError("Invalid OAuth clock value.")
                now = int(now)
            except Exception:
                raise TwitchUserOAuthTransientError(
                    "Twitch user token expiry could not be checked; retry shortly."
                ) from None
            if record["expires_at"] > now + 120:
                return record["access_token"]
            credentials = read_twitch_credentials(self.data_dir)
            if credentials is None:
                raise TwitchUserOAuthError("Twitch application credentials are not configured.")
            try:
                response = self.session.post(TOKEN_URL, data={
                    "client_id": credentials["client_id"], "client_secret": credentials["client_secret"],
                    "grant_type": "refresh_token", "refresh_token": record["refresh_token"],
                }, timeout=self._request_timeout(timeout, timeout_provider), stream=True)
                try:
                    if response.status_code == 400:
                        # Only invalidate local credentials when Twitch explicitly
                        # identifies the refresh grant as invalid. Other 400s can
                        # reflect request/application configuration problems.
                        try:
                            error_payload = read_bounded_json(
                                response, max_bytes=_MAX_TOKEN_BYTES,
                            )
                        except (ValueError, TypeError, RecursionError):
                            error_payload = {}
                        if not isinstance(error_payload, dict):
                            error_payload = {}
                        error_code = error_payload.get("error")
                        error_message = " ".join(str(error_payload.get(key, "")) for key in (
                            "message", "error_description",
                        )).lower()
                        if (isinstance(error_code, str) and error_code.lower() == "invalid_grant"
                                or "invalid_grant" in error_message
                                or "invalid refresh token" in error_message):
                            self.store._clear_locked()
                            raise TwitchUserOAuthError(
                                "Twitch refresh grant is no longer valid; reconnect the bot account."
                            )
                        raise TwitchUserOAuthError(
                            "Twitch rejected the refresh request; check application credentials."
                        )
                    if response.status_code in (408, 425, 429) or response.status_code >= 500:
                        raise TwitchUserOAuthTransientError(
                            "Twitch user token refresh is temporarily unavailable."
                        )
                    if response.status_code != 200:
                        raise TwitchUserOAuthError(
                            "Twitch user token refresh was rejected; check application credentials."
                        )
                    try:
                        payload = read_bounded_json(response, max_bytes=_MAX_TOKEN_BYTES)
                    except Exception:
                        # HTTP 200 means Twitch may already have rotated the
                        # refresh token. If its response cannot be consumed,
                        # the previously stored refresh token is no longer safe.
                        self.store._clear_locked()
                        raise TwitchUserOAuthError(
                            "Twitch rotated the bot token but its response could not be read; reconnect the bot account."
                        ) from None
                finally:
                    _close_response(response)
            except TwitchUserOAuthError:
                raise
            except requests.RequestException:
                raise TwitchUserOAuthTransientError("Twitch user token refresh failed.") from None
            except (ValueError, TypeError):
                raise TwitchUserOAuthError("Twitch user token refresh returned invalid data.") from None
            # Twitch rotates refresh tokens. Validate and atomically persist the
            # replacement pair before returning the new access token.
            try:
                self._validate_and_store(
                    payload, timeout=timeout, timeout_provider=timeout_provider,
                    expected_user_id=record["user_id"],
                )
            except Exception:
                # Twitch has already accepted the refresh and rotated its
                # refresh token. The old persisted pair is no longer a safe
                # retry credential if validation or local persistence fails.
                # This includes filesystem errors from the atomic token write.
                self.store._clear_locked()
                raise
            updated = self.store.read()
            if not updated:
                raise TwitchUserOAuthError("Twitch refreshed credentials could not be loaded.")
            return updated["access_token"]

    def revoke_and_clear(self) -> None:
        # Serialize revocation with refresh-token rotation. Otherwise a refresh
        # can replace the access token after this method reads it, allowing us
        # to revoke the stale token and then erase the newly rotated local pair.
        with self._refresh_guard(_TIMEOUT, None):
            record = self.store.read()
            if record is None:
                self.store._clear_locked()
                return
            credentials = read_twitch_credentials(self.data_dir)
            if credentials is None:
                raise TwitchUserOAuthError("Twitch application credentials are required to revoke the grant.")
            try:
                response = self.session.post(REVOKE_URL, data={
                    "client_id": credentials["client_id"], "token": record["access_token"],
                }, timeout=_TIMEOUT, stream=True)
                try:
                    if response.status_code in (408, 425, 429) or response.status_code >= 500:
                        raise TwitchUserOAuthTransientError(
                            "Twitch token revocation is temporarily unavailable; local credentials were retained."
                        )
                    if response.status_code not in (200, 204):
                        raise TwitchUserOAuthError("Twitch token revocation was rejected; local credentials were retained.")
                finally:
                    _close_response(response)
            except TwitchUserOAuthError:
                raise
            except requests.RequestException:
                raise TwitchUserOAuthTransientError(
                    "Twitch token revocation failed temporarily; local credentials were retained."
                ) from None
            self.store._clear_locked()
            return
