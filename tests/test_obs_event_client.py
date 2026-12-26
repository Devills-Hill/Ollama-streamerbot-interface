from obs_event_client import OBSWebSocketEventClient


def test_obs_handshake_does_not_publish_connected_after_stop():
    states = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="test",
        on_event=lambda _event: None,
        on_state=lambda state, _details: states.append(state),
    )
    connection = object()
    client._connect = lambda: connection

    def stop_during_identify(_connection):
        client._stop.set()

    client._identify = stop_during_identify
    client._read_events = lambda _connection, _generation: None

    client._run()

    assert "connected" not in states
    assert states[-1] == "stopped"
