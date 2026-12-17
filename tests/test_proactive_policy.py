"""Contract coverage for proactive-message eligibility policy."""

from proactive_policy import proactive_eligible


def test_proactive_requires_all_runtime_guards():
    base = dict(
        enabled=True, connected=True, stream_live=True,
        quiet_seconds=90, quiet_required=60, queue_empty=True,
        reply_busy=False, recent_sends=[], now=1000,
        cooldown=300, hourly_cap=3, chat_pace="quiet",
    )
    assert proactive_eligible(**base)
    for change in (
        {"enabled": False}, {"connected": False}, {"stream_live": False},
        {"quiet_seconds": 10}, {"queue_empty": False}, {"reply_busy": True},
        {"chat_pace": "busy"}, {"chat_pace": "very busy"},
        {"viewer_conversation_active": True},
    ):
        assert not proactive_eligible(**(base | change))


def test_proactive_enforces_cooldown_and_hourly_cap():
    base = dict(
        enabled=True, connected=True, stream_live=True,
        quiet_seconds=90, quiet_required=60, queue_empty=True,
        reply_busy=False, now=2000, cooldown=300, hourly_cap=2,
        chat_pace="quiet",
    )
    assert not proactive_eligible(**(base | {"recent_sends": [1900]}))
    assert not proactive_eligible(**(base | {"recent_sends": [1500, 1700]}))
    assert proactive_eligible(**(base | {"recent_sends": [1500]}))
