#!/usr/bin/env python3
"""Stream test output while redacting the one-time dashboard bearer token."""
from __future__ import annotations

import re
import sys

_TOKEN_TEXT = re.compile(
    r"First-run web UI token \\(shown once\\):\\s*\\S+"
)

for line in sys.stdin:
    redacted = _TOKEN_TEXT.sub(
        "[REDACTED: first-run dashboard access token]", line
    )
    sys.stdout.write(redacted)
    sys.stdout.flush()
