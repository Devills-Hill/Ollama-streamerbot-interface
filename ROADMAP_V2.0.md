### Normalize legacy profile preview fixtures before migration mapping — December 31, 2026

- Dell1 CI for revision `8438808a4adb27b83b9e938ab16398d5e4efebc9`: **2,092 passed, 1 failed** in `CommandRedeemMigrationTests.test_preview_maps_only_discovered_targets_and_preserves_settings_disabled`.
- The preview contract consumes normalized profile records (as returned by `ProfileStore.snapshot()`), including the derived `identity_scope` field. Two pure-preview tests passed raw, unnormalized legacy dictionaries and therefore raised `KeyError` before reaching their intended mapping assertions.
- Updated those fixtures to pass `validate_profile(legacy_reward())`, matching the production snapshot contract. The stored-profile migration regression remains separately covered.
- Status: fixture correction committed; full-suite verification pending.



