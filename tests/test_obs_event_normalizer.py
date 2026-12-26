import pytest

from obs_event_normalizer import flatten_obs_event_data


def test_obs_flattening_rejects_excessive_source_entries_before_expansion():
    payload = {f"field_{index}": index for index in range(513)}
    with pytest.raises(ValueError, match="too many source properties"):
        flatten_obs_event_data(payload)


def test_obs_flattening_bounds_nested_source_entries_and_property_paths():
    payload = {"root": {f"field_{index}": index for index in range(512)}}
    with pytest.raises(ValueError, match="too many source properties"):
        flatten_obs_event_data(payload)

    with pytest.raises(ValueError, match="property path is too long"):
        flatten_obs_event_data({"a" * 128: {"b" * 128: {"c": 1}}})


def test_obs_flattening_preserves_bounded_nested_event_values():
    payload = {
        "input": {"name": "Mic", "muted": False},
        "sceneName": "Gameplay",
    }
    assert flatten_obs_event_data(payload) == {
        "input.name": "Mic",
        "input.muted": False,
        "sceneName": "Gameplay",
    }
