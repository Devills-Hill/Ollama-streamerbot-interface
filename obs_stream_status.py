"""Small OBS WebSocket v5 client for authoritative initial stream status."""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
from typing import Any


def _receive_json(connection: Any) -> dict[str, Any]:
    value = json.loads(connection.recv())
    if not isinstance(value, dict):
        raise ValueError("OBS returned an invalid WebSocket message.")
    return value


def query_obs_stream_status(host: str, port: int = 4455, password: str = "", timeout: float = 3.0) -> str:
    """Return 'live' or 'offline' using OBS GetStreamStatus; raise on unavailable/invalid replies."""
    host = str(host or "").strip()
    if not host or not 1 <= int(port) <= 65535:
        raise ValueError("A valid OBS WebSocket host and port are required.")
    import websocket

    # IPv6 literals must be bracketed in a WebSocket URL. The settings
    # validator intentionally accepts both bracketed and unbracketed forms,
    # so normalize them here rather than making valid IPv6 endpoints fail.
    url_host = host
    if ":" in host:
        literal = host[1:-1] if host.startswith("[") and host.endswith("]") else host
        try:
            address = ipaddress.ip_address(literal)
        except ValueError as exc:
            raise ValueError("OBS host containing colons must be a valid IPv6 address.") from exc
        if not isinstance(address, ipaddress.IPv6Address):
            raise ValueError("OBS host containing colons must be a valid IPv6 address.")
        url_host = f"[{address.compressed}]"
    elif host.startswith("[") or host.endswith("]"):
        raise ValueError("OBS host brackets are only valid around an IPv6 address.")
    connection = websocket.create_connection(
        f"ws://{url_host}:{int(port)}", timeout=max(1.0, min(float(timeout), 10.0)),
        enable_multithread=False, suppress_origin=True,
    )
    try:
        hello = _receive_json(connection)
        if hello.get("op") != 0 or not isinstance(hello.get("d"), dict):
            raise ValueError("OBS did not send a valid WebSocket Hello.")
        hello_data = hello["d"]
        identify: dict[str, Any] = {"rpcVersion": 1, "eventSubscriptions": 0}
        authentication = hello_data.get("authentication")
        if isinstance(authentication, dict):
            challenge = authentication.get("challenge")
            salt = authentication.get("salt")
            if not password or not isinstance(challenge, str) or not isinstance(salt, str):
                raise PermissionError("OBS WebSocket authentication is required but no valid password is configured.")
            secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest()).decode("ascii")
            identify["authentication"] = base64.b64encode(
                hashlib.sha256((secret + challenge).encode("utf-8")).digest()
            ).decode("ascii")
        connection.send(json.dumps({"op": 1, "d": identify}))
        identified = _receive_json(connection)
        if identified.get("op") != 2:
            raise ConnectionError("OBS WebSocket identification was not accepted.")
        request_id = "localcast-initial-stream-status"
        connection.send(json.dumps({
            "op": 6,
            "d": {"requestType": "GetStreamStatus", "requestId": request_id},
        }))
        while True:
            response = _receive_json(connection)
            if response.get("op") != 7:
                continue
            data = response.get("d")
            if not isinstance(data, dict) or data.get("requestId") != request_id:
                continue
            request_status = data.get("requestStatus")
            response_data = data.get("responseData")
            if not isinstance(request_status, dict) or request_status.get("result") is not True:
                code = request_status.get("code") if isinstance(request_status, dict) else "unknown"
                raise RuntimeError(f"OBS GetStreamStatus failed (code {code}).")
            if not isinstance(response_data, dict) or not isinstance(response_data.get("outputActive"), bool):
                raise ValueError("OBS GetStreamStatus did not include outputActive.")
            return "live" if response_data["outputActive"] else "offline"
    finally:
        connection.close()
