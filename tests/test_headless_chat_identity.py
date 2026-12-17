"""Contracts for headless Twitch chat identity normalization."""

from headless_chat_identity import normalize_bot_login, normalize_chat_identity


def test_bot_login_is_optional_and_normalized():
    assert normalize_bot_login(None) == ""
    assert normalize_bot_login(" @LocalCastBot ") == "localcastbot"


def test_chat_identity_preserves_streamerbot_fallback_order():
    assert normalize_chat_identity({"login": " Viewer "}, {"username": "fallback"}) == ("viewer", "Viewer")
    assert normalize_chat_identity({"userName": "VIEWER"}, {}) == ("viewer", "VIEWER")
    assert normalize_chat_identity({}, {"username": "Fallback"}) == ("fallback", "Fallback")


def test_display_name_falls_back_to_login_then_viewer():
    assert normalize_chat_identity({"login": "viewer"}, {}) == ("viewer", "viewer")
    assert normalize_chat_identity({}, {}) == ("", "Viewer")
