"""Contracts for addressed-chat trigger decisions."""

from chat_trigger_policy import evaluate_chat_trigger


def test_exact_bot_mention_triggers_without_matching_username_prefix():
    result = evaluate_chat_trigger("hello @localcast!", "localcast", {})
    assert result["mentioned"] is True
    assert result["should_trigger"] is True
    assert result["is_reply_to_bot"] is False


def test_malformed_double_at_and_embedded_mentions_do_not_trigger():
    for message in ("@@localcast", "hello@@localcast", "hello@localcast"):
        result = evaluate_chat_trigger(message, "localcast", {})
        assert result["mentioned"] is False
        assert result["should_trigger"] is False


def test_direct_reply_to_bot_triggers_and_reply_to_viewer_is_separate():
    bot_reply = evaluate_chat_trigger("thanks", "localcast", {"userLogin": "LocalCast"})
    viewer_reply = evaluate_chat_trigger("thanks", "localcast", {"parentUserLogin": "someone"})
    assert bot_reply["is_reply_to_bot"] is True
    assert bot_reply["should_trigger"] is True
    assert viewer_reply["is_reply_to_viewer"] is True
    assert viewer_reply["should_trigger"] is False


def test_invalid_reply_shape_is_ignored_and_login_is_normalized():
    result = evaluate_chat_trigger("ordinary chat", "@LocalCast", "invalid")
    assert result["reply_login"] == ""
    assert result["should_trigger"] is False

def test_thread_root_metadata_never_counts_as_direct_reply_to_bot():
    for reply in (
        {"threadUserLogin": "localcast"},
        {"userLogin": "localcast", "threadUserLogin": "another_viewer"},
        {"userLogin": "localcast", "thread_user_id": "thread-root-1"},
    ):
        result = evaluate_chat_trigger("I agree", "localcast", reply)
        assert result["is_reply_to_bot"] is False
        assert result["should_trigger"] is False


def test_threaded_reply_uses_explicit_parent_not_current_chatter_login():
    result = evaluate_chat_trigger(
        "I agree", "localcast",
        {"userLogin": "localcast", "thread_user_login": "another_viewer",
         "parent_user_login": "another_viewer"},
    )
    assert result["reply_login"] == "another_viewer"
    assert result["is_reply_to_bot"] is False
    assert result["should_trigger"] is False


def test_eventsub_snake_case_reply_parent_login_triggers_case_insensitively():
    result = evaluate_chat_trigger(
        "thanks for the help", "LocalCastBot",
        {"parent_user_login": "LOCALCASTBOT", "parent_message_id": "parent-1"},
    )
    assert result["reply_login"] == "localcastbot"
    assert result["is_reply_to_bot"] is True
    assert result["should_trigger"] is True


def test_reply_to_another_user_does_not_trigger_even_when_thread_root_is_bot():
    result = evaluate_chat_trigger(
        "thanks", "localcastbot",
        {"parentUserLogin": "another_viewer", "threadUserLogin": "localcastbot"},
    )
    assert result["is_reply_to_bot"] is False
    assert result["is_reply_to_viewer"] is True
    assert result["should_trigger"] is False

def test_twitch_typed_mention_fragment_triggers_when_plain_text_has_no_login():
    result = evaluate_chat_trigger(
        "hello there", "localcastbot", {},
        [{"type": "text", "text": "hello "},
         {"type": "mention", "text": "@LocalCastBot", "user_id": "123",
          "user_login": "LocalCastBot", "user_name": "LocalCastBot"},
         {"type": "text", "text": " how are you?."}],
    )
    assert result["mentioned"] is True
    assert result["should_trigger"] is True


def test_twitch_mention_fragment_does_not_match_another_user_or_plain_text():
    fragments = [
        {"type": "mention", "text": "@localcastbot2", "user_login": "localcastbot2"},
    ]
    result = evaluate_chat_trigger("@someone else", "localcastbot", {}, fragments)
    assert result["mentioned"] is False
    assert result["should_trigger"] is False


def test_non_mention_fragment_with_bot_text_does_not_trigger():
    result = evaluate_chat_trigger(
        "ordinary text", "localcastbot", {},
        [{"type": "text", "text": "@localcastbot"}],
    )
    assert result["mentioned"] is False
    assert result["should_trigger"] is False
