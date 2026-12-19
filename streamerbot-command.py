#!/usr/bin/env python3
"""Drop-in Streamer.bot command client for LocalCast AI.

All arguments after the script name are joined safely. The known !pp command
is parsed into viewer name, unchanged joke text, and the already-rolled RNG
value; other command text continues through the plain-message endpoint.

Existing command remains:
    streamerbot-command.py %username% their pp measures out at %randomNumber% cm long make a joke about it!
"""

import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PP_COMMAND_PATTERN = re.compile(
    r"^(?P<viewer>[A-Za-z0-9_]{1,25})\s+"
    r"(?P<message>.*?\b(?:their|your)\s+pp(?:\s*\([^)]{1,100}\))?\s+"
    r"(?:measures?\s+out\s+at|is)\s+"
    r"(?P<measurement>\d{1,2})\s*cm\b.*)$",
    re.IGNORECASE,
)


def build_payload(arguments: list[str]) -> dict[str, object]:
    """Build the API payload from Streamer.bot's expanded command arguments."""
    expanded = " ".join(str(item) for item in arguments).strip()
    if not expanded:
        return {}
    match = PP_COMMAND_PATTERN.match(expanded)
    if match:
        value = int(match.group("measurement"))
        if 1 <= value <= 30:
            # Streamer.bot expands %rawInput% to the invoking viewer name before this script runs; the first token is that name.
            # Keep the actual joke text intact and pass the known command meaning
            # and the already-rolled RNG value as separate trusted metadata.
            return {
                "message": match.group("message").strip(),
                "viewer_name": match.group("viewer"),
                "pp_measurement": value,
                "command_type": "pp_rng_joke",
            }
    # Never downgrade a recognisable PP-check template to ordinary LLM text.
    # A parser mismatch must fail visibly rather than reintroduce the consent refusal.
    if re.search(r"\bpp\b.*\b(?:measures?\s+out\s+at|is)\s+\d{1,2}\s*cm\b", expanded, re.IGNORECASE):
        raise ValueError("PP-check command format was not recognised; expected a viewer name and a 1-30 cm result.")
    # Non-PP commands remain compatible with the original plain-message route.
    return {"message": expanded}


def main() -> int:
    # Streamer.bot may pass command arguments as several tokens or one combined
    # argument. Joining supports both without argparse consuming message words.
    payload = build_payload(sys.argv[1:])
    if not payload:
        print("LocalCast AI: no command message was supplied.", file=sys.stderr)
        return 2

    base_url = os.environ.get("LOCALCAST_API_URL") or os.environ.get(
        "SAINT_API_URL", "http://127.0.0.1:8000",
    ).rstrip("/")
    api_url = base_url + "/api/v1/runtime/reply"

    # Structured PP metadata lets the backend resolve the invoking viewer for
    # personal stats. That lookup is best-effort and must not block the reply.
    payload = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}

    token = (os.environ.get("LOCALCAST_API_TOKEN") or os.environ.get("SAINT_API_TOKEN", "")).strip()
    if token:
        headers["Authorization"] = "Bearer " + token

    request = Request(api_url, data=payload, headers=headers, method="POST")

    try:
        with urlopen(request, timeout=125) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(detail)
            if isinstance(parsed, dict):
                detail = parsed.get("error", detail)
        except (ValueError, OSError):
            detail = "HTTP " + str(exc.code)
        print("LocalCast AI API error: " + str(detail)[:400], file=sys.stderr)
        return 1
    except (URLError, TimeoutError, OSError) as exc:
        print("LocalCast AI connection error: " + str(exc)[:300], file=sys.stderr)
        return 1
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print("LocalCast AI returned an invalid response: " + str(exc), file=sys.stderr)
        return 1

    reply = result.get("reply", "") if isinstance(result, dict) else ""
    if not isinstance(reply, str) or not reply.strip():
        print("LocalCast AI returned an empty reply.", file=sys.stderr)
        return 1

    # The backend sends live replies through Streamer.bot itself. In Offline
    # test mode it returns a generated preview without sending anything.
    if result.get("offline_mode") is True:
        print("Offline test mode: LocalCast AI generated a reply; nothing was sent.", file=sys.stderr)
    else:
        print("LocalCast AI sent the reply to Twitch.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
