#!/usr/bin/env python3
"""Drop-in Streamer.bot command client for Saint Prototype NR5.

Keep existing command arguments unchanged, for example:
    ollama-example.py %username% tell a joke about their score!
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> int:
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        print("Number 5: no message was supplied.", file=sys.stderr)
        return 2

    base_url = os.environ.get("SAINT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    api_url = base_url + "/api/v1/runtime/reply"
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
