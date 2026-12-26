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


def test_obs_connected_notification_rejects_socket_after_stop():
    states = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="test",
        on_event=lambda _event: None,
        on_state=lambda state, _details: states.append(state),
    )
    connection = object()
    client._socket = connection
    client._stop.set()

    assert client._set_state_if_current("connected", connection, generation=1) is False
    assert states == []
    assert client.state == "stopped"


def test_obs_stop_suppresses_late_reconnecting_and_duplicate_stopped_callbacks():
    states = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="test",
        on_event=lambda _event: None,
        on_state=lambda state, _details: states.append(state),
    )

    client.stop()
    client._set_state("reconnecting", error="ConnectionError")
    client._set_state("stopped")

    assert states == ["stopped"]
    assert client.state == "stopped"



def test_obs_manager_serializes_concurrent_reconcile_transactions():
    import threading
    import time

    from obs_event_client import OBSConnectionManager

    stop_entered = threading.Event()
    release_stop = threading.Event()
    created = []
    errors = []

    class PreviousClient:
        connection_id = "old"

        def stop(self, timeout=5.0):
            stop_entered.set()
            assert release_stop.wait(2.0)

    class ReplacementClient:
        def __init__(self, host, port, password, **kwargs):
            self.connection_id = kwargs["connection_id"]
            self._state = "connecting"
            created.append(host)

        @property
        def state(self):
            return self._state

        @property
        def generation(self):
            return 0

        def start(self):
            return None

        def stop(self, timeout=5.0):
            self._state = "stopped"

    manager = OBSConnectionManager(
        on_event=lambda _event: None,
        client_factory=ReplacementClient,
    )
    manager._client = PreviousClient()
    manager._fingerprint = ("old", 4455, "old-password-fingerprint", "old")

    def reconcile(host):
        try:
            manager.reconcile({
                "host": host, "port": 4455, "password": "",
                "connection_id": host,
            })
        except Exception as exc:
            errors.append(exc)

    first = threading.Thread(target=reconcile, args=("first",))
    second = threading.Thread(target=reconcile, args=("second",))
    first.start()
    assert stop_entered.wait(1.0)
    second.start()
    time.sleep(0.05)
    assert created == []

    release_stop.set()
    first.join(2.0)
    second.join(2.0)

    assert not first.is_alive()
    assert not second.is_alive()
    assert errors == []
    assert created == ["first", "second"]
    assert manager.snapshot()["connection_id"] == "second"



def test_obs_event_callback_runs_inside_socket_ownership_guard(monkeypatch):
    import threading

    import obs_event_client

    lock_was_held = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="test",
        on_event=lambda _event: None,
    )
    connection = object()
    client._socket = connection
    client._generation = 7

    def callback(_event):
        acquired = []

        def try_acquire():
            result = client._lock.acquire(timeout=0.05)
            acquired.append(result)
            if result:
                client._lock.release()

        contender = threading.Thread(target=try_acquire)
        contender.start()
        contender.join(1.0)
        lock_was_held.append(acquired == [False])
        client._stop.set()

    client.on_event = callback
    monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection: {
        "op": 5,
        "d": {
            "eventType": "CurrentProgramSceneChanged",
            "eventIntent": 4,
            "eventData": {"sceneName": "Scene"},
        },
    })

    client._read_events(connection, 7)

    assert lock_was_held == [True]



def test_obs_manager_retires_candidate_when_start_raises():
    import pytest

    from obs_event_client import OBSConnectionManager

    stopped = []

    class PartiallyStartedClient:
        connection_id = "partial"
        state = "connecting"
        generation = 0

        def start(self):
            raise OSError("worker launch failed after partial setup")

        def stop(self, timeout=5.0):
            stopped.append(timeout)

    manager = OBSConnectionManager(
        on_event=lambda _event: None,
        client_factory=lambda *_args, **_kwargs: PartiallyStartedClient(),
    )

    with pytest.raises(OSError, match="worker launch failed"):
        manager.reconcile({
            "host": "localhost", "port": 4455, "password": "",
            "connection_id": "partial",
        })

    assert stopped == [5.0]
    assert manager.snapshot()["configured"] is False
    assert manager.snapshot()["state"] == "disabled"



