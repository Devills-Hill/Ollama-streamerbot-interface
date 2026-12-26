"""Headless Streamer.bot WebSocket transport with reconnect and subscription recovery."""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import threading
import time
import uuid
from typing import Any, Callable
from urllib.parse import urlsplit

import websocket

from streamerbot_protocol import StreamerBotProtocol


class StreamerBotRequestRejected(RuntimeError):
    """A correlated provider response explicitly rejected the request."""


class StreamerBotConnection:
    """Own one reconnecting WebSocket connection; UI and chatbot logic are callbacks."""

    def __init__(
        self,
        url: str,
        subscriptions: dict[str, list[str]],
        password: str = "",
        on_event: Callable[[dict[str, Any]], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        on_log: Callable[[str], None] | None = None,
        reconnect_min: float = 2.0,
        reconnect_max: float = 30.0,
    ) -> None:
        if not isinstance(url, str):
            raise ValueError("Streamer.bot URL must be text")
        parsed = urlsplit(url.strip())
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Streamer.bot URL contains an invalid port") from exc
        if (parsed.scheme not in {"ws", "wss"} or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or (port is not None and not 1 <= port <= 65535)):
            raise ValueError("Streamer.bot URL must be a ws:// or wss:// endpoint without credentials, query or fragment")
        if not isinstance(password, str):
            raise ValueError("Streamer.bot password must be text")
        if not isinstance(subscriptions, dict):
            raise ValueError("Streamer.bot subscriptions must be an object")
        self.url = url.strip()
        self.subscriptions = StreamerBotProtocol.parse_subscriptions(json.dumps(subscriptions))
        self.password = password
        self.on_event = on_event or (lambda event: None)
        self.on_status = on_status or (lambda status: None)
        self.on_log = on_log or logging.getLogger("nr5-streamerbot").info
        self.reconnect_min = max(0.25, float(reconnect_min))
        self.reconnect_max = max(self.reconnect_min, float(reconnect_max))
        self.stop_event = threading.Event()
        self.connected = threading.Event()
        self._thread: threading.Thread | None = None
        self._socket = None
        self._socket_generation = 0
        self._send_lock = threading.Lock()
        # Serializes event callback admission with session replacement/retirement.
        # Re-entrant callbacks may synchronously request stop().
        self._event_admission_lock = threading.RLock()
        self._request_lock = threading.Lock()
        self._subscription_lock = threading.RLock()
        self._subscriptions_synchronized = False
        self._pending_requests: dict[str, dict[str, Any]] = {}
        self._lifecycle_lock = threading.Lock()
        self._close_failure_lock = threading.Lock()
        self._failed_close_sockets: dict[int, tuple[Any, str]] = {}
        self.discovered: dict[str, dict[str, Any]] = {}

    MAX_INBOUND_MESSAGE_BYTES = 1024 * 1024

    @classmethod
    def _decode_packet(cls, raw: str | bytes) -> Any:
        """Decode one bounded UTF-8 JSON WebSocket message, rejecting non-standard constants."""
        if isinstance(raw, bytes):
            if len(raw) > cls.MAX_INBOUND_MESSAGE_BYTES:
                raise ValueError("Streamer.bot WebSocket message exceeds the 1 MiB limit.")
            text = raw.decode("utf-8")
        elif isinstance(raw, str):
            try:
                encoded_size = len(raw.encode("utf-8"))
            except UnicodeEncodeError as exc:
                raise ValueError("Streamer.bot WebSocket message is not valid UTF-8 text.") from exc
            if encoded_size > cls.MAX_INBOUND_MESSAGE_BYTES:
                raise ValueError("Streamer.bot WebSocket message exceeds the 1 MiB limit.")
            text = raw
        else:
            raise TypeError("Streamer.bot WebSocket message must be text or bytes.")

        def reject_constant(value: str) -> None:
            raise ValueError(f"Streamer.bot WebSocket message contains invalid JSON number {value}.")

        return json.loads(text, parse_constant=reject_constant)

    @staticmethod
    def _notify(callback: Callable[..., None], *args: Any) -> None:
        """Keep application callbacks from breaking the transport lifecycle."""
        try:
            callback(*args)
        except Exception:
            # Callback failures belong to the consumer, not the WebSocket session.
            # Avoid recursive logging if the logger itself is failing.
            pass

    def _log(self, message: str) -> None:
        self._notify(self.on_log, message)

    def _status(self, status: str, callback: Callable[[str], None] | None = None) -> None:
        self._notify(self.on_status, status)
        if callback is not None and callback is not self.on_status:
            self._notify(callback, status)

    def _event(self, event: dict[str, Any]) -> None:
        self._notify(self.on_event, event)

    def start(self, *, on_status: Callable[[str], None] | None = None) -> None:
        with self._lifecycle_lock:
            if self._thread and self._thread.is_alive():
                if not self.stop_event.is_set():
                    return
                self._thread.join(timeout=5.0)
                if self._thread.is_alive():
                    raise RuntimeError("Previous Streamer.bot connection is still shutting down; retry Start shortly.")
            self.stop_event.clear()
            self._thread = threading.Thread(
                target=self._run, args=(on_status,),
                name="nr5-streamerbot-ws", daemon=True,
            )
            self._thread.start()

    def _close_socket_best_effort(self, sock: Any) -> None:
        """Close a socket while retaining failed handles for observable retry."""
        try:
            sock.close()
        except BaseException as exc:
            error_type = type(exc).__name__
            if not error_type.isalnum():
                error_type = "SocketCloseError"
            with self._close_failure_lock:
                self._failed_close_sockets[id(sock)] = (sock, error_type[:80])
        else:
            with self._close_failure_lock:
                self._failed_close_sockets.pop(id(sock), None)

    def diagnostics(self) -> dict[str, Any]:
        """Return bounded close-failure and worker-shutdown diagnostics."""
        with self._close_failure_lock:
            error_types = sorted({item[1] for item in self._failed_close_sockets.values()})[:16]
            failed_count = len(self._failed_close_sockets)
        thread = self._thread
        worker_alive = bool(thread is not None and thread.is_alive())
        if failed_count:
            detail = "socket_close_failed"
        elif worker_alive:
            detail = "worker_stopping"
        elif self.stop_event.is_set():
            detail = "stopped"
        else:
            detail = "none"
        return {
            "worker_alive": worker_alive,
            "socket_close_error_count": min(failed_count, 1024),
            "socket_close_error_types": error_types,
            "shutdown_detail": detail,
        }

    def stop(self, timeout: float = 5.0) -> None:
        # The outer event fence makes callback admission atomic with stop.
        # RLock permits an event callback to synchronously call stop itself.
        with self._event_admission_lock:
            with self._lifecycle_lock:
                with self._send_lock:
                    self.stop_event.set()
                    self.connected.clear()
                    self._subscriptions_synchronized = False
                    current = self._socket
                thread = self._thread
                self._status("Disconnected")
            if current is not None:
                self._close_socket_best_effort(current)
            if thread and thread is not threading.current_thread():
                thread.join(timeout=max(0.0, timeout))
            if thread is not None and thread.is_alive():
                raise RuntimeError(
                    "Streamer.bot connection worker is still shutting down; retry Stop shortly."
                )
            # A worker may have exited even though close() failed. Retain and
            # retry those exact handles; a dead worker is not proof of cleanup.
            with self._close_failure_lock:
                failed_sockets = [item[0] for item in self._failed_close_sockets.values()]
            for failed_socket in failed_sockets:
                self._close_socket_best_effort(failed_socket)
            snapshot = self.diagnostics()
            if snapshot["socket_close_error_count"]:
                error_type = snapshot["socket_close_error_types"][0]
                raise RuntimeError(
                    f"Streamer.bot socket cleanup failed ({error_type}); retry Stop to recover."
                )

    def _send(self, payload: dict[str, Any], *, expected_generation: int | None = None,
              expected_socket: Any | None = None, require_connected: bool = True) -> None:
        with self._send_lock:
            # Handshake writes are not yet connected/generation-bound, but
            # they must still respect shutdown once stop has been published.
            if self.stop_event.is_set():
                raise ConnectionError("Streamer.bot connection is stopping; request was not sent.")
            if expected_socket is not None and expected_socket is not self._socket:
                raise ConnectionError("Streamer.bot connection changed before the request could be sent.")
            if expected_generation is not None:
                if expected_generation != self._socket_generation:
                    raise ConnectionError("Streamer.bot connection changed before the request could be sent.")
                if self.stop_event.is_set() or (require_connected and not self.connected.is_set()):
                    raise ConnectionError("Streamer.bot connection is stopping; request was not sent.")
            current = self._socket
            if current is None:
                raise ConnectionError("Streamer.bot WebSocket is not connected")
            current.send(json.dumps(payload))

    def _handshake_request(self, payload: dict[str, Any], timeout: float = 8.0, *,
                           expected_socket: Any | None = None,
                           expected_generation: int | None = None) -> dict[str, Any]:
        if self.stop_event.is_set():
            raise ConnectionError("Streamer.bot connection was stopped during handshake.")
        # Bind the complete request/response exchange to the connection worker
        # that installed the socket. Never recapture mutable shared state here:
        # a delayed old handshake must not migrate onto a replacement session.
        with self._send_lock:
            handshake_socket = self._socket if expected_socket is None else expected_socket
            handshake_generation = (self._socket_generation if expected_generation is None
                                    else expected_generation)
            if (self.stop_event.is_set() or handshake_socket is not self._socket
                    or handshake_generation != self._socket_generation):
                raise ConnectionError("Streamer.bot connection changed before handshake.")
        request_id = "nr5-" + uuid.uuid4().hex
        self._send({**payload, "id": request_id},
                   expected_socket=handshake_socket,
                   expected_generation=handshake_generation,
                   require_connected=False)
        deadline = time.monotonic() + timeout
        while not self.stop_event.is_set() and time.monotonic() < deadline:
            current = handshake_socket
            if current is None:
                raise ConnectionError("Streamer.bot disconnected during handshake")
            current.settimeout(max(0.1, min(1.0, deadline - time.monotonic())))
            try:
                raw = current.recv()
            except websocket.WebSocketTimeoutException:
                continue
            packet = self._decode_packet(raw)
            with self._send_lock:
                if (self.stop_event.is_set()
                        or current is not self._socket
                        or self._socket_generation != handshake_generation):
                    raise ConnectionError("Streamer.bot connection changed during handshake.")
            if isinstance(packet, dict) and str(packet.get("id", "")) == request_id:
                if packet.get("status") not in {"ok", "error"}:
                    raise RuntimeError("Streamer.bot returned an invalid handshake status")
                return packet
            if isinstance(packet, dict) and packet.get("event"):
                self._emit_event(packet, expected_generation=handshake_generation)
                continue
            if isinstance(packet, dict) and (packet.get("id") or packet.get("status")):
                raise RuntimeError("Streamer.bot returned an unrelated handshake response")
        raise TimeoutError(f"Streamer.bot did not answer {payload.get('request')}")

    def request(self, request_name: str, *, timeout: float = 10.0,
                _connection_generation: int | None = None, **payload: Any) -> dict[str, Any]:
        """Send one correlated Streamer.bot request after the subscription handshake."""
        import math
        import re

        if not isinstance(request_name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,63}", request_name):
            raise ValueError("Streamer.bot request name must be a valid API request identifier.")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError("Streamer.bot request timeout must be greater than 0 and at most 120 seconds.")
        if {"request", "id"} & payload.keys():
            raise ValueError("Request payload cannot override request or correlation ID.")
        request_id = "nr5-" + uuid.uuid4().hex
        waiter = {"event": threading.Event(), "response": None, "completed": False,
                  "transport_failed": False, "generation": None}
        # Register atomically with stop/socket retirement. If cleanup wins
        # first, admission fails; if registration wins, the ensuing teardown
        # necessarily sees and terminally completes this waiter.
        with self._send_lock:
            if self.stop_event.is_set() or not self.connected.is_set():
                raise ConnectionError("Streamer.bot is not connected")
            generation = self._socket_generation
            if (_connection_generation is not None
                    and _connection_generation != generation):
                raise ConnectionError("Streamer.bot connection changed; retry on the current session.")
            if self._socket is None:
                raise ConnectionError("Streamer.bot WebSocket is not connected")
            waiter["generation"] = generation
            with self._request_lock:
                if request_id in self._pending_requests:
                    raise RuntimeError("Streamer.bot request correlation ID collision.")
                self._pending_requests[request_id] = waiter
        try:
            self._send({"request": request_name, "id": request_id, **payload},
                       expected_generation=generation)
            if not waiter["event"].wait(float(timeout)):
                # Resolve the deadline race under the same lock used by
                # response correlation. A response admitted before this
                # decision wins; otherwise timeout becomes terminal and a
                # late packet cannot revive the request.
                with self._request_lock:
                    if waiter["completed"]:
                        response = waiter["response"]
                    else:
                        waiter["completed"] = True
                        raise TimeoutError(f"Streamer.bot request {request_name} timed out")
            else:
                response = waiter["response"]
            if not isinstance(response, dict) or response.get("status") not in {"ok", "error"}:
                raise RuntimeError(f"Streamer.bot returned an invalid response to {request_name}")
            if response["status"] == "error":
                if waiter["transport_failed"]:
                    raise RuntimeError("Streamer.bot connection ended before the request was acknowledged.")
                # A correlated provider error is an explicit negative response.
                # Do not expose provider-supplied error text at this boundary.
                raise StreamerBotRequestRejected("Streamer.bot explicitly rejected the request.")
            return response
        finally:
            with self._request_lock:
                self._pending_requests.pop(request_id, None)

    def _dispatch_packet(self, packet: dict[str, Any], *,
                         expected_generation: int | None = None) -> None:
        # Correlation admission is atomic with socket retirement and stop:
        # otherwise a packet could pass the generation check, lose the send
        # lock, and complete its waiter after shutdown had already won.
        request_id = str(packet.get("id", ""))
        if expected_generation is not None:
            with self._send_lock:
                if (self.stop_event.is_set()
                        or expected_generation != self._socket_generation
                        or self._socket is None):
                    return
                if request_id:
                    with self._request_lock:
                        waiter = self._pending_requests.get(request_id)
                        if (waiter is not None and not waiter["completed"]
                                and waiter.get("generation") == expected_generation):
                            waiter["response"] = packet
                            waiter["completed"] = True
                            waiter["event"].set()
                            return
        elif request_id:
            # Compatibility callers without a socket token retain first-result
            # semantics, but production receive dispatch always supplies one.
            with self._request_lock:
                waiter = self._pending_requests.get(request_id)
                if waiter is not None and not waiter["completed"]:
                    waiter["response"] = packet
                    waiter["completed"] = True
                    waiter["event"].set()
                    return
        if packet.get("event"):
            self._emit_event(packet, expected_generation=expected_generation)

    def _fail_pending_requests(self, reason: str, *,
                               expected_generation: int | None = None) -> None:
        # Match the admission/dispatch lock order. A retiring socket may only
        # complete its own waiters; it must not clear requests admitted by a
        # newer generation.
        with self._send_lock:
            with self._request_lock:
                pending_ids = [
                    request_id for request_id, waiter in self._pending_requests.items()
                    if (expected_generation is None
                        or waiter.get("generation") == expected_generation)
                ]
                for request_id in pending_ids:
                    waiter = self._pending_requests.pop(request_id)
                    if not waiter["completed"]:
                        waiter["response"] = {"status": "error", "error": reason}
                        waiter["transport_failed"] = True
                        waiter["completed"] = True
                        waiter["event"].set()

    def _subscribe_session(self, session_socket: Any, session_generation: int) -> dict[str, Any]:
        """Subscribe a newly installed socket using the latest serialized configuration."""
        # Serialize reconnect recovery with live subscription updates. An update
        # already in flight must publish its acknowledged configuration before
        # this worker snapshots subscriptions for the replacement session.
        with self._subscription_lock:
            with self._send_lock:
                if (self.stop_event.is_set() or session_socket is not self._socket
                        or session_generation != self._socket_generation):
                    raise ConnectionError("Streamer.bot connection changed before subscription recovery.")
            subscriptions = json.loads(json.dumps(self.subscriptions))
            result = self._handshake_request({
                "request": "Subscribe",
                "events": subscriptions,
            }, expected_socket=session_socket,
                expected_generation=session_generation)
            StreamerBotProtocol.validate_subscription_response(result, subscriptions)
            if self.stop_event.is_set():
                raise ConnectionError("Streamer.bot connection was stopped during subscription.")
            with self._send_lock:
                if (self.stop_event.is_set() or session_socket is not self._socket
                        or session_generation != self._socket_generation):
                    raise ConnectionError("Streamer.bot connection changed during subscription recovery.")
                self.connected.set()
                self._subscriptions_synchronized = True
            return result

    def _invalidate_subscription_session(self, generation: int) -> None:
        """Retire a session whose subscription outcome can no longer be trusted."""
        with self._event_admission_lock:
            with self._send_lock:
                if generation != self._socket_generation or self._socket is None:
                    return
                socket = self._socket
                self.connected.clear()
                self._socket = None
                self._socket_generation += 1
                self._subscriptions_synchronized = False
        try:
            socket.close()
        except BaseException:
            # The worker's normal teardown/reconnect path remains authoritative;
            # a close failure must not hide the original subscription failure.
            pass

    def update_subscriptions(self, subscriptions: dict[str, list[str]]) -> dict[str, Any]:
        """Replace the active event subscriptions and require an exact provider acknowledgement."""
        normalized = StreamerBotProtocol.parse_subscriptions(json.dumps(subscriptions))
        with self._subscription_lock:
            if not self.connected.is_set() or self.stop_event.is_set():
                raise ConnectionError("Streamer.bot must be connected before updating subscriptions.")
            generation = self._socket_generation
            catalog_result = self.discovered.get("GetEvents", {})
            catalog = catalog_result.get("events") if catalog_result.get("status") == "ok" else None
            StreamerBotProtocol.validate_subscriptions_against_catalog(normalized, catalog)
            try:
                response = self.request("Subscribe", timeout=10, _connection_generation=generation,
                                        events=normalized)
                StreamerBotProtocol.validate_subscription_response(response, normalized)
                # Publish only after an exact acknowledgement from the same
                # session. Any uncertain outcome retires that session so its
                # reconnect handshake reapplies the last committed snapshot.
                with self._send_lock:
                    if (self.stop_event.is_set() or generation != self._socket_generation
                            or self._socket is None or not self.connected.is_set()):
                        raise ConnectionError("Streamer.bot connection changed while subscriptions were being updated.")
                    self.subscriptions = normalized
                    self._subscriptions_synchronized = True
                return response
            except BaseException:
                self._invalidate_subscription_session(generation)
                raise

    def discover_capabilities(self) -> dict[str, dict[str, Any]]:
        """Query capabilities only within the WebSocket session that started discovery."""
        if not self.connected.is_set():
            raise ConnectionError("Connect to Streamer.bot before refreshing capabilities.")
        generation = self._socket_generation
        discovered: dict[str, dict[str, Any]] = {}
        for request_name in ("GetInfo", "GetEvents", "GetBroadcaster", "GetActions", "GetCommands", "GetCodeTriggers"):
            if (not self.connected.is_set() or self.stop_event.is_set()
                    or generation != self._socket_generation):
                break
            try:
                response = self.request(request_name, timeout=8, _connection_generation=generation)
                if generation != self._socket_generation or not self.connected.is_set():
                    break
                discovered[request_name] = StreamerBotProtocol.validate_discovery_response(
                    request_name, response
                )
            except Exception as exc:
                discovered[request_name] = {
                    "status": "unavailable",
                    "error": f"{type(exc).__name__}: {exc}"[:240],
                }
        if generation != self._socket_generation or not self.connected.is_set():
            raise ConnectionError("Streamer.bot connection changed during capability discovery.")
        self.discovered = discovered
        return {name: dict(value) for name, value in discovered.items()}

    def _authenticate(self, auth: dict[str, str], *, expected_socket: Any | None = None,
                      expected_generation: int | None = None) -> None:
        mode = StreamerBotProtocol.authentication_mode(auth, self.password)
        if mode == "privileged-only":
            self._log("Streamer.bot authentication is enabled but no password is configured; privileged requests may be unavailable.")
            return
        if mode == "disabled":
            return
        secret = base64.b64encode(
            hashlib.sha256((self.password + auth["salt"]).encode("utf-8")).digest()
        ).decode("ascii")
        response = base64.b64encode(
            hashlib.sha256((secret + auth["challenge"]).encode("utf-8")).digest()
        ).decode("ascii")
        result = self._handshake_request(
            {"request": "Authenticate", "authentication": response},
            expected_socket=expected_socket, expected_generation=expected_generation,
        )
        if result.get("status") != "ok":
            raise PermissionError("Streamer.bot rejected WebSocket authentication")

    def _emit_event(self, packet: dict[str, Any], *,
                    expected_generation: int | None = None) -> None:
        # Keep callback admission serialized with stop/replacement/retirement.
        # Events observed during Hello/auth/Subscribe are discarded until the
        # exact socket generation has an acknowledged subscription snapshot.
        with self._event_admission_lock:
            if expected_generation is not None:
                with self._send_lock:
                    if (self.stop_event.is_set()
                            or expected_generation != self._socket_generation
                            or self._socket is None
                            or not self.connected.is_set()
                            or not self._subscriptions_synchronized):
                        return
            try:
                normalized = StreamerBotProtocol.normalize_event(packet)
            except (TypeError, ValueError):
                self._log("Ignored malformed Streamer.bot event envelope.")
                return
            self._event({
                "timestamp": normalized.timestamp,
                "source": normalized.source,
                "type": normalized.event_type,
                "data": normalized.data,
                "raw": normalized.raw,
            })

    def _retire_socket_generation(self, session_socket: Any,
                                   session_generation: int | None) -> Any | None:
        """Detach a socket only while its worker still owns the active generation."""
        if session_generation is None:
            return None
        with self._event_admission_lock:
            with self._send_lock:
                if (self._socket is not session_socket
                        or self._socket_generation != session_generation):
                    return None
                self.connected.clear()
                self._subscriptions_synchronized = False
                current, self._socket = self._socket, None
                self._socket_generation += 1
                return current

    def _run(self, on_status: Callable[[str], None] | None = None) -> None:
        delay = self.reconnect_min
        while not self.stop_event.is_set():
            session_generation = None
            session_socket = None
            try:
                self._status("Connecting", on_status)
                new_socket = websocket.create_connection(
                    self.url, timeout=2, enable_multithread=True
                )
                with self._event_admission_lock:
                    with self._send_lock:
                        self._socket_generation += 1
                        session_generation = self._socket_generation
                        session_socket = new_socket
                        self._socket = new_socket
                        self.connected.clear()
                        self._subscriptions_synchronized = False
                if self.stop_event.is_set():
                    raise ConnectionError("Streamer.bot connection was stopped during connect.")
                hello = self._decode_packet(session_socket.recv())
                info, auth = StreamerBotProtocol.validate_hello_packet(hello)
                self._log(
                    "Connected to " + str(info.get("name", "Streamer.bot")) +
                    " " + str(info.get("version", ""))
                )
                self._authenticate(
                    auth, expected_socket=session_socket,
                    expected_generation=session_generation,
                )
                result = self._subscribe_session(session_socket, session_generation)
                # Keep the socket and generation captured at installation;
                # all handshake and receive work belongs to this worker token.
                delay = self.reconnect_min
                self._status("Connected", on_status)
                self._log("Streamer.bot event subscriptions acknowledged")
                while not self.stop_event.is_set():
                    with self._send_lock:
                        if (self.stop_event.is_set()
                                or session_socket is not self._socket
                                or session_generation != self._socket_generation):
                            raise ConnectionError("Streamer.bot connection changed during receive.")
                    try:
                        raw = session_socket.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if not raw:
                        raise ConnectionError("Streamer.bot closed the WebSocket")
                    packet = self._decode_packet(raw)
                    if isinstance(packet, dict):
                        self._dispatch_packet(packet, expected_generation=session_generation)
            except Exception as exc:
                # Connection readiness is cleared only by retirement of the
                # socket generation that owns it; a stale worker must not
                # downgrade a replacement session.
                if not self.stop_event.is_set():
                    self._log(f"Streamer.bot connection error ({type(exc).__name__}): {exc}")
                    self._status(f"Reconnecting in {delay:g}s", on_status)
                    self.stop_event.wait(delay)
                    delay = min(delay * 2, self.reconnect_max)
            finally:
                current = self._retire_socket_generation(
                    session_socket, session_generation
                )
                if session_generation is not None:
                    self._fail_pending_requests(
                        "Streamer.bot disconnected",
                        expected_generation=session_generation,
                    )
                if current is not None:
                    self._close_socket_best_effort(current)
        self._status("Disconnected", on_status)
