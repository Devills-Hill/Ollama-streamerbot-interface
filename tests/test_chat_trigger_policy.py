"""Contracts for addressed-chat trigger decisions."""

from chat_trigger_policy import evaluate_chat_trigger


def test_exact_bot_mention_triggers_without_matching_username_prefix():
    result = evaluate_chat_trigger("hello @localcast!", "localcast", {})
    assert result["mentioned"] is True
    assert result["should_trigger"] is True
    assert result["is_reply_to_bot"] is False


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
    ):
        result = evaluate_chat_trigger("I agree", "localcast", reply)
        assert result["is_reply_to_bot"] is False
        assert result["should_trigger"] is False
