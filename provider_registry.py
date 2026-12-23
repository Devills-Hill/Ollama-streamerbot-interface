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
        return identity

    def connect(self, identity: ProviderIdentity) -> None:
        adapter = self.get(identity)
        if adapter is None:
            raise KeyError("Provider adapter is not registered.")
        adapter.connect()

    def disconnect(self, identity: ProviderIdentity) -> None:
        adapter = self.get(identity)
        if adapter is None:
            raise KeyError("Provider adapter is not registered.")
        adapter.disconnect()

    def unregister(self, identity: ProviderIdentity, *, disconnect: bool = True) -> bool:
        key = self._key(identity)
        with self._lock:
            adapter = self._adapters.pop(key, None)
        if adapter is None:
            return False
        if disconnect:
            adapter.disconnect()
        return True

    def get(self, identity: ProviderIdentity) -> ProviderAdapter | None:
        with self._lock:
            return self._adapters.get(self._key(identity))

    def snapshot(self) -> tuple[ProviderIdentity, ...]:
        with self._lock:
            adapters = tuple(self._adapters.values())
        return tuple(adapter.identity for adapter in adapters)

    def connect_all(self) -> dict[ProviderIdentity, str]:
        with self._lock:
            adapters = tuple(self._adapters.values())
        results: dict[ProviderIdentity, str] = {}
        for adapter in adapters:
            identity = adapter.identity
            try:
                adapter.connect()
                results[identity] = "started"
            except Exception as exc:
                results[identity] = f"failed:{type(exc).__name__}"
        return results

    def disconnect_all(self) -> dict[ProviderIdentity, str]:
        with self._lock:
            adapters = tuple(self._adapters.values())
        results: dict[ProviderIdentity, str] = {}
        for adapter in adapters:
            identity = adapter.identity
            try:
                adapter.disconnect()
                results[identity] = "stopped"
            except Exception as exc:
                results[identity] = f"failed:{type(exc).__name__}"
        return results
