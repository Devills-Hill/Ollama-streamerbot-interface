"""Contracts for headless connection status transitions."""

from headless_connection_policy import evaluate_connection_status


def test_connected_status_marks_connection_active_without_resetting_session():
    result = evaluate_connection_status("Connected", False)
    assert result == {
        "connected": True,
        "reconnecting": False,
        "disconnected": False,
        "invalidate_session": False,
    }


def test_disconnect_invalidates_only_when_previously_connected():
    active = evaluate_connection_status("Disconnected", True)
    inactive = evaluate_connection_status("Disconnected", False)
    assert active["disconnected"] is True
    assert active["invalidate_session"] is True
    assert inactive["disconnected"] is False
    assert inactive["invalidate_session"] is False


def test_reconnecting_status_invalidates_even_if_transport_flag_already_cleared():
    result = evaluate_connection_status("Reconnecting in 2 seconds", False)
    assert result["reconnecting"] is True
    assert result["disconnected"] is False
    assert result["invalidate_session"] is True


def test_unknown_non_connected_status_does_not_create_an_extra_boundary():
    result = evaluate_connection_status("Starting", False)
    assert result["connected"] is False
    assert result["invalidate_session"] is False
