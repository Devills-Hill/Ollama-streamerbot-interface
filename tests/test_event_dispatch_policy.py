"""Contracts for pure incoming Streamer.bot event routing."""

from event_dispatch_policy import classify_incoming_event


def test_synthetic_events_are_ignored_before_dispatch():
    assert classify_incoming_event("Twitch", "Follow", {"isTest": True}) == "ignore"
    assert classify_incoming_event("Twitch", "Follow", {"meta": {"isTest": True}}) == "ignore"


def test_stream_lifecycle_routes_take_precedence():
    assert classify_incoming_event("Twitch", "StreamOffline", {"type": "offline"}) == "offline"
    assert classify_incoming_event("Twitch", "StreamOnline", {}) == "online"


def test_chat_and_other_events_are_distinguished():
    assert classify_incoming_event("Twitch", "ChatMessage", {}) == "chat"
    assert classify_incoming_event("OBS", "SceneChanged", {}) == "event"
