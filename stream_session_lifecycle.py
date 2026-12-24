"""Stateful stream-session lifecycle operations for the Streamer.bot runtime.

The runtime owns synchronization primitives and queues; this module coordinates
their established lifecycle boundary without duplicating that ownership.
"""


def reset_stream_session_state(runtime, is_live: bool) -> None:
    """Invalidate old replies and clear ephemeral state for a new stream session."""
    runtime.invalidate_pending_replies()
    with runtime.context_lock:
        runtime.context.clear()
        runtime.stream_event_context.clear()
        runtime.viewer_event_context.clear()
        runtime.stream_event_counts.clear()
        runtime.stream_event_type_counts.clear()
        runtime.stream_topic_counts.clear()
        runtime.stream_topic_threads.clear()
        runtime.stream_question_threads.clear()
        runtime.stream_topic_turn = 0
        runtime.current_personality_state = "thoughtful"
        runtime.personality_state_remaining_turns = 0
        runtime.stream_is_live = bool(is_live)


def handle_transport_disconnect(runtime) -> None:
    """Apply the same session invalidation and rhythm reset on socket loss."""
    reset_stream_session_state(runtime, False)
    runtime.clear_chat_rhythm()
