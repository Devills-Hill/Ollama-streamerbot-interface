"""Pure validation and capability classification for Streamer.bot requests."""
from __future__ import annotations

import math
import re
from typing import Any


def classify_request_capability_failure(response: dict[str, Any]) -> str | None:
    """Classify definitive API rejections; transient failures must not poison capability state."""
    if not isinstance(response, dict):
        return None
    status = str(response.get("status") or "").casefold()
    code = str(response.get("code") or response.get("errorCode") or "").casefold()
    code = code.replace("_", " ").replace("-", " ")
    message = " ".join(str(response.get(key) or "") for key in ("error", "message", "reason")).casefold()
    combined = f"{status} {code} {message}"
    if any(token in combined for token in ("unauthor", "forbidden", "permission denied", "access denied", "not permitted")):
        return "unauthorized"
    if any(token in combined for token in ("unsupported", "not supported", "unknown request", "request not found", "invalid request")):
        return "unsupported"
    return None


def validate_request_envelope(request_name: Any, timeout: Any, payload: dict[str, Any]) -> None:
    """Reject invalid request names, timeouts and attempts to override correlation fields."""
    if not isinstance(request_name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,63}", request_name):
        raise ValueError("Streamer.bot request name must be a valid API request identifier.")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValueError("Streamer.bot request timeout must be a finite value greater than 0 and at most 120 seconds.")
    # Integers are always finite; math.isfinite() can overflow converting huge ints.
    if ((isinstance(timeout, float) and not math.isfinite(timeout))
            or timeout <= 0 or timeout > 120):
        raise ValueError("Streamer.bot request timeout must be a finite value greater than 0 and at most 120 seconds.")
    if not isinstance(payload, dict) or {"request", "id"} & payload.keys():
        raise ValueError("Streamer.bot request payload cannot override the request name or correlation ID.")
