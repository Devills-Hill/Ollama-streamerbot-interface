import unittest
from unittest.mock import Mock

from provider_contracts import ProviderIdentity
from provider_registry import ProviderRegistry


class ProviderRegistryTests(unittest.TestCase):
    def make_adapter(self, provider="native", platform="twitch", account="channel-1"):
        adapter = Mock()
        adapter.identity = ProviderIdentity(provider, platform, account)
        adapter.connect.return_value = None
        adapter.disconnect.return_value = None
        adapter.capabilities.return_value = []
        return adapter

    def test_register_lookup_and_snapshot(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.snapshot(), (identity,))

    def test_duplicate_account_registration_is_rejected(self):
        registry = ProviderRegistry()
        registry.register(self.make_adapter())
        with self.assertRaises(ValueError):
            registry.register(self.make_adapter())

    def test_distinct_provider_accounts_can_coexist(self):
        registry = ProviderRegistry()
        first = self.make_adapter()
        second = self.make_adapter(provider="streamerbot", platform="unknown", account="instance-1")
        registry.register(first)
        registry.register(second)
        self.assertEqual(len(registry.snapshot()), 2)

    def test_unregister_disconnects_and_is_idempotent(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        self.assertTrue(registry.unregister(identity))
        adapter.disconnect.assert_called_once_with()
        self.assertFalse(registry.unregister(identity))

    def test_bulk_lifecycle_reports_failures_without_aborting(self):
        registry = ProviderRegistry()
        good = self.make_adapter(account="good")
        bad = self.make_adapter(account="bad")
        bad.connect.side_effect = RuntimeError("secret details")
        registry.register(good)
        registry.register(bad)
        results = registry.connect_all()
        self.assertEqual(results[good.identity], "started")
        self.assertEqual(results[bad.identity], "failed:RuntimeError")
        self.assertNotIn("secret details", repr(results))


if __name__ == "__main__":
    unittest.main()
