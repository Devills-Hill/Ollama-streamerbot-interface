"""Contracts for the Docker runtime stream-context lifecycle reset."""

import threading

from headless_stream_lifecycle import reset_stream_context


class RuntimeState:
    def __init__(self):
        self._lock = threading.RLock()
        self.conversation_history = [{"role": "user", "content": "recent"}]
        self.character_state = "excited"
        self.character_state_remaining = 3
        self.recent_movie_reference_keys = ["legacy"]
        self.stream_topic_counts = {"game": 2}
        self.stream_event_context = ["follow"]
        self.stream_event_counts = {"support": 1}
        self.last_chat_activity = 123.0
        self.proactive_times = [1.0]
        self.event_reaction_times = [2.0]


def test_stream_reset_clears_transient_state_but_preserves_conversation_by_default():
    runtime = RuntimeState()
    reset_stream_context(runtime)
    assert runtime.conversation_history == [{"role": "user", "content": "recent"}]
    assert runtime.character_state == "thoughtful"
    assert runtime.character_state_remaining == 0
    assert runtime.recent_movie_reference_keys == []
    assert runtime.stream_topic_counts == {}
    assert runtime.stream_event_context == []
    assert runtime.stream_event_counts == {}
    assert runtime.last_chat_activity == 0.0
    assert runtime.proactive_times == []
    assert runtime.event_reaction_times == []


def test_new_stream_can_clear_rolling_conversation_when_requested():
    runtime = RuntimeState()
    reset_stream_context(runtime, clear_conversation=True)
    assert runtime.conversation_history == []
