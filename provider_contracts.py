"""Provider-neutral contracts shared by streaming-platform adapters and domain services.

Provider payloads must be validated and translated at the adapter boundary. This
module intentionally imports no provider transport or SDK modules.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Any, Protocol, runtime_checkable
import re

CONTRACT_VERSION = 1


class EventAdmissionOutcome(Enum):
    """Distinguish transient queue backpressure from terminal event rejection."""

    ACCEPTED = "accepted"
    RETRY = "retry"
    REJECTED = "rejected"

    def __bool__(self) -> bool:
        # Preserve the historical bool callback contract for integrations
        # that only test whether an event was admitted.
        return self is EventAdmissionOutcome.ACCEPTED


MAX_ID = 256
MAX_EVENT_TYPE = 96
MAX_TEXT = 4096


def _bounded_text(value: Any, label: str, maximum: int = MAX_ID, *, optional: bool = False) -> str | None:
    if optional and value is None:
        return None
    if type(value) is not str or not value.strip() or len(value) > maximum:
        raise ValueError(f"{label} must be a non-empty string of at most {maximum} characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"{label} contains control characters.")
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError(f"{label} contains invalid Unicode surrogate code points.")
    return value.strip()


@dataclass(frozen=True)
class ProviderIdentity:
    provider: str
    platform: str
    account_id: str

    def __post_init__(self) -> None:
        for field in ("provider", "platform", "account_id"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))


@dataclass(frozen=True)
class ProviderResourceIdentity:
    """Stable identity for a provider-owned resource within one account."""

    provider: str
    platform: str
    account_id: str
    resource_type: str
    resource_id: str

    def __post_init__(self) -> None:
        for field in ("provider", "platform", "account_id", "resource_type", "resource_id"):
            maximum = MAX_EVENT_TYPE if field == "resource_type" else MAX_ID
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field, maximum))

    @property
    def key(self) -> str:
        import json
        return json.dumps(
            [self.provider, self.platform, self.account_id, self.resource_type, self.resource_id],
            ensure_ascii=False, separators=(",", ":"),
        )


@dataclass(frozen=True)
class ProviderDeliveryIdentity:
    """A provider-issued delivery identity scoped to its owning account."""

    provider: str
    platform: str
    account_id: str
    delivery_id: str

    def __post_init__(self) -> None:
        for field in ("provider", "platform", "account_id", "delivery_id"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))

    @property
    def key(self) -> str:
        import json
        return json.dumps(
            [self.provider, self.platform, self.account_id, self.delivery_id],
            ensure_ascii=False, separators=(",", ":"),
        )


@dataclass(frozen=True)
class NormalizedEvent:
    provider: str
    platform: str
    event_type: str
    channel_id: str | None
    actor_id: str | None
    occurred_at: str | None
    delivery_id: str | None
    data: dict[str, Any]
    version: int = CONTRACT_VERSION
    account_id: str | None = None

    def __getattribute__(self, name: str) -> Any:
        if name == "data":
            try:
                encoded = object.__getattribute__(self, "_data_json")
            except AttributeError:
                return object.__getattribute__(self, name)
            import json
            return json.loads(encoded)
        return object.__getattribute__(self, name)

    def __post_init__(self) -> None:
        for field in ("provider", "platform"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))
        object.__setattr__(self, "channel_id", _bounded_text(self.channel_id, "channel_id", optional=True))
        object.__setattr__(self, "account_id", _bounded_text(self.account_id, "account_id", optional=True))
        object.__setattr__(self, "event_type", _bounded_text(self.event_type, "event_type", MAX_EVENT_TYPE))
        object.__setattr__(self, "actor_id", _bounded_text(self.actor_id, "actor_id", optional=True))
        object.__setattr__(self, "occurred_at", _bounded_text(self.occurred_at, "occurred_at", 80, optional=True))
        object.__setattr__(self, "delivery_id", _bounded_text(self.delivery_id, "delivery_id", optional=True))
        if type(self.version) is not int or self.version != CONTRACT_VERSION:
            raise ValueError("Unsupported normalized event contract version.")
        if type(self.data) is not dict:
            raise ValueError("data must be a plain JSON object.")
        # Preflight the complete tree iteratively before JSON serialization.
        # NormalizedEvent is a shared boundary and must remain safe even when
        # constructed directly, outside the headless runtime's stricter intake.
        import json
        pending = [(self.data, 1)]
        nodes = 0
        while pending:
            value, depth = pending.pop()
            nodes += 1
            if nodes > 20_000 or depth > 32:
                raise ValueError("data exceeds the normalized event structure limit.")
            if value is None or type(value) is bool:
                continue
            if type(value) is str:
                if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
                    raise ValueError("data contains invalid Unicode surrogate code points.")
                continue
            if type(value) is int:
                # Avoid converting arbitrarily large integers to decimal text.
                if value.bit_length() > 54_000:
                    raise ValueError("data exceeds the normalized event size limit.")
                continue
            if type(value) is float:
                if not math.isfinite(value):
                    raise ValueError("data must contain finite JSON numbers.")
                continue
            if type(value) is list:
                pending.extend((item, depth + 1) for item in value)
                continue
            if type(value) is dict:
                for key, item in value.items():
                    if type(key) is not str:
                        raise ValueError("data object keys must be strings.")
                    if any(0xD800 <= ord(char) <= 0xDFFF for char in key):
                        raise ValueError("data contains invalid Unicode surrogate code points.")
                    pending.append((item, depth + 1))
                continue
            raise ValueError("data must contain only JSON-compatible values.")
        try:
            encoded = json.dumps(self.data, ensure_ascii=False, allow_nan=False)
            encoded_size = len(encoded.encode("utf-8"))
        except (TypeError, ValueError, RecursionError, UnicodeError) as exc:
            raise ValueError("data must contain finite UTF-8 JSON-compatible values within the supported nesting depth.") from exc
        if encoded_size > MAX_TEXT * 4:
            raise ValueError("data exceeds the normalized event size limit.")
        # Keep only canonical serialized state. Each read returns a detached
        # mapping so callers cannot mutate the event through nested containers.
        object.__setattr__(self, "_data_json", encoded)
        object.__setattr__(self, "data", None)

    @property
    def deduplication_key(self) -> str | None:
        """Return provider-scoped identity only when the adapter supplied a real delivery ID."""
        if self.delivery_id is None:
            return None
        # A channel identifies a broadcaster resource, not necessarily the
        # authenticated provider account. Never synthesize account scope from it:
        # without an explicit account identity, cross-account deduplication is
        # not authoritative and must be left to the adapter/provider boundary.
        account_id = self.account_id
        if account_id is None:
            return None
        return ProviderDeliveryIdentity(
            provider=self.provider,
            platform=self.platform,
            account_id=account_id,
            delivery_id=self.delivery_id,
        ).key

    @property
    def actor_identity(self) -> "ViewerIdentity | None":
        """Return the account-scoped actor identity only when both IDs are authoritative."""
        if self.account_id is None or self.actor_id is None:
            return None
        return ViewerIdentity(
            provider=self.provider,
            platform=self.platform,
            account_id=self.account_id,
            user_id=self.actor_id,
        )


@dataclass(frozen=True)
class Capability:
    name: str
    state: str
    reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _bounded_text(self.name, "name", MAX_EVENT_TYPE))
        if type(self.state) is not str or self.state not in {"supported", "unsupported", "unknown"}:
            raise ValueError("Capability state must be supported, unsupported or unknown.")
        if type(self.reason) is not str or len(self.reason) > 512:
            raise ValueError("Capability reason must be bounded text.")
        if any(ord(char) < 32 or ord(char) == 127 for char in self.reason):
            raise ValueError("Capability reason contains control characters.")
        if any(0xD800 <= ord(char) <= 0xDFFF for char in self.reason):
            raise ValueError("Capability reason contains invalid Unicode surrogate code points.")
        object.__setattr__(self, "reason", self.reason.strip())


@dataclass(frozen=True)
class ProviderError:
    """Safe, provider-neutral failure information; never carries raw exceptions or secrets."""

    provider: str
    platform: str
    category: str
    code: str
    message: str
    retryable: bool
    request_id: str | None = None

    def __post_init__(self) -> None:
        for field in ("provider", "platform"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))
        if type(self.category) is not str or self.category not in {
            "authentication", "authorization", "rate_limit", "unavailable",
            "invalid_request", "conflict", "internal",
        }:
            raise ValueError("Invalid provider error category.")
        object.__setattr__(self, "code", _bounded_text(self.code, "code", 96))
        object.__setattr__(self, "message", _bounded_text(self.message, "message", 512))
        if type(self.retryable) is not bool:
            raise ValueError("retryable must be a boolean.")
        object.__setattr__(self, "request_id", _bounded_text(self.request_id, "request_id", 256, optional=True))




class ProviderLifecycleState(str, Enum):
    REGISTERED = "registered"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    HANDOFF = "handoff"
    DISCONNECTING = "disconnecting"
    ERROR = "error"


@dataclass(frozen=True)
class ProviderHealth:
    """Versioned, provider-neutral lifecycle and health snapshot."""

    provider: str
    platform: str
    account_id: str
    state: ProviderLifecycleState
    last_operation: str
    updated_at_monotonic: float
    last_error: str | None = None
    last_error_detail: ProviderError | None = None

    def __post_init__(self) -> None:
        for field in ("provider", "platform", "account_id"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))
        if type(self.state) is not ProviderLifecycleState:
            raise ValueError("Invalid provider lifecycle state.")
        if type(self.last_operation) is not str or self.last_operation not in {"register", "connect", "disconnect", "unregister"}:
            raise ValueError("Invalid provider lifecycle operation.")
        if type(self.updated_at_monotonic) not in (int, float) or not math.isfinite(self.updated_at_monotonic) or self.updated_at_monotonic < 0:
            raise ValueError("Provider health timestamp must be finite and non-negative.")
        if self.last_error is not None:
            object.__setattr__(self, "last_error", _bounded_text(self.last_error, "last_error", 96))
        if self.last_error_detail is not None:
            if type(self.last_error_detail) is not ProviderError:
                raise ValueError("Provider health error detail must use ProviderError.")
            if (self.last_error_detail.provider, self.last_error_detail.platform) != (self.provider, self.platform):
                raise ValueError("Provider health error identity does not match its provider.")

    def to_dict(self) -> dict[str, Any]:
        detail = self.last_error_detail
        return {
            "provider": self.provider,
            "platform": self.platform,
            "account_id": self.account_id,
            "state": self.state.value,
            "last_operation": self.last_operation,
            "last_error": self.last_error or "",
            "last_error_detail": ({
                "provider": detail.provider,
                "platform": detail.platform,
                "category": detail.category,
                "code": detail.code,
                "message": detail.message,
                "retryable": detail.retryable,
                "request_id": detail.request_id,
            } if detail is not None else None),
            "updated_at_monotonic": float(self.updated_at_monotonic),
        }


@dataclass(frozen=True)
class DeliveryResult:
    provider: str
    platform: str
    status: str
    delivery_id: str | None = None
    detail: str = ""
    retry_after_seconds: float | None = None

    def __post_init__(self) -> None:
        for field in ("provider", "platform"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))
        if type(self.status) is not str or self.status not in {"sent", "rejected", "retryable_failure", "permanent_failure", "unknown"}:
            raise ValueError("Invalid delivery status.")
        if self.retry_after_seconds is not None:
            if (isinstance(self.retry_after_seconds, bool)
                    or type(self.retry_after_seconds) not in {int, float}
                    or not math.isfinite(self.retry_after_seconds)
                    or not 0 <= self.retry_after_seconds <= 86400):
                raise ValueError("retry_after_seconds must be a finite delay between 0 and 86400 seconds.")
            if self.status != "retryable_failure":
                raise ValueError("Only retryable delivery failures may include a retry delay.")
            object.__setattr__(self, "retry_after_seconds", float(self.retry_after_seconds))
        object.__setattr__(self, "delivery_id", _bounded_text(self.delivery_id, "delivery_id", optional=True))
        if type(self.detail) is not str or len(self.detail) > 512:
            raise ValueError("Delivery detail must be bounded text.")
        if any(ord(char) < 32 or ord(char) == 127 for char in self.detail):
            raise ValueError("Delivery detail contains control characters.")
        if any(0xD800 <= ord(char) <= 0xDFFF for char in self.detail):
            raise ValueError("Delivery detail contains invalid Unicode surrogate code points.")
        object.__setattr__(self, "detail", self.detail.strip())


@runtime_checkable
class ProviderAdapter(Protocol):
    """Minimal lifecycle contract; implementations own provider-specific details."""

    @property
    def identity(self) -> ProviderIdentity: ...

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def capabilities(self) -> list[Capability]: ...

    def send_chat(self, message: "OutboundMessage") -> DeliveryResult:
        """Deliver one validated outbound chat request with an explicit outcome."""
        ...



@dataclass(frozen=True)
class OutboundMessage:
    """Provider-neutral request for one bounded chat message chunk."""

    platform: str
    message: str
    bot: bool = True
    internal: bool = False
    reply_parent_message_id: str | None = None
    allow_sender_fallback: bool = False
    reply_channel_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "platform", _bounded_text(self.platform, "platform", 32))
        if self.platform.casefold() not in {"twitch", "youtube", "kick"}:
            raise ValueError("Unsupported chat platform.")
        if type(self.message) is not str or not self.message.strip() or len(self.message) > MAX_TEXT:
            raise ValueError("message must be non-empty bounded text.")
        if any(ord(char) < 32 or ord(char) == 127 for char in self.message):
            raise ValueError("message contains control characters.")
        if any(0xD800 <= ord(char) <= 0xDFFF for char in self.message):
            raise ValueError("message contains invalid Unicode surrogate code points.")
        if (not isinstance(self.bot, bool) or not isinstance(self.internal, bool)
                or not isinstance(self.allow_sender_fallback, bool)):
            raise ValueError("bot, internal and sender fallback flags must be booleans.")
        parent = self.reply_parent_message_id
        if parent is not None:
            object.__setattr__(self, "reply_parent_message_id", _bounded_text(parent, "reply_parent_message_id", 256))
        reply_channel = self.reply_channel_id
        if reply_channel is not None:
            object.__setattr__(self, "reply_channel_id", _bounded_text(reply_channel, "reply_channel_id", 64))
        if parent is None and reply_channel is not None:
            raise ValueError("A reply channel ID requires a parent message ID.")


@dataclass(frozen=True)
class ViewerIdentity:
    """Provider-neutral viewer identity, scoped to its owning provider account."""

    provider: str
    platform: str
    account_id: str
    user_id: str
    login: str | None = None
    display_name: str | None = None

    def __post_init__(self) -> None:
        for field in ("provider", "platform", "account_id", "user_id"):
            object.__setattr__(self, field, _bounded_text(getattr(self, field), field))
        object.__setattr__(self, "login", _bounded_text(self.login, "login", 64, optional=True))
        object.__setattr__(self, "display_name", _bounded_text(self.display_name, "display_name", 128, optional=True))

    @property
    def key(self) -> str:
        """Canonical account-scoped key; usernames are deliberately not identity dimensions."""
        import json
        return json.dumps(
            [self.provider, self.platform, self.account_id, self.user_id],
            ensure_ascii=False, separators=(",", ":"),
        )
