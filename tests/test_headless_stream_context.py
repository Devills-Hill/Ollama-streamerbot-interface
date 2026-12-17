"""Contracts for privacy-conscious production stream topic extraction."""

from headless_stream_context import extract_stream_topics


def test_extracts_only_generic_lowercase_topics():
    assert extract_stream_topics("we love minecraft and speedrunning") == ["love", "minecraft", "speedrunning"]


def test_rejects_messages_containing_private_or_sensitive_patterns():
    assert extract_stream_topics("email me at viewer@example.com") == []
    assert extract_stream_topics("visit https://example.com") == []
    assert extract_stream_topics("my phone number is 123-456-7890") == []
    assert extract_stream_topics("my medical diagnosis is private") == []
    assert extract_stream_topics("my name is Alex") == []


def test_omits_proper_names_and_common_words():
    assert extract_stream_topics("Hello Twitch, we really want minecraft") == ["minecraft"]


def test_topic_output_is_unique_and_bounded():
    result = extract_stream_topics("minecraft minecraft speedrunning speedrunning modding crafting building exploring")
    assert len(result) <= 8
    assert len(result) == len(set(result))


def test_empty_and_non_string_inputs_are_safe():
    assert extract_stream_topics("") == []
    assert extract_stream_topics(None) == []


def test_stream_event_labels_are_sanitized_and_bounded():
    from headless_stream_context import sanitize_stream_event_label

    assert sanitize_stream_event_label("Twitch / user", "Follow Event!") == ("Twitchuser", "FollowEvent")
    source, event_type = sanitize_stream_event_label("S" * 40, "E" * 80)
    assert source == "S" * 24
    assert event_type == "E" * 48
    assert sanitize_stream_event_label("", "") == ("", "")
