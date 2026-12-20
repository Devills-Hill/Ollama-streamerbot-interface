"""In-memory Streamer.bot peer for deterministic event and request replay tests.

This simulator drives the production StreamerBotConnection packet dispatcher.
It never opens a socket, contacts Twitch/OBS, or executes real Streamer.bot actions.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


class InMemoryStreamerBotPeer:
    """A small protocol peer attached to a production connection instance."""

    def __init__(
        self,
        connection: Any,
        responses: dict[str, dict[str, Any]] | None = None,
        on_request: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None,
    ) -> None:
        self.connection = connection
        self.responses = responses or {}
        self.on_request = on_request
        self.requests: list[dict[str, Any]] = []
        self.received_events: list[dict[str, Any]] = []
        self.connected = True
        connection.connected.set()
        connection._send = self.send

    def send(self, packet: dict[str, Any], *, expected_generation: int | None = None) -> None:
        """Accept a client request and synchronously return its configured response."""
        if not self.connected:
            raise ConnectionError("Simulated Streamer.bot peer is disconnected")
        request = dict(packet)
        self.requests.append(request)
        response = self.on_request(request) if self.on_request else None
        if response is None:
            response = self.responses.get(request.get("request"), {"status": "ok"})
        self.connection._dispatch_packet({
            **response,
            "id": request.get("id"),
            "request": request.get("request"),
        })

    def emit(self, packet: dict[str, Any]) -> None:
        """Deliver an event envelope exactly through the production packet dispatcher."""
        if not self.connected:
            raise ConnectionError("Cannot emit while the simulated peer is disconnected")
        self.received_events.append(dict(packet))
        self.connection._dispatch_packet(packet)

    def emit_event(self, source: str, event_type: str, data: dict[str, Any] | None = None,
                   *, timestamp: str = "2026-01-01T12:00:00Z") -> dict[str, Any]:
        packet = {
            "timeStamp": timestamp,
            "event": {"source": source, "type": event_type},
            "data": data or {},
        }
        self.emit(packet)
        return packet

    def replay(self, packets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replay a recorded, already-sanitized sequence in its original order."""
        for packet in packets:
            self.emit(packet)
        return list(self.received_events)

    def disconnect(self, reason: str = "simulated disconnect") -> None:
        if not self.connected:
            return
        self.connected = False
        self.connection.connected.clear()
        self.connection._fail_pending_requests(reason)

    def reconnect(self) -> None:
        self.connected = True
        self.connection.connected.set()
