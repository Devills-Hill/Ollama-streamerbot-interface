"""Thread-safe registry for provider adapters.

The registry owns adapter selection and lifecycle only. It does not interpret
provider payloads, subscribe to events, or bypass application safety controls.
"""
from __future__ import annotations

import math
import threading
import time
from contextlib import contextmanager

from provider_contracts import (Capability, ProviderAdapter, ProviderError, ProviderHealth, ProviderIdentity, ProviderLifecycleState)


# Bound account registrations so lifecycle state, capability inventories and
# health snapshots cannot grow without limit as adapters/accounts churn.
MAX_REGISTERED_PROVIDERS = 128


class ProviderRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._adapters: dict[tuple[str, str, str], ProviderAdapter] = {}
        # Preserve the registration identity even if an adapter exposes a
        # mutable or dynamically refreshed identity property.
        self._identities: dict[tuple[str, str, str], ProviderIdentity] = {}
        # Serialize lifecycle operations per account without blocking unrelated
        # providers while a network-backed adapter connects or disconnects.
        self._lifecycle_locks: dict[tuple[str, str, str], object] = {}
        self._lifecycle_owners: dict[tuple[str, str, str], int] = {}
        self._health: dict[tuple[str, str, str], dict[str, object]] = {}
        # Registry-wide shutdown fences connect calls that were already queued
        # on per-account locks when disconnect_all began.
        self._shutdown_generation = 0
        self._shutdown_active = False
        # Count callers that have published shutdown intent, including callers
        # queued behind the registry-wide shutdown serializer. The fence stays
        # raised until the final queued shutdown request has completed.
        self._shutdown_requests = 0
        self._shutdown_lock = threading.Lock()

    @staticmethod
    def _key(identity: ProviderIdentity) -> tuple[str, str, str]:
        # ProviderIdentity is a shared trust-boundary contract. Accepting a
        # subclass would let overridden attribute access run while deriving
        # registry keys, potentially making lookup/lifecycle behavior depend
        # on caller-controlled code. Require the exact immutable contract.
        if type(identity) is not ProviderIdentity:
            raise TypeError("Provider registry operations require an exact ProviderIdentity.")
        return identity.provider, identity.platform, identity.account_id

    def register(self, adapter: ProviderAdapter) -> ProviderIdentity:
        if not isinstance(adapter, ProviderAdapter):
            raise TypeError("Adapter does not implement the provider lifecycle contract.")
        identity = adapter.identity
        key = self._key(identity)
        with self._lock:
            if self._shutdown_active:
                raise RuntimeError(
                    "Provider registry shutdown is in progress; registration is blocked."
                )
            if key in self._adapters:
                raise ValueError("A provider adapter is already registered for this account.")
            if len(self._adapters) >= MAX_REGISTERED_PROVIDERS:
                raise ValueError("Provider registry capacity has been reached.")
            self._adapters[key] = adapter
            self._identities[key] = identity
            self._lifecycle_locks[key] = threading.Lock()
            self._health[key] = {"state": "registered", "last_operation": "register", "last_error": "", "last_error_detail": None, "updated_at_monotonic": time.monotonic(), "state_revision": 0, "operation_generation": 0}
        return identity

    @contextmanager
    def _lifecycle_guard(self, key, lifecycle_lock):
        """Serialize adapter operations and reject same-thread lifecycle re-entry."""
        owner = threading.get_ident()
        with self._lock:
            if self._lifecycle_owners.get(key) == owner:
                raise RuntimeError("Reentrant provider lifecycle operations are not allowed.")
        lifecycle_lock.acquire()
        with self._lock:
            self._lifecycle_owners[key] = owner
        try:
            yield
        finally:
            with self._lock:
                if self._lifecycle_owners.get(key) == owner:
                    self._lifecycle_owners.pop(key, None)
            lifecycle_lock.release()

    @staticmethod
    def _safe_error_detail(identity: ProviderIdentity, exc: BaseException) -> ProviderError:
        """Convert an adapter failure to a bounded, provider-neutral diagnostic."""
        unavailable = isinstance(exc, (OSError, TimeoutError, ConnectionError))
        error = ProviderError(
            provider=identity.provider,
            platform=identity.platform,
            category="unavailable" if unavailable else "internal",
            code=type(exc).__name__,
            message=("Provider transport is temporarily unavailable." if unavailable
                     else "Provider lifecycle operation failed."),
            retryable=unavailable,
        )
        return error

    def _lifecycle_operation(
        self, identity: ProviderIdentity, operation: str, *,
        expected_shutdown_generation: int | None = None,
    ) -> None:
        key = self._key(identity)
        with self._lock:
            adapter = self._adapters.get(key)
            lifecycle_lock = self._lifecycle_locks.get(key)
            observed_shutdown_generation = self._shutdown_generation
            if operation == "connect" and (
                self._shutdown_active
                or (expected_shutdown_generation is not None
                    and expected_shutdown_generation != observed_shutdown_generation)
            ):
                raise RuntimeError("Provider registry shutdown is in progress; reconnect is blocked.")
        if adapter is None or lifecycle_lock is None:
            raise KeyError("Provider adapter is not registered.")
        with self._lifecycle_guard(key, lifecycle_lock):
            # unregister may have won the race while this operation waited.
            with self._lock:
                if self._adapters.get(key) is not adapter:
                    raise KeyError("Provider adapter is not registered.")
                if operation == "connect" and (
                    self._shutdown_active
                    or self._shutdown_generation != observed_shutdown_generation
                ):
                    raise RuntimeError(
                        "Provider registry shutdown superseded this reconnect request."
                    )
                health = self._health[key]
                if (operation == "connect"
                        and health.get("last_operation") in {"disconnect", "unregister"}
                        and health.get("state") in {"disconnecting", "error"}):
                    raise RuntimeError(
                        "Provider teardown is incomplete; retry shutdown before reconnecting."
                    )
                health.update({
                    "state": "connecting" if operation == "connect" else "disconnecting",
                    "last_operation": operation, "last_error": "", "last_error_detail": None,
                    "updated_at_monotonic": time.monotonic(),
                    "operation_generation": self._health[key].get("operation_generation", 0) + 1,
                })
                operation_generation = self._health[key]["operation_generation"]
                operation_revision = self._health[key].get("state_revision", 0)
            try:
                reporter_setter = getattr(adapter, "set_lifecycle_reporter", None)
                if callable(reporter_setter):
                    reporter_setter(self.lifecycle_reporter(
                        identity, adapter=adapter,
                        operation_generation=operation_generation,
                    ))
                getattr(adapter, operation)()
            except BaseException as exc:
                with self._lock:
                    if self._adapters.get(key) is adapter:
                        health = self._health[key]
                        health.update({
                            "state": "error", "last_error": type(exc).__name__,
                            "last_error_detail": self._safe_error_detail(identity, exc),
                            "updated_at_monotonic": time.monotonic(),
                            "state_revision": health.get("state_revision", 0) + 1,
                        })
                raise
            with self._lock:
                if self._adapters.get(key) is adapter:
                    health = self._health[key]
                    # Some adapters start an asynchronous transport and report
                    # connection transitions through report_lifecycle_state().
                    # Preserve a callback that arrived while connect() returned.
                    if health.get("state_revision", 0) == operation_revision:
                        adapter_connected = None
                        try:
                            adapter_connected = getattr(adapter, "is_connected", None)
                        except BaseException:
                            # A broken status property must never make a
                            # transport look healthier than we can establish.
                            adapter_connected = False if operation == "connect" else True
                        if operation == "connect":
                            # Only an explicit boolean connected signal proves
                            # readiness. Adapters without this optional property
                            # may still be starting asynchronously; do not report
                            # them as connected merely because the value is None
                            # (or another truthy, malformed value).
                            resulting_state = (
                                "connected" if adapter_connected is True
                                else "connecting"
                            )
                        else:
                            # Asynchronous transports may return from
                            # disconnect() before their worker has stopped.
                            # Keep that lifecycle visible until a callback
                            # confirms the final registered state. A missing
                            # status property retains the synchronous-disconnect
                            # contract; explicit True still means disconnecting.
                            resulting_state = (
                                "disconnecting" if adapter_connected is True
                                else "registered"
                            )
                        health.update({
                            "state": resulting_state,
                            "last_error": "", "last_error_detail": None,
                            "updated_at_monotonic": time.monotonic(),
                        })

    def lifecycle_generation(self, identity: ProviderIdentity, *, adapter: ProviderAdapter) -> int | None:
        """Return the active generation for an adapter to capture when starting async work.

        Callbacks must retain this value from operation initiation and pass it
        unchanged; looking it up when a delayed callback fires defeats stale-work rejection.
        """
        key = self._key(identity)
        with self._lock:
            if self._adapters.get(key) is not adapter or self._identities.get(key) != identity:
                return None
            return int(self._health[key].get("operation_generation", 0))

    def lifecycle_reporter(
        self, identity: ProviderIdentity, *, adapter: ProviderAdapter,
        operation_generation: int,
    ):
        """Create a callback permanently bound to one lifecycle operation.

        Adapters should capture this reporter when connect/disconnect starts
        and retain it with that worker/session. A later operation receives a
        different reporter; delayed callbacks must never consult the registry
        for a fresh generation at callback time.
        """
        if type(operation_generation) is not int or operation_generation < 0:
            raise TypeError("Lifecycle reporters require a non-negative operation generation.")
        if self.lifecycle_generation(identity, adapter=adapter) != operation_generation:
            raise ValueError("Lifecycle reporter generation is not current for this adapter.")

        def report(state: ProviderLifecycleState) -> bool:
            return self.report_lifecycle_state(
                identity, state, adapter=adapter,
                operation_generation=operation_generation,
            )

        return report

    def report_lifecycle_state(
        self, identity: ProviderIdentity, state: ProviderLifecycleState, *,
        adapter: ProviderAdapter, operation_generation: int,
    ) -> bool:
        """Publish a lifecycle transition only from the currently registered adapter.

        The adapter identity alone is insufficient: an old worker can outlive
        unregister/re-register for the same account. Requiring the reporting
        adapter instance prevents stale callbacks from mutating its successor's
        health record.
        """
        key = self._key(identity)
        if not isinstance(state, ProviderLifecycleState):
            raise TypeError("Provider lifecycle reports require ProviderLifecycleState.")
        if not isinstance(adapter, ProviderAdapter):
            raise TypeError("Lifecycle reports require the registered provider adapter.")
        if type(operation_generation) is not int or operation_generation < 0:
            raise TypeError("Lifecycle reports require a non-negative operation generation.")
        with self._lock:
            if self._adapters.get(key) is not adapter:
                return False
            if self._identities.get(key) != identity:
                return False
            health = self._health[key]
            if health.get("operation_generation", 0) != operation_generation:
                return False
            # Lifecycle callbacks can be delayed across a failed operation and
            # its retry. Reject terminal states that contradict the currently
            # authoritative operation intent; otherwise a late callback can
            # make a still-connected provider appear stopped (or vice versa).
            operation = health.get("last_operation")
            current = health.get("state")
            # A failed lifecycle call is authoritative for its generation.
            # Even non-terminal callbacks from a worker that was partially
            # started before the call raised must not erase the failure.
            # A retry advances operation_generation and receives a new reporter.
            if current == "error" and state is not ProviderLifecycleState.ERROR:
                return False
            # Terminal confirmations are monotonic within an operation
            # generation. A delayed worker progress callback must not reopen a
            # completed shutdown or move an established connection backwards
            # to its initial CONNECTING phase.
            if (operation in {"disconnect", "unregister"}
                    and current == ProviderLifecycleState.REGISTERED.value
                    and state in {
                        ProviderLifecycleState.DISCONNECTING,
                        ProviderLifecycleState.HANDOFF,
                    }):
                return False
            if (operation == "connect"
                    and current == ProviderLifecycleState.CONNECTED.value
                    and state is ProviderLifecycleState.CONNECTING):
                return False
            allowed_states = (
                {
                    ProviderLifecycleState.CONNECTING,
                    ProviderLifecycleState.CONNECTED,
                    ProviderLifecycleState.RECONNECTING,
                    ProviderLifecycleState.HANDOFF,
                    ProviderLifecycleState.ERROR,
                }
                if operation == "connect"
                else {
                    ProviderLifecycleState.DISCONNECTING,
                    ProviderLifecycleState.REGISTERED,
                    ProviderLifecycleState.HANDOFF,
                    ProviderLifecycleState.ERROR,
                }
                if operation in {"disconnect", "unregister"}
                else set()
            )
            # A callback is bound to an operation generation, but adapters can
            # still emit an out-of-order state from the worker being retired.
            # Enforce the transition vocabulary for that operation as well as
            # generation identity, so stale progress cannot overwrite shutdown.
            if state not in allowed_states:
                return False
            health.update({
                "state": state.value,
                "updated_at_monotonic": time.monotonic(),
                "state_revision": health.get("state_revision", 0) + 1,
            })
            if state is ProviderLifecycleState.ERROR:
                health["last_error"] = "ProviderReportedError"
                health["last_error_detail"] = ProviderError(
                    provider=identity.provider,
                    platform=identity.platform,
                    category="internal",
                    code="ProviderReportedError",
                    message="The provider reported a lifecycle failure.",
                    retryable=False,
                )
            else:
                health["last_error"] = ""
                health["last_error_detail"] = None
                if state is ProviderLifecycleState.CONNECTED:
                    health["last_operation"] = "connect"
                elif state is ProviderLifecycleState.REGISTERED:
                    health["last_operation"] = "disconnect"
            return True

    def connect(self, identity: ProviderIdentity) -> None:
        self._lifecycle_operation(identity, "connect")

    def disconnect(self, identity: ProviderIdentity) -> None:
        self._lifecycle_operation(identity, "disconnect")

    def unregister(self, identity: ProviderIdentity, *, disconnect: bool = True) -> bool:
        key = self._key(identity)
        if type(disconnect) is not bool:
            raise TypeError("disconnect must be a boolean.")
        with self._lock:
            adapter = self._adapters.get(key)
            lifecycle_lock = self._lifecycle_locks.get(key)
        if adapter is None or lifecycle_lock is None:
            return False
        with self._lifecycle_guard(key, lifecycle_lock):
            with self._lock:
                # The adapter and lifecycle lock are one registration
                # generation. A queued unregister must not adopt a newer
                # adapter registered for the same identity after the prior
                # unregister removed its owner.
                if (self._adapters.get(key) is not adapter
                        or self._lifecycle_locks.get(key) is not lifecycle_lock):
                    return False
                health = self._health[key]
                health_state = health.get("state")
                last_operation = health.get("last_operation")
            # A registry-wide shutdown may have completed while this
            # unregister waited for the account lifecycle lock. Do not invoke
            # provider teardown a second time when that exact completed
            # disconnect is independently confirmed by the adapter.
            teardown_already_confirmed = False
            if (disconnect and health_state == ProviderLifecycleState.REGISTERED.value
                    and last_operation == "disconnect"):
                try:
                    teardown_already_confirmed = getattr(adapter, "is_connected", None) is False
                except BaseException:
                    teardown_already_confirmed = False
            if not disconnect:
                # Skipping the adapter shutdown hook is safe only when the
                # registry already records a terminal registered state and the
                # adapter independently confirms it is not connected. Otherwise
                # removing the registry entry would orphan a live/uncertain
                # worker and make later cleanup impossible.
                try:
                    adapter_connected = getattr(adapter, "is_connected", None)
                except BaseException:
                    adapter_connected = None
                if health_state != ProviderLifecycleState.REGISTERED.value or adapter_connected is not False:
                    return False
                with self._lock:
                    if (self._adapters.get(key) is not adapter
                            or self._health.get(key, {}).get("state") != ProviderLifecycleState.REGISTERED.value):
                        return False
            # Disconnect before removing the registration. If the provider
            # reports a failure, keep its identity and lifecycle lock so the
            # caller can inspect it and retry shutdown instead of orphaning a
            # potentially live adapter.
            if disconnect and not teardown_already_confirmed:
                with self._lock:
                    if self._adapters.get(key) is adapter:
                        health = self._health[key]
                        health.update({
                            "state": "disconnecting", "last_operation": "unregister",
                            "last_error": "", "last_error_detail": None,
                            "updated_at_monotonic": time.monotonic(),
                            "operation_generation": health.get("operation_generation", 0) + 1,
                        })
                        unregister_generation = health["operation_generation"]
                        unregister_revision = health.get("state_revision", 0)
                try:
                    reporter_setter = getattr(adapter, "set_lifecycle_reporter", None)
                    if callable(reporter_setter):
                        reporter_setter(self.lifecycle_reporter(
                            identity, adapter=adapter,
                            operation_generation=unregister_generation,
                        ))
                    adapter.disconnect()
                except BaseException as exc:
                    with self._lock:
                        if self._adapters.get(key) is adapter:
                            health = self._health[key]
                            health.update({
                                "state": "error", "last_error": type(exc).__name__,
                                "last_error_detail": self._safe_error_detail(identity, exc),
                                "updated_at_monotonic": time.monotonic(),
                                "state_revision": health.get("state_revision", 0) + 1,
                            })
                    raise
                with self._lock:
                    if self._adapters.get(key) is not adapter:
                        return False
                    health = self._health[key]
                    # A lifecycle callback is authoritative when it raced with
                    # disconnect(). Never discard an adapter whose worker has
                    # not confirmed its terminal registered state.
                    if health.get("state_revision", 0) != unregister_revision:
                        if health.get("state") != ProviderLifecycleState.REGISTERED.value:
                            return False
                    else:
                        try:
                            still_connected = getattr(adapter, "is_connected", None)
                        except BaseException:
                            still_connected = True
                        if still_connected is not False:
                            # A missing or malformed status is not proof that
                            # an asynchronous adapter has stopped. Retain the
                            # registration and lifecycle lock until an
                            # authoritative REGISTERED callback (or an
                            # explicit is_connected=False) confirms shutdown.
                            health.update({
                                "state": "disconnecting",
                                "last_operation": "unregister",
                                "last_error": "",
                                "last_error_detail": None,
                                "updated_at_monotonic": time.monotonic(),
                            })
                            return False
            with self._lock:
                # The per-account lifecycle lock prevents replacement while
                # this operation is active; retain the identity guard anyway.
                if self._adapters.get(key) is not adapter:
                    return False
                self._adapters.pop(key, None);
                self._identities.pop(key, None)
                self._lifecycle_locks.pop(key, None)
                self._health.pop(key, None)
        return True

    def identity_for_adapter(self, adapter: ProviderAdapter) -> ProviderIdentity | None:
        """Return the immutable identity captured for this exact registered adapter."""
        with self._lock:
            for key, registered_adapter in self._adapters.items():
                if registered_adapter is adapter:
                    return self._identities[key]
        return None

    def get(self, identity: ProviderIdentity) -> ProviderAdapter | None:
        with self._lock:
            return self._adapters.get(self._key(identity))

    def snapshot(self) -> tuple[ProviderIdentity, ...]:
        with self._lock:
            # Registry keys and lifecycle operations use the identity captured
            # at registration, not a mutable adapter property read later.
            return tuple(self._identities.values())

    def capability_snapshot(self) -> tuple[dict[str, object], ...]:
        """Return bounded, provider-neutral capability inventories without leaking adapter failures."""
        with self._lock:
            entries = tuple(
                (self._identities[key], self._adapters[key], self._lifecycle_locks[key])
                for key in self._identities
                if key in self._adapters and key in self._lifecycle_locks
            )
        snapshots: list[dict[str, object]] = []
        for identity, adapter, lifecycle_lock in entries:
            key = self._key(identity)
            # Adapter code must never execute while holding the lifecycle lock:
            # capability discovery is observational and may be slow or re-enter
            # runtime code. Snapshot first, then verify registration ownership.
            with self._lock:
                if self._adapters.get(key) is not adapter:
                    continue
            try:
                capabilities = adapter.capabilities()
                if type(capabilities) is not list or len(capabilities) > 128:
                    raise ValueError("Invalid capability inventory.")
                normalized: list[dict[str, str]] = []
                seen: set[str] = set()
                for capability in capabilities:
                    if type(capability) is not Capability:
                        raise ValueError("Invalid capability contract.")
                    if capability.name in seen:
                        raise ValueError("Duplicate capability name.")
                    seen.add(capability.name)
                    normalized.append({
                        "name": capability.name,
                        "state": capability.state,
                        "reason": capability.reason,
                    })
                snapshot = {
                    "provider": identity.provider,
                    "platform": identity.platform,
                    "account_id": identity.account_id,
                    "status": "available",
                    "capabilities": normalized,
                    "error": "",
                }
            except BaseException as exc:
                snapshot = {
                    "provider": identity.provider,
                    "platform": identity.platform,
                    "account_id": identity.account_id,
                    "status": "failed",
                    "capabilities": [],
                    "error": type(exc).__name__,
                }
            with self._lock:
                if (self._adapters.get(key) is not adapter
                        or self._identities.get(key) != identity):
                    continue
            snapshots.append(snapshot)
        return tuple(snapshots)

    def health_snapshot(self) -> tuple[dict[str, object], ...]:
        """Return a current ownership view plus bounded adapter diagnostics."""
        with self._lock:
            entries = tuple(
                (key, identity, self._adapters.get(key),
                 self._health[key]["operation_generation"])
                for key, identity in self._identities.items()
            )
        snapshots = []
        for key, identity, adapter, captured_generation in entries:
            detail = None
            try:
                diagnostic_reader = getattr(adapter, "diagnostics", None)
                candidate = diagnostic_reader() if callable(diagnostic_reader) else None
            except BaseException:
                candidate = None
            if isinstance(candidate, dict):
                    # Only publish a bounded, closed diagnostic schema. Provider
                    # adapters cannot smuggle arbitrary exception or secret text
                    # into the shared runtime health endpoint.
                    transport = candidate.get("transport")
                    state = candidate.get("state")
                    shutdown_detail = candidate.get("shutdown_detail")
                    worker_alive = candidate.get("worker_alive")
                    registered = candidate.get("registered_socket_count")
                    pending = candidate.get("pending_socket_close_count")
                    close_errors = candidate.get("socket_close_error_count")
                    close_error = candidate.get("socket_close_error")
                    close_error_types = candidate.get("socket_close_error_types")
                    if (transport == "eventsub" and isinstance(state, str)
                            and state in {"connecting", "awaiting_welcome", "subscribing",
                                          "connected", "reconnecting", "stopping", "stopped",
                                          "authorization_revoked", "authorization_error",
                                          "unavailable", "unknown"}
                            and shutdown_detail in {"socket_close_pending", "socket_close_failed",
                                                    "worker_stopping", "stopped", "none", "unknown"}
                            and type(worker_alive) is bool
                            and type(registered) is int and 0 <= registered <= 1024
                            and type(pending) is int and 0 <= pending <= 1024
                            and type(close_errors) is int and 0 <= close_errors <= 1024
                            and isinstance(close_error, str) and len(close_error) <= 80
                            and isinstance(close_error_types, list) and len(close_error_types) <= 16
                            and all(isinstance(item, str) and item.isalnum() and len(item) <= 80
                                    for item in close_error_types)
                            and close_error_types == sorted(set(close_error_types))
                            and ((close_errors == 0 and not close_error and not close_error_types)
                                 or (close_errors > 0 and bool(close_error_types)
                                     and close_error in close_error_types
                                     and len(close_error_types) <= close_errors))):
                        detail = {
                            "transport": "eventsub",
                            "state": state,
                            "worker_alive": worker_alive,
                            "registered_socket_count": registered,
                            "pending_socket_close_count": pending,
                            "socket_close_error_count": close_errors,
                            "socket_close_error": close_error,
                            "socket_close_error_types": close_error_types,
                            "shutdown_detail": shutdown_detail,
                        }
                        cooldown = candidate.get("chat_delivery_cooldown")
                        if isinstance(cooldown, dict):
                            cooldown_active = cooldown.get("active")
                            cooldown_remaining = cooldown.get("remaining_seconds")
                            if (type(cooldown_active) is bool
                                    and type(cooldown_remaining) in {int, float}
                                    and 0 <= cooldown_remaining <= 86400
                                    and math.isfinite(cooldown_remaining)):
                                detail["chat_delivery_cooldown"] = {
                                    "active": cooldown_active and cooldown_remaining > 0,
                                    "remaining_seconds": round(float(cooldown_remaining), 1),
                                }
                        metrics = candidate.get("chat_delivery_metrics")
                        if isinstance(metrics, dict):
                            metric_names = (
                                "attempts", "sent", "rejected", "retryable_failure",
                                "permanent_failure", "unknown",
                            )
                            values = {name: metrics.get(name) for name in metric_names}
                            if (all(type(value) is int and 0 <= value <= 2147483647
                                    for value in values.values())
                                    and values["attempts"] == sum(
                                        values[name] for name in metric_names[1:]
                                    )):
                                detail["chat_delivery_metrics"] = values
                        connection_states = {
                            "connecting", "awaiting_welcome", "subscribing", "connected",
                            "reconnecting", "stopping", "stopped", "authorization_revoked",
                            "authorization_error", "unavailable", "unknown", "error",
                            "failed", "connection_error",
                        }
                        connection_history = candidate.get("connection_history")
                        if isinstance(connection_history, list) and len(connection_history) <= 64:
                            safe_connections = []
                            valid_connections = True
                            for item in connection_history:
                                if not isinstance(item, dict):
                                    valid_connections = False
                                    break
                                at, previous, current, category = (
                                    item.get("at"), item.get("from"), item.get("to"),
                                    item.get("category"),
                                )
                                if (not isinstance(at, str) or not at or len(at) > 40
                                        or any(ord(char) < 32 for char in at)
                                        or previous not in connection_states
                                        or current not in connection_states
                                        or category not in {
                                            "authorization", "connection", "recovered",
                                            "lifecycle", "transport", "state_change",
                                        }):
                                    valid_connections = False
                                    break
                                safe_connections.append({
                                    "at": at, "from": previous, "to": current,
                                    "category": category,
                                })
                            if valid_connections:
                                detail["connection_history"] = safe_connections
                        connection_duration = candidate.get("connection_duration")
                        if isinstance(connection_duration, dict):
                            duration_state = connection_duration.get("state")
                            state_since = connection_duration.get("state_since")
                            duration_detail = {}
                            if isinstance(duration_state, str) and duration_state in connection_states:
                                duration_detail["state"] = duration_state
                                if (isinstance(state_since, str) and 0 < len(state_since) <= 40
                                        and not any(ord(char) < 32 for char in state_since)):
                                    duration_detail["state_since"] = state_since
                                valid_duration = True
                                for field in ("state_duration_seconds", "session_uptime_seconds", "outage_duration_seconds"):
                                    value = connection_duration.get(field)
                                    if value is None:
                                        duration_detail[field] = None
                                    elif (type(value) in (int, float) and 0 <= value <= 315360000
                                          and math.isfinite(value)):
                                        duration_detail[field] = round(float(value), 1)
                                    else:
                                        valid_duration = False
                                        break
                                if valid_duration:
                                    detail["connection_duration"] = duration_detail
                        connection_reliability = candidate.get("connection_reliability")
                        if isinstance(connection_reliability, dict):
                            reliability_detail = {}
                            reliability_valid = True
                            for field in ("sample_sessions", "sample_outages", "history_window"):
                                value = connection_reliability.get(field)
                                if type(value) is int and 0 <= value <= 64:
                                    reliability_detail[field] = value
                                else:
                                    reliability_valid = False
                                    break
                            if reliability_valid:
                                for field in ("average_session_uptime_seconds", "average_outage_seconds", "longest_outage_seconds"):
                                    value = connection_reliability.get(field)
                                    if value is None:
                                        reliability_detail[field] = None
                                    elif (type(value) in (int, float) and 0 <= value <= 315360000
                                          and math.isfinite(value)):
                                        reliability_detail[field] = round(float(value), 1)
                                    else:
                                        reliability_valid = False
                                        break
                            if reliability_valid:
                                detail["connection_reliability"] = reliability_detail
                        transition_count = candidate.get("connection_transition_count")
                        if type(transition_count) is int and 0 <= transition_count <= 2147483647:
                            detail["connection_transition_count"] = transition_count
                        connection_storage = candidate.get("connection_history_storage")
                        if isinstance(connection_storage, dict):
                            storage_status = connection_storage.get("status")
                            storage_failures = connection_storage.get("failures")
                            storage_dirty = connection_storage.get("dirty")
                            if (storage_status in {"ready", "healthy", "degraded"}
                                    and type(storage_failures) is int and 0 <= storage_failures <= 2147483647
                                    and type(storage_dirty) is bool):
                                detail["connection_history_storage"] = {
                                    "status": storage_status, "failures": storage_failures,
                                    "dirty": storage_dirty,
                                }
                        recovery_history = candidate.get("required_chat_recovery_history")
                        if isinstance(recovery_history, list) and len(recovery_history) <= 32:
                            safe_history = []
                            valid_history = True
                            for item in recovery_history:
                                if not isinstance(item, dict):
                                    valid_history = False
                                    break
                                generation = item.get("session_generation")
                                event_type = item.get("event_type")
                                outcome = item.get("result")
                                attempt = item.get("attempt")
                                reason = item.get("reason")
                                recorded_at = item.get("at")
                                if not (
                                    type(generation) is int and 0 <= generation <= 1_000_000_000
                                    and event_type == "channel.chat.message"
                                    and outcome in {"recovered", "failed"}
                                    and type(attempt) is int and 1 <= attempt <= 5
                                    and isinstance(reason, str) and len(reason) <= 80
                                    and (not reason or reason.isalnum())
                                    and ((outcome == "recovered" and not reason)
                                         or (outcome == "failed" and bool(reason)))
                                    and type(recorded_at) in {int, float}
                                    and 0 <= recorded_at <= 1_000_000_000_000
                                ):
                                    valid_history = False
                                    break
                                safe_history.append({
                                    "session_generation": generation,
                                    "event_type": event_type,
                                    "result": outcome,
                                    "attempt": attempt,
                                    "reason": reason,
                                    "at": recorded_at,
                                })
                            if valid_history:
                                detail["required_chat_recovery_history"] = safe_history
                        retry_state = candidate.get("required_chat_retry_state")
                        retry_status = retry_state.get("status") if isinstance(retry_state, dict) else None
                        retry_attempts = retry_state.get("attempts") if isinstance(retry_state, dict) else None
                        next_retry_in = candidate.get("required_chat_next_retry_in")
                        if (retry_status in {"idle", "scheduled", "exhausted"}
                                and type(retry_attempts) is int and 0 <= retry_attempts <= 5):
                            safe_retry = {"status": retry_status, "attempts": retry_attempts}
                            if type(next_retry_in) in {int, float} and 0 <= next_retry_in <= 3600:
                                safe_retry["next_retry_in"] = round(float(next_retry_in), 1)
                            detail["required_chat_retry"] = safe_retry
                        retry_details = candidate.get("optional_subscription_retry_details")
                        if isinstance(retry_details, dict) and len(retry_details) <= 128:
                            safe_details = {}
                            for event_type, item in retry_details.items():
                                if (not isinstance(event_type, str) or not event_type
                                        or len(event_type) > 160 or not isinstance(item, dict)):
                                    continue
                                family = item.get("family")
                                status = item.get("status")
                                attempts = item.get("attempts")
                                delay = item.get("next_retry_in")
                                if (not isinstance(family, str) or not family or len(family) > 80
                                        or status not in {"idle", "scheduled", "manual_pending", "running", "exhausted"}
                                        or type(attempts) is not int or not 0 <= attempts <= 5):
                                    continue
                                safe_item = {"family": family, "status": status, "attempts": attempts}
                                if type(delay) in {int, float} and 0 <= delay <= 3600:
                                    safe_item["next_retry_in"] = round(float(delay), 1)
                                safe_details[event_type] = safe_item
                            detail["optional_subscription_retry_details"] = safe_details
                        history = candidate.get("optional_recovery_history")
                        if isinstance(history, list) and len(history) <= 32:
                            safe_history = []
                            for item in history:
                                if not isinstance(item, dict):
                                    continue
                                family, event_type = item.get("family"), item.get("event_type")
                                outcome, attempt = item.get("result"), item.get("attempt")
                                reason, recorded_at = item.get("reason"), item.get("at")
                                duration = item.get("duration_ms")
                                if (not isinstance(family, str) or not family or len(family) > 80
                                        or not isinstance(event_type, str) or not event_type or len(event_type) > 160
                                        or outcome not in {"recovered", "failed"}
                                        or type(attempt) is not int or not 1 <= attempt <= 5
                                        or not isinstance(reason, str) or len(reason) > 80
                                        or (reason and not reason.isalnum())
                                        or type(recorded_at) not in {int, float}
                                        or not 0 <= recorded_at <= 1_000_000_000_000
                                        or (duration is not None and
                                            (type(duration) is not int or not 0 <= duration <= 600000))):
                                    continue
                                safe_history.append({
                                    "family": family, "event_type": event_type,
                                    "result": outcome, "attempt": attempt,
                                    "reason": reason, "at": recorded_at,
                                    "duration_ms": duration,
                                })
                            detail["optional_recovery_history"] = safe_history
                        archive = candidate.get("optional_recovery_history_archive")
                        if isinstance(archive, list) and len(archive) <= 128:
                            safe_archive = []
                            for item in archive:
                                if not isinstance(item, dict):
                                    continue
                                family, event_type = item.get("family"), item.get("event_type")
                                outcome, attempt = item.get("result"), item.get("attempt")
                                reason, recorded_at = item.get("reason"), item.get("at")
                                duration = item.get("duration_ms")
                                if (not isinstance(family, str) or not family or len(family) > 80
                                        or not isinstance(event_type, str) or not event_type or len(event_type) > 160
                                        or outcome not in {"recovered", "failed"}
                                        or type(attempt) is not int or not 1 <= attempt <= 5
                                        or not isinstance(reason, str) or len(reason) > 80
                                        or (reason and not reason.isalnum())
                                        or type(recorded_at) not in {int, float}
                                        or not 0 <= recorded_at <= 1_000_000_000_000
                                        or (duration is not None and
                                            (type(duration) is not int or not 0 <= duration <= 600000))):
                                    continue
                                safe_archive.append({
                                    "family": family, "event_type": event_type,
                                    "result": outcome, "attempt": attempt,
                                    "reason": reason, "at": recorded_at,
                                    "duration_ms": duration,
                                })
                            detail["optional_recovery_history_archive"] = safe_archive
            redemption_detail = None
            try:
                reader = getattr(adapter, "redemption_reconciliation_health", None)
                raw = reader() if callable(reader) else None
                if isinstance(raw, dict):
                    state, last_run, result = raw.get("state"), raw.get("last_run"), raw.get("last_result")
                    last_successful_run = raw.get("last_successful_run")
                    next_run_at = raw.get("next_run_at")
                    runs_completed = raw.get("runs_completed", 0)
                    consecutive_failures = raw.get("consecutive_failures", 0)
                    valid_time = last_run is None
                    if isinstance(last_run, str) and len(last_run) <= 64:
                        try:
                            from datetime import datetime
                            parsed = datetime.fromisoformat(last_run.replace("Z", "+00:00"))
                            valid_time = parsed.tzinfo is not None and parsed.utcoffset() is not None
                        except ValueError:
                            valid_time = False
                    valid_success_time = last_successful_run is None
                    if isinstance(last_successful_run, str) and len(last_successful_run) <= 64:
                        try:
                            parsed_success = datetime.fromisoformat(last_successful_run.replace("Z", "+00:00"))
                            valid_success_time = parsed_success.tzinfo is not None and parsed_success.utcoffset() is not None
                        except ValueError:
                            valid_success_time = False
                    valid_next_time = next_run_at is None
                    if isinstance(next_run_at, str) and len(next_run_at) <= 64:
                        try:
                            parsed_next = datetime.fromisoformat(next_run_at.replace("Z", "+00:00"))
                            valid_next_time = parsed_next.tzinfo is not None and parsed_next.utcoffset() is not None
                        except ValueError:
                            valid_next_time = False
                    valid_counters = (
                        type(runs_completed) is int and 0 <= runs_completed <= 1_000_000_000
                        and type(consecutive_failures) is int and 0 <= consecutive_failures <= 1_000_000_000
                    )
                    safe_result = None
                    if isinstance(result, dict):
                        if set(result) == {"error"} and result.get("error") in {"PermissionError", "RuntimeError", "ValueError", "TimeoutError"}:
                            safe_result = {"error": "authorization_required" if result["error"] == "PermissionError" else "sync_failed"}
                        elif set(result).issubset({"checked", "reconciled", "unchanged", "stale_ignored", "not_in_status_filter", "missing"}):
                            keys = ("checked", "reconciled", "unchanged", "stale_ignored", "not_in_status_filter", "missing")
                            counts = [result.get(key, 0) for key in keys]
                            if all(type(value) is int and 0 <= value <= 50 for value in counts):
                                safe_result = dict(zip(keys, counts))
                    if state in {"stopped", "waiting", "syncing", "healthy", "degraded"} and valid_time and valid_success_time and valid_next_time and valid_counters and (result is None or safe_result is not None):
                        redemption_detail = {
                            "state": state, "last_run": last_run,
                            "last_successful_run": last_successful_run,
                            "next_run_at": next_run_at,
                            "runs_completed": runs_completed,
                            "consecutive_failures": consecutive_failures,
                            "last_result": safe_result,
                        }
            except BaseException:
                redemption_detail = None
            # Diagnostics may execute provider code and race with disconnect or
            # unregister. Re-read health only after the call and discard results
            # from an adapter that no longer owns this registration.
            with self._lock:
                if self._adapters.get(key) is not adapter or self._identities.get(key) != identity:
                    continue
                health = dict(self._health[key])
                ownership_retained = True
                # Adapter diagnostics are sampled without lifecycle locks. If a
                # lifecycle operation began while sampling, do not combine that
                # potentially stale transport view with a newer registry state.
                if health["operation_generation"] != captured_generation:
                    detail = None
            row = ProviderHealth(
                provider=identity.provider,
                platform=identity.platform,
                account_id=identity.account_id,
                state=ProviderLifecycleState(health["state"]),
                last_operation=health["last_operation"],
                updated_at_monotonic=health["updated_at_monotonic"],
                last_error=health.get("last_error") or None,
                last_error_detail=health.get("last_error_detail"),
            ).to_dict()
            row["ownership_retained"] = ownership_retained
            if detail is not None:
                row["adapter_diagnostics"] = detail
            if redemption_detail is not None and health["operation_generation"] == captured_generation:
                row["redemption_reconciliation"] = redemption_detail
            snapshots.append(row)
        return tuple(snapshots)

    def connect_all(self) -> dict[ProviderIdentity, str]:
        # Bind the whole startup pass to the generation visible when it began.
        # A shutdown that starts and finishes before a later account is visited
        # must still invalidate that queued bulk-start request.
        with self._lock:
            startup_generation = self._shutdown_generation
            identities = tuple(self._identities.values())
            shutdown_active = self._shutdown_active
        results: dict[ProviderIdentity, str] = {}
        if shutdown_active:
            # Return an explicit outcome for every registered provider. An
            # empty result used to make a fenced startup indistinguishable
            # from a registry with no providers, hiding the reason no work ran.
            return {identity: "failed:RegistryShuttingDown" for identity in identities}
        for identity in identities:
            try:
                self._lifecycle_operation(
                    identity, "connect",
                    expected_shutdown_generation=startup_generation,
                )
                results[identity] = "started"
            except KeyError:
                results[identity] = "failed:NotRegistered"
            except BaseException as exc:
                # A fatal adapter exception must not prevent later providers
                # from receiving their lifecycle operation. The individual
                # operation has already published sanitized health state.
                results[identity] = f"failed:{type(exc).__name__}"
        return results

    def disconnect_all(self) -> dict[ProviderIdentity, str]:
        # Publish intent before waiting for the serializer. A second shutdown
        # request must fence connects/registrations even while the first pass
        # still owns the serializer; otherwise a reconnect can slip between
        # the two passes.
        with self._lock:
            self._shutdown_generation += 1
            self._shutdown_requests += 1
            self._shutdown_active = True
        try:
            with self._shutdown_lock:
                identities = self.snapshot()
                results: dict[ProviderIdentity, str] = {}
                for identity in identities:
                    try:
                        self.disconnect(identity)
                        results[identity] = "stopped"
                    except KeyError:
                        results[identity] = "failed:NotRegistered"
                    except BaseException as exc:
                        # Continue best-effort shutdown across all registered
                        # providers even if one adapter raises SystemExit-like errors.
                        results[identity] = f"failed:{type(exc).__name__}"
                return results
        finally:
            with self._lock:
                self._shutdown_requests -= 1
                self._shutdown_active = self._shutdown_requests > 0
