"""Bounded JSON response reader for native Twitch HTTP transports."""
from __future__ import annotations

import json


def read_bounded_json(response, max_bytes: int, *, chunk_size: int = 4096):
    """Decode JSON while retaining at most max_bytes plus one overflow byte."""
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("A positive response limit is required.")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1:
        raise ValueError("A positive response chunk size is required.")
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
    return json.loads(bytes(body))