def test_obs_manager_reads_client_state_without_holding_manager_lock():
    import threading

    from obs_event_client import OBSConnectionManager

    manager = OBSConnectionManager(on_event=lambda _event: None)
    lock_available = []

    class LockCheckingClient:
        connection_id = "lock-check"

        @property
        def state(self):
            acquired = []

            def contender():
                result = manager._lock.acquire(timeout=0.1)
                acquired.append(result)
                if result:
                    manager._lock.release()

            thread = threading.Thread(target=contender)
            thread.start()
            thread.join(1.0)
            lock_available.append(acquired == [True])
            return "connected"

        @property
        def generation(self):
            return 3

    manager._client = LockCheckingClient()

    assert manager.state == "connected"
    snapshot = manager.snapshot()
    assert snapshot["state"] == "connected"
    assert lock_available == [True, True]



def test_obs_manager_retains_failed_candidate_when_cleanup_is_unconfirmed():
    import pytest

    from obs_event_client import OBSConnectionManager

    attempts = []

    class UncertainCleanupClient:
        connection_id = "uncertain"
        state = "connecting"
        generation = 0

        def start(self):
            raise OSError("start failed")

        def stop(self, timeout=5.0):
            attempts.append(timeout)
            if len(attempts) == 1:
                raise TimeoutError("worker still alive")

    manager = OBSConnectionManager(
        on_event=lambda _event: None,
        client_factory=lambda *_args, **_kwargs: UncertainCleanupClient(),
    )

    with pytest.raises(RuntimeError, match="remains owned"):
        manager.reconcile({
            "host": "localhost", "port": 4455, "password": "",
            "connection_id": "uncertain",
        })

    assert manager.snapshot()["configured"] is True
    assert manager.snapshot()["last_error"] == "start:OSError;cleanup:TimeoutError"

    manager.stop()

    assert attempts == [5.0, 5.0]
    assert manager.snapshot()["configured"] is False
    assert manager.snapshot()["state"] == "disabled"



def test_obs_manager_reports_shutdown_failure_and_clears_it_after_retry():
    import pytest

    from obs_event_client import OBSConnectionManager

    attempts = []

    class FlakyStopClient:
        connection_id = "flaky-stop"
        state = "connected"
        generation = 2

        def stop(self, timeout=5.0):
            attempts.append(timeout)
            if len(attempts) == 1:
                raise TimeoutError("worker still stopping")

    manager = OBSConnectionManager(on_event=lambda _event: None)
    manager._client = FlakyStopClient()
    manager._fingerprint = ("localhost", 4455, "fingerprint", "flaky-stop")

    with pytest.raises(TimeoutError):
        manager.stop()

    failed = manager.snapshot()
    assert failed["configured"] is True
    assert failed["last_error"] == "stop:TimeoutError"

    manager.stop()

    recovered = manager.snapshot()
    assert recovered["configured"] is False
    assert recovered["state"] == "disabled"
    assert recovered["last_error"] == ""
    assert attempts == [5.0, 5.0]



def test_obs_manager_reports_client_factory_failure_and_clears_on_recovery():
    import pytest

    from obs_event_client import OBSConnectionManager

    attempts = []

    class WorkingClient:
        connection_id = "factory-recovery"
        state = "connecting"
        generation = 0

        def start(self):
            return None

        def stop(self, timeout=5.0):
            return None

    def factory(*_args, **_kwargs):
        attempts.append(True)
        if len(attempts) == 1:
            raise OSError("construction failed")
        return WorkingClient()

    manager = OBSConnectionManager(
        on_event=lambda _event: None,
        client_factory=factory,
    )
    config = {
        "host": "localhost", "port": 4455, "password": "",
        "connection_id": "factory-recovery",
    }

    with pytest.raises(OSError, match="construction failed"):
        manager.reconcile(config)

    failed = manager.snapshot()
    assert failed["configured"] is False
    assert failed["last_error"] == "create:OSError"

    assert manager.reconcile(config) is True
    recovered = manager.snapshot()
    assert recovered["configured"] is True
    assert recovered["last_error"] == ""



