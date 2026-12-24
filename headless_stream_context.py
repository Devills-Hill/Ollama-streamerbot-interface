"""Privacy-conscious stream topic extraction for the production runtime."""

import re


def extract_stream_topics(message: str) -> list[str]:
    """Retain generic keywords only; discard messages that resemble private data."""
    text = str(message or "")
    if (re.search(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", text)
            or re.search(r"(?:https?://|www\.)\S+", text, re.IGNORECASE)
            or re.search(r"\b(?:password|passwd|phone number|street address|my address|medical|diagnosis|"
                         r"medication|prescription|social security|credit card|bank account|"
                         r"my name is|i live (?:at|in)|date of birth|birthday|religion|political)\b",
                         text, re.IGNORECASE)
            or re.search(r"(?<!\w)(?:\+?\d[\d .()/-]{7,}\d)(?!\w)", text)):
        return []
    stopwords = {
        "about", "after", "again", "also", "because", "before", "being", "could",
        "does", "doing", "from", "have", "hello", "here", "just", "like", "make",
        "maybe", "more", "much", "need", "only", "please", "really", "should",
        "something", "still", "that", "their", "there", "these", "they", "thing",
        "think", "this", "those", "today", "want", "what", "when", "where", "which",
        "with", "would", "your", "youre", "yeah", "number", "five",
    }
    # Preserve case so likely proper names are not retained as topic tags.
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{3,}", text)
    return list(dict.fromkeys(
        token.lower() for token in tokens
        if token[0].islower() and token.lower() not in stopwords
    ))[:8]


def sanitize_stream_event_label(source: str, event_type: str) -> tuple[str, str]:
    """Return bounded source/event labels suitable for ephemeral stream context."""
    safe_source = re.sub(r"[^a-zA-Z0-9_-]", "", str(source or ""))[:24]
    safe_type = re.sub(r"[^a-zA-Z0-9_-]", "", str(event_type or ""))[:48]
    return safe_source, safe_type
