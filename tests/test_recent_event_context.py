from recent_event_context import append_recent_event_context, format_recent_event_context


def test_goal_event_facts_are_retained_for_follow_up_questions():
    events = append_recent_event_context(
        [], "Twitch", "GoalProgress",
        "goal_description=Subathon goal; currentAmount=25; targetAmount=50",
        "The stream goal just reached 25 out of 50!",
    )
    context = format_recent_event_context(events)
    assert "goal_description=Subathon goal" in context
    assert "currentAmount=25" in context
    assert "targetAmount=50" in context
    assert "LocalCast AI's previous public reaction" in context


def test_recent_event_context_is_bounded_and_keeps_newest_event():
    events = []
    for index in range(12):
        events = append_recent_event_context(
            events, "Twitch", "GoalProgress", f"goal_description=Goal {index}",
            f"Goal update {index}",
        )
    assert len(events) == 8
    context = format_recent_event_context(events)
    assert "Goal 11" in context
    assert "Goal 0" not in context


def test_invalid_or_empty_event_facts_are_not_remembered():
    assert append_recent_event_context([], "Twitch", "GoalProgress", "", "Something happened") == []
    assert format_recent_event_context([{"source": "Twitch"}]) == ""


def test_recent_event_context_strips_control_characters_and_bounds_text():
    events = append_recent_event_context(
        [], "Twitch\n", "GoalProgress",
        "goal_description=Goal\x00 1" + ("x" * 2000),
        "Reaction\n" + ("y" * 400),
    )
    assert len(events) == 1
    assert "\x00" not in events[0]["details"]
    assert len(events[0]["details"]) <= 1400
    assert len(events[0]["reaction"]) <= 220
