"""Contracts for owner-authored community milestone rules."""

import pytest

from community_milestone_policy import active_community_milestones, parse_community_milestones


def test_rules_are_deduplicated_and_case_normalized():
    rules = parse_community_milestones(
        '[{"event":"Twitch/Follow","every":10,"note":"Celebrate our community!"},'
        '{"event":"twitch/Follow","every":10,"note":"duplicate"}]'
    )
    assert rules == [{"event": "twitch/Follow", "every": 10, "note": "Celebrate our community!"}]


def test_milestones_activate_only_at_reached_intervals():
    rules = parse_community_milestones(
        '[{"event":"twitch/Follow","every":10,"note":"A little community celebration!"}]'
    )
    assert active_community_milestones(rules, {"twitch/Follow": 9}) == []
    first = active_community_milestones(rules, {"twitch/Follow": 10})[0]
    assert "first configured milestone" in first
    assert "10 observed event(s)" in first
    recurring = active_community_milestones(rules, {"twitch/Follow": 23})[0]
    assert "recurring tradition milestone #2" in recurring
    assert "20 observed event(s)" in recurring
    assert "23 currently observed" in recurring


@pytest.mark.parametrize("raw", [
    "not-json",
    '{"event":"twitch/Follow","every":10,"note":"hello"}',
    '[{"event":"bad event/Follow","every":10,"note":"hello"}]',
    '[{"event":"twitch/Follow","every":0,"note":"hello"}]',
    '[{"event":"twitch/Follow","every":10.5,"note":"hello"}]',
    '[{"event":"twitch/Follow","every":10,"note":"my password is secret"}]',
    '[{"event":"twitch/Follow","every":10,"note":"contact me at viewer@example.com"}]',
    '[{"event":"twitch/Follow","every":10,"note":"visit https://example.com"}]',
    '[{"event":"twitch/Follow","every":10,"note":"hello","extra":true}]',
])
def test_invalid_or_sensitive_rules_are_rejected(raw):
    with pytest.raises(ValueError):
        parse_community_milestones(raw)


def test_unmatched_event_counts_do_not_activate_rules():
    rules = parse_community_milestones(
        '[{"event":"twitch/Follow","every":5,"note":"Community tradition"}]'
    )
    assert active_community_milestones(rules, {"twitch/Raid": 50}) == []
