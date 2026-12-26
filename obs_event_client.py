"""Owned OBS WebSocket v5 event connection with bounded reconnect semantics.

This transport emits only validated envelopes. Trigger normalization and action
admission remain responsibilities of the runtime above this boundary.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import threading
import time
from typing import Any, Callable

from obs_stream_status import _receive_json, _MAX_OBS_FRAME_BYTES

# OBS WebSocket v5 event intents: subscribe to all documented categories so
# the Core OBS Event trigger can select any event type. Payloads remain bounded
# and trigger routing requires an exact configured event name.
OBS_EVENT_SUBSCRIPTIONS = (1 << 11) - 1
_MAX_BACKOFF_SECONDS = 30.0


def _valid_connection_id(value: Any) -> bool:
    return (
        type(value) is str
        and bool(value.strip())
        and len(value) <= 128
        and value.isascii()
        and all(32 <= ord(char) < 127 for char in value)
    )


def _valid_obs_event_data(value: Any) -> bool:
    """Bound nested OBS payload work before it reaches runtime consumers."""
    if type(value) is not dict or len(value) > 512:
        return False
    pending: list[tuple[Any, int]] = [(value, 0)]
    visited = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if visited > 4096 or depth > 8:
            return False
        if type(current) is dict:
            if len(current) > 512:
                return False
            if visited + len(current) + len(pending) > 4096:
                return False
            for key, child in current.items():
                if (
                    type(key) is not str
                    or not key
                    or len(key) > 256
                    or not key.isascii()
                    or any(ord(char) < 32 or ord(char) == 127 for char in key)
                ):
                    return False
                pending.append((child, depth + 1))
        elif type(current) is list:
            if len(current) > 512 or visited + len(current) + len(pending) > 4096:
                return False
            pending.extend((child, depth + 1) for child in current)
        elif type(current) is str:
            if len(current) > 65536 or any(0xD800 <= ord(char) <= 0xDFFF for char in current):
                return False
        elif current is None or type(current) is bool:
            continue
        elif type(current) is int:
            if not -(2 ** 53) <= current <= 2 ** 53:
                return False
        elif type(current) is float:
            if not math.isfinite(current):
                return False
        else:
            return False
    return True


def _safe_callback(callback: Callable[..., Any] | None, *args: Any) -> None:
    if callback is None:
        return
    try:
        callback(*args)
    except BaseException:
        # Application callbacks must not take ownership of the transport loop,
        # including by raising process-control exceptions on this worker thread.
        return


def _close_quietly(connection: Any) -> None:
    """Best-effort socket retirement must not interrupt lifecycle cleanup."""
    try:
        connection.close()
    except BaseException:
        return


def _authentication_response(password: str, authentication: Any) -> str | None:
    if authentication is None:
        return None
    if not isinstance(authentication, dict):
        raise ValueError("OBS supplied an invalid authentication challenge.")
    challenge, salt = authentication.get("challenge"), authentication.get("salt")
    if not password or not isinstance(challenge, str) or not challenge or not isinstance(salt, str) or not salt:
        raise PermissionError("OBS WebSocket authentication is required but no valid password is configured.")
    secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest()).decode("ascii")
    return base64.b64encode(hashlib.sha256((secret + challenge).encode("utf-8")).digest()).decode("ascii")


class OBSWebSocketEventClient:
    """One configured OBS connection, with generation-isolated event delivery."""

    def __init__(
        self,
        host: str,
        port: int,
        password: str,
        *,
        connection_id: str,
        on_event: Callable[[dict[str, Any]], None],
        on_state: Callable[[str, dict[str, Any]], None] | None = None,
        websocket_factory: Callable[..., Any] | None = None,
        connect_timeout: float = 5.0,
        read_timeout: float = 1.0,
        minimum_backoff: float = 1.0,
        maximum_backoff: float = _MAX_BACKOFF_SECONDS,
    ) -> None:
        if not _valid_connection_id(connection_id):
            raise ValueError("OBS connection ID must be bounded printable ASCII text.")
        if (
            not isinstance(host, str)
            or not host.strip()
            or len(host) > 253
            or any(ord(char) < 33 or ord(char) == 127 for char in host)
            or any(char in host for char in "/\\\\@?#")
        ):
            raise ValueError("OBS host must be a bounded hostname or IP address.")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("OBS port must be between 1 and 65535.")
        if not isinstance(password, str) or len(password.encode("utf-8")) > 4096:
            raise ValueError("OBS password must be bounded text.")
        if not callable(on_event) or (on_state is not None and not callable(on_state)):
            raise ValueError("OBS event and state callbacks must be callable.")
        for label, value in (("connect_timeout", connect_timeout), ("read_timeout", read_timeout),
                             ("minimum_backoff", minimum_backoff), ("maximum_backoff", maximum_backoff)):
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or value <= 0 or value > 60
                    or (isinstance(value, float) and not math.isfinite(value))):
                raise ValueError(f"{label} must be finite, greater than zero and at most 60 seconds.")
        if minimum_backoff > maximum_backoff:
            raise ValueError("Minimum reconnect backoff cannot exceed maximum backoff.")
        self.host = host.strip()
        self.port = port
        self.password = password
        self.connection_id = connection_id.strip()
        self.on_event = on_event
        self.on_state = on_state
        self.websocket_factory = websocket_factory
        self.connect_timeout = float(connect_timeout)
        self.read_timeout = float(read_timeout)
        self.minimum_backoff = float(minimum_backoff)
        self.maximum_backoff = float(maximum_backoff)
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._socket: Any = None
        self._generation = 0
        self._state = "stopped"
        self._stop_notified = False
        self._reconnect_attempt = 0
        self._reconnect_delay_seconds = 0.0

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._stop_notified = False
            self._thread = threading.Thread(
                target=self._run, name=f"obs-events-{self.connection_id[:32]}", daemon=True
            )
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not 0 < timeout <= 30
                or (isinstance(timeout, float) and not math.isfinite(timeout))):
            raise ValueError("OBS shutdown timeout must be finite, greater than zero and at most 30 seconds.")
        self._stop.set()
        with self._lock:
            connection = self._socket
            thread = self._thread
        if connection is not None:
            _close_quietly(connection)
        if thread is not None and thread is not threading.current_thread():
            thread.join(float(timeout))
            if thread.is_alive():
                raise TimeoutError("OBS event client did not stop within the shutdown deadline.")
        with self._lock:
            if self._thread is thread:
                self._thread = None
            self._socket = None
            if not self._stop_notified:
                self._state = "stopped"
                self._stop_notified = True
                _safe_callback(self.on_state, "stopped", {"connection_id": self.connection_id})

    def _set_state(self, state: str, **details: Any) -> None:
        with self._lock:
            # A worker that loses the race to stop must not publish a later
            # connecting/reconnecting transition. Suppress duplicate stopped
            # notifications when stop() already completed the transition.
            if state != "stopped" and self._stop.is_set():
                return
            if state == "stopped":
                if self._stop_notified:
                    return
                self._stop_notified = True
            self._state = state
            _safe_callback(self.on_state, state, {"connection_id": self.connection_id, **details})

    def _set_state_if_current(self, state: str, connection: Any, **details: Any) -> bool:
        """Publish a lifecycle transition only while its socket is still owned."""
        with self._lock:
            if self._stop.is_set() or self._socket is not connection:
                return False
            self._state = state
            # Serialize notification with stop/reconcile so an obsolete
            # connected callback cannot overtake the stopped transition.
            _safe_callback(self.on_state, state, {"connection_id": self.connection_id, **details})
            return True

    def _connect(self) -> Any:
        factory = self.websocket_factory
        if factory is None:
            import websocket
            factory = websocket.create_connection
        url_host = self.host
        if ":" in url_host and not (url_host.startswith("[") and url_host.endswith("]")):
            url_host = f"[{url_host}]"
        connection = factory(
            f"ws://{url_host}:{self.port}", timeout=self.connect_timeout,
            enable_multithread=False, suppress_origin=True,
        )
        try:
            connection.settimeout(self.read_timeout)
        except BaseException:
            # Setup may be interrupted by process-control exceptions too; _run()
            # cannot clean up this socket until _connect() returns it.
            # Retire partially configured transports here before propagating
            # the original setup failure into the reconnect loop.
            _close_quietly(connection)
            raise
        return connection

    def _identify(self, connection: Any) -> None:
        hello = _receive_json(connection)
        if hello.get("op") != 0:
            raise ConnectionError("OBS did not send a WebSocket Hello.")
        identify: dict[str, Any] = {
            "rpcVersion": 1,
            "eventSubscriptions": OBS_EVENT_SUBSCRIPTIONS,
        }
        authentication = _authentication_response(self.password, hello["d"].get("authentication"))
        if authentication is not None:
            identify["authentication"] = authentication
        connection.send(json.dumps({"op": 1, "d": identify}, separators=(",", ":")))
        identified = _receive_json(connection)
        if identified.get("op") != 2:
            raise ConnectionError("OBS WebSocket identification was not accepted.")

    def _run(self) -> None:
        backoff = self.minimum_backoff
        while not self._stop.is_set():
            connection = None
            connected_at: float | None = None
            try:
                self._set_state("connecting")
                connection = self._connect()
                with self._lock:
                    if self._stop.is_set():
                        _close_quietly(connection)
                        break
                    self._socket = connection
                self._identify(connection)
                with self._lock:
                    # Stop/reconcile may have invalidated this socket while the
                    # handshake was in progress. Never publish a stale connected
                    # transition after ownership has been withdrawn.
                    if self._stop.is_set() or self._socket is not connection:
                        break
                    self._generation += 1
                    generation = self._generation
                if not self._set_state_if_current(
                    "connected", connection, generation=generation,
                    event_subscriptions=OBS_EVENT_SUBSCRIPTIONS,
                ):
                    break
                connected_at = time.monotonic()
                with self._lock:
                    # A live socket has no pending retry scheduled. Keep the
                    # attempt count until the session proves stable.
                    self._reconnect_delay_seconds = 0.0
                self._read_events(connection, generation)
                if not self._stop.is_set():
                    raise ConnectionError("OBS WebSocket closed the event connection.")
            except Exception as exc:
                if not self._stop.is_set():
                    with self._lock:
                        self._reconnect_attempt += 1
                        self._reconnect_delay_seconds = round(backoff, 3)
                        attempt = self._reconnect_attempt
                        delay = self._reconnect_delay_seconds
                    self._set_state(
                        "reconnecting", error=type(exc).__name__,
                        attempt=attempt, delay_seconds=delay,
                    )
            finally:
                with self._lock:
                    if self._socket is connection:
                        self._socket = None
                if connection is not None:
                    _close_quietly(connection)
                # A brief connection is not evidence of recovery. Only reset
                # exponential backoff after a sustained healthy session.
                if connected_at is not None and time.monotonic() - connected_at >= 30.0:
                    backoff = self.minimum_backoff
                    with self._lock:
                        self._reconnect_attempt = 0
                        self._reconnect_delay_seconds = 0.0
            if self._stop.is_set():
                break
            self._stop.wait(backoff)
            backoff = min(self.maximum_backoff, backoff * 2)
        self._set_state("stopped")

    def _read_events(self, connection: Any, generation: int) -> None:
        while not self._stop.is_set():
            try:
                message = _receive_json(connection)
            except Exception as exc:
                # A normal receive timeout is a poll tick, not a reconnect.
                try:
                    import websocket
                    if isinstance(exc, websocket.WebSocketTimeoutException):
                        continue
                except ImportError:
                    pass
                raise
            if type(message) is not dict:
                raise ValueError("OBS sent an invalid WebSocket message.")
            if message.get("op") != 5:
                # Responses and request traffic are not event deliveries.
                continue
            data = message.get("d")
            if type(data) is not dict:
                raise ValueError("OBS sent an invalid event envelope.")
            event_type = data.get("eventType")
            event_intent = data.get("eventIntent")
            event_data = data.get("eventData")
            if (
                type(event_type) is not str
                or not 1 <= len(event_type) <= 128
                or not event_type.isascii()
                or not event_type[0].isalpha()
                or not event_type.isalnum()
                or type(event_intent) is not int
                or not 0 <= event_intent <= 2047
                or not _valid_obs_event_data(event_data)
            ):
                raise ValueError("OBS sent an invalid event envelope.")
            if not event_intent & OBS_EVENT_SUBSCRIPTIONS:
                continue
            event = {
                "version": 1,
                "connection_id": self.connection_id,
                "generation": generation,
                "event_type": event_type,
                "event_intent": event_intent,
                "event_data": event_data,
            }
            # Keep ownership validation and delivery in one critical section.
            # Otherwise stop/reconcile could retire this socket after the check
            # but before the callback, leaking an event from a stale generation.
            with self._lock:
                if self._stop.is_set() or self._socket is not connection or self._generation != generation:
                    continue
                _safe_callback(self.on_event, event)


class OBSConnectionManager:
    """Own and reconcile the configured OBS event client for one runtime."""

    def __init__(
        self,
        *,
        on_event: Callable[[dict[str, Any]], None],
        on_state: Callable[[str, dict[str, Any]], None] | None = None,
        client_factory: Callable[..., OBSWebSocketEventClient] = OBSWebSocketEventClient,
    ) -> None:
        if not callable(on_event):
            raise ValueError("OBS event callback is required.")
        self.on_event = on_event
        self.on_state = on_state
        self.client_factory = client_factory
        self._lock = threading.RLock()
        # Serialize complete reconcile/stop transactions. The manager lock is
        # deliberately released while joining workers, so a separate lifecycle
        # lock prevents competing callers from installing clients out of order.
        self._lifecycle_lock = threading.RLock()
        self._client: OBSWebSocketEventClient | None = None
        self._fingerprint: tuple[str, int, str, str] | None = None
        self._last_error = ""

    @property
    def state(self) -> str:
        # Never acquire a client lock while holding the manager lock: client
        # lifecycle callbacks run under the client lock and enter this manager.
        with self._lock:
            client = self._client
        return client.state if client is not None else "disabled"

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            client = self._client
            last_error = self._last_error
        # Read client-owned state only after releasing the manager lock to
        # preserve the same lock order as lifecycle callbacks.
        return {
            "configured": client is not None,
            "connection_id": client.connection_id if client is not None else None,
            "state": client.state if client is not None else "disabled",
            "generation": client.generation if client is not None else 0,
            "last_error": last_error,
            "reconnect_attempt": getattr(client, "_reconnect_attempt", 0) if client is not None else 0,
            "reconnect_delay_seconds": getattr(client, "_reconnect_delay_seconds", 0.0) if client is not None else 0.0,
        }

    def reconcile(self, config: dict[str, Any] | None) -> bool:
        with self._lifecycle_lock:
            return self._reconcile(config)

    def _reconcile(self, config: dict[str, Any] | None) -> bool:
        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise ValueError("OBS connection configuration must be an object.")
        host = config.get("host", "")
        if host is None:
            host = ""
        if not isinstance(host, str):
            raise ValueError("OBS host must be text.")
        host = host.strip()
        if not host:
            self.stop()
            return False
        port = config.get("port", 4455)
        password = config.get("password", "")
        connection_id = config.get("connection_id", "default")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("OBS port must be between 1 and 65535.")
        if not isinstance(password, str) or len(password.encode("utf-8")) > 4096:
            raise ValueError("OBS password must be bounded text.")
        if not _valid_connection_id(connection_id):
            raise ValueError("OBS connection ID must be bounded printable ASCII text.")
        connection_id = connection_id.strip()
        password_fingerprint = hashlib.sha256(password.encode("utf-8")).hexdigest()
        fingerprint = (host, port, password_fingerprint, connection_id)
        with self._lock:
            if self._fingerprint == fingerprint and self._client is not None:
                return False
            previous = self._client
        # Never join the client worker while holding the manager lock: state
        # callbacks acquire this lock, and stop waits for those callbacks. Keep
        # ownership until stop succeeds so a failed shutdown remains retryable.
        if previous is not None:
            try:
                previous.stop(timeout=5.0)
            except Exception as stop_error:
                with self._lock:
                    if self._client is previous:
                        self._last_error = f"stop:{type(stop_error).__name__}"[:80]
                raise
            with self._lock:
                if self._client is previous:
                    self._client = None
                    self._fingerprint = None
                    self._last_error = ""
        try:
            client = self.client_factory(
                host, port, password,
                connection_id=connection_id,
                on_event=self.on_event,
                on_state=self._handle_state,
            )
        except Exception as factory_error:
            with self._lock:
                self._last_error = f"create:{type(factory_error).__name__}"[:80]
            raise
        with self._lock:
            self._client = client
            self._fingerprint = fingerprint
            self._last_error = ""
        try:
            client.start()
        except Exception as start_error:
            # Keep the failed candidate in the ownership slot until shutdown
            # is confirmed. A timed-out/failed stop must remain retryable via
            # manager.stop() or the next reconcile(), not become an orphan.
            try:
                client.stop(timeout=5.0)
            except Exception as cleanup_error:
                with self._lock:
                    if self._client is client:
                        self._fingerprint = None
                    self._last_error = (
                        f"start:{type(start_error).__name__};"
                        f"cleanup:{type(cleanup_error).__name__}"
                    )[:160]
                raise RuntimeError(
                    "OBS client start failed; candidate remains owned because cleanup could not be confirmed."
                ) from start_error
            with self._lock:
                if self._client is client:
                    self._client = None
                    self._fingerprint = None
            raise
        return True

    def _handle_state(self, state: str, details: dict[str, Any]) -> None:
        if state == "reconnecting":
            with self._lock:
                self._last_error = str(details.get("error", "ConnectionError"))[:80]
                client = self._client
            if client is not None and "generation" not in details:
                details = {**details, "generation": client.generation}
        elif state == "connected":
            with self._lock:
                self._last_error = ""
        if self.on_state is not None:
            try:
                self.on_state(state, details)
            except Exception:
                pass

    def stop(self) -> None:
        with self._lifecycle_lock:
            self._stop()

    def _stop(self) -> None:
        with self._lock:
            client = self._client
            if client is None:
                self._fingerprint = None
                return
        # The worker may be inside the state callback, which also needs _lock.
        try:
            client.stop(timeout=5.0)
        except Exception as stop_error:
            with self._lock:
                if self._client is client:
                    self._last_error = f"stop:{type(stop_error).__name__}"[:80]
            raise
        with self._lock:
            if self._client is client:
                self._client = None
                self._fingerprint = None
                self._last_error = ""
