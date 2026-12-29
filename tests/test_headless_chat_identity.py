"""Contracts for headless Twitch chat identity normalization."""

from headless_chat_identity import normalize_bot_login, normalize_chat_identity


def test_bot_login_is_optional_and_normalized():
    assert normalize_bot_login(None) == ""
    assert normalize_bot_login(" @LocalCastBot ") == "localcastbot"


def test_chat_identity_prefers_login_over_display_name_fields():
    assert normalize_chat_identity(
        {"userLogin": "viewer_login", "userName": "Viewer Display"}, {}
    ) == ("viewer_login", "Viewer Display")
    assert normalize_chat_identity({"login": " Viewer "}, {"username": "fallback"}) == ("viewer", "Viewer")
    assert normalize_chat_identity({"userName": "VIEWER"}, {}) == ("viewer", "VIEWER")
    assert normalize_chat_identity({}, {"username": "Fallback"}) == ("fallback", "Fallback")


def test_display_name_falls_back_to_login_then_viewer():
    assert normalize_chat_identity({"login": "viewer"}, {}) == ("viewer", "viewer")
    assert normalize_chat_identity({}, {}) == ("", "Viewer")


def test_reply_target_login_normalizes_common_reply_metadata():
    from headless_chat_identity import reply_target_login

    assert reply_target_login({"userLogin": " Alice "}) == "alice"
    assert reply_target_login({"parentUserLogin": "BOB"}) == "bob"
    assert reply_target_login({"parent_user_login": "Carol"}) == "carol"
    assert reply_target_login({"userLogin": "", "parentUserLogin": "Dave"}) == "dave"
    assert reply_target_login(None) == ""


def test_broadcaster_oauth_identity_never_overrides_configured_chat_bot_login():
    from headless_chat_identity import resolve_bot_login

    assert resolve_bot_login("saint_prototype_nr5", "devills_hill") == "saint_prototype_nr5"
    assert resolve_bot_login("@ConfiguredBot", None) == "configuredbot"
    assert resolve_bot_login("", "Devills_Hill") == "devills_hill"
    assert resolve_bot_login(None, "@Devills_Hill") == "devills_hill"
    assert resolve_bot_login("", None) == ""
