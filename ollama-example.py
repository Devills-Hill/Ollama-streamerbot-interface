#!/usr/bin/env python3
"""Drop-in Streamer.bot command client for Saint Prototype NR5.

For the PP joke command, pass the invoking username and RNG result in the
message. The dashboard resolves the username to a stable Twitch ID over its
existing Streamer.bot WebSocket connection:
    ollama-example.py %username% their pp measures out at %randomNumber% cm long make a joke about it!
"""

import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a Streamer.bot command to Saint NR5.")
    parser.add_argument("--viewer-id", help="Stable Twitch user ID supplied by Streamer.bot.")
    parser.add_argument("--measurement", type=int, help="Fictional RNG result from 1 to 30.")
    parser.add_argument("message", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    message = " ".join(args.message).strip()
    if not message:
        print("Number 5: no message was supplied.", file=sys.stderr)
        return 2

    if bool(args.viewer_id) != (args.measurement is not None):
        parser.error("--viewer-id and --measurement must be supplied together.")
    if args.viewer_id and (not args.viewer_id.isdigit() or not 1 <= len(args.viewer_id) <= 32):
        parser.error("--viewer-id must be a numeric Twitch user ID.")
    if args.measurement is not None and not 1 <= args.measurement <= 30:
        parser.error("--measurement must be between 1 and 30.")

    base_url = os.environ.get("SAINT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    api_url = base_url + "/api/v1/runtime/reply"
    body = {"message": message}
    if args.viewer_id:
        body.update({"viewer_id": args.viewer_id, "pp_measurement": args.measurement})
    elif len(args.message) >= 2:
        # Keep the existing Streamer.bot argument string unchanged. The first
        # token is the invoking username; detect the same RNG value embedded
        # in the joke text so no second random roll can desynchronise memory.
        match = re.search(
            r"\\bmeasures?\\s+out\\s+at\\s+(\\d{1,2})\\s*cm\\b",
            message,
            flags=re.IGNORECASE,
        )
        if match:
            measurement = int(match.group(1))
            if 1 <= measurement <= 30:
                body.update({
                    "viewer_name": args.message[0].strip().lstrip("@"),
                    "pp_measurement": measurement,
                })
    payload = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("SAINT_API_TOKEN", "").strip()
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
            detail = parsed.get("error", detail) if isinstance(parsed, dict) else detail
        except (ValueError, OSError):
            detail = "HTTP " + str(exc.code)
        print("Number 5 API error: " + str(detail)[:400], file=sys.stderr)
        return 1
    except (URLError, TimeoutError, OSError) as exc:
        print("Number 5 connection error: " + str(exc)[:300], file=sys.stderr)
        return 1
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print("Number 5 returned an invalid response: " + str(exc), file=sys.stderr)
        return 1

    reply = result.get("reply", "") if isinstance(result, dict) else ""
    if not isinstance(reply, str) or not reply.strip():
        print("Number 5 returned an empty reply.", file=sys.stderr)
        return 1

    replacements = {
        "\u2014": "-", "\u2013": "-", "\u201c": '"', "\u201d": '"',
        "\u2018": "'", "\u2019": "'", "\u2026": "...", "\u2022": "*",
    }
    output = " ".join(reply.split()).strip()
    for old, new in replacements.items():
        output = output.replace(old, new)
    print(output.encode("ascii", errors="replace").decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