def test_obs_connection_id_requires_bounded_printable_ascii():
    import pytest

    from obs_event_client import OBSConnectionManager

    invalid = ["", "   ", "obs\\nmain", "obs\\x00main", "obs-é", "x" * 129]
    for connection_id in invalid:
        with pytest.raises(ValueError):
            OBSWebSocketEventClient(
                "localhost", 4455, "", connection_id=connection_id,
                on_event=lambda _event: None,
            )

    created = []
    class FakeClient:
        def __init__(self, host, port, password, **kwargs):
            created.append(kwargs["connection_id"])
        def start(self):
            pass
        def stop(self, timeout=5.0):
            pass
        @property
        def state(self):
            return "connecting"
        @property
        def generation(self):
            return 0

    manager = OBSConnectionManager(
        on_event=lambda _event: None, client_factory=FakeClient,
    )
    with pytest.raises(ValueError):
        manager.reconcile({"host": "localhost", "connection_id": "bad\\nname"})
    assert created == []
    assert manager.reconcile({"host": "localhost", "connection_id": "studio-obs"})
    assert created == ["studio-obs"]
    manager.stop()


def test_obs_client_rejects_unsafe_host_and_non_callable_callbacks():
    import pytest
    from obs_event_client import OBSWebSocketEventClient

    for host in ("host/path", "host?query", "host#fragment", "user@host", "bad\\nhost", "x" * 254):
        with pytest.raises(ValueError, match="host"):
            OBSWebSocketEventClient(
                host, 4455, "", connection_id="invalid-host",
                on_event=lambda _event: None,
            )
    with pytest.raises(ValueError, match="callbacks"):
        OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="invalid-callback",
            on_event=None,
        )
    with pytest.raises(ValueError, match="callbacks"):
        OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="invalid-state-callback",
            on_event=lambda _event: None, on_state=False,
        )





def test_obs_reconnect_backoff_resets_only_after_stable_session(monkeypatch):
    import obs_event_client

    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="backoff-stability",
        on_event=lambda _event: None, minimum_backoff=1.0, maximum_backoff=8.0,
    )
    clock = {"now": 100.0}
    monkeypatch.setattr(obs_event_client.time, "monotonic", lambda: clock["now"])
    client._connect = lambda: object()
    client._identify = lambda _connection: None
    reads = {"count": 0}

    def unstable_read(_connection, _generation):
        reads["count"] += 1
        clock["now"] += 2.0
        raise ConnectionError("short-lived connection")

    client._read_events = unstable_read
    waits = []

    def wait(delay):
        waits.append(delay)
        if len(waits) == 3:
            client._stop.set()
        return client._stop.is_set()

    monkeypatch.setattr(client._stop, "wait", wait)
    client._run()
    assert waits == [1.0, 2.0, 4.0]


def test_obs_reconnect_backoff_resets_after_stable_session(monkeypatch):
    import obs_event_client

    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="backoff-stable",
        on_event=lambda _event: None, minimum_backoff=1.0, maximum_backoff=8.0,
    )
    clock = {"now": 100.0}
    monkeypatch.setattr(obs_event_client.time, "monotonic", lambda: clock["now"])
    client._connect = lambda: object()
    client._identify = lambda _connection: None
    reads = {"count": 0}

    def read(_connection, _generation):
        reads["count"] += 1
        clock["now"] += 31.0 if reads["count"] == 1 else 1.0
        raise ConnectionError("connection closed")

    client._read_events = read
    waits = []

    def wait(delay):
        waits.append(delay)
        if len(waits) == 3:
            client._stop.set()
        return client._stop.is_set()

    monkeypatch.setattr(client._stop, "wait", wait)
    client._run()
    assert waits == [1.0, 1.0, 2.0]



def test_obs_client_rejects_non_finite_timeout_and_backoff_values():
    import math
    import pytest

    from obs_event_client import OBSWebSocketEventClient

    for option in ("connect_timeout", "read_timeout", "minimum_backoff", "maximum_backoff"):
        for value in (math.nan, math.inf, -math.inf):
            with pytest.raises(ValueError, match="finite"):
                OBSWebSocketEventClient(
                    "localhost", 4455, "", connection_id="invalid-timeout",
                    on_event=lambda _event: None, **{option: value},
                )


def test_obs_connect_closes_socket_when_read_timeout_setup_fails():
    import pytest

    from obs_event_client import OBSWebSocketEventClient

    class PartiallyConfiguredSocket:
        closed = False

        def settimeout(self, _timeout):
            raise OSError("read timeout setup failed")

        def close(self):
            self.closed = True

    connection = PartiallyConfiguredSocket()
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="timeout-setup",
        on_event=lambda _event: None,
        websocket_factory=lambda *_args, **_kwargs: connection,
    )

    with pytest.raises(OSError, match="read timeout setup failed"):
        client._connect()

    assert connection.closed is True



