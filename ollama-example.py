#!/usr/bin/env python3
"""Drop-in Streamer.bot command client for Saint Prototype NR5.

All arguments after the script name are joined into the viewer message.
This deliberately does not parse Streamer.bot placeholders or require a
viewer lookup: the expanded command text is forwarded unchanged to the
working runtime-reply endpoint.

Existing command remains:
    ollama-example.py %username% their pp measures out at %randomNumber% cm long make a joke about it!
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> int:
    # Streamer.bot may pass the command as many argv tokens or as one
    # combined argument. Joining handles both forms without argparse
    # consuming the username or treating message words as options.
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        print("Number 5: no command message was supplied.", file=sys.stderr)
        return 2

    base_url = os.environ.get(
        "SAINT_API_URL",
        "http://127.0.0.1:8000",
    ).rstrip("/")
    api_url = base_url + "/api/v1/runtime/reply"

    # Send only the message. Do not trigger optional viewer-name lookup:
    # a lookup failure must never prevent an otherwise valid command reply.
    payload = json.dumps({"message": message}).encode("utf-8")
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
            if isinstance(parsed, dict):
                detail = parsed.get("error", detail)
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

    # The backend sends the reply through Streamer.bot itself. Keep stdout
    # empty so an Execute Program output-capture action cannot send it twice.
    print("Number 5 sent the reply to Twitch.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
