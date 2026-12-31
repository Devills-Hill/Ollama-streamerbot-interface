"""Native Twitch Helix chat delivery using the authorized bot user token."""
from __future__ import annotations

from typing import Any
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import json
import os
import fcntl
import stat
import tempfile
import time
import threading
from pathlib import Path

import requests
import re

from provider_contracts import DeliveryResult, OutboundMessage
from twitch_user_oauth import TwitchUserOAuthError, TwitchUserOAuthTransientError
from twitch_http import read_bounded_json

SEND_CHAT_URL = "https://api.twitch.tv/helix/chat/messages"
_TIMEOUT = (5, 15)
_MAX_RESPONSE_BYTES = 64 * 1024
_MAX_MESSAGE_LENGTH = 500


def _header_value(headers, name):
    """Read an HTTP header without assuming a case-insensitive mapping."""
    if headers is None:
        return None
    getter = getattr(headers, "get", None)
    if callable(getter):
        value = getter(name)
        if value is not None:
            return value
    items = getattr(headers, "items", None)
    if callable(items):
        for key, value in items():
            if isinstance(key, str) and key.casefold() == name.casefold():
                return value
    return None


class TwitchChatSendError(RuntimeError):
    """Sanitized native chat delivery failure."""


class TwitchChatSender:
    """Transport-only Helix sender; runtime policy gates remain authoritative."""

    def __init__(self, client_id: str, token_provider: Any, broadcaster_user_id: str, *, broadcaster_token_provider: Any | None = None, session=None, metrics_path: str | Path | None = None):
        values = (client_id, broadcaster_user_id)
        if any(
            not isinstance(value, str) or not value.strip() or len(value) > 256
            or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)
            for value in values
        ):
            raise ValueError("A valid Twitch client ID and broadcaster ID are required.")
        if not callable(getattr(token_provider, "get_valid_access_token", None)):
            raise ValueError("A Twitch user-token provider is required.")
        self.client_id = client_id.strip()
        if (broadcaster_token_provider is not None and not callable(getattr(broadcaster_token_provider, "get_valid_access_token", None))):
            raise ValueError("A Twitch broadcaster user-token provider is required.")
        self.token_provider = token_provider
        self.broadcaster_token_provider = broadcaster_token_provider
        # The provider adapter binds this to the bot identity used by its
        # EventSub session. A later OAuth account switch must not silently
        # make Helix replies originate from a different bot.
        self._expected_bot_user_id: str | None = None
        self.broadcaster_user_id = broadcaster_user_id.strip()
        self.session = session or requests.Session()
        self._cooldown_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._fallback_rate_limit_delay = 1.0
        self._delivery_metrics_lock = threading.Lock()
        self._delivery_metrics_path = Path(metrics_path) if metrics_path is not None else None
        self._delivery_metrics = self._load_delivery_metrics()
        # Confirmed sends remain visible in this process even when durable
        # metrics storage is temporarily unavailable. Pending deltas are
        # merged into the next successful atomic write.
        self._pending_delivery_metrics = self._empty_delivery_metrics()
        # Serialize the cooldown check and provider request as one operation.
        # Otherwise concurrent callers can all pass the check before one
        # receives a 429 and establishes the shared cooldown.
        self._send_lock = threading.Lock()

    def bind_bot_identity(self, bot_user_id: str) -> None:
        """Pin chat sends to the bot identity used by the active EventSub session."""
        if (not isinstance(bot_user_id, str) or not bot_user_id.strip()
                or len(bot_user_id) > 256 or not bot_user_id.isascii()
                or any(ord(char) < 33 or ord(char) > 126 for char in bot_user_id)):
            raise ValueError("A valid Twitch bot user ID is required.")
        with self._send_lock:
            if (self._expected_bot_user_id is not None
                    and self._expected_bot_user_id != bot_user_id):
                raise RuntimeError("Twitch chat sender is already bound to another bot identity.")
            self._expected_bot_user_id = bot_user_id

    def cooldown_health(self) -> dict[str, object]:
        """Return bounded, identity-free diagnostics for the sender-wide cooldown."""
        with self._cooldown_lock:
            remaining = max(0.0, self._cooldown_until - time.monotonic())
        return {
            "active": remaining > 0,
            # Preserve the active/remaining invariant after rounding: a
            # positive cooldown must never be reported as active for 0.0s.
            "remaining_seconds": max(0.1, round(remaining, 1)) if remaining > 0 else 0.0,
        }

    @staticmethod
    def _empty_delivery_metrics() -> dict[str, int]:
        return {
            "attempts": 0, "sent": 0, "rejected": 0,
            "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
        }

    def _load_delivery_metrics(self) -> dict[str, int]:
        path = self._delivery_metrics_path
        if path is None:
            return self._empty_delivery_metrics()
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            descriptor = os.open(path, flags)
        except FileNotFoundError:
            return self._empty_delivery_metrics()
        except OSError:
            return self._empty_delivery_metrics()
        try:
            metadata = os.fstat(descriptor)
            if (not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 4096
                    or metadata.st_mode & 0o077):
                return self._empty_delivery_metrics()
            with os.fdopen(descriptor, "rb") as handle:
                descriptor = -1
                def reject_duplicate_keys(pairs):
                    parsed = {}
                    for key, value in pairs:
                        if key in parsed:
                            raise ValueError("Duplicate Twitch chat metrics key.")
                        parsed[key] = value
                    return parsed

                raw = json.loads(
                    handle.read(4097).decode("utf-8"),
                    object_pairs_hook=reject_duplicate_keys,
                    parse_constant=lambda value: (_ for _ in ()).throw(
                        ValueError("Non-standard JSON numeric constant.")
                    ),
                )
        except (OSError, ValueError, UnicodeError, TypeError, RecursionError):
            return self._empty_delivery_metrics()
        finally:
            if descriptor >= 0:
                os.close(descriptor)
        empty = self._empty_delivery_metrics()
        if not isinstance(raw, dict) or set(raw) != set(empty):
            return empty
        if any(type(value) is not int or value < 0 or value > 2147483647 for value in raw.values()):
            return empty
        if raw["attempts"] != sum(raw[name] for name in raw if name != "attempts"):
            return empty
        return dict(raw)

    def _record_pending_delivery_metric(self, status: str) -> None:
        if status not in self._pending_delivery_metrics:
            return
        if (self._pending_delivery_metrics["attempts"] < 2147483647
                and self._pending_delivery_metrics[status] < 2147483647):
            self._pending_delivery_metrics["attempts"] += 1
            self._pending_delivery_metrics[status] += 1

    def _persist_delivery_metrics(self, status: str) -> bool:
        path = self._delivery_metrics_path
        if path is None:
            return False
        # Record the authoritative provider result before attempting I/O. If
        # persistence fails, delivery_health still reports the confirmed send
        # and a later successful write can merge this pending delta.
        self._record_pending_delivery_metric(status)
        temporary = None
        lock_descriptor = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            lock_path = path.with_name(path.name + ".lock")
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
            lock_descriptor = os.open(lock_path, flags, 0o600)
            metadata = os.fstat(lock_descriptor)
            if not stat.S_ISREG(metadata.st_mode):
                raise OSError("Delivery metrics lock is not a regular file.")
            os.fchmod(lock_descriptor, 0o600)
            fcntl.flock(lock_descriptor, fcntl.LOCK_EX)
            # Merge this worker's unsaved confirmed deliveries with the latest
            # committed aggregate only after acquiring the cross-worker lock.
            merged = self._load_delivery_metrics()
            for key, value in self._pending_delivery_metrics.items():
                merged[key] = min(2147483647, merged[key] + value)
            descriptor, temporary = tempfile.mkstemp(
                prefix=".twitch-chat-metrics-", suffix=".tmp", dir=path.parent,
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                os.fchmod(handle.fileno(), 0o600)
                json.dump(merged, handle, separators=(",", ":"), sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
            temporary = None
            self._delivery_metrics = merged
            self._pending_delivery_metrics = self._empty_delivery_metrics()
            return True
        except Exception:
            # Ordinary telemetry I/O failures must not alter a confirmed
            # provider delivery. BaseException subclasses such as
            # KeyboardInterrupt/SystemExit are deliberately allowed through.
            return False
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
            if lock_descriptor is not None:
                try:
                    fcntl.flock(lock_descriptor, fcntl.LOCK_UN)
                except OSError:
                    pass
                try:
                    os.close(lock_descriptor)
                except OSError:
                    pass

    def delivery_health(self) -> dict[str, int]:
        """Return the latest persisted aggregate without message or account data."""
        with self._delivery_metrics_lock:
            # Sender instances are long-lived and each backend worker owns its
            # own instance. Refresh the read-only dashboard view so it sees
            # increments committed by sibling workers after this instance was
            # constructed. Atomic replacement makes each read a whole snapshot.
            latest = self._load_delivery_metrics()
            if latest["attempts"] >= self._delivery_metrics["attempts"]:
                self._delivery_metrics = latest
            reported = dict(self._delivery_metrics)
            for key, value in self._pending_delivery_metrics.items():
                reported[key] = min(2147483647, reported[key] + value)
            return reported

    def send_chat(self, message: OutboundMessage) -> DeliveryResult:
        with self._send_lock:
            result = self._send_chat_serialized(message)
            if isinstance(result, DeliveryResult):
                with self._delivery_metrics_lock:
                    try:
                        if self._delivery_metrics_path is None:
                            # Without durable storage this instance is the
                            # entire metrics authority, so retain local counts.
                            if self._delivery_metrics["attempts"] < 2147483647:
                                self._delivery_metrics["attempts"] += 1
                                if result.status in self._delivery_metrics:
                                    self._delivery_metrics[result.status] += 1
                        else:
                            # Durable mode applies the delta only after taking
                            # the cross-worker file lock and merging the latest
                            # committed snapshot. Never advance the local cache
                            # before persistence: a failed write would make
                            # later dashboard reads ignore newer sibling data.
                            self._persist_delivery_metrics(result.status)
                    except Exception:
                        # The provider result is authoritative. A metrics
                        # adapter failure must not turn a confirmed public
                        # send into an apparent failure. Process-control
                        # exceptions still propagate to the caller.
                        pass
            return result

    def _send_chat_serialized(self, message: OutboundMessage) -> DeliveryResult:
        if not isinstance(message, OutboundMessage):
            raise TypeError("message must be an OutboundMessage.")
        if message.platform.casefold() != "twitch":
            return DeliveryResult("twitch", message.platform, "permanent_failure",
                                  detail="Native Twitch sender only supports Twitch chat.")
        # Threaded replies are bound to the exact channel identity verified
        # by the action executor. Never let a valid message ID be replayed
        # against a different channel or an unbound sender configuration.
        if message.reply_parent_message_id is not None:
            if message.reply_channel_id != self.broadcaster_user_id:
                return DeliveryResult(
                    "twitch", "twitch", "rejected",
                    detail="Twitch reply context must identify the configured broadcaster channel.",
                )
        elif message.reply_channel_id is not None:
            return DeliveryResult(
                "twitch", "twitch", "rejected",
                detail="Twitch reply channel context requires a parent message ID.",
            )
        # A 429 cooldown applies to this sender/account, not just the request
        # that received it. Avoid hammering Helix while the provider window is
        # still closed; the caller receives the remaining delay as metadata.
        with self._cooldown_lock:
            remaining = max(0.0, self._cooldown_until - time.monotonic())
        if remaining > 0:
            seconds = max(1, int(remaining + 0.999))
            return DeliveryResult(
                "twitch", "twitch", "retryable_failure",
                detail=f"Twitch chat rate limit cooldown is active; retry after approximately {seconds} seconds.",
                retry_after_seconds=min(86400.0, remaining),
            )
        if len(message.message) > _MAX_MESSAGE_LENGTH:
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="Twitch chat message exceeds the platform limit.")
        parent_message_id = message.reply_parent_message_id
        if parent_message_id is not None and (
                not isinstance(parent_message_id, str)
                or not parent_message_id
                or len(parent_message_id) > 256
                or not parent_message_id.isascii()
                or any(ord(char) < 33 or ord(char) > 126 for char in parent_message_id)):
            return DeliveryResult("twitch", "twitch", "rejected",
                                  detail="Twitch reply parent message ID is invalid.")
        # Fallback is an explicit opt-in and is considered only for a
        # definitive pre-send account-unavailable condition. Once POST begins,
        # the selected identity is fixed and no second send is ever attempted.
        requested_bot = message.bot
        selections = [(requested_bot, self.token_provider if requested_bot else self.broadcaster_token_provider)]
        selected_status = None
        fallback_reason = None
        primary_provider = selections[0][1]
        if primary_provider is None:
            fallback_reason = "account_unavailable"
        else:
            try:
                selected_status = primary_provider.store.status()
                if isinstance(selected_status, dict) and selected_status.get("connected") is not True:
                    fallback_reason = "account_disconnected"
                elif (isinstance(selected_status, dict)
                      and isinstance(selected_status.get("scopes"), (list, tuple))
                      and "user:write:chat" not in selected_status.get("scopes", [])):
                    fallback_reason = "chat_scope_missing"
            except Exception:
                # Corrupt/unreadable authorization state is not a safe fallback trigger.
                selected_status = None
        if message.allow_sender_fallback and fallback_reason is not None:
            alternate_bot = not requested_bot
            alternate = self.token_provider if alternate_bot else self.broadcaster_token_provider
            selections.append((alternate_bot, alternate))
        selected_index = 1 if len(selections) > 1 else 0
        bot_identity, token_provider = selections[selected_index]
        account_label = "bot" if bot_identity else "broadcaster"
        if token_provider is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"The Twitch {account_label} account is not connected for chat sending.")
        try:
            status = token_provider.store.status()
            if not isinstance(status, dict):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"Twitch {account_label} authorization metadata is unavailable.")
            sender_user_id = status.get("user_id")
            scopes = status.get("scopes")
            expected_user_id = (
                self._expected_bot_user_id if bot_identity else self.broadcaster_user_id
            )
            if (status.get("connected") is not True or not isinstance(sender_user_id, str)
                    or not sender_user_id.strip() or len(sender_user_id) > 256
                    or (expected_user_id is not None and sender_user_id != expected_user_id)):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"The selected Twitch {account_label} account is not connected or does not match the channel.")
            if (not isinstance(scopes, (list, tuple)) or any(not isinstance(scope, str) for scope in scopes)
                    or "user:write:chat" not in scopes):
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"The selected Twitch {account_label} account lacks chat-send permission.")
            token = token_provider.get_valid_access_token()
            if not isinstance(token, str) or not token.strip():
                return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"Twitch {account_label} authorization returned an unusable access token.")
            # OAuth refresh/reconnect can replace the persisted account while
            # this send is preparing. Re-read the identity after token
            # acquisition so sender_id can never be paired with a token from
            # a different Twitch account (Helix rejects that with 401).
            refreshed_status = token_provider.store.status()
            if (not isinstance(refreshed_status, dict)
                    or refreshed_status.get("connected") is not True
                    or refreshed_status.get("user_id") != sender_user_id
                    or not isinstance(refreshed_status.get("scopes"), (list, tuple))
                    or "user:write:chat" not in refreshed_status.get("scopes", [])):
                return DeliveryResult(
                    "twitch", "twitch", "permanent_failure",
                    detail=f"The selected Twitch {account_label} account changed during authorization; reconnect it before sending.",
                )
        except TwitchUserOAuthTransientError:
            return DeliveryResult("twitch", "twitch", "retryable_failure", detail=f"Twitch {account_label} authorization is temporarily unavailable.")
        except TwitchUserOAuthError:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"Twitch {account_label} authorization is unavailable.")
        except (OSError, ValueError):
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"Twitch {account_label} authorization storage is unavailable or invalid.")
        except Exception:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail=f"Twitch {account_label} authorization could not be validated.")
        try:
            response = self.session.post(
                SEND_CHAT_URL,
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                json={
                    "broadcaster_id": self.broadcaster_user_id,
                    "sender_id": sender_user_id,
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
                return DeliveryResult(
                    "twitch", "twitch", "permanent_failure",
                    detail=f"Twitch rejected the selected {account_label} account authorization.",
                )
            if status_code == 403:
                # Helix authorization failures are configuration/account
                # problems, not transient provider outages or message rejects.
                return DeliveryResult("twitch", "twitch", "permanent_failure",
                                      detail="Twitch denied chat authorization; verify the selected account and chat permissions.")
            if status_code in (400, 422):
                return DeliveryResult("twitch", "twitch", "rejected",
                                      detail="Twitch rejected the chat message; review its content and reply context.")
            if status_code == 429:
                # An explicit rate-limit response rejects this request; retrying
                # later cannot duplicate a message accepted by this response.
                # Prefer Retry-After, then Helix's epoch-based Ratelimit-Reset.
                # Header values are untrusted: accept only bounded numeric delays.
                retry_delay = None
                try:
                    headers = response.headers
                    raw_delay = _header_value(headers, "Retry-After")
                    if raw_delay is not None:
                        try:
                            parsed = float(raw_delay)
                        except (TypeError, ValueError, OverflowError):
                            # Retry-After also permits an HTTP-date. Parse it
                            # only when timezone-aware and within the same
                            # bounded window as delta-seconds.
                            parsed = None
                        if parsed is not None and 0 <= parsed <= 86400:
                            retry_delay = parsed
                        elif parsed is None and isinstance(raw_delay, str):
                            try:
                                retry_at = parsedate_to_datetime(raw_delay)
                                if retry_at.tzinfo is not None and retry_at.utcoffset() is not None:
                                    delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
                                    if 0 <= delay <= 86400:
                                        retry_delay = delay
                            except (TypeError, ValueError, OverflowError):
                                pass
                    if retry_delay is None and headers is not None:
                        raw_reset = _header_value(headers, "Ratelimit-Reset")
                        if raw_reset is not None:
                            parsed_reset = float(raw_reset)
                            delay = parsed_reset - time.time()
                            if 0 <= delay <= 86400:
                                retry_delay = delay
                except (AttributeError, TypeError, ValueError, OverflowError):
                    retry_delay = None
                # A 429 is an explicit rejection even when the provider omits
                # or corrupts its timing headers. Apply a short local backoff
                # rather than immediately allowing another concurrent POST.
                with self._cooldown_lock:
                    if retry_delay is None:
                        # If Twitch omits or corrupts both timing headers,
                        # progressively back off repeated explicit 429s.
                        # The cap bounds recovery latency and never applies to
                        # ambiguous post-send transport failures.
                        retry_delay = self._fallback_rate_limit_delay
                        self._fallback_rate_limit_delay = min(
                            60.0, self._fallback_rate_limit_delay * 2.0,
                        )
                    else:
                        self._fallback_rate_limit_delay = 1.0
                    self._cooldown_until = max(
                        self._cooldown_until, time.monotonic() + retry_delay,
                    )
                detail = ("Twitch chat rate limit was reached; retry after approximately "
                          + str(max(1, int(retry_delay + 0.999))) + " seconds."
                          if retry_delay is not None
                          else "Twitch chat rate limit was reached; retry after the provider cooldown.")
                return DeliveryResult(
                    "twitch", "twitch", "retryable_failure", detail=detail,
                    retry_after_seconds=retry_delay,
                )
            if status_code in (408, 425):
                # A timeout or early-response status after POST began is not a
                # delivery acknowledgement. Do not retry automatically: Twitch
                # may have accepted the message before the response was emitted.
                return DeliveryResult("twitch", "twitch", "unknown",
                                      detail="Twitch did not confirm the chat send; delivery outcome is unknown.")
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
            with self._cooldown_lock:
                self._fallback_rate_limit_delay = 1.0
            delivery_id = result.get("message_id")
            if (not isinstance(delivery_id, str) or not delivery_id or len(delivery_id) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in delivery_id)
                    or any(0xD800 <= ord(char) <= 0xDFFF for char in delivery_id)):
                # Twitch has already confirmed the public send. Treat a
                # malformed optional ID as unavailable rather than allowing
                # result-contract validation to raise after successful delivery.
                delivery_id = None
            return DeliveryResult("twitch", "twitch", "sent", delivery_id=delivery_id)
        if result.get("is_sent") is False:
            # Helix returns HTTP 200 even when chat policy drops a message.
            # Preserve the structured drop reason in a bounded, sanitized
            # diagnostic so operators can distinguish AutoMod, slow mode,
            # follower-only mode, duplicate suppression, and other causes.
            drop_reason = result.get("drop_reason")
            detail = "Twitch did not send the chat message."
            if isinstance(drop_reason, dict):
                code = drop_reason.get("code")
                reason_message = drop_reason.get("message")
                if isinstance(code, str) and re.fullmatch(r"[a-z0-9_]{1,64}", code):
                    detail += " Reason: " + code + "."
                if isinstance(reason_message, str):
                    safe_message = " ".join(
                        "".join(
                            " " if ord(char) < 32 or ord(char) == 127 else char
                            for char in reason_message
                            if not 0xD800 <= ord(char) <= 0xDFFF
                        ).split()
                    ).[:160]
                    if safe_message:
                        detail += " " + safe_message
            return DeliveryResult("twitch", "twitch", "rejected", detail=detail)
        return DeliveryResult("twitch", "twitch", "unknown",
                              detail="Twitch delivery acknowledgement did not confirm the outcome.")
