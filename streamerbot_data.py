"""Bounded, identity-minimising Streamer.bot response and prompt classifiers."""
from __future__ import annotations

import re
from typing import Any


def summarize_active_viewers(response: dict[str, Any]) -> dict[str, int]:
    """Validate GetActiveViewers and immediately discard all viewer identities."""
    if not isinstance(response, dict) or response.get("status") != "ok":
        raise ValueError("Streamer.bot did not return a successful active-viewers response.")
    viewers = response.get("viewers")
    if not isinstance(viewers, list) or len(viewers) > 100000:
        raise ValueError("Streamer.bot active-viewers response has no valid bounded viewers list.")
    count = response.get("count")
    if count is not None and (
        isinstance(count, bool) or not isinstance(count, int) or count != len(viewers)
    ):
        raise ValueError("Streamer.bot active-viewers response count does not match its viewer list.")
    known_fields = {"id", "login", "display", "name", "role", "subscribed", "type"}
    viewers = [
        viewer for viewer in viewers
        if isinstance(viewer, dict)
        and (not viewer or any(key in viewer for key in known_fields))
    ]
    roles = []
    subscribed = 0
    for viewer in viewers:
        role = viewer.get("role", "")
        if role is not None and not isinstance(role, str):
            raise ValueError("Streamer.bot active-viewers response contains an invalid viewer role.")
        is_subscribed = viewer.get("subscribed", False)
        if not isinstance(is_subscribed, bool):
            raise ValueError("Streamer.bot active-viewers response contains an invalid subscription flag.")
        roles.append((role or "").strip().casefold())
        subscribed += int(is_subscribed)
    return {
        "total": len(viewers),
        "subscribed": subscribed,
        "moderators": sum(1 for role in roles if role == "moderator"),
        "broadcasters": sum(1 for role in roles if role == "broadcaster"),
    }


def classify_learning_signal(message: str) -> str:
    """Identify possible teaching/correction cues without retaining the message."""
    text = str(message or "").strip().casefold()
    if not text:
        return "none"
    correction_cues = (
        "that's not right", "that is not right", "you got that wrong", "actually,",
        "correction:", "it's actually", "it is actually", "i meant", "not quite",
        "the correct term", "you mean",
    )
    explanation_cues = (
        "because ", "the reason is", "that works by", "it works by", "this happens when",
        "for example", "in other words", "the difference is", "what that means is",
        "you can tell because", "it's called", "it is called",
    )
    if any(cue in text for cue in correction_cues):
        return "possible_correction"
    if any(cue in text for cue in explanation_cues):
        return "possible_explanation"
    return "none"


def classify_contribution_style(message: str) -> str:
    """Choose a light reply strategy from the addressed message, without storing it."""
    text = str(message or "").strip().casefold()
    if not text:
        return "conversational"
    support_cues = ("sad", "depressed", "lonely", "anxious", "worried", "rough day",
                    "bad day", "struggling", "heartbroken", "that hurts")
    celebration_cues = ("lets go", "let's go", "we did it", "won", "victory", "huge win",
                        "congrats", "congratulations", "pog", "🎉", "🎊")
    playful_cues = ("lol", "lmao", "rofl", "haha", "hehe", "😂", "🤣")
    wonder_cues = (
        "isn't it amazing", "isnt it amazing", "isn't it strange", "isnt it strange",
        "isn't it weird", "isnt it weird", "ever wonder", "think about it",
        "when you think about it", "the universe", "nature is", "tiny but",
        "something so simple", "everyday object", "fun fact", "mind blowing",
        "mind-blowing", "beautiful connection", "strange connection", "in common",
    )
    curiosity_cues = (
        "science", "scientific", "space", "planet", "stars", "black hole", "physics",
        "chemistry", "biology", "robot", "robotics", "engineering", "technology",
        "computer", "programming", "artificial intelligence", "machine learning",
        "quantum", "experiment", "discovery", "invention", "how it works", "evolution",
        "deep sea", "dinosaur", "history", "mathematics", "maths",
    )
    question_cues = ("what ", "why ", "how ", "when ", "where ", "who ", "which ",
                     "can you ", "could you ", "do you ", "is it ", "are there ")
    if any(cue in text for cue in support_cues):
        return "supportive"
    if any(
        cue in text if cue in {"🎉", "🎊"} else re.search(r"\b" + re.escape(cue) + r"\b", text)
        for cue in celebration_cues
    ):
        return "celebratory"
    if any(cue in text for cue in playful_cues):
        return "playful"
    strong_wonder_cues = tuple(cue for cue in wonder_cues if cue != "ever wonder")
    if any(cue in text for cue in strong_wonder_cues):
        return "wonder"
    if text.endswith("?") or any(cue in text for cue in question_cues):
        return "answer_and_explore"
    if any(cue in text for cue in wonder_cues):
        return "wonder"
    if any(cue in text for cue in curiosity_cues):
        return "curiosity"
    return "conversational"


def classify_model_prompt_profile(parameter_size: str) -> str:
    """Choose conservative prompt scaffolding from llama.cpp's reported parameter size."""
    if not isinstance(parameter_size, str):
        return "standard"
    match = re.search(r"(?i)(\d+(?:\.\d+)?)\s*B\b", parameter_size.strip())
    if not match:
        return "standard"
    size = float(match.group(1))
    if size < 8:
        return "compact"
    if size >= 30:
        return "high_capacity"
    return "standard"