def test_obs_callback_base_exception_does_not_escape_transport_boundary():
    from obs_event_client import _safe_callback

    calls = []

    def callback():
        calls.append("called")
        raise SystemExit("callback attempted to terminate worker")

    _safe_callback(callback)

    assert calls == ["called"]



def test_obs_connect_closes_socket_when_timeout_setup_is_interrupted():
    import pytest

    from obs_event_client import OBSWebSocketEventClient

    class InterruptedSocket:
        closed = False

        def settimeout(self, _timeout):
            raise SystemExit("timeout setup interrupted")

        def close(self):
            self.closed = True

    connection = InterruptedSocket()
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="timeout-interrupted",
        on_event=lambda _event: None,
        websocket_factory=lambda *_args, **_kwargs: connection,
    )

    with pytest.raises(SystemExit, match="timeout setup interrupted"):
        client._connect()

    assert connection.closed is True



def test_obs_connect_cleanup_interruption_does_not_mask_setup_failure():
    import pytest

    from obs_event_client import OBSWebSocketEventClient

    class InterruptedCleanupSocket:
        def settimeout(self, _timeout):
            raise SystemExit("original setup failure")

        def close(self):
            raise KeyboardInterrupt("cleanup interruption")

    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="cleanup-interrupted",
        on_event=lambda _event: None,
        websocket_factory=lambda *_args, **_kwargs: InterruptedCleanupSocket(),
    )

    with pytest.raises(SystemExit, match="original setup failure"):
        client._connect()



def test_obs_client_rejects_non_finite_shutdown_timeout():
    import math
    import pytest

    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="invalid-stop-timeout",
        on_event=lambda _event: None,
    )
    for value in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError, match="finite"):
            client.stop(timeout=value)



def test_obs_worker_cleanup_contains_socket_close_base_exception():
    class InterruptedCloseSocket:
        def close(self):
            raise KeyboardInterrupt("socket close interrupted")

    connection = InterruptedCloseSocket()
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="close-interrupted",
        on_event=lambda _event: None,
    )
    client._connect = lambda: connection
    client._identify = lambda _connection: None

    def stop_after_handshake(_connection, _generation):
        client._stop.set()

    client._read_events = stop_after_handshake

    client._run()

    assert client.state == "stopped"
    assert client._socket is None



def test_obs_connect_stop_race_contains_socket_close_base_exception():
    states = []

    class InterruptedCloseSocket:
        closed = False

        def settimeout(self, _timeout):
            return None

        def close(self):
            self.closed = True
            raise KeyboardInterrupt("socket close interrupted")

    connection = InterruptedCloseSocket()
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="stop-connect-close",
        on_event=lambda _event: None,
        on_state=lambda state, _details: states.append(state),
        websocket_factory=lambda *_args, **_kwargs: connection,
    )

    def connect_then_stop():
        client._stop.set()
        return connection

    client._connect = connect_then_stop
    client._run()

    assert connection.closed is True
    assert client.state == "stopped"
    assert states[-1] == "stopped"



def test_obs_event_transport_bounds_root_event_properties(monkeypatch):
    import pytest
    import obs_event_client

    for event_data in (
        {f"property_{index}": index for index in range(513)},
        {"x" * 257: "oversized"},
        {"bad\\nkey": "control"},
        {"Ｎame": "unicode"},
    ):
        delivered = []
        client = OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="invalid-event-properties",
            on_event=delivered.append,
        )
        connection = object()
        client._socket = connection
        client._generation = 1
        monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection, value=event_data: {
            "op": 5,
            "d": {"eventType": "SceneChanged", "eventIntent": 1, "eventData": value},
        })
        with pytest.raises(ValueError, match="invalid event envelope"):
            client._read_events(connection, 1)
        assert delivered == []



