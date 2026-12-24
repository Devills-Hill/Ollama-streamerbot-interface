"""Thread-safe registry for provider adapters.

The registry owns adapter selection and lifecycle only. It does not interpret
provider payloads, subscribe to events, or bypass application safety controls.
"""
from __future__ import annotations

import threading

from provider_contracts import ProviderAdapter, ProviderIdentity


class ProviderRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._adapters: dict[tuple[str, str, str], ProviderAdapter] = {}
        # Preserve the registration identity even if an adapter exposes a
        # mutable or dynamically refreshed identity property.
        self._identities: dict[tuple[str, str, str], ProviderIdentity] = {}
        # Serialize lifecycle operations per account without blocking unrelated
        # providers while a network-backed adapter connects or disconnects.
        self._lifecycle_locks: dict[tuple[str, str, str], threading.RLock] = {}

    @staticmethod
    def _key(identity: ProviderIdentity) -> tuple[str, str, str]:
        return identity.provider, identity.platform, identity.account_id

    def register(self, adapter: ProviderAdapter) -> ProviderIdentity:
        if not isinstance(adapter, ProviderAdapter):
            raise TypeError("Adapter does not implement the provider lifecycle contract.")
        identity = adapter.identity
        key = self._key(identity)
        with self._lock:
            if key in self._adapters:
                raise ValueError("A provider adapter is already registered for this account.")
            self._adapters[key] = adapter
            self._identities[key] = identity
            self._lifecycle_locks[key] = threading.RLock()
        return identity

    def _lifecycle_operation(self, identity: ProviderIdentity, operation: str) -> None:
        key = self._key(identity)
        with self._lock:
            adapter = self._adapters.get(key)
            lifecycle_lock = self._lifecycle_locks.get(key)
        if adapter is None or lifecycle_lock is None:
            raise KeyError("Provider adapter is not registered.")
        with lifecycle_lock:
            # unregister may have won the race while this operation waited.
            with self._lock:
                if self._adapters.get(key) is not adapter:
                    raise KeyError("Provider adapter is not registered.")
            getattr(adapter, operation)()

    def connect(self, identity: ProviderIdentity) -> None:
        self._lifecycle_operation(identity, "connect")

    def disconnect(self, identity: ProviderIdentity) -> None:
        self._lifecycle_operation(identity, "disconnect")

    def unregister(self, identity: ProviderIdentity, *, disconnect: bool = True) -> bool:
        key = self._key(identity)
        with self._lock:
            lifecycle_lock = self._lifecycle_locks.get(key)
        if lifecycle_lock is None:
            return False
        with lifecycle_lock:
            with self._lock:
                adapter = self._adapters.get(key)
                if adapter is None:
                    return False
                # Remove only after in-flight lifecycle work has completed.
                self._adapters.pop(key, None)
                self._identities.pop(key, None)
                self._lifecycle_locks.pop(key, None)
            if disconnect:
                adapter.disconnect()
        return True

    def get(self, identity: ProviderIdentity) -> ProviderAdapter | None:
        with self._lock:
            return self._adapters.get(self._key(identity))

    def snapshot(self) -> tuple[ProviderIdentity, ...]:
        with self._lock:
            # Registry keys and lifecycle operations use the identity captured
            # at registration, not a mutable adapter property read later.
            return tuple(self._identities.values())

    def connect_all(self) -> dict[ProviderIdentity, str]:
        identities = self.snapshot()
        results: dict[ProviderIdentity, str] = {}
        for identity in identities:
            try:
                self.connect(identity)
                results[identity] = "started"
            except KeyError:
                results[identity] = "failed:NotRegistered"
            except Exception as exc:
                results[identity] = f"failed:{type(exc).__name__}"
        return results

    def disconnect_all(self) -> dict[ProviderIdentity, str]:
        identities = self.snapshot()
        results: dict[ProviderIdentity, str] = {}
        for identity in identities:
            try:
                self.disconnect(identity)
                results[identity] = "stopped"
            except KeyError:
                results[identity] = "failed:NotRegistered"
            except Exception as exc:
                results[identity] = f"failed:{type(exc).__name__}"
        return results
