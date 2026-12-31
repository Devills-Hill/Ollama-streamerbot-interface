"""Opaque-contract regression tests for Elgato Wave Link FilterAdded."""

from headless_event_policy import event_context_from_data, event_reaction_guidance


def test_elgato_wave_link_filter_added_stays_opaque_and_suppresses_payload_facts():
    payload = {
        "filter": {"id": "secret-filter-id", "name": "Injected Filter"},
        "name": "Injected Name", "type": "Injected Type",
        "enabled": True, "bypassed": False, "position": 3,
        "input": "Injected Input", "device": "Injected Device",
        "profile": "Injected Profile", "owner": "Injected Owner",
        "timestamp": "2030-01-01T00:00:00Z",
    }
    result = event_context_from_data(payload, "WaveLinkFilterAdded", "Elgato")
    assert "OPAQUE EVENT: Elgato.WaveLinkFilterAdded" in result
    assert "secret-filter-id" not in result
    assert "Injected Filter" not in result
    guidance = event_reaction_guidance("Elgato", "WaveLinkFilterAdded", payload)
    for secret in ("secret-filter-id", "Injected Filter", "Injected Name",
                   "Injected Type", "Injected Input", "Injected Device",
                   "Injected Profile", "Injected Owner"):
        assert secret not in guidance
    assert "Elgato" in guidance
    assert "WaveLinkFilterAdded" in guidance
    assert "Keep it opaque, silent and non-reactive" in guidance
    assert "No public reaction or side effect is authorized" in guidance


def test_elgato_wave_link_filter_added_is_exact_source_only():
    payload = {"name": "must-not-leak", "filter": {"id": "must-not-leak"}}
    assert "OPAQUE EVENT: Twitch.WaveLinkFilterAdded" in event_context_from_data(payload, "WaveLinkFilterAdded", "Twitch")
    assert "OPAQUE EVENT: Elgato.WaveLinkFilterAdded" in event_context_from_data(payload, "WaveLinkFilterAdded", "Elgato")
    assert "OPAQUE EVENT: Elgato.WaveLinkFilterAdded" in event_context_from_data(None, "WaveLinkFilterAdded", "Elgato")