def test_obs_event_transport_bounds_nested_payloads_and_scalars(monkeypatch):
    import pytest
    import obs_event_client

    invalid_payloads = [
        {"nested": {"bad\\nkey": "value"}},
        {"nested": [float("inf")]},
        {"nested": [2 ** 60]},
        {"nested": ["x" * 65537]},
        {"nested": [{"value": 1}] * 513},
        {"nested": [[[[[[[[[["too deep"]]]]]]]]]]},
    ]
    for event_data in invalid_payloads:
        delivered = []
        client = OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="nested-payload",
            on_event=delivered.append,
        )
        connection = object()
        client._socket = connection
        client._generation = 1
        monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection, value=event_data: {
            "op": 5,
            "d": {"eventType": "SceneChanged", "eventIntent": 1, "eventData": value},
        })
        with pytest.raises(ValueError, match="invalid event envelope"):
            client._read_events(connection, 1)
        assert delivered == []

    delivered = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="nested-payload-valid",
        on_event=delivered.append,
    )
    connection = object()
    client._socket = connection
    client._generation = 1
    monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection: {
        "op": 5,
        "d": {"eventType": "SceneChanged", "eventIntent": 1,
              "eventData": {"sceneName": "Main", "nested": [True, None, 2, 1.5]}},
    })
    client._stop.set()
    client._read_events(connection, 1)
    assert delivered == []


def test_obs_event_transport_delivers_valid_nested_payload(monkeypatch):
    import obs_event_client

    delivered = []
    client = OBSWebSocketEventClient(
        "localhost", 4455, "", connection_id="valid-nested-payload",
        on_event=lambda event: (delivered.append(event), client._stop.set()),
    )
    connection = object()
    client._socket = connection
    client._generation = 4
    payload = {"sceneName": "Main", "nested": {"items": [True, None, 7, 1.5]}}
    monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection: {
        "op": 5,
        "d": {"eventType": "SceneChanged", "eventIntent": 1, "eventData": payload},
    })

    client._read_events(connection, 4)

    assert len(delivered) == 1
    assert delivered[0]["event_data"] == payload
    assert delivered[0]["generation"] == 4


def test_obs_event_transport_rejects_malformed_event_identifiers(monkeypatch):
    import pytest
    import obs_event_client

    invalid_types = ("", "Input Volume", "Input\\nVolume", "ＳceneChanged", "1SceneChanged", "Scene_Changed")
    for event_type in invalid_types:
        delivered = []
        client = OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="invalid-event-type",
            on_event=delivered.append,
        )
        connection = object()
        client._socket = connection
        client._generation = 1
        monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection, name=event_type: {
            "op": 5,
            "d": {"eventType": name, "eventIntent": 1, "eventData": {}},
        })
        with pytest.raises(ValueError, match="invalid event envelope"):
            client._read_events(connection, 1)
        assert delivered == []


def test_obs_event_transport_rejects_malformed_message_and_data_containers(monkeypatch):
    import pytest
    import obs_event_client

    malformed = [None, [], "event", {"op": 5}, {"op": 5, "d": None},
                 {"op": 5, "d": []}, {"op": 5, "d": {"eventType": "SceneChanged",
                 "eventIntent": 1}}]
    for message in malformed:
        delivered = []
        client = OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="malformed-container",
            on_event=delivered.append,
        )
        connection = object()
        client._socket = connection
        client._generation = 1
        monkeypatch.setattr(obs_event_client, "_receive_json",
                            lambda _connection, value=message: value)
        with pytest.raises(ValueError, match="invalid"):
            client._read_events(connection, 1)
        assert delivered == []


def test_obs_event_transport_requires_exact_integer_intent(monkeypatch):
    import pytest
    import obs_event_client

    for intent in (True, 1.0, "1", -1, 2048):
        delivered = []
        client = OBSWebSocketEventClient(
            "localhost", 4455, "", connection_id="invalid-event-intent",
            on_event=delivered.append,
        )
        connection = object()
        client._socket = connection
        client._generation = 1
        monkeypatch.setattr(obs_event_client, "_receive_json", lambda _connection, value=intent: {
            "op": 5,
            "d": {"eventType": "SceneChanged", "eventIntent": value, "eventData": {}},
        })
        with pytest.raises(ValueError, match="invalid event envelope"):
            client._read_events(connection, 1)
        assert delivered == []


def test_obs_manager_snapshot_exposes_reconnect_backoff_diagnostics():
    from obs_event_client import OBSConnectionManager

    class ReconnectingClient:
        connection_id = "reconnect-test"
        state = "reconnecting"
        generation = 4
        _reconnect_attempt = 3
        _reconnect_delay_seconds = 8.0

    manager = OBSConnectionManager(on_event=lambda _event: None)
    manager._client = ReconnectingClient()

    snapshot = manager.snapshot()
    assert snapshot["reconnect_attempt"] == 3
    assert snapshot["reconnect_delay_seconds"] == 8.0
