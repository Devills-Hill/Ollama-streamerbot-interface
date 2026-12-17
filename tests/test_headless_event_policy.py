"""Contracts for production headless event-route classification."""

from headless_event_policy import classify_event_route


def test_offline_mode_lifecycle_events_do_not_change_real_stream_state():
    assert classify_event_route("Twitch", "StreamOnline", {}, True) == "offline_lifecycle"
    assert classify_event_route("Twitch", "StreamOffline", {}, True) == "offline_lifecycle"


def test_online_and_offline_routes_keep_lifecycle_precedence():
    assert classify_event_route("Twitch", "StreamOnline", {}, False) == "online"
    assert classify_event_route("Twitch", "StreamOffline", {}, False) == "offline"
    assert classify_event_route("Custom", "Event", {"type": "offline"}, False) == "offline"


def test_chat_and_other_events_are_distinguished():
    assert classify_event_route("Twitch", "ChatMessage", {}, False) == "chat"
    assert classify_event_route("OBS", "SceneChanged", {}, False) == "event"


def test_route_matching_is_case_insensitive():
    assert classify_event_route("tWiTcH", "sTrEaMoNlInE", {}, False) == "online"
    assert classify_event_route("tWiTcH", "cHaTmEsSaGe", {}, False) == "chat"
