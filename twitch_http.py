"""Bounded JSON response reader for native Twitch HTTP transports."""
from __future__ import annotations

import json

_MAX_CHUNK_SIZE = 65_536


def _reject_json_constant(value: str):
    raise ValueError("Invalid JSON constant.")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


def read_bounded_json(response, max_bytes: int, *, chunk_size: int = 4096):
    """Decode JSON while retaining at most max_bytes plus one overflow byte."""
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("A positive response limit is required.")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or not 1 <= chunk_size <= _MAX_CHUNK_SIZE:
        raise ValueError("Response chunk size must be between 1 and 65536 bytes.")
    body = bytearray()
    for chunk in response.iter_content(chunk_size=chunk_size):
        if not chunk:
            continue
        if not isinstance(chunk, (bytes, bytearray)):
            raise ValueError("Invalid response stream.")
        remaining = max_bytes + 1 - len(body)
        body.extend(chunk[:remaining])
        if len(body) > max_bytes:
            raise ValueError("Response exceeds its size limit.")
    # Provider JSON is UTF-8; do not auto-detect UTF-16/32 encodings.
    decoded = bytes(body).decode("utf-8")
    try:
        return json.loads(decoded, parse_constant=_reject_json_constant,
                          object_pairs_hook=_unique_json_object)
    except RecursionError:
        raise ValueError("Response JSON exceeds the supported nesting depth.") from None
