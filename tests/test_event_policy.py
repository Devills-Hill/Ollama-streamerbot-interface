"""Contracts for pure Streamer.bot event policies."""

from types import SimpleNamespace

import pytest

from event_policy import (
    increment_event_type_count,
    parse_event_reaction_categories,
    stable_event_key,
)


def test_reaction_categories_are_validated_and_deduplicated():
    assert parse_event_reaction_categories('["community", "obs", "community"]') == ["community", "obs"]
    with pytest.raises(ValueError):
        parse_event_reaction_categories('{"community": true}')
    with pytest.raises(ValueError):
        parse_event_reaction_categories('["unknown"]')


def test_event_type_counts_are_sanitized_and_bounded():
    counts = increment_event_type_count({}, "Twitch!", "Follow")
    assert counts == {"twitch/Follow": 1}
    assert increment_event_type_count(counts, "Twitch!", "Follow") == {"twitch/Follow": 2}
    assert increment_event_type_count({}, "Twitch", "", 2) == {}
    with pytest.raises(ValueError):
        increment_event_type_count({}, "Twitch", "Follow", 0)


def test_stable_event_key_requires_explicit_id_and_is_namespaced():
    event = SimpleNamespace(source="Twitch", event_type="Follow", data={"eventId": "123"})
    assert stable_event_key(event) == stable_event_key(event)
    assert stable_event_key(SimpleNamespace(source="Twitch", event_type="Follow", data={})) is None
