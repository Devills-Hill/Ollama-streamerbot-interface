"""Word-aware, bounded chat-message chunking helpers."""

import re

@staticmethod
def split_chat_message(message: str, max_chars: int = 450) -> list[str]:
    """Split chat output into conservative, word-aware platform-sized messages."""
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 1 <= max_chars <= 500:
        raise ValueError("Chat message chunk size must be an integer from 1 to 500.")
    remaining = str(message or "").strip()
    if not remaining:
        return []
    chunks: list[str] = []
    while len(remaining) > max_chars:
        window = remaining[:max_chars + 1]
        # Prefer a whitespace boundary so normal words are not broken.
        boundaries = list(re.finditer(r"\s+", window))
        if boundaries and boundaries[-1].start() > 0:
            boundary = boundaries[-1]
            cut = boundary.start()
            next_start = boundary.end()
        else:
            # A single unusually long token has no safe word boundary.
            cut = max_chars
            next_start = cut
        chunk = remaining[:cut].rstrip()
        if not chunk:
            cut = max_chars
            next_start = cut
            chunk = remaining[:cut]
        chunks.append(chunk)
        remaining = remaining[next_start:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks
