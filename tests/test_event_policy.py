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


def test_event_type_counts_reject_corrupt_existing_state():
    import pytest

    for corrupt in (
        {"twitch/Follow": True},
        {"twitch/Follow": -1},
        {"twitch/Follow": 1.5},
        {"x" * 81: 1},
    ):
        with pytest.raises(ValueError):
            increment_event_type_count(corrupt, "Twitch", "Follow")


def test_event_type_counts_saturate_and_bound_input_processing():
    assert increment_event_type_count(
        {"twitch/Follow": 2_147_483_647}, "Twitch", "Follow"
    )["twitch/Follow"] == 2_147_483_647
    assert increment_event_type_count({}, "T" * 100000, "F" * 100000) == {
        "t" * 24 + "/" + "F" * 48: 1
    }


def test_reaction_categories_reject_oversized_payloads():
    import pytest

    with pytest.raises(ValueError):
        parse_event_reaction_categories('["community"]' + " " * 4096)
    with pytest.raises(ValueError):
        parse_event_reaction_categories('["community"]' * 33)

def test_event_count_rejects_non_text_identifiers_without_stringifying_them():
    class ExplosiveString:
        def __str__(self):
            raise AssertionError("untrusted identifier was stringified")

    with pytest.raises(ValueError, match="source"):
        increment_event_type_count({}, ExplosiveString(), "Follow")
    with pytest.raises(ValueError, match="(?i)event type"):
        increment_event_type_count({}, "Twitch", ExplosiveString())


def test_stable_event_key_ignores_non_scalar_and_oversized_ids():
    event = SimpleNamespace(
        source="Twitch", event_type="Follow",
        data={"eventId": {"nested": "value"}, "messageId": "x" * 257, "id": []},
    )
    assert stable_event_key(event) is None


def test_stable_event_key_accepts_bounded_integer_ids():
    event = SimpleNamespace(source="Twitch", event_type="Follow", data={"eventId": 123})
    assert stable_event_key(event) == stable_event_key(
        SimpleNamespace(source="Twitch", event_type="Follow", data={"eventId": "123"})
    )
