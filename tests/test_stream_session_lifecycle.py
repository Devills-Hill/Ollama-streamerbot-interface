"""Contracts for stream-session lifecycle coordination."""

import threading

from stream_session_lifecycle import handle_transport_disconnect, reset_stream_session_state


class RuntimeState:
    def __init__(self):
        self.context_lock = threading.Lock()
        self.context = [{"role": "user", "content": "private"}]
        self.stream_event_context = ["event"]
        self.viewer_event_context = {"123": [{"category": "support"}]}
        self.stream_event_counts = {"support": 1}
        self.stream_event_type_counts = {"Twitch.Follow": 1}
        self.stream_topic_counts = {"game": 2}
        self.stream_topic_threads = {"game": {"count": 2}}
        self.stream_question_threads = {"game": {"count": 1}}
        self.stream_topic_turn = 7
        self.current_personality_state = "excited"
        self.personality_state_remaining_turns = 2
        self.stream_is_live = True
        self.invalidated = 0
        self.rhythm_cleared = 0

    def invalidate_pending_replies(self):
        self.invalidated += 1

    def clear_chat_rhythm(self):
        self.rhythm_cleared += 1


def assert_ephemeral_state_cleared(runtime):
    assert runtime.context == []
    assert runtime.stream_event_context == []
    assert runtime.viewer_event_context == {}
    assert runtime.stream_event_counts == {}
    assert runtime.stream_event_type_counts == {}
    assert runtime.stream_topic_counts == {}
    assert runtime.stream_topic_threads == {}
    assert runtime.stream_question_threads == {}
    assert runtime.stream_topic_turn == 0
    assert runtime.current_personality_state == "thoughtful"
    assert runtime.personality_state_remaining_turns == 0


def test_new_stream_session_invalidates_and_resets_without_clearing_rhythm():
    runtime = RuntimeState()
    reset_stream_session_state(runtime, True)
    assert_ephemeral_state_cleared(runtime)
    assert runtime.invalidated == 1
    assert runtime.stream_is_live is True
    assert runtime.rhythm_cleared == 0


def test_transport_disconnect_resets_session_and_chat_rhythm():
    runtime = RuntimeState()
    handle_transport_disconnect(runtime)
    assert_ephemeral_state_cleared(runtime)
    assert runtime.invalidated == 1
    assert runtime.stream_is_live is False
    assert runtime.rhythm_cleared == 1
