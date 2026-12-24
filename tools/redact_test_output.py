#!/usr/bin/env python3
"""Stream test output while redacting the one-time dashboard bearer token."""
from __future__ import annotations

import re
import sys

_TOKEN_LINE = re.compile(
    r"^First-run web UI token \\(shown once\\):\\s*\\S+\\s*$"
)

for line in sys.stdin:
    if _TOKEN_LINE.match(line.rstrip("\\r\\n")):
        sys.stdout.write("[REDACTED: first-run dashboard access token]\\n")
    else:
        sys.stdout.write(line)
    sys.stdout.flush()
