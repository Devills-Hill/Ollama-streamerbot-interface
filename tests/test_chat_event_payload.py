"""Contracts for Streamer.bot chat payload extraction."""

import pytest

from chat_event_payload import parse_chat_event_payload


def test_parses_string_message_and_user_fields():
    result = parse_chat_event_payload({
        "message": " hello ", "username": "Fallback",
        "user": {"login": "Viewer", "name": "Viewer Name"},
        "reply": {"threadUserLogin": "bot"},
    })
    assert result == (
        "hello", {"login": "Viewer", "name": "Viewer Name"},
        "viewer", "Viewer Name", {"threadUserLogin": "bot"},
    )


def test_parses_object_message_and_embedded_reply():
    result = parse_chat_event_payload({
        "message": {"text": " hi ", "reply": {"userLogin": "target"}},
        "chatter": {"userName": "Someone"},
    })
    assert result[0] == "hi"
    assert result[2:4] == ("someone", "someone")
    assert result[4] == {"userLogin": "target"}


def test_rejects_invalid_message_and_user_shapes():
    with pytest.raises(TypeError):
        parse_chat_event_payload({"message": 42})
    with pytest.raises(TypeError):
        parse_chat_event_payload({"message": "hi", "user": "not-an-object"})
