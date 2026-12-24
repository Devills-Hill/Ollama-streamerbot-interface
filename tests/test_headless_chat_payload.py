"""Contracts for production headless chat payload parsing."""

from headless_chat_payload import parse_chat_payload


def test_message_object_prefers_text_then_message_then_top_level_text():
    assert parse_chat_payload({"message": {"text": " hello "}, "user": {"login": "a"}}) == ("hello", {}, {"login": "a"})
    assert parse_chat_payload({"message": {"message": " hello "}, "text": "fallback"})[0] == "hello"
    assert parse_chat_payload({"message": {}, "text": " fallback "})[0] == "fallback"


def test_scalar_message_uses_top_level_text_before_message_value():
    assert parse_chat_payload({"message": "body", "text": " top "}) == ("top", {}, {})
    assert parse_chat_payload({"message": " body "}) == ("body", {}, {})


def test_reply_and_chatter_fallbacks_are_preserved():
    assert parse_chat_payload({"message": {"reply": {"id": "m"}}, "chatter": {"login": "viewer"}}) == ("", {"id": "m"}, {"login": "viewer"})
    assert parse_chat_payload({"reply": {"id": "top"}, "user": {"login": "u"}, "chatter": {"login": "fallback"}}) == ("", {"id": "top"}, {"login": "u"})


def test_missing_payload_fields_return_empty_defaults():
    assert parse_chat_payload({}) == ("", {}, {})
