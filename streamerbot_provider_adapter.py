"""Compatibility adapter translating existing Streamer.bot events to shared contracts.

This wrapper does not own another socket, infer platform/channel identity, or
invent a delivery identifier. It owns provider-specific transport details for lifecycle, discovery, subscriptions
and chat delivery; runtime safety gates remain outside the adapter.
"""
from __future__ import annotations

from typing import Any, Callable

from provider_contracts import (Capability, DeliveryResult, NormalizedEvent, OutboundMessage,
                                 ProviderIdentity, ProviderLifecycleState, ViewerIdentity)
from command_redeem_subscriptions import plan_native_command_subscriptions
from streamerbot_protocol import StreamerBotProtocol
from streamerbot_connection import StreamerBotRequestRejected


class StreamerBotProviderAdapter:
    PROVIDER_KEY = "streamerbot"

    def __init__(
        self,
        connection: Any,
        *,
        instance_id: str,
        on_event: Callable[[NormalizedEvent], None],
        on_status: Callable[[str], None] | None = None,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        if not callable(on_event):
            raise ValueError("on_event callback is required.")
        self.connection = connection
        self._identity = ProviderIdentity(self.PROVIDER_KEY, "unknown", instance_id)
        self.on_event = on_event
        self.on_status = on_status or (lambda _status: None)
        self.on_log = on_log or (lambda _message: None)
        self._lifecycle_reporter = None

    @property
    def identity(self) -> ProviderIdentity:
        return self._identity

    def set_lifecycle_reporter(self, reporter: Callable[[ProviderLifecycleState], bool]) -> None:
        """Capture the registry's operation-bound reporter before transport work begins."""
        if not callable(reporter):
            raise TypeError("A callable operation-bound lifecycle reporter is required.")
        self._lifecycle_reporter = reporter

    def connect(self) -> None:
        reporter = self._lifecycle_reporter
        self._lifecycle_reporter = None

        def worker_status(status: str) -> None:
            # This callback is a shared lifecycle boundary: ignore malformed
            # producer values before string operations or status publication.
            if type(status) is not str or not status or len(status) > 128:
                return
            self.handle_status(status)
            if reporter is None:
                return
            if status == "Connected":
                reporter(ProviderLifecycleState.CONNECTED)
            elif status == "Disconnected":
                reporter(ProviderLifecycleState.REGISTERED)
            elif status == "Connecting" or status.startswith("Reconnecting in "):
                reporter(ProviderLifecycleState.CONNECTING)

        self.connection.start(on_status=worker_status)

    def disconnect(self) -> None:
        reporter = self._lifecycle_reporter
        self._lifecycle_reporter = None
        self.connection.stop()
        if reporter is not None:
            reporter(ProviderLifecycleState.REGISTERED)

    def diagnostics(self) -> dict[str, Any]:
        """Expose bounded transport teardown diagnostics to provider health callers."""
        reader = getattr(self.connection, "diagnostics", None)
        if not callable(reader):
            return {
                "transport": "streamerbot",
                "worker_alive": False,
                "socket_close_error_count": 0,
                "socket_close_error_types": [],
                "shutdown_detail": "unavailable",
            }
        try:
            snapshot = reader()
        except BaseException:
            snapshot = {}
        if not isinstance(snapshot, dict):
            snapshot = {}
        count = snapshot.get("socket_close_error_count")
        count = count if type(count) is int and 0 <= count <= 1024 else 0
        raw_types = snapshot.get("socket_close_error_types")
        types = sorted({
            item for item in raw_types
            if type(item) is str and item.isalnum() and len(item) <= 80
        })[:16] if isinstance(raw_types, list) else []
        if count and not types:
            types = ["UnknownError"]
        detail = snapshot.get("shutdown_detail")
        if detail not in {"socket_close_failed", "worker_stopping", "stopped", "none"}:
            detail = "unknown"
        return {
            "transport": "streamerbot",
            "worker_alive": snapshot.get("worker_alive") is True,
            "socket_close_error_count": count,
            "socket_close_error_types": types,
            "shutdown_detail": detail,
        }

    @property
    def is_connected(self) -> bool:
        connected = getattr(self.connection, "connected", None)
        return bool(connected is not None and connected.is_set())

    def discover_capabilities(self) -> dict[str, dict[str, Any]]:
        """Run provider-specific discovery without exposing its transport to the runtime."""
        return self.connection.discover_capabilities()

    def reconcile_command_subscriptions(
        self, configured_subscriptions: Any, profiles: list[dict[str, Any]]
    ) -> bool:
        """Plan and acknowledge command subscriptions using this adapter's provider contract."""
        configured = StreamerBotProtocol.parse_subscriptions(configured_subscriptions)
        discovered = getattr(self.connection, "discovered", {})
        event_result = discovered.get("GetEvents", {}) if isinstance(discovered, dict) else {}
        event_catalog = event_result.get("events") if event_result.get("status") == "ok" else None
        command_result = discovered.get("GetCommands", {}) if isinstance(discovered, dict) else {}
        command_catalog = (command_result.get("commands")
                           if command_result.get("status") == "ok" else None)
        planned = plan_native_command_subscriptions(
            configured, profiles, event_catalog, command_catalog
        )
        if planned == self.connection.subscriptions:
            return False
        self.connection.update_subscriptions(planned)
        return True

    def resolve_viewer(self, username: str, platform: str) -> ViewerIdentity:
        """Resolve a currently active viewer without leaking provider records."""
        name = str(username or "").strip().lstrip("@")
        normalized_platform = str(platform or "").strip().casefold()
        if not name or len(name) > 64:
            raise ValueError("A viewer login or display name is required.")
        if normalized_platform != "twitch":
            raise NotImplementedError("Viewer lookup is not supported for this platform.")
        if not self.is_connected:
            raise ConnectionError("The provider is disconnected; viewer lookup is unavailable.")
        response = self.connection.request("GetActiveViewers", timeout=8)
        viewers = response.get("viewers", []) if isinstance(response, dict) else None
        if not isinstance(viewers, list):
            raise RuntimeError("The provider returned an invalid active-viewer list.")
        needle = name.casefold()
        login_matches: list[ViewerIdentity] = []
        display_matches: list[ViewerIdentity] = []
        for viewer in viewers:
            if not isinstance(viewer, dict) or str(viewer.get("type", "")).casefold() != normalized_platform:
                continue
            user_id = str(viewer.get("id", "")).strip()
            if not user_id or len(user_id) > 256:
                continue
            login = str(viewer.get("login", "")).strip()
            display = str(viewer.get("display", "")).strip()
            try:
                identity = ViewerIdentity(
                    provider=self.identity.provider, platform=normalized_platform,
                    account_id=self.identity.account_id, user_id=user_id,
                    login=login or None, display_name=display or None,
                )
            except ValueError:
                continue
            if login.casefold() == needle:
                login_matches.append(identity)
            elif display.casefold() == needle:
                display_matches.append(identity)
        candidates = login_matches or display_matches
        unique = {item.user_id: item for item in candidates}
        if len(unique) == 1:
            return next(iter(unique.values()))
        if len(unique) > 1:
            raise LookupError("Multiple viewers match that display name; use the platform login.")
        raise LookupError(
            f"Viewer '{name}' was not found in the active {normalized_platform} viewer list. "
            "Use the platform login and make sure the viewer is present in chat."
        )

    def send_chat(self, message: OutboundMessage) -> DeliveryResult:
        """Deliver one validated chat chunk using this provider's transport."""
        if not isinstance(message, OutboundMessage):
            raise TypeError("message must be an OutboundMessage.")
        if message.reply_parent_message_id is not None:
            return DeliveryResult(
                self.identity.provider, message.platform, "rejected",
                detail="This compatibility transport does not support threaded chat replies.",
            )
        if not self.is_connected:
            return DeliveryResult(
                self.identity.provider, message.platform, "retryable_failure",
                detail="Provider is disconnected.",
            )
        try:
            self.connection.request(
                "SendMessage", timeout=10,
                platform=message.platform, bot=message.bot,
                internal=message.internal, message=message.message,
            )
        except StreamerBotRequestRejected:
            # The correlated provider response explicitly rejected this request;
            # unlike a transport loss, this is a confirmed non-delivery outcome.
            return DeliveryResult(
                self.identity.provider, message.platform, "rejected",
                detail="Streamer.bot rejected the chat message.",
            )
        except (ConnectionError, TimeoutError):
            # The request call has begun; a dropped connection or timeout
            # cannot establish whether Streamer.bot accepted the message.
            # Automatic retry could therefore publish a duplicate.
            return DeliveryResult(
                self.identity.provider, message.platform, "unknown",
                detail="Provider transport failed after send began; delivery outcome is unknown.",
            )
        except Exception as exc:
            return DeliveryResult(
                self.identity.provider, message.platform, "unknown",
                detail=f"Provider request failed ({type(exc).__name__}); delivery outcome is unknown.",
            )
        return DeliveryResult(self.identity.provider, message.platform, "sent")

    def capabilities(self) -> list[Capability]:
        discovered = getattr(self.connection, "discovered", {})
        event_catalog = discovered.get("GetEvents", {}) if isinstance(discovered, dict) else {}
        events = event_catalog.get("events") if isinstance(event_catalog, dict) else None
        if not isinstance(events, list):
            return [
                Capability("events", "unknown", "Provider event catalog has not been validated."),
                Capability("chat.reply", "unsupported", "The compatibility transport cannot target a verified parent chat message."),
            ]
        return [Capability("events", "supported", "A validated provider event catalog is available.")]

    def handle_status(self, status: str) -> None:
        if isinstance(status, str) and len(status) <= 128:
            self.on_status(status)

    def handle_log(self, message: str) -> None:
        if isinstance(message, str):
            # Keep diagnostics bounded; callers remain responsible for redaction.
            self.on_log(message[:512])

    def handle_event(self, event: Any) -> None:
        if not isinstance(event, dict):
            self.handle_log("Ignored non-object provider event.")
            return
        event_type = event.get("type")
        source = event.get("source")
        data = event.get("data")
        timestamp = event.get("timestamp")
        if not isinstance(event_type, str) or not event_type.strip():
            self.handle_log("Ignored provider event without a valid type.")
            return
        if not isinstance(source, str) or not source.strip():
            self.handle_log("Ignored provider event without a valid source.")
            return
        if not isinstance(data, dict):
            self.handle_log("Ignored provider event with invalid data.")
            return
        try:
            normalized = NormalizedEvent(
                provider=self.PROVIDER_KEY,
                platform="unknown",
                event_type=event_type,
                channel_id=None,
                actor_id=None,
                occurred_at=timestamp if isinstance(timestamp, str) else None,
                # The registered instance is the only stable compatibility account scope.
                account_id=self.identity.account_id,
                # The existing event envelope has no verified delivery ID.
                delivery_id=None,
                data={"source": source, "payload": data},
            )
        except (TypeError, ValueError):
            self.handle_log("Ignored provider event that failed normalized contract validation.")
            return
        self.on_event(normalized)
