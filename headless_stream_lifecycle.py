"""Stream-local state reset for the Docker headless runtime."""


def reset_stream_context(runtime, *, clear_conversation: bool = False) -> None:
    """Clear transient stream signals under the runtime's existing state lock."""
    with runtime._lock:
        if clear_conversation:
            runtime.conversation_history.clear()
        runtime.character_state = "thoughtful"
        runtime.character_state_remaining = 0
        runtime.recent_movie_reference_keys.clear()
        runtime.stream_topic_counts.clear()
        runtime.stream_event_context.clear()
        runtime.stream_event_counts.clear()
        runtime.last_chat_activity = 0.0
        runtime.proactive_times.clear()
        runtime.event_reaction_times.clear()
