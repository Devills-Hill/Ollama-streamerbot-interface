### Normalize migration preview inputs before reading legacy scope metadata — December 31, 2026

- Dell1 CI reached **2,092 passed, 1 failed** in `test_preview_maps_only_discovered_targets_and_preserves_settings_disabled`.
- The preview helper assumed every caller had already passed profiles through `ProfileStore`; the public pure helper test (and potential direct callers) supplied a valid raw legacy profile without derived `identity_scope`.
- Normalize and validate the bounded source profile collection at the preview boundary, reject duplicate stable identities, then derive the migration plan from normalized profiles. This makes raw legacy and persisted profile inputs follow the same validation contract.
- Status: production hardening committed to `develop`; full-suite verification pending.

### Re-derive account identity metadata during legacy profile migration — December 31, 2026

- Dell1 CI reached **2,089 passed, 1 failed** in `test_apply_creates_application_backup_and_profile_checkpoint_then_rolls_back`.
- Root cause: `ProfileStore` normalizes legacy profiles with derived identity metadata. Migration changed the stable profile ID to an account-scoped Twitch ID but copied the old legacy metadata unchanged, so profile validation correctly rejected it.
- Strip the four derived identity fields before validating the migrated profile; validation then re-derives provider, account, resource and scope from the new stable ID. Added a regression using a profile read back from `ProfileStore`, not only a raw legacy fixture.
- Status: production fix and focused test committed to `develop`; full-suite verification pending.

### Exercise actual invalid bytes and surrogate identity in history tests — December 31, 2026

- Dell1 CI reached **2,068 passed, 1 failed** in `test_history_append_rejects_surrogate_delivery_identity`.
- The test used a double-escaped surrogate sequence, which is ordinary backslash text rather than a Python surrogate code point. The adjacent invalid-UTF-8 fixture likewise wrote printable `\\xff` text rather than a non-UTF-8 byte.
- Replaced both with explicit values (`chr(0xD800)` and `bytes([0xFF])`) so the tests exercise the production validation paths they name.
- Status: fixture correction committed to `develop`; full-suite verification pending.

### Decouple history pagination bounds from configured retention — December 31, 2026

- Dell1 CI reached **2,067 passed, 1 failed** in `test_failed_retention_write_preserves_live_limit`.
- Root cause: `snapshot()` rejected its default 100-record page when the store's configured retention limit was below 100. The dashboard also requests a 100-record page explicitly, so a valid low-retention configuration could break history reads.
- Treat page size and offset as bounded query parameters (`MAX_RECORDS`), independent of the retention cap; the persisted record count naturally limits returned rows. Added a regression test with retention set to two and a 100-record page request.
- Status: production fix and focused regression committed to `develop`; full-suite verification pending.

### Assert fail-closed dedupe parsing preserves malformed evidence — December 31, 2026

- Dell1 CI for revision `3dd18018aa2d278253fc9e720c55430863625dbc`: **2,064 passed, 1 failed** in `DurableDispatchDedupeStoreTests.test_store_rejects_unknown_top_level_schema_fields`.
- The production reader correctly rejected unknown top-level fields before mutation. The test incorrectly expected the rejected field to be removed from disk, contradicting the fail-closed contract and risking destructive recovery behavior.
- Changed the assertion to verify the malformed file remains byte-for-byte unchanged after the rejected claim, preserving evidence for operator inspection.
- Status: test correction committed; full-suite verification pending.



### Make all malformed dedupe fixtures satisfy the private-file precondition — December 31, 2026

- The next Dell1 run reached **2,054 passed, 1 failed** in `test_corrupt_store_fails_closed`; its fixture, like the other malformed-store fixtures, wrote files with default `0644` permissions.
- Applied `0600` to corrupt JSON, deeply nested JSON, invalid UTF-8, duplicate-key, unknown-field and out-of-range revision fixtures. This ensures each test reaches its intended parser/schema assertion instead of being short-circuited by the production permission guard. The separate unsafe-permission test remains deliberately `0644`.
- Status: fixture corrections committed to `develop`; full-suite verification pending.

### Exercise actual control and surrogate characters in dedupe identity tests — December 31, 2026

- Dell1 CI reached **2,051 passed, 1 failed** in `test_claim_and_release_reject_noncanonical_or_non_utf8_identities`.
- The fixture used double-escaped sequences (`\\n`, `\\x7f`, `\\ud800`), so it supplied printable backslash text rather than the control and surrogate characters the production validator correctly rejects.
- Build the test values with `chr(10)`, `chr(127)` and `chr(0xD800)` so the regression exercises the intended invalid inputs.
- Status: fixture correction committed to `develop`; full-suite verification pending.

### Set private permissions in malformed dedupe-store fixture — December 31, 2026

- Dell1 CI reached **2,049 passed, 1 failed** in `DurableDispatchDedupeStoreTests.test_boolean_schema_version_is_rejected`.
- The test wrote a malformed JSON store with the platform's default file mode (typically `0644`), so the production reader correctly rejected unsafe permissions before reaching the intended boolean-schema assertion.
- Set the fixture file to `0600` so the test isolates schema validation while retaining the production fail-closed permission check.
- Status: fixture correction committed to `develop`; full-suite verification pending.

### Keep threaded chatter identity separate from direct reply target — December 31, 2026

- Dell1 CI reached **2,038 passed, 1 failed** in `test_thread_root_metadata_never_counts_as_direct_reply_to_bot`.
- The compatibility parser treated `userLogin` as a direct reply target even when thread-root metadata was present. In threaded messages that field can identify the current chatter; only an explicit parent login can establish a reply-to-bot trigger.
- Kept the shared reply-target parser's existing compatibility contract, and applied the stricter rule specifically at the AI trigger boundary: when thread-root metadata exists, only explicit parent fields can trigger a bot reply. Added regression coverage for parent and thread identity.
- Status: production fix and focused tests committed to `develop`; full-suite verification pending.

### Align character audit regression with privacy-preserving identifier hashing — December 31, 2026

- Dell1 CI reached **2,010 passed, 1 failed** in `CharacterLibraryAuditEventTests.test_all_character_library_actions_are_accepted_by_audit_log`.
- Production audit sanitization intentionally replaces raw `character_id` values with a stable truncated SHA-256 `character_id_hash`; the regression test still expected the raw identifier, contrary to the audit privacy contract.
- Updated the assertion to verify the exact hash and verify that the raw identifier is absent. Production audit behavior is unchanged.
- Status: fixture correction committed to `develop`; full-suite verification pending.

### Complete backup scheduler concurrency fixture setup — December 31, 2026

- Dell1 CI advanced past the descriptor capability regression and reported **1,966 passed, 1 failed** in `test_schedule_save_cannot_overwrite_running_backup_completion`.
- Its mocked `create_backup()` returned success without creating the `backups` destination that the real operation guarantees before retention pruning. The fixture now establishes that postcondition; production scheduling and pruning code are unchanged.
- Status: fixture correction committed to `develop`; full-suite verification pending.

### Match Twitch EventSub conditions to documented Helix response normalization — December 31, 2026

- Twitch's current EventSub reference documents that a raid subscription's returned condition includes an empty `from_broadcaster_user_id` when created with only `to_broadcaster_user_id`. Channel Points redemption subscription metadata likewise includes an empty `reward_id` when the request is channel-wide.
- The adapter previously compared response and inventory conditions byte-for-byte with the request. This rejected valid Twitch-enabled subscriptions as `create_contract`, then treated the same valid inventory entries as missing and retried into HTTP 409 conflicts.
- Normalize only those documented empty optional fields when validating create responses and reconciling inventory. Non-empty alternate raid identities and reward IDs remain distinct contracts.
- Added regression tests for raid, redemption-add and redemption-update response validation and inventory matching, including a negative non-empty-field case.
- Status: code-side fix prepared on `develop`; Dell1 CI and live Twitch recovery verification pending.

### Correct backup descriptor test's patched function identity — December 31, 2026

- The prior test fix registered the wrapper in `os.supports_dir_fd`, but used `patch.object(..., side_effect=...)`, which leaves a `MagicMock` installed as `os.open`. The production capability guard checks the installed function by identity, so the wrapper registration did not match.
- Install the transparent wrapper directly with `new=checked_open`; the capability set and actual callable now agree. Production backup code is unchanged.
- Status: code-side correction prepared on `develop`; Dell1 CI pending.

### Fix backup retention descriptor capability test instrumentation — December 31, 2026

- Dell1 CI for revision `ac97542dfacfc829f435790f18041b430a983c50` reached **1,962 passed, 1 failed** in `BackupSchedulerTests.test_retention_directory_descriptor_is_close_on_exec`.
- Root cause: the test replaced `os.open` with a tracking wrapper, but the scheduler correctly checks `os.supports_dir_fd` by function identity. The wrapper was not in that capability set, so the test itself made a supported operation appear unavailable.
- Updated the test to explicitly register its transparent wrapper in the mocked capability set for the duration of the assertion. Production fail-closed capability checks are unchanged.
- Status: test correction committed to `develop`; fresh Dell1 full-suite verification pending.

### Update restore rollback test for descriptor-relative moves — December 31, 2026

- Dell1 CI for revision `5da05cda648166f6a0a1d385aeeaf6481daf716b`: **1,958 passed, 1 failed** in `BackupManagerTests.test_restore_rolls_back_original_data_if_snapshot_install_fails`.
- The restore implementation now correctly uses `src_dir_fd`/`dst_dir_fd` arguments for descriptor-relative atomic moves, but the older test mock accepted only two positional arguments and inspected pathname parents. It failed during the pre-restore checkpoint rather than simulating a stage install failure.
- Updated the mock to forward keyword arguments and identify the pinned `.restore-stage-*` source directory through its descriptor before injecting the failure. Production behavior unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Remove empty restore staging directories after failed validation — December 31, 2026

- Dell1 CI for revision `e4c9fe9ca3f1083f4fb38b17edf993f45c2e1a91`: **1,956 passed, 1 failed** in `BackupManagerTests.test_restore_rejects_tampered_snapshot_without_mutating_current_data`.
- Root cause: the restore `finally` block emptied the staging directory but never removed the directory entry on failed restore paths. The test correctly found a leftover `.restore-stage-*` after rejecting a tampered archive.
- Added descriptor-relative, inode-verified removal of the empty staging directory after cleanup. If identity checks or removal fail, the code preserves the directory and reports cleanup uncertainty rather than deleting a replacement.
- Status: production fix committed; full-suite verification pending.



### Stabilize queue terminal-state regression synchronization — December 31, 2026

- Dell1 CI for revision `7d0576127b45f59526412dfe739eb8bfac6c0e11`: **825 passed, 1 failed** in `QueueFailureIsolationTests.test_failed_timed_out_and_cancelled_jobs_do_not_poison_queue`.
- The test's `completed` event is set inside the runner callable, immediately before the scheduler worker commits the job's terminal status. Snapshotting as soon as that event fired raced the worker's finalization and intermittently observed `running`.
- Updated the test to wait with a bounded deadline for the scheduler snapshot to show `completed`; production queue semantics are unchanged.
- Status: fixture synchronization correction committed; full-suite verification pending.



### Membership backup round-trip fixture uses identity-key contract — December 31, 2026

- Dell1 CI for revision `165871419ef6779cc28d6849173348a0c4446ae7`: **1,945 passed, 1 failed** in `BackupManagerTests.test_backup_restore_round_trips_viewer_membership_groups`.
- The test supplied optional display labels to `remove_member()` and `contains()`, whose contract accepts only the provider-qualified identity key fields. Labels are retained by `add_member()` but are not part of membership-key operations.
- Updated the test to use a stripped provider/platform/account/user identity for remove and contains, while preserving labels in the stored member record and backup/restore assertions.
- Status: fixture correction committed; full-suite verification pending.



### Repair backup publication capability guard — December 31, 2026

- Dell1 CI for revision `13c2e4e89a0897cc00d460a3682a57c991a02443`: **1,940 passed, 1 failed** in `BackupManagerTests.test_backup_contains_app_data_manifest_and_excludes_backup_folder`.
- Root cause: literal escaped `\n` sequences were embedded in a Python comment, causing the required descriptor-relative capability tuple assignment to remain commented out. `create_backup()` then raised `NameError: required_dir_fd is not defined`.
- Replaced the literal escapes with actual source newlines so the capability tuple and fail-closed platform check execute. Existing backup security behavior remains intact.
- Status: production fix committed; full-suite verification pending.



### Correct audit genesis import placement in archive export — December 31, 2026

- Dell1 CI for revision `40733071eb3ae3dd0da0d40f74b34a954d36b929`: **1,936 passed, 1 failed**. The first export-schema patch placed the local `GENESIS` import in `export_idempotency_archive()` rather than `export_archive_only_history()`, leaving the new snapshot reference undefined.
- Moved the import into the archive-only history export method that uses it. No schema or validation behavior changed.
- Status: production correction committed; full-suite verification pending.



### Repair archive-only portable review export schema — December 31, 2026

- Dell1 CI for revision `ee3834668a941c03f7ed11287a1a7dd2f1b3b601`: **1,936 passed, 1 failed** in `ArchiveOnlyHistorySnapshotTests.test_export_verification_distinguishes_portable_and_local_audit_boundaries`.
- Root cause: `export_archive_only_history()` emitted a legacy filter containing only `execution_status`, omitted the now-required `assessment_status` and `audit_snapshot` fields, and marked `audit_chain_verified=False`, while the verifier required the complete portable review-export schema.
- Updated the exporter to include `assessment_status="all"`, a genesis audit boundary for its empty operator-assessment set, and matching verified integrity metadata. Added explicit schema assertions to the regression test. The verifier can now validate the export against a supplied audit archive or local audit lookup without weakening its integrity checks.
- Status: production fix committed; full-suite verification pending.



### Read the installed archive digest for assessment fixtures — December 31, 2026

- Dell1 CI for revision `48e6dc1e4ad783a1dc92ecf3ce26216178a99542`: **1,934 passed, 1 failed** in the assessment-filter fixture. The test derived `archive_sha256` from a fresh export, but export can advance its `exported_at` timestamp and therefore produce a new digest rather than the digest of the installed archive that the listing API validates against.
- Updated both archive assessment fixtures to read the digest from the installed configured archive file itself, matching the API's trust boundary and preventing time-dependent snapshot mismatch.
- Status: fixture correction committed; full-suite verification pending.



### Assessment-filter test uses complete archive-bound audit metadata — December 31, 2026

- Dell1 CI for revision `28f4dbf57f4b2c980bff2a871af64432cf8ab4df`: **1,934 passed, 1 failed**. The assessment-filter test returned only an unsupported free-form `reviewed` value; the archive history API correctly requires a recognized outcome plus full audit metadata bound to the archive digest.
- Updated the test lookup to return a supported outcome and complete audit metadata (`archive_sha256`, sequence, hash, timestamp, and `assertion_verified=False`).
- Status: fixture correction committed; full-suite verification pending.



### Archive assessment snapshot fixture matches verified audit schema — December 31, 2026

- Dell1 CI for revision `671671bd6693eb5a272e1e4ab3582d44fd5939e6`: **1,933 passed, 1 failed**. The archive-history assessment test supplied only `assessment` and `audit_sequence`; the reader correctly requires a complete, archive-bound audit record including archive digest, audit hash, RFC3339 timestamp and an explicitly unverified assertion.
- Updated the fixture to provide the complete validated audit metadata and use one of the supported assessment outcomes. The test still changes the assessment between pages to prove snapshot invalidation.
- Status: fixture correction committed; full-suite verification pending.



### Archive history snapshot fixture reserves an ordinary journal slot — December 31, 2026

- Dell1 CI for revision `342e740f243ada418af6fae1eee88f13439e423e`: **1,932 passed, 1 failed**. The snapshot invalidation case attempted to append a non-keyed invocation to a one-record journal already holding a non-evictable idempotency tombstone; the journal correctly refused to evict the keyed record.
- Increased the configured fixture journal capacity to two records. The idempotency admission quota remains one keyed record, while the second slot permits the ordinary invocation used to test snapshot invalidation. Production capacity policy is unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Archive-only history fixture respects bounded idempotency quota — December 31, 2026

- Dell1 CI for revision `de5e3ec80ce5452ba305398153b0bdb56f07e18a`: **1,928 passed, 1 failed**. The fixture tried to add three keyed records to a configured journal with `max_records=1`; its 75% idempotency quota intentionally permits only one current keyed admission.
- Reworked the scenario to export two keys from a separate source journal, bootstrap those into the bounded configured journal, and admit one current keyed invocation. This produces the intended two archive-only entries without bypassing the quota. The snapshot invalidation test now uses a valid pending → running → completed transition for a non-keyed invocation.
- Status: fixture correction committed; full-suite verification pending.



### Archive-only history fixture creates private archive directory — December 31, 2026

- The next Dell1 run advanced to bootstrap and correctly rejected the fixture because the external archive parent directory did not exist. Production bootstrap intentionally pins an already-existing private directory rather than creating it implicitly.
- Updated the test setup to create the external archive directory with mode `0700` before bootstrap, matching the runtime security contract.
- Status: fixture correction committed; full-suite verification pending.



### Archive-only history fixture bootstraps before configured admissions — December 31, 2026

- The next Dell1 run reached the same archive-only history test and exposed the next setup issue: a configured journal with an external idempotency archive correctly refuses keyed admissions until the archive has been installed. The fixture tried to write its first keyed invocation before bootstrapping that file.
- Reworked the fixture to build a verified source-journal export, instantiate the configured journal, bootstrap the export, and only then record additional invocations through valid pending → running → completed transitions. This now models the intended production bootstrap sequence.
- Status: fixture correction committed; full-suite verification pending.



### Archive-only history test fixture follows invocation journal state machine — December 31, 2026

- Dell1 CI for revision `7a8d065c24d4c4024a770a562692e042474886b8`: **1,928 passed, 1 failed** in `ArchiveOnlyHistorySnapshotTests.test_archive_history_pages_are_bound_to_verified_snapshot`.
- The archive-history fixture attempted to create terminal journal records directly with `status="completed"`; the journal correctly requires new records to begin as `pending` and transition through `running` before completion.
- Updated the test helper to record the valid pending → running → completed lifecycle for each archive entry. No production code change.
- Status: fixture correction committed; full-suite verification pending.



### Validate inactive shoutout filter configuration without cross-direction matching — December 31, 2026

- Dell1 CI for revision `e4c2137a6ae68993fbb7d886a17d7cea62ff4fa0`: **1,841 passed, 1 failed** in `TwitchShoutoutDisplayNameFilterTests.test_display_name_filters_reject_mismatch_missing_and_invalid_values`.
- The new direction-specific matcher correctly ignored the opposite direction's event fields, but also skipped validating the configured filter value itself. An invalid inactive filter such as `from_broadcaster_user_name: null` could therefore be accepted on a create event.
- Added a config-only identity-filter validator for all configured directional filters, then compare event data only for fields applicable to the current shoutout direction. This preserves coexistence of create/receive filters while rejecting malformed config on either direction.
- Status: production fix committed; full-suite verification pending.



### Shoutout directional identity filters — December 31, 2026

- Dell1 CI for revision `ccfd73f20d3879ad11ce8da9b2c2b86b7cfb3af0`: **1,926 passed, 1 failed** in `TwitchShoutoutDirectionalIdentityConfigurationTests.test_both_directional_filters_can_coexist_for_create_and_receive`.
- Root cause: the matcher applied `to_broadcaster`, `from_broadcaster` and `moderator` identity filters to both shoutout subtypes. Twitch create events contain the target and moderator, while receive events contain the source broadcaster; applying absent opposite-direction fields made valid configuration combinations impossible.
- Changed filtering to apply target + moderator filters only to `channel.shoutout.create`, and source filters only to `channel.shoutout.receive`. Corrected regression fixture actor IDs to match Twitch's event schema (moderator for create, source broadcaster for receive).
- Status: production fix committed; full-suite verification pending.



### Fix malformed subscription optional-boolean admission — December 31, 2026

- Dell1 CI for revision `643cae4d0af31fc1a1320f1840985cbdc1495a78`: **1,924 passed, 1 failed** in `TwitchSubscriptionOptionalMetadataParityTests.test_optional_boolean_metadata_rejects_non_boolean_values`.
- Root cause was a real production bug: the invalid-type check used `continue` inside a nested `for optional_flag` loop, which continued only that inner loop and did not reject the event. Malformed `is_free_trial`, `is_prime` or `gifter_is_sub_tenure` values could therefore pass admission.
- Replaced the nested loop with a single `any(...)` guard whose `continue` correctly exits the outer subscription-event processing path. Regression tests exercise the fields on their corresponding subscription/gift EventSub subtypes.
- Status: production fix committed; full-suite verification pending.



### Subscription optional-boolean subtype fixture correction — December 31, 2026

- Dell1 CI for revision `703eaac19038d00ca4b859b298ca8e7da41b22ec`: **1,924 passed, 1 failed**. The optional-boolean test placed `is_free_trial`, `is_prime` and `gifter_is_sub_tenure` on a `channel.subscription.message` event, where those subtype-specific flags are not consumed.
- Updated the test helper to select the EventSub subtype and supplied the required subtype envelope (`is_gift` for `channel.subscribe`; `is_anonymous` for gift events). The test now verifies each optional boolean is rejected when malformed on the event type that actually defines it. Production routing unchanged.
- Status: fixture correction committed; full-suite verification pending.



### AutoMod hold timestamp optionality regression test — December 31, 2026

- Dell1 CI for revision `0fa9ee47536faaf554c5f435f0c435c2a74dd91f`: **1,920 passed, 1 failed**. The AutoMod hold completeness test treated `held_at` as a required normalized field, but the matcher only requires the common identity/message envelope plus `level` and `category`; `held_at` is optional context for this event.
- Updated the test to verify the hold still routes without `held_at` and to reject omissions of the actual required fields. No production behavior changed.
- Status: fixture/expectation correction committed; full-suite verification pending.



### Support both documented Get Moderators scopes — December 31, 2026

- Extended the broadcaster-owned moderator-role lookup to accept either Twitch-documented scope for Helix Get Moderators: `moderation:read` or `channel:manage:moderators`. The token must still belong to the broadcaster, and the request continues to fail closed without a valid broadcaster identity.
- Added regression coverage for the manage-scope alternative. The default OAuth request remains least-privilege with optional `moderation:read`; the higher-privilege manage scope is accepted only if already granted.
- Status: IMPLEMENTED — pending Dell1 CI verification.



### AutoMod decision status optionality regression test — December 31, 2026

- Dell1 CI for revision `b3bd10f81341305e5de37753e4042f06584a6741`: **1,918 passed, 1 failed**. The AutoMod decision test expected a missing `status` field to reject the event, but the router explicitly treats status as optional context for `automod.message.update`; only common identity/message fields are routing prerequisites.
- Updated the test name and assertions to verify a decision routes both with and without optional status, while still rejecting missing required common fields. Production behavior unchanged.
- Status: fixture/expectation correction committed; full-suite verification pending.



### AutoMod decision EventSub fixture correction — December 31, 2026

- Dell1 CI for revision `3fabcbda7f1047d0a72203b2fa523cf8ccbf59cf`: **1,918 passed, 1 failed**. The AutoMod decision fixture incorrectly removed `held_at`, although the decision-event matcher requires the original held timestamp and only excludes hold-specific `level` and `category` fields.
- Corrected both decision-event test fixtures to retain the required `held_at` timestamp while omitting hold-only fields. Production validation is unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Follow identity projection regression fixture — December 31, 2026

- Dell1 CI for revision `6c9c08064296e7ab84988c8fab4d764977d42026`: **1,917 passed, 1 failed**. The follow projection regression fixture omitted Twitch's required `followed_at` field, so the router correctly rejected the incomplete event before projection.
- Added a valid RFC3339 `followed_at` timestamp to the fixture; production validation remains unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Remove shadowed EventSub timestamp tests and tighten membership filter regression — December 31, 2026

- Removed a dead duplicate `TwitchRfc3339OffsetRoutingParityRegressionTests` class. Python had overwritten the first class with the second class of the same name, leaving three stale incomplete tests silently undiscovered.
- Corrected the moderator/VIP explicit-null event-type-filter test to use the generic Native Action trigger types, so it actually exercises the intended configuration validation instead of trivially failing on an unknown trigger type.
- Status: test cleanup committed; full-suite verification pending.



### Complete stream-marker Unicode fixture alignment — December 31, 2026

- Extended the stream-marker contract test correction to include the optional `user_name` field: unpaired surrogate code points are rejected when constructing `NormalizedEvent`, before trigger matching. Newline rejection remains a router-level validation.
- Status: fixture correction committed; current CI run predates this final assertion update and must be rerun.



### Stream marker invalid-Unicode regression tests — December 31, 2026

- Dell1 CI for revision `3e59f1a5ebefe8769f233af45e162f60b73e8000`: **1,906 passed, 1 failed**. The stream-marker tests attempted to construct a `NormalizedEvent` containing an unpaired UTF-16 surrogate and expected the router to reject it. The shared event contract correctly rejects such invalid Unicode earlier in `NormalizedEvent.__post_init__`, so the test was asserting at the wrong layer.
- Updated the description, URL and ID cases to assert the contract-level `ValueError` on event construction. Valid DEL-character coverage remains unchanged. No production code change.
- Status: fixture correction committed; full-suite verification pending.



### Remove false moderator-grant dependency from reward role lookup — December 31, 2026

- Follow-up review found the role lookup still had a stale guard requiring `_moderation_oauth` to exist even after the request was corrected to use the broadcaster's `moderation:read` token. This incorrectly blocked moderator-role reward checks when only the correctly authorized broadcaster grant was connected.
- Removed that unrelated precondition. Regression test now proves the moderator role lookup succeeds with the broadcaster grant and no separate moderator OAuth grant, and verifies the request's bearer token and broadcaster ID.
- The separate moderator OAuth grant remains used for moderator-scoped EventSub/action operations; it is no longer treated as authorization for Helix Get Moderators.
- Status: IMPLEMENTED — pending Dell1 CI verification.



### Shoutout timestamp regression fixture — December 31, 2026

- Dell1 CI for revision `b4ce8bb3b49ad110bf9a112f760a27867eb1f3c5`: **1,904 passed, 1 failed**. The failing RFC3339-offset test used the EventSub wire name as the Native Action trigger type and omitted the broadcaster/channel and moderator identities required by the normalized shoutout contract.
- Corrected the fixture to use the generic `channel.shoutout` trigger and a complete create-event envelope while retaining the timezone-offset timestamp assertion. No production validation was relaxed.
- Status: fixture correction committed; full-suite verification pending.



### Reward redemption timestamp regression fixture — December 31, 2026

- Dell1 CI for revision `09ff103336daff0d0f22aa0d663dda1bd978502e`: **1,903 passed, 1 failed**. The failing RFC3339-offset test used an incomplete synthetic reward redemption event (missing broadcaster/account/user identity, redemption ID, user fields, status and user input) despite the matcher correctly requiring the full normalized EventSub contract.
- Updated the fixture to preserve the timezone-offset assertion while supplying a complete normalized redemption envelope. No production validation was weakened.
- Status: fixture correction committed; current branch includes subsequent moderator-role OAuth fix and tests. Full-suite verification pending.



### Reward moderator-role lookup OAuth contract — December 31, 2026

- Audited the Helix role lookup against Twitch's current API reference. `GET /helix/moderation/moderators` requires a broadcaster-owned user token whose user ID matches `broadcaster_id`, with `moderation:read` or `channel:manage:moderators`. The separate moderator EventSub grant and `moderator:read:moderators` scope do not satisfy that Helix endpoint contract.
- Fixed moderator reward-role resolution to use the broadcaster OAuth client, require the broadcaster identity, and require `moderation:read`. This scope is already an optional requested broadcaster scope. Missing scope, mismatched token identity, and API errors continue to fail closed.
- Added regression assertions proving the Helix request uses the broadcaster token, not the separate moderator token.
- Official Twitch reference: `https://dev.twitch.tv/docs/api/reference/moderation/#get-moderators`; scope reference: `https://dev.twitch.tv/docs/authentication/scopes/`.
- Status: IMPLEMENTED — pending Dell1 CI verification.



### Chat moderation timestamp regression fixture — December 31, 2026

- Dell1 CI for revision `ef1de2fdc7347c425aa31eb34cfab913f9b4f815`: **1,902 passed, 1 failed**. The failing RFC3339-offset test constructed a `channel.chat.user_message_hold` trigger instead of the implemented generic `channel.chat.message_moderation` trigger, and omitted the required broadcaster/user identity envelope and message fields.
- Corrected the test to retain its timestamp-offset assertion while using a valid Native Action trigger and normalized Twitch chat-moderation envelope. No production behavior was relaxed.
- Status: fixture correction committed; full-suite verification pending.


### Moderator/VIP membership actor identity — December 31, 2026

- Dell1 full-suite run `bd204661884590e713f7cb5b20477241` reached **1,899 passed, 1 failed** in `TwitchModeratorVipEnvelopeIdentityTests.test_moderator_and_vip_membership_events_reject_unexpected_actor`.
- Root cause: Twitch's `channel.moderator.add/remove` and `channel.vip.add/remove` payloads identify the affected account as `user_id`; they do not contain a separate actor identity. The normalizer incorrectly copied the affected user's ID into `actor_id`, conflating subject and actor.
- Corrected normalization to leave `actor_id` unset. Both trigger matching and action-context projection now fail closed unless broadcaster, authenticated account and channel agree, the affected user ID is valid, and no unsupported actor is present. Regression fixtures use generic Native Action trigger types (`channel.moderator` / `channel.vip`).
- Twitch reference: `https://dev.twitch.tv/docs/eventsub/reference/channel-moderation` (Channel Moderator Add/Remove and VIP Add/Remove payload schemas).
- Status: IMPLEMENTED — pending Dell1 CI verification.



### Cheer identity fixture delivery isolation — December 30, 2026

- Dell1 full-suite run `f7751da6caabea601e29c0d856f41c16` on revision `5fb6e75ab058bc2bb25f385d298c5da88afc3a78` reached **1,841 passed, 1 failed** at `TwitchCheerIdentityParityTests.test_accepts_anonymous_and_identified_cheers_with_exact_identity_shape`.
- The anonymous and identified cheer fixtures shared a delivery ID while using the same router. The router correctly deduplicates a repeated delivery; gave the independent cases distinct IDs. Production identity handling unchanged.
- Test commit: `2da592e34a2cb41f5f8e9bc94008494dc61c7899`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Shoutout display-name deduplication fixture — December 30, 2026

- Dell1 full-suite run `9732134999ad06d1615ce881a7a96ea9` on revision `d36bda06e9669b2a6942346e9e5ecd68a27fb8c0` reached **1,839 passed, 1 failed** at `TwitchShoutoutDisplayNameFilterTests.test_create_and_receive_display_names_match_case_insensitively`.
- Both independent event directions reused the same EventSub delivery ID on one router. Corrected the helper to generate distinct create/receive delivery IDs so the second case is not correctly deduplicated as a replay.
- Test commit: `f5d220466a59feb09edcc1b58be43eb8cf515fd5`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Shoutout display-name fixture envelope — December 30, 2026

- Dell1 full-suite run `1937683797919863efbb20e2903cdc59` on revision `619e5535fa4c321e200a12db51281196c557c9fc` reached **1,839 passed, 1 failed** at `TwitchShoutoutDisplayNameFilterTests.test_create_and_receive_display_names_match_case_insensitively`.
- Its helper created both shoutout directions without the required `started_at`; create also omitted moderator identity and receive/create actor identity. Completed the fixtures with direction-correct actor, participant and timestamp fields. Production validation unchanged.
- Test commit: `35cbc6278fa31979589e507556f22d6aa2eb9977`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Received shoutout source-login fixture identity — December 30, 2026

- Dell1 full-suite run `a1894a0dcc84f70c8bac279e37dcc629` on revision `cb2a4a940767628ee3bd1391963bbf9c41927174` reached **1,428 passed, 1 failed** at `NativeShoutoutTriggerTests.test_shoutout_source_login_filter_and_malformed_identity_filters`.
- Its synthetic receive event supplied `from_broadcaster_user_id=789` but left normalized `actor_id` null. Corrected the fixture to bind actor ID to the source broadcaster; production receive validation remains strict.
- Test commit: `1da130b66032276adb0dac0ef8c3f77de058671e`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Received shoutout actor identity — December 30, 2026

- Cross-checked `normalize_shoutout_notification` against the native action router. The normalizer correctly sets `actor_id` to `from_broadcaster_user_id` for `channel.shoutout.receive`, but a later router validation incorrectly rejected every non-null actor on receive events. That would have dropped every real received-shoutout notification after normalization.
- Corrected the router to require `actor_id == from_broadcaster_user_id`; create events continue to require `actor_id == moderator_user_id`. Updated action-variable and payload-parity fixtures and added an explicit mismatched-actor rejection assertion.
- Production commit: `63a6a0654eaddb0b200572ee5e7d01035ce8f256`; fixture commit: `d524b69e846997cfcac8f14acaad8dbce737a449`; mismatch regression commit: `3006670ef45f34d8bd2603b49da7953231640a6c`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Shoutout cooldown chronology fixture timezone — December 30, 2026

- Full-suite job `2a0dcfdc95be26b6931d318c461ea43b` on revision `e70a0efeb7d9d1d3df74b47982120051cdf9fae7` reached **1,835 passed, 1 failed** at `TwitchShoutoutTimestampParityTests.test_requires_start_timestamp_and_validates_cooldown_chronology`.
- Root cause: the test's start time was `2026-12-27T00:00:00+02:00` (22:00Z on the prior date), while the supposedly earlier cooldown fixture was `2026-12-26T23:59:59Z` (almost two hours later). Production correctly accepted it.
- Changed both early-cooldown cases to `2026-12-26T21:59:59Z`, which is one second before the start instant. Invalid-format cases and production chronology validation are unchanged.
- Test commit: `f7959738e26bb445defb62011556e7d0da8eb392`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite execution.


### Shoutout moderator display-name fixture identity — December 30, 2026

- Full-suite job `f36c2bfb71bf7be7691a94bf5f34267e` on revision `dbbb8969869603b9c97a4b918f96163978ca67b5` stopped after **1,831 passed, 1 failed** at `TwitchModeratorDisplayNameParityTests.test_shoutout_can_filter_moderator_display_name`.
- Root cause: the create-event test fixture set normalized `actor_id` to the moderator ID. Shoutout create is broadcaster-scoped and its normalized actor must be null; the moderator identity is carried separately in the EventSub payload. The production matcher correctly rejected the inconsistent envelope.
- Corrected only the fixture to use `actor_id=None`; moderator ID/login/display-name remain in the payload and the case-insensitive moderator-name filter remains under test.
- Test commit: `e1f103192fd698d05df37e42247ea45d51bfe7ba`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.


### Shoutout create actor identity fixture — December 30, 2026

- Dell1 full-suite run `f36c2bfb71bf7be7691a94bf5f34267e` on revision `dbbb8969869603b9c97a4b918f96163978ca67b5` reached **1,831 passed, 1 failed** at `TwitchModeratorDisplayNameParityTests.test_shoutout_can_filter_moderator_display_name`.
- The create fixture supplied a moderator in the EventSub payload but left normalized `actor_id` null. The canonical event identity must bind the actor to `moderator_user_id`; corrected the fixture to actor ID `300`. Production identity validation remains unchanged.
- Test commit: `fe26bf03e82065aef6230ab7f1c4b4e4e6e39404`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.


### Shoutout cooldown timestamp validation — December 30, 2026

- Dell1 full-suite run `6f572be1d82ce31550f2d01eff0e4d6d` on revision `27da39d933305624f6930dba1b72a7d80b906338` reached **1,835 passed, 1 failed** at `TwitchShoutoutTimestampParityTests.test_requires_start_timestamp_and_validates_cooldown_chronology`.
- Root cause: `channel.shoutout.create` matching validated `started_at` but accepted malformed or chronologically earlier `cooldown_ends_at` / `target_cooldown_ends_at` values. Added RFC3339 validation and ordering checks for both optional cooldown timestamps (null remains accepted); expanded independent-delivery regression cases for both fields.
- Twitch EventSub's official Channel reference defines these cooldown timestamps for Shoutout Create: https://dev.twitch.tv/docs/eventsub/reference/channel.
- Production commit: `c6c63f6e5864d393660db9384dae3ef6fac2bc55`; regression commit: `c0c676785038482f93d9f12880accdaba7aff0cd`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.


### Follow timestamp parity test isolation — December 30, 2026

- Dell1 full-suite run `0e41fde848788a44d5aa8022b53bc3e9` at revision `2e958295f9e76436b808dfd4f06861ab847540ed` reached **1,832 passed, 1 failed** at `TwitchFollowTimestampParityTests.test_accepts_rfc3339_offset_and_utc_follow_timestamps`.
- Both timestamp variants reused one delivery ID against the same router. The router correctly deduplicates a previously admitted delivery, so the second independent fixture was suppressed. Gave each timestamp case a fresh router; timestamp parsing and production deduplication remain unchanged.
- Test commit: `fcdaa0a54b901679507cfb2c2d3a9ab8e6ef2ae7`.
- Status: IMPLEMENTED — NOT VERIFIED pending CI.

### Twitch raid display-name matcher test delivery isolation — December 30, 2026

- Full-suite job `1518c12b8dfd22d0c5a5527430a57fff` on revision `20df2d56a089db819f03ac24d31d114de54c55a3` failed at `TwitchRaidChannelDisplayNameFilterTests.test_source_and_target_display_names_match_case_insensitively` after **1,829 passed**.
- Root cause was test-level delivery deduplication, not the raid matcher: all independent positive cases reused the same `delivery_id` while the router intentionally suppresses duplicate EventSub deliveries. Negative cases also reused one ID, so later assertions could pass by deduplication rather than exercising their filter.
- Assigned unique delivery IDs to every independent positive and negative case. Production matcher and deduplication behavior remain unchanged.
- Test commit: `b668f2997fd05d537f34c35db7f4d19ab2b5f463`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite execution.

### Twitch goal threshold fixture completeness — December 30, 2026

- Full Localcast CI job `8b42eed5dfc1ed524b598ca74350b77d` on revision `56aa783c3459f1823470fb7d9b754ca4d31d3535` reached **1,824 passed, 1 failed** at `TwitchGoalMaximumThresholdTests.test_amount_range_is_inclusive_and_rejects_outside`.
- The synthetic `channel.goal.progress` event included broadcaster and amount fields but omitted required Twitch goal lifecycle fields `id`, `description`, and `started_at`. The production matcher correctly rejected the incomplete envelope before amount thresholds.
- Completed the test event with those required fields. Threshold values and assertions remain unchanged; production validation was not relaxed.
- Test fixture commit: `2a8f43d6202492cfdcc5eb1cfe2ce26573e650b3`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.

### Poll choice vote-range test envelope — December 30, 2026

- Full-suite job `dac212232514320c943f39a4521ecdfe` on revision `252260e003c2c1d7bce2677b1df920e72710ccaa` reached **1,820 passed, 1 failed** at `TwitchPollMaximumVoteFilterTests.test_choice_vote_range_and_invalid_configuration`.
- The synthetic progress event omitted required poll fields and each choice's `channel_points_votes` and `bits_votes`; it also used a non-null normalized actor. The production matcher correctly rejected the malformed EventSub envelope before evaluating choice thresholds.
- Replaced the hand-built event with the existing complete `poll_event` helper, preserving the intended eight-vote choice boundary and invalid-filter cases. Production code unchanged.
- Test commit: `6d3336caa00c9a5e1becd543ca7ab8c5a846bcce`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite execution.

### Shoutout viewer-range actor identity fixture — December 30, 2026

- Full-suite job `6e3aa51d6259f9ab13bc0ee8e4097636` on revision `6570822140df0f72bb23f61a11af218b7647c0bc` reached **1,815 passed, 1 failed** at `NativeShoutoutViewerRangeTests.test_shoutout_viewer_range_includes_boundaries_and_rejects_outside`.
- The shoutout payload contained the required broadcaster, moderator and target fields, but its normalized `event.actor_id` was `123` while `moderator_user_id` was `789`. The production matcher correctly requires the normalized actor to match the moderator identity.
- Aligned both positive/negative viewer-range test events to `actor_id="789"`. Production identity validation and range logic are unchanged.
- Test commit: `6bb7d2b59f0fc569e03f52ecc806a6b89925ecf7`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Shoutout create regression fixture completeness — December 30, 2026

- Dell1 full-suite run `6e3aa51d6259f9ab13bc0ee8e4097636` on revision `6570822140df0f72bb23f61a11af218b7647c0bc` reached **1,815 passed, 1 failed** at `NativeShoutoutViewerRangeTests.test_shoutout_viewer_range_includes_boundaries_and_rejects_outside`.
- The synthetic `channel.shoutout.create` payload omitted Twitch-required broadcaster, moderator, target-channel identity fields and `started_at`. The router correctly rejects incomplete EventSub envelopes. Completed both positive and negative test fixtures with a valid create payload; production validation remains unchanged.
- Test commit: `6db444200f2428fb27972cd81a3db244df73cee3`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.

### Native Actions prompt cancellation during dashboard navigation — December 30, 2026

- Traced the operator-dismissal path from the browser dialog to the waiting action worker. The normal response/cancel calls use the shared API helper, which attaches the dashboard bearer token. The `pagehide` fallback used `navigator.sendBeacon`, which cannot attach the required Authorization header; in token-authenticated dashboard mode its cancellation request could be rejected while the browser navigated away.
- Replaced the unauthenticated beacon with a small `fetch(..., {keepalive: true})` request carrying the same bearer token and JSON content type. This preserves best-effort delivery after page teardown without changing prompt ownership, broker validation, or timeout semantics.
- Frontend commit: `f31ba9cbd135da9d97212faadb9c40eb2cf31bd1`.
- Status: IMPLEMENTED — NOT VERIFIED. Python broker/API tests exist, but no real browser navigation test is available in this repository harness; full pytest verification is queued separately.

### Provider-neutral custom event action routing — December 30, 2026

- Full-suite job `dce6d88937ecab72da15bd5e3493edc6` on revision `4984053ef65ed01387d2976dd42d2b658fa1cd17` failed after **1,813 passed, 1 failed** at `CanonicalEventMetadataContextTests.test_non_twitch_event_also_gets_provider_neutral_metadata`.
- Re-inspection of the production matcher and fixture shows the actual contract mismatch: custom action matching compares `config.event_name` against `event.data.event_name`; the fixture supplied `data.name`. The trigger was correctly rejected.
- Corrected the test event payload to use `event_name`. Production routing and validation are unchanged.
- Previous test correction commit: `2bc7c27ebe1ee0975e8404622943f52b93068cc6`.
- Current test correction commit: `fbd656eb4ded9bfdf04ead290acb72f1743afef3`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.
### AutoMod malformed-status context test envelope — December 30, 2026

- Dell1 full-suite run `871a3c3d9b02b9f5abbdc582757fd9a4` reached **1,806 passed, 1 failed** at `NativeAutoModActionContextValidationTests.test_malformed_automod_status_is_omitted_from_action_context`.
- The test intended to verify that an invalid optional decision status is omitted from the action context, but its event omitted required broadcaster, moderator, viewer, message, and identity fields. The production matcher correctly rejected that incomplete envelope before context projection. Completed the fixture with a valid event envelope while retaining the malformed status values under test; production validation remains unchanged.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.

### Goal lifecycle fixture broadcaster-account binding — December 30, 2026

- Dell1 full-suite run `a7122a3162df4afd04081465a1e8391f` on revision `330a00d3fa8aa3d186818265a540ab2efe06d427` reached **1,758 passed, 1 failed** at `TwitchPollPredictionGoalPayloadScopeRegressionTests.test_goal_accepts_valid_progress`.
- Root cause: this legacy goal/poll/prediction helper populated the broadcaster payload ID and channel ID but omitted the normalized `account_id`. The production goal matcher correctly requires the authenticated account, channel, and payload broadcaster identities to agree. Added the account binding to the shared fixture; production validation remains unchanged.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.

### Unban-request resolution timestamp fixture follow-up — December 30, 2026

- Full-suite CI at `6c62598c9596cd43eefbbbff260e8481e766f899` stopped after 1,710 passed with the positive ISO timestamp test failing on its resolution-event case.
- The case changed the event type to `resolve` while retaining the creation fixture's `pending` status and omitting resolution moderator identity and resolution text. Updated the positive resolution fixture to use a coherent approved resolution with moderator identity and resolution text, preserving timezone-offset timestamp assertions. Production matching remains unchanged.
- Exact run result: `1 failed, 1710 passed`. Full-suite rerun pending; focused command: `pytest -q tests/test_action_trigger_router.py -k TwitchUnbanRequestPayloadValidationRegressionTests`.

### Ban EventSub actor identity fixture correction — December 30, 2026

- Full-suite CI at `6df83895c17f01e91e4964d46c71559d7fffeee5` stopped after 1,685 passed with `TwitchBanUnbanPayloadValidationRegressionTests.test_ban_accepts_rfc3339_timezone_offset_timestamps` failing.
- Root cause: the shared ban/unban fixture populated `data.user_id` but set normalized `event.actor_id=None`. The production matcher correctly requires the normalized actor to equal the banned target ID, so the positive timestamp test never reached timestamp validation. Updated the fixture helper to derive actor_id from its target user ID; production validation is unchanged.
- The focused reproduction is `pytest -q tests/test_action_trigger_router.py -k TwitchBanUnbanPayloadValidationRegressionTests`. Full-suite verification is pending.

### Ad-break broadcaster account fixture correction — December 30, 2026

- Full-suite CI at `b79a8f7f2a6dbdd2825efda89da72dcbfef573c6` reached 1,681 passed before the positive ad-break payload test failed. The native handler correctly requires the event's authenticated `account_id` to match `broadcaster_user_id`; the test fixture omitted that account binding. Added `account_id="100"` to the ad-break fixture.
- New full-suite run `cd72d2c475fa7e779327d5d3784cd6cc` has been queued against `develop`. The prior run also verified the reward prompt fixture correction (1,677 tests passed before reaching the next defect).
- All these changes are confined to `develop`; no changes to `main`. V2.0 is not marked verified until the full suite and live native workflows pass.

### Reward redemption payload fixture correction — December 30, 2026

- Full-suite CI at `144b7325aef144a09a3418fdef1fd9d016452d12` reached 1,677 passed before a positive Twitch reward-redemption fixture failed. The production validator correctly requires the nested reward's documented `prompt` field; the shared test fixture had omitted it. Added the prompt to all four shared reward fixtures without relaxing validation.
- New full-suite job `f6d4cca9c3cbdb36a0c4759e163561b9` has been queued against `develop` after this correction. Continue to treat V2.0 as IMPLEMENTED — NOT VERIFIED until the complete suite passes and live integrations are exercised.

### Prediction winner regression fixture correction — December 30, 2026

- Full suite reached 1,659 passed before a prediction-winner positive test failed because it replaced the helper's two valid outcomes with a one-outcome list. Corrected both the positive winner-match and negative missing-winner fixtures to retain two valid outcomes, ensuring each test exercises the winner invariant rather than the independent outcome-count guard.
- New full-suite run `1a9786ae43780541384401edb99f5af6` is queued on `develop`. No production validation has been relaxed.

### Prediction outcome count fixture correction — December 30, 2026

- After the poll fixture was repaired, the full suite reached 1,632 passed and found the analogous prediction positive fixture contained only one outcome. Twitch predictions require at least two outcomes; corrected the test to use two valid outcome records and retain all documented fields.
- The next full-suite job `834a89d1045b8db8b96b9a3518c7df1e` is running against `develop`. These successive failures are exposing stale test fixtures as strict EventSub validation is exercised; they do not justify weakening the production schema checks.

### Poll vote-count invariant correction — December 30, 2026

- The next full-suite pass again reached 1,626 tests, then showed the new valid poll fixture had a total-votes mismatch: one choice had one vote while the envelope retained `total_votes=0`. Corrected the fixture so the sum of choice votes equals the poll total. This invariant is enforced by the production validator.
- Current full-suite run `50dbba7c99ecb7a03b71a892428e25a1` is running on `develop` at the latest test revision. Full-suite status remains pending.

### Poll EventSub schema fixture correction — December 30, 2026

- The next full-suite run reached 1,626 passed and exposed one remaining invalid positive poll fixture. Twitch requires 2–5 choices, each with `id`, `title`, `votes`, `channel_points_votes`, and `bits_votes`; the old test supplied only one choice and omitted the two vote counters. Replaced it with a complete broadcaster-scoped progress event containing two valid choices.
- The same run series has also corrected incomplete Hype Train contributor identity fixtures across the earlier native regression tests; production validation remains aligned to the official Twitch payload contract.
- Latest full-suite run `1f43869230b76cf4c818f7e3fee6997f` is running against `develop`. No claim of full-suite success or live Twitch verification is made.

### Continued EventSub fixture contract cleanup — December 30, 2026

- Further full-suite failures exposed older native regression fixtures that were incomplete rather than production defects: Hype Train contributor records omitted Twitch-required `user_login` / `user_name`, and a positive poll-choice test omitted broadcaster/account identity and the required per-choice vote counters. Updated those fixtures without weakening runtime validation.
- Hype Train identity validation now covers every discovered test fixture in `tests/test_action_trigger_router.py`; the poll positive case now uses the shared complete EventSub fixture builder.
- The prior CI run `f207bf19acb4ca9905eca062e308a320` reached 1,626 passed before the invalid poll fixture. New full-suite run `9323b039a6b43b3583f60e1ac9f5db84` is running against `develop`.
- These are code-side test/contract corrections only. Live EventSub connection and actual bot-account message delivery remain unverified.

### Hype Train contributor identity schema follow-up — December 30, 2026

- Expanded the Twitch EventSub contract check to every native Hype Train test fixture. `top_contributions` entries require the documented Twitch surrogate/user account ID, login, display name, valid contribution type, and nonnegative bounded total. Corrected old regression fixtures that omitted login/display-name fields; these were not valid Twitch EventSub payloads.
- The prior full-suite run reached 1,329 passed before exposing an old valid-contribution fixture that omitted the required Twitch login/display name. That fixture and related malformed-record fixtures have now been corrected; the next full run is `e617b2315a2fa919c1ac51b1b6af6aac` against `develop`.
- Twitch reference: https://dev.twitch.tv/docs/eventsub/reference/hype-train. Anonymous Hype Train contributions are represented by Twitch-owned surrogate accounts, not null contributor identity.
- The Hype Train identity validator change and associated regression tests are committed to `develop`; overall V2.0 remains IMPLEMENTED — NOT VERIFIED pending a clean suite and live workflow verification.

### Hype Train EventSub payload validation — December 30, 2026

- Checked the Hype Train EventSub reference against the native router. Twitch's documented anonymous-contributor representation is a Twitch surrogate account with a real `user_id`, `user_login`, and `user_name`; the payload does not represent anonymous contributions with null identity fields. The validator now requires all three identity fields and validates their formats. Added positive coverage for a surrogate anonymous account and negative coverage for null identity. Reference: https://dev.twitch.tv/docs/eventsub/reference/hype-train.
- Corrected the oversized-contribution-list regression fixture so it stays within the normalized-event raw-data size limit and exercises the intended 1,000-item guard rather than failing during event construction.
- Corrected the stream lifecycle success fixtures to bind `account_id` to the broadcaster, and the redemption-cost boundary fixtures to use Twitch-valid reward IDs. These were test-data defects; production validation remains strict.
- Full-suite CI has repeatedly progressed past 1,600 tests and exposed additional protocol-fixture mismatches. Latest full-suite job is queued/running on `develop` at commit `5849de2b8e4ba6278d829ef4b981f729339478c1`; results are pending.
- V2.0 remains IMPLEMENTED — NOT VERIFIED. No live Twitch EventSub connection, OAuth token scope grant, Ollama request, or bot-account send has been exercised by this CI.

### Native moderation routing regression pass — December 30, 2026

- Continued full-suite pytest -q -x runs on Dell1 against develop. Each run is isolated and stops at the first failing test; this CI does not exercise a live Twitch account or production runtime.
- Corrected stale native Action regression fixtures to match the current Twitch EventSub contract: broadcaster/channel identity binding, requester-versus-moderator actor identity for unban-request resolution, and canonical Action trigger types for chat deletion/clear and warning events.
- Matched AutoMod fixtures to Twitch's documented payload: both hold and update events carry the original message's held_at timestamp. The shared test event builder now supplies it for update events too. Official reference: https://dev.twitch.tv/docs/eventsub/reference/automod.
- Corrected received-shoutout context to distinguish the source broadcaster from the target broadcaster, and aligned the receive-event regression fixture with the documented source identity and viewer count. Tightened invalid raid and moderation scope assertions to reject malformed or cross-channel events.
- Successive runs have advanced through 1,559 passing tests before the next fixture-only failure. The newest run is queued/running against develop; the complete suite is not yet green.
- Status: code-side fixes and focused regression assertions are committed to develop; overall V2.0 remains IMPLEMENTED — NOT VERIFIED pending a clean full suite and live Twitch EventSub / bot-send verification.

### Subscription action-router regression blocker — December 30, 2026

- Fixed a production defect in `NativeActionTriggerRouter._matches`: subscription subtype classification was initialized after the first gift-event branch read it, causing `UnboundLocalError` on dedicated gift subscription matching.
- Moved subtype resolution ahead of gift classification and removed the later duplicate initialization.
- This was the first failure in the previous full CI run (1,226 passed before failure); a fresh full run is required to establish whether the fix clears the blocker.

### Twitch EventSub capability inventory correction — December 30, 2026

- Removed the Stream Markers family from EventSub subscription attempts and health/revocation accounting. Twitch exposes stream markers through Helix marker APIs, not as a current EventSub subscription type; repeatedly attempting to subscribe it can never become available.
- Retained marker data normalization helpers for compatibility with any already-normalized internal events, but no longer ask Twitch EventSub to create an unsupported subscription.
- Verification: current-head CI run `f2f9092078404bfadd1d30e334cd2d25` on `f93fdb759dc4cac7fcd7118b769cc2378e89306e` failed at `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_dedicated_gift_subscription_and_gift_bomb_route_distinct_events` after 1,226 passed. Failure is an unrelated `UnboundLocalError` (`subscription_event_type` referenced before assignment). This change still requires a fresh run; live Twitch verification remains pending.

### Events & reactions automatic saving — December 30, 2026

- Removed the manual Save event listening & reactions button. Listen/React checkboxes, per-event cooldown changes and per-event reaction guidance now debounce and persist automatically through the existing guarded bulk-settings API.
- Autosave waits 650 ms after the last edit, reports saving/saved/error state inline, preserves drafts on failed or conflicting writes, and queues newer edits made while a save is in flight. It keeps the existing expected-value concurrency check and exact server acknowledgement validation.
- Status: IMPLEMENTED — NOT VERIFIED. Added UI regression coverage. Full pytest collection on revision `66c22aa4ef9aa22a7d1991c320b96dea6582bc91` failed before tests ran because the existing `action_trigger_router.py:4032-4033` has an `IndentationError` (`expected an indented block after 'if' statement`). This is outside the autosave changes and blocks all pytest collection; browser interaction against a deployed dashboard also remains pending.

### Twitch application credential editor visibility — December 30, 2026

- The application credential editor now starts hidden before authenticated status loads. After the credential-status API confirms the source, it remains hidden when a complete credential pair is supplied through the container environment (`.env`/Compose); it is revealed when credentials are absent or dashboard-managed.
- Added regression coverage for environment-source reporting, secret-free status, initial hidden markup and source-based visibility logic. Updated the app.js cache key.
- Status: IMPLEMENTED — NOT VERIFIED. Requires test execution and browser confirmation with both environment variables configured in the deployed container.

### P0 Separate scheduled and started Twitch ad events — December 30, 2026

- Added distinct `AdBreakUpcoming` and `AdBreakStarting` controls. `AdBreakUpcoming` is a LocalCast-generated runtime event sourced from Twitch's broadcaster ad schedule; it is not incorrectly represented as a native EventSub delivery.
- The scheduler polls every 15 seconds and dispatches `AdBreakUpcoming` when `next_ad_at` is within 300 seconds. It uses its own Listen/React permissions, cooldown/guidance and per-scheduled-time deduplication.
- `AdBreakStarting` remains the real Twitch EventSub event. Native Action triggers and start-time reactions continue to run only when Twitch reports the break actually started.
- Existing saved configurations that had `AdBreakStarting` enabled are migrated to enable the new upcoming event; an existing React opt-in is carried over to the new warning event. New installs keep React off by default.
- Added focused runtime tests for the five-minute boundary, deduplication and independent Listen/React permissions; existing native-start Action routing regression remains.
- Status: IMPLEMENTED — NOT VERIFIED. Latest full-suite run `ee6a7838c52db4b0f343e6d42ff01e3c` on revision `95ac2cd60392f325386ea5bce0a55bb29458ae88` reached 1,263 passed, then stopped at the unrelated `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_routed_action_context_excludes_sensitive_metadata_recursively` (`dict` has no `snapshot`). The restricted runner accepts no focused-test path, so the new runtime tests were not reached in this `-x` run. Browser UI verification, broadcaster authorization and live Twitch delivery remain pending.

### P0 Native EventSub identity and gift-batch routing hardening — December 30, 2026

- Fixed gift-batch gifter filters to use Twitch's native `user_id/user_login/user_name` tuple when the normalized payload does not contain a separate gifter tuple. Added ID, login and display-name match/mismatch regressions.
- Enforced normalized actor/account parity at the Native Action boundary for ad-break requesters, affected users in ban/unban events, reward redeemers, and unban-request subjects/moderators. Corrected unban-request resolution normalization to attribute the event to `moderator_user_id` (the prior `.update` suffix check never matched Twitch's `.resolve` event).
- Corrected multiple regression fixtures to use complete Twitch payload envelopes and isolated independent filter assertions from per-router delivery deduplication. Added regression coverage for mismatched actor and broadcaster-account identities.
- Verification: the latest Dell1 full-suite run is running as job `a50d9e894a542d3ba5780ce76c856344` against revision `d1edf37e0957a796f7e68dd16c34fefcf47b27c2`. Earlier revisions stopped on successive defects/fixture issues; no full-suite pass is claimed yet.
- These are code-side changes only. Live EventSub delivery, Ollama processing and bot-account message delivery remain unverified in this run.

# Native Twitch integration cleanup — December 30, 2026

- Removed the retired external protocol/policy modules, the old desktop compatibility entrypoint, and the obsolete command catalog, command-event adapter, command observer and subscription planner. Native Twitch chat-command and reward-redemption dispatch remain.
- Removed the external `GetCommands` / `Command.Triggered` observer path from the runtime and deleted its provider-specific profile resolution and tests.
- Removed external event-source policies and helpers from `headless_event_policy.py`, including remote-instance, raw-action and WebSocket-client/server event families. Native Twitch raid context now uses normalized EventSub `from_broadcaster` / `to_broadcaster` fields; obsolete provider-specific raid assumptions were removed.
- Removed the old external WebSocket URL/password import from `migrate-desktop.sh`; updated Docker build inputs to omit retired modules and include the provider-neutral prompt classifier module.
- Removed old dashboard route aliases and branded export identifiers. The native Events editor retains only its native Twitch inventory and bounded saved-setting alias migration.
- Added an early regression guard that checks runtime, browser assets, deployment files, environment templates and test imports for retired integration references.
- This is code-side cleanup, not a claim of live Twitch verification. The latest Dell1 full-suite run at `3061b23` reached 1,266 passing tests before stopping at `test_subscription_gift_filter_requires_boolean_and_preserves_delivery_claim` (native subscription trigger routing returned no match). The early no-external-integration guard and native stream-event regressions passed; the full suite is not green yet.

### Native Twitch EventSub inventory and per-event controls — December 30, 2026

- The Events & reactions editor exposes the explicit native Twitch EventSub event inventory; it does not depend on a third-party event catalogue or external event-provider connection.
- Every native event has independent Listen and React controls. React remains off by default and is disabled until Listen is enabled; reaction guidance and cooldown controls remain event-specific.
- New installs enable the required native chat and stream lifecycle events by default. Existing saved event selections are normalized against supported native event names, and known legacy aliases are migrated without restoring any external transport.
- Regression coverage verifies the complete native event inventory, independent controls, saved-setting migration and cache-busted assets.
- Verification history: the earlier focused editor regressions passed, but the full suite was not green at that historical revision. Current-head CI is tracked separately below; no live Twitch subscription is claimed here.

### P0 Invalid redemption input test now asserts the event is rejected at the validation boundary — December 30, 2026

- Full-suite run on `a777f5b8ea2924053950322ba241dc0da590c2e8`: **1,328 passed, 1 failed**. The invalid-input test expected an action execution and then inspected the absence of three optional metadata aliases. However, the production redemption validator correctly rejects a non-string `user_input` before action routing, so indexing the empty route result raised `IndexError`.
- Updated the regression to assert that the malformed redemption event produces no routed action. The existing valid-input cases continue to verify that the metadata aliases are populated for valid string input.
- Status: IMPLEMENTED — NOT VERIFIED. The next full run is against the updated assertion.

### P0 Restore the shared Native Action trigger matcher test helper — December 30, 2026

- Full-suite run on `1074bdb5384ac3cae581b242851b2f6028d6f94a`: **1,309 passed, 1 failed**. The first failure was a `NameError` in the malformed prediction top-predictor regression: the test module contained many calls to `matches_trigger(trigger, event)` but no helper definition. This was a test harness defect, not a production prediction-routing failure.
- Restored a single module-level helper delegating to `NativeActionTriggerRouter()._matches(trigger, event)`, the actual production matcher. This also repairs the remaining matcher contract tests that use the shared helper.
- Status: IMPLEMENTED — NOT VERIFIED. The current CI job was already running against the preceding revision; the new helper requires a subsequent run.

### P0 Hype Train counter and contribution regressions isolate malformed fields on complete event envelopes — December 30, 2026

- Extended the Hype Train fixture audit beyond the first positive contribution failure. The level/total validation, begin-event positive path, malformed contribution records, valid contribution identity and unhashable-type tests all previously omitted required train metadata. Those tests could reject on missing broadcaster/train state before reaching the field under test.
- Rebuilt progress fixtures with broadcaster ID, train ID, level, total, progress, goal, start timestamp and contributions. The begin positive path now supplies the required level/total/goal/start fields; renamed it to reflect the actual Twitch schema (level and total are not optional for begin). Invalid field variants remain the only malformed values in each targeted case.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Hype Train contribution filter tests use complete progress envelopes — December 30, 2026

- Full-suite run on `4d4614f6efa27098e5c296674ecffcd0617db74e`: **1,301 passed, 1 failed**. The positive contribution-filter event contained only broadcaster ID and `top_contributions`, omitting the normalized Hype Train ID, level, total, progress, goal and `started_at`. The contribution validator was therefore never reached. The negative-type and negative-total tests also used incomplete events and could pass for the wrong reason.
- Updated all three fixtures to complete Twitch `channel.hype_train.progress` envelopes, with `actor_id=None`, valid train counters and timestamps. Each test now isolates the contribution-specific validation.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Goal-type filter tests use complete broadcaster-scoped normalized goal events — December 30, 2026

- Full-suite run on `a625e8deff09796a477669e4336e04ff24c47603`: **1,295 passed, 1 failed**. The positive goal-type test supplied only `type/current_amount/target_amount`; the Native Action goal matcher requires broadcaster scope, goal ID, description and `started_at`, and the normalized envelope has no actor ID. The invalid-value cases also used the same incomplete payload, so they could pass for the wrong reason.
- Updated both positive and negative filter fixtures to the complete normalized goal envelope with `broadcaster_user_id`, canonical goal fields, RFC3339 start time and `actor_id=None`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Goal completeness regression respects immutable NormalizedEvent payload snapshots — December 30, 2026

- Full-suite run on `fc18181d3b508a84e99f8ecc5663ccef2b30e0f7`: **1,294 passed, 1 failed**. The missing-field test called `event.data.pop(field)`, but `NormalizedEvent.data` intentionally returns a detached JSON snapshot on every read. The test mutated a copy, leaving the canonical event unchanged; the router correctly accepted it.
- Reworked the test to remove each field from a detached dictionary first, then construct a fresh `NormalizedEvent` with that incomplete payload. This now exercises the intended required-field rejection without weakening the immutable event contract.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Goal completeness regressions invoke the actual router matcher — December 30, 2026

- Full-suite run on `5710ea75b1454b59c7b2a47f3f88d0edd7e484c8`: **1,293 passed, 1 failed**. The goal payload-completeness and end-timestamp tests called an undefined `matches_trigger` helper, failing before exercising their assertions.
- Replaced those calls with `NativeActionTriggerRouter()._matches(trigger, event)`, the actual matcher entry point used by production routing. No production goal validation behavior was changed.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### Canonical stream-marker EventSub mapping corrected — December 30, 2026

- Full suite on revision `0217a5a1dfd1974501a5a3ecf2f807024867069e` failed at `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_eventsub_routes_are_twitch_native_except_shared_chat_triggers`: **1 failed, 1,206 passed** (pytest stopped at first failure).
- Root cause: the canonical EventSub name had been added as a *trigger type value* inside the legacy mapping, rather than as an EventSub event-name key mapping to the normalized trigger type. This incorrectly made the raw EventSub name look like a trigger and caused the native-provider-guard audit to fail. The matcher also still accepted only the legacy normalized event name.
- Corrected both sides: `channel.stream.marker.create` now maps to `channel.stream_marker`, and the matcher accepts both canonical and legacy event names. Legacy map entries no longer contain the raw EventSub name as a trigger type.
- Commit: `d6bbc5ef60f2ecf531a093399d6fcff15c5e44d1`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Charity donation currency filter fixtures use the normalized Twitch donation envelope — December 30, 2026

- Full-suite run on `49f7fc56ae7445fe44b5b4488e2a89a19a89f8d1`: **1,292 passed, 1 failed**. The valid-currency test's direct `NormalizedEvent` omitted required normalized donation fields: donation `id`, `created_at`, and `amount.decimal_places`. The Twitch adapter requires and emits all three; the incomplete fixture did not represent a deliverable EventSub notification.
- Added those fields to both positive and malformed-currency cases, retaining the real campaign ID, donor identity, broadcaster scope, and amount currency.
- Reference: Twitch Channel Charity EventSub schema. citeturn428783search0
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### Charity donation router fixture correction — December 30, 2026

- Full Localcast run `0004f5dd16a2eabe908154f347e328a1` on runner revision `49f7fc56ae7445fe44b5b4488e2a89a19a89f8d1` reached **1,292 passed, 1 failed**. Failure: `TwitchCharityCurrencyFilterValidationTests.test_valid_currency_filter_matches_donation`.
- Inspection confirmed the charity trigger correctly requires Twitch's canonical EventSub type `channel.charity_campaign.donate`, broadcaster scope, parent `campaign_id`, donor identity and a valid charity donation amount. The two currency tests used a noncanonical event name and omitted all required envelope fields, making both tests fail closed before currency validation (including the invalid-value cases).
- Corrected only the fixtures to use the canonical event and complete valid donation envelope, preserving the currency assertions. Commit: `4413cb62ca19f55674f4189e3c411ca5436f7497`.
- Focused and full-suite verification pending. Status: IMPLEMENTED — NOT VERIFIED.

### Stream-marker routing follow-up — December 30, 2026

- The first production alias edit in `e9c95ec` did not fix the failing test: the full run still reported **1 failed, 1,289 passed** at `tests/test_action_trigger_router.py:3384`.
- Full-file inspection found a second `"channel.stream_marker"` key later in `EVENT_TRIGGER_TYPES`. Python dictionary construction let this later duplicate overwrite the earlier mapping, so the first edit was ineffective.
- Updated the effective (final) mapping as well. Commit: `a0a657ecd2014e0c4d67bc0490606cf891f52265`.
- A fresh full pytest run is underway (Localcast job `0004f5dd16a2eabe908154f347e328a1`; runner-reported revision `49f7fc56ae7445fe44b5b4488e2a89a19a89f8d1`). Await final result before promoting status.
- Status: IMPLEMENTED — NOT VERIFIED.

### P0 Native Action stream-marker matcher uses Twitch's actual EventSub type — December 30, 2026

- Full-suite run on `2d14f3b96c12c4381318e3d68001f783b132a498`: **1,289 passed, 1 failed**. Tracing the failing positive description filter through the adapter and router exposed a production mismatch: `normalize_stream_marker_notification` emits the canonical Twitch EventSub type `channel.stream_marker`, but the Native Action matcher required the invented `channel.stream.marker.create` value. Consequently every real stream-marker notification was rejected regardless of filter configuration.
- Corrected the matcher to accept the actual normalized type. Updated both positive and negative filter fixtures to use the exact normalized envelope: broadcaster ID, marker ID, description, position, timestamp and no actor identity (the EventSub marker is broadcaster-authored and normalizer sets `actor_id=None`).
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Canonical Twitch stream-marker EventSub events reach Native Actions routing — December 30, 2026

- Localcast job `f686bd56619e8fd3e4fa7936a06f75a4` tested revision `2d14f3b96c12c4381318e3d68001f783b132a498` and failed after **1,289 passed, 1 failed**. Exact failure: `TwitchStreamMarkerDescriptionFilterValidationTests.test_description_filter_matches_case_insensitively`.
- Root cause was in production event dispatch classification, not the marker payload fixture or description comparison: `EVENT_TRIGGER_TYPES["channel.stream_marker"]` accepted only the legacy normalized name `channel.stream_marker`, while Twitch's canonical EventSub event is `channel.stream.marker.create`. The trigger matcher rejected the event before it reached the marker-specific description filter.
- Updated the production mapping to accept both the legacy alias and canonical Twitch EventSub event name. Existing marker envelope validation and case-insensitive description matching remain unchanged.
- Production commit: `e9c95ecb596af146528a06ad77cad019b167f769`.
- Verification: full Localcast pytest rerun queued as job `fbaca004784d93c66f0bf83a7365e9ad`; result pending.
- Status: IMPLEMENTED — NOT VERIFIED. End-to-end EventSub delivery through action execution remains unverified.

### P0 Subscription-end subtype filter tests use the complete Twitch EventSub envelope — December 30, 2026

- Full-suite run on `872060329f69fe431b671a97c34e8494a0bb45b6`: **1,278 passed, 1 failed**. The positive subscription subtype-filter test used `channel.subscription.end` but omitted its required `ended_at` timestamp and canonical broadcaster/user login and display-name fields. The router correctly rejected the malformed EventSub payload before applying the configured subtype list.
- Updated both positive and malformed-filter fixtures with the complete subscription-end payload shape, including RFC3339 `ended_at`. The malformed filter cases remain malformed and are still expected to reject.
- Reference: Twitch Channel Subscription End EventSub payload schema.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Native Twitch chat identity filters enforce actor/payload consistency at the trigger boundary — December 30, 2026

- Full-suite run on `56c0e4af2280d0ba4ee8163725b43701129127d2`: **1,275 passed, 1 failed**. The actor-mismatch regression still admitted a Twitch chat action when the configured identity matched payload data but the normalized actor differed. Although the shared identity helper contains an actor check, the trigger now enforces this security invariant explicitly before applying user ID/login/display-name filters.
- Added a direct guard in the `chat.message` matcher: when any chatter identity filter is configured, both the payload user ID and normalized actor ID must be canonical Twitch IDs and must match exactly. The existing helper continues to validate each configured identity field.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat moderation identity fixtures use the target-user actor supplied by EventSub normalizers — December 30, 2026

- Full-suite run on `b1184d5fefd00f3f45612b5b31742ba63b983b76`: **1,273 passed, 1 failed**. The chat message deletion fixture attributed `actor_id` to an invented moderator ID even though the normalized contract intentionally attributes the affected target user; the corresponding clear-user-messages normalizer does the same. Full-chat-clear events have no target actor.
- Updated the message-delete and clear-user-messages fixtures to use `actor_id=target_user_id`, and the full-clear fixture to use `actor_id=None`. The message ID is now a valid UUID and the target identity includes its display name, matching Twitch's documented EventSub payload.
- Reference: Twitch Chat EventSub Channel Chat Message Delete payload. citeturn498573search0
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat-clear target identity regression includes required broadcaster scope — December 30, 2026

- Full-suite run on `402c4b9d2d6dc6f1f8f0304b2ba104b987c1a8d6`: **1,272 passed, 1 failed**. The positive `channel.chat.clear_user_messages` filter fixture omitted `broadcaster_user_id`, so the router correctly rejected the event before matching its target-user identity and event subtype.
- Added the canonical broadcaster ID/login/display name and target display name to the fixture. The full-clear negative case remains separate and must not match target-only filters.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Suspicious-user status updates attribute the normalized actor to the moderator — December 30, 2026

- Code review against Twitch's `channel.suspicious_user.update` EventSub schema found a production identity bug: the event includes both the affected `user_id` and the acting `moderator_user_id`, but normalization assigned `actor_id` to the affected user for both update and message events.
- Corrected actor attribution: status-update events now use `moderator_user_id`; suspicious-user message events continue to use the message author `user_id`. The existing EventSub regression explicitly asserts both paths. This keeps normalized actor identity aligned with who performed the action, not who was affected.
- Reference: Twitch Channel Moderation EventSub, Channel Suspicious User Update and Message schemas. citeturn428783search0
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Suspicious-user lifecycle tests distinguish Update from Message EventSub schemas — December 30, 2026

- Full-suite run on `1ba33616e05119e00d7eb56d468893069f1cb87d`: **1,268 passed, 1 failed**. The failing empty-collection test used `channel.suspicious_user.update` while supplying message-only fields (`shared_ban_channel_ids`, `types`) and an empty `types` array. Twitch documents those fields on `channel.suspicious_user.message`, where `types` contains at least one supported value. The update event instead carries moderator identity and a low-trust status.
- Aligned all adjacent suspicious-user regressions with the provider contract: update tests now include moderator attribution and the documented `active_monitoring`, `restricted`, and `no_treatment` statuses; message projection tests use the message subtype, canonical user/broadcaster identity, supported `types` values and structured message. The empty-list case now tests an empty shared-ban list while retaining the required non-empty user-type array.
- Reference: Twitch Channel Moderation EventSub schema for suspicious-user update/message. citeturn428783search0
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Suspicious-user identity filter regression supplies broadcaster-scoped EventSub identity — December 30, 2026

- Full-suite run on `ecdc458df62c52d25d38e1f87bc45b269ac534c1`: **1,267 passed, 1 failed**. The case-insensitive user identity test omitted `broadcaster_user_id`, which is required to bind the suspicious-user notification to its channel. The matcher correctly rejected the event before evaluating user filters.
- Added matching broadcaster ID, login and display name, plus the user's display name, preserving the intended case-insensitive login comparison and malformed-filter checks.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Delivery-retention regression commits successful queue-admission claims before LRU eviction — December 30, 2026

- Full-suite run on `fb448b54b76c6b1b737fa17798dbce2c6fa20874`: **1,264 passed, 1 failed**. After adding account scope, the LRU test reached the intended retention path but left the first two claims in-flight. Production deliberately pins in-flight claims until queue admission commits or fails, so a third delivery correctly raised capacity exhaustion instead of evicting either uncommitted claim.
- Updated the test to call `commit_claim(event, action_id)` after each successful admission, matching the runtime contract. The duplicate observation refreshes the committed first claim; the third admission can then evict the second as intended.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Delivery-retention regression supplies the provider account scope required for authoritative deduplication — December 30, 2026

- Full-suite run on `6be7ff9bb958e4826d2b3496fd9774320df98b9d`: **1,264 passed, 1 failed**. The delivery-retention test's synthetic Twitch events omitted `account_id`. The provider contract deliberately refuses to synthesize account scope from channel ID, so `NormalizedEvent.deduplication_key` returned no authoritative key and repeated observations were admitted again.
- Added the explicit Twitch account ID to the test event factory. This exercises the intended account-scoped LRU claim retention behavior without weakening production's cross-account isolation.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Unban EventSub fixture omits ban-only fields rather than sending null values — December 30, 2026

- Full-suite run on `839cbcb15db4c887cec09ec461909445b2f7deb6`: **1,263 passed, 1 failed**. The failing case was the valid unban identity-filter assertion. Its fixture included `reason: null` and `is_permanent: null`; those are not unban fields, and the router correctly rejects a present `is_permanent` value unless it is a boolean.
- Removed the ban-only fields from the unban EventSub payload. The test continues to verify matching target and moderator identity without fabricating ban metadata.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Generic subscription subtype regression supplies the required broadcaster scope — December 30, 2026

- Full-suite run on `8acf6309438874d57612f4dcee66f56a4ccfc860`: **1,255 passed, 1 failed**. The generic subscription subtype test expected the legacy explicit-`is_gift` envelope to route, but its event omitted the now-required Twitch broadcaster identity fields. Both the unknown-subtype and valid legacy cases were rejected at broadcaster-scope validation, before subtype logic.
- Updated both envelopes with matching broadcaster/channel/account identity, canonical numeric user identity, and valid login/display-name fields. The unknown subtype still must fail without claiming the delivery; the valid legacy boolean classification must then route using the same delivery ID.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat actor-mismatch test asserts absence of unverified role evidence — December 30, 2026

- Full-suite run on `c81bb458c23e10a7ecd7738ad162e12e7ee91e12`: **1,249 passed, 1 failed**. The actor-mismatch test expected a `role` key containing null, but the action-context contract omits role entirely when the payload chatter does not match the normalized event actor. This prevents spoofed moderator badges from becoming role evidence.
- Changed the assertion to verify that `role` is absent. Existing checks still ensure the payload cannot populate user identity.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Twitch membership account-fallback test uses a valid follow envelope — December 30, 2026

- Full-suite run on `12b92086d13c90a48dcd5ddb00eb1d11b3d2291b`: **1,248 passed, 1 failed**. The account-fallback regression used descriptive channel/actor IDs and an empty follow payload, which no longer satisfies the native Twitch follow contract.
- Kept the intended scenario (missing explicit `account_id`) but supplied canonical numeric broadcaster/channel and actor/user identities, login/display names and the required RFC3339 `followed_at`. The assertion now verifies fallback to channel ID `100`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Explicit-null subscription tier test invokes the router matcher directly — December 30, 2026

- Full-suite run on `17ccf149519bd928f5206f601dc84c2f8bc8cd0f`: **1,246 passed, 1 failed**. The explicit-null tier regression called an undefined `matches_trigger` helper, causing a test-side `NameError` before the assertion.
- Replaced it with the existing `NativeActionTriggerRouter()._matches(trigger, event)` API. The valid broadcaster-scoped subscription fixture and explicit-null rejection assertion remain unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Subscription null-tier regression invokes the router matcher API — December 30, 2026

- Localcast full pytest on `17ccf149519bd928f5206f601dc84c2f8bc8cd0f`: **1,246 passed, 1 failed**. The failing test called an undefined `matches_trigger` helper, raising `NameError` before exercising the null-tier rejection.
- Corrected the regression to call `NativeActionTriggerRouter._matches(trigger, event)`, the actual matcher used by production routing. This is a test harness correction; it does not change matcher behavior.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.

### P0 Gift recipient filters fail closed because Twitch EventSub does not identify individual gift recipients — December 30, 2026

- Full-suite run on `e308e1b0e274b973eb0b180b44de700cc9653b13`: **1,245 passed, 1 failed**. The test expected a Twitch `channel.subscription.gift` notification to provide a recipient identity through an arbitrary `notice_data` extension. Twitch's official EventSub schema identifies the gifter (or null for anonymous gifts), broadcaster, gift count, tier and anonymity; it does not identify each recipient.
- Kept production behavior fail-closed for recipient filters on gift-batch EventSub events. Rewrote the regression to use a valid canonical gift envelope with a spoofable `notice_data.recipient` extension and assert that the recipient filter is rejected rather than trusting undocumented data.
- Reference: Twitch EventSub Channel reference, Channel Subscription Gift payload. citeturn428783search0
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Gift lifecycle filter test binds canonical broadcaster and gifter identities — December 30, 2026

- Full-suite run on `530db1e264385467640bbaf6a10781695c7f67f5`: **1,243 passed, 1 failed**. The gift lifecycle filter test constructed four synthetic subscription subtypes with no broadcaster identity, non-numeric actor/user IDs and no gift-batch metadata for gift/community-gift events. The matcher correctly rejected them before checking `is_gift` and tier filters.
- Rebuilt each variant with matching broadcaster/channel/account identity, canonical numeric actor/user identity, valid login/display-name values and gift anonymity/count metadata where applicable. The lifecycle classification assertions remain unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Subscription subscriber/gifter filter regressions use canonical identity and required subtype fields — December 30, 2026

- Full-suite run on `eb8285f505062a5cd0f0ec2b62b1812db32fb334`: **1,241 passed, 1 failed**. The subscriber/gifter role test used descriptive non-numeric actor IDs, omitted broadcaster login/display-name and gift-batch fields, and represented a resubscription without its required months/message data. The matcher correctly rejected the malformed provider events.
- Rebuilt the gift, resubscription and explicit-gifter fixtures with canonical numeric actor/user IDs, broadcaster-scoped account identity, valid login/display-name fields, gift anonymity/count metadata, and the required resubscription months/message envelope. Updated the role filter IDs to match.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Native Action subscription trigger accepts every normalized subscription subtype — December 30, 2026

- Localcast full pytest on `50692433af7722fa2d8bd0c231810926281894eb`: **1,240 passed, 1 failed**. The failing regression exercised the explicit event-type filter for subscription subtypes; `channel.subscription.community_gift`, `channel.subscription.gift_upgrade`, and `channel.subscription.prime_upgrade` were accepted by the subtype validator but absent from the top-level event-to-trigger dispatch map. The matcher therefore rejected them before applying the configured subtype filter.
- Added all three normalized subtype aliases to the `channel.subscription` trigger dispatch mapping. Existing subtype validation and filter semantics are unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.

### P0 Subscription event-type filter tests use complete subtype-specific EventSub envelopes — December 30, 2026

- Full-suite run on `50692433af7722fa2d8bd0c231810926281894eb`: **1,240 passed, 1 failed**. The subscription event-type filter test reused the generic chat fixture, which omitted broadcaster/account identity, canonical user identity, tier, and subtype-specific fields. The matcher correctly rejected the invalid synthetic subscription before evaluating its event-type filter.
- Replaced the generic fixture with a valid broadcaster-scoped envelope for each tested subtype: subscribe/end gift classification, gift/community-gift anonymity and count, and resubscription message months/text. Upgrade variants retain canonical actor and broadcaster identity.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Native Action trigger event-context regression asserts canonical metadata rather than a pre-enrichment payload — December 30, 2026

- Localcast full pytest on `0aac42f03f5d9023293ec4020e7b883bff318366`: **1,238 passed, 1 failed**. The failing legacy assertion compared the routed `event` object to only the original two input fields. The router intentionally enriches that object with canonical actor, broadcaster, and `meta` fields before it enters the execution context; the assertion therefore rejected the current context contract.
- Replaced the stale exact-dictionary comparison with focused assertions for the original message, canonical actor/broadcaster identity, and event metadata. Production routing is unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.

### P0 Native Action trigger privacy regression reads the immutable argument stack through its public snapshot API — December 30, 2026

- Localcast full pytest on `9791c7f90f5cd078b66e166677eec34994bbf537`: **1,236 passed, 1 failed**. The failing regression attempted dictionary subscripting on `ExecutionArgumentStack`, which intentionally exposes `lookup()` and `snapshot()` rather than mutable mapping/subscript semantics. The failure occurred in the test before any privacy assertions ran.
- Updated the test to read the routed event through `arguments.snapshot()["event"]`. No production behavior changed.
- Status: IMPLEMENTED — NOT VERIFIED. Focused privacy regression and full Localcast rerun pending.

### P0 Reward router positive-path fixtures bind configured actor filters to normalized Twitch identity — December 30, 2026

- The next full Localcast run on `8c03401c55723685218c3ecda6bc1a6aa6a5b176` reached the reward page-variable projection regression and failed because its descriptive actor ID did not satisfy the Twitch numeric redeemer contract.
- Aligned that fixture's actor and expected projected user identity with its normalized `user_id`. Audited adjacent positive reward-redemption fixtures and corrected two more actor mismatches: reward status/filter and exact redemption-ID cases now bind actor to the redeemer, and the status-update trigger's explicit actor filter matches its event actor. No production code changed.
- Status: IMPLEMENTED — NOT VERIFIED. Focused reward-redemption router tests and full Localcast rerun pending.

### P0 Redemption page-variable test fixture includes required RFC3339 redeemed_at — December 30, 2026

- Full-suite run on `39902e7696d7d4ba87feea50628b314c29c75671`: **1,234 passed, 1 failed**. The page-variable fixture omitted the required `redeemed_at` timestamp, so the router correctly rejected the malformed redemption before projecting variables.
- Added the documented RFC3339 timestamp to the fixture. The actor identity in the current branch fixture is numeric and matches the payload; the remaining failure was the missing timestamp.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Reward-redemption page-variable regression uses a canonical Twitch redeemer identity — December 30, 2026

- Localcast full pytest on `39902e7696d7d4ba87feea50628b314c29c75671`: **1,234 passed, 1 failed**. The failing page-variable projection test used the descriptive actor/user ID `actor-1`, while the production EventSub matcher correctly requires Twitch's numeric user ID.
- Updated the fixture's actor, `data.user_id`, and expected projected identity variables to the same valid numeric redeemer ID. No production code changed.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the focused reward-redemption router tests and full suite.

### P0 Redemption identity-filter regression uses distinct delivery IDs for independent admissions — December 30, 2026

- Full-suite run on `d317b40f83e5be50d82630393e945192b69dc3ce`: **1,231 passed, 1 failed**. The test reused one EventSub delivery ID for three independent router calls. The router's exactly-once delivery claim correctly suppresses subsequent deliveries with the same ID, so the test was inadvertently asserting identity-filter outcomes after deduplication had already claimed the event.
- Updated the test to use distinct delivery IDs for matching, mismatching and malformed identity cases for each tested field. This preserves the production exactly-once behaviour and isolates each filter assertion.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Subscription router assertion follows the documented tuple return shape — December 30, 2026

- Full-suite run on `c705d5b00c3364ea5ee0786c86274dbafcc32adb`: **1,224 passed, 1 failed**. The test treated the first element of the router result tuple as an action dictionary; the router contract returns the action identifier string there, followed by routed context.
- Corrected the assertion to compare the tuple's first element directly with `"subscription"`. No production routing code changed.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Reward-redemption identity filter remains failing after fixture actor alignment — December 30, 2026

- Localcast full pytest on `e7e5eca85b762dfc09ca5f41635127b9a37ed627`: **1,231 passed, 1 failed**. Exact failure: `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_reward_redemption_filters_match_exact_redeemer_identity`, assertion at line 1801: expected one route, received zero.
- The previous diagnosis (fixture actor ID mismatch) was insufficient: aligning `actor_id` to the normalized redeemer `user_id` did not clear the failure. Do not make further fixture-only changes. Trace the full matcher execution with a field-by-field diagnostic and verify the actual Twitch EventSub adapter projection before deciding whether production validation or the fixture is wrong.
- Run revision: `e7e5eca85b762dfc09ca5f41635127b9a37ed627`; Localcast job `c9cd5beb8793c158a86e9e2fd237524b`.
- Status: BLOCKED — WITH EVIDENCE. One unresolved full-suite failure; no production fix claimed.

### P0 Subscription route regression asserts routed action identifiers, not action objects — December 30, 2026

- Full-suite run on `674082444489a5e50569df12c8184462d9dbb2e5`: **1,224 passed, 1 failed**. The subscription test correctly produced one routed match, but its final assertion compared the returned action dictionary itself with the string ID `"subscription"`. This was a test assertion-shape defect, not a routing failure.
- Corrected the assertion to compare `match[0]["id"]` with the expected action ID. The test continues to validate each supported normalized subscription subtype and the negative unsupported aliases.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Reward-redemption identity filter fixture binds normalized actor to redeemer — December 30, 2026

- Localcast full pytest on `85fa898fd790bade33586582f39661596a9b722f`: **1,231 passed, 1 failed**. The failing exact-redeemer identity test supplied `actor_id="viewer-1"` while the normalized Twitch EventSub payload identified `user_id="123456789"`. The production redemption matcher requires a canonical numeric redeemer and the normalized event actor identity to agree; the fixture contradicted its own provider envelope.
- Updated only the fixture actor ID to `123456789`; production validation and the identity-filter assertions are unchanged.
- Test commit: `095db7ec03451ce0eb314c25d70af9fd1f30a997`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Subscription variant router regression models normalized EventSub payloads and tuple results — December 30, 2026

- Full-suite run on `674082444489a5e50569df12c8184462d9dbb2e5`: **1,224 passed, 1 failed**. The subscription-variant test reused the generic chat fixture, which omitted broadcaster identity and subscription fields, and indexed the route result as an action dictionary instead of the documented `(action_id, ExecutionContext)` tuple.
- Replaced it with complete normalized subscription envelopes for subscribe, resubscription, gift and end variants, including matching channel/account/broadcaster identity and correct gift classification. Updated the assertion to inspect the returned action ID.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Router contract tests respect normalized-event Unicode and Twitch follow validation boundaries — December 30, 2026

- Full-suite run on `63228a1b23718864577652e605181cf97fa6027b`: **1,223 passed, 1 failed**. The OBS malformed-name test attempted to construct a `NormalizedEvent` containing a lone surrogate, but the provider contract rejects that payload during construction before the router can inspect it. The adjacent membership-context test used descriptive/non-platform Twitch IDs and omitted the required follow event envelope.
- The OBS test now supplies a valid event and exercises malformed configured identifiers at the router boundary. The membership test now uses a complete valid follow envelope with numeric broadcaster/actor IDs, login/display-name fields and timestamp, while still verifying that account/actor values reach the action context.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Subscription gift/tier regressions exercise filters with valid EventSub identities — December 30, 2026

- Audited the adjacent subscription filter tests after the numeric-range failure. The gift-boolean, explicit subtype, and tier-null cases were using incomplete provider envelopes or descriptive actor IDs, so they could fail before reaching the configuration condition under test.
- Completed broadcaster/account/channel binding, canonical numeric actor/user IDs, valid login/display-name fields and gift metadata. The resubscription and contradictory explicit-non-gift variants now also carry valid identity envelopes while preserving their expected negative outcomes.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Numeric-range filter regressions use valid raid and redemption envelopes — December 30, 2026

- Full-suite run on `81e04cf02d6a29c274a2427983d3a8a2a236c1ab`: **1,222 passed, 1 failed**. The numeric-range test's raid fixture lacked the source/target identity required by the raid matcher, and its reward-redemption fixture omitted required EventSub identity, redemption timestamp and reward fields. The test therefore never reached the numeric-bound validation it intended to cover.
- The raid fixture now has matching numeric source/target, actor, channel and account identities. The reward fixture now contains a complete valid redemption envelope, including RFC3339 `redeemed_at` and the full reward object; invalid numeric range configurations remain the only negative variable.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Subscription gift route tests supply the full action-context broadcaster envelope — December 30, 2026

- Localcast full pytest on `273c6b305bd806035b87ae453cae77f4830158ff`: **1,221 passed, 1 failed**. The matcher accepted the new-subscription gift event, but the action-context projection requires the broadcaster account ID to match the channel plus validated broadcaster login/display name before admitting subscription variables. Both recipient-gift and gift-batch fixtures omitted those envelope fields.
- Added matching `account_id`, broadcaster login and broadcaster display name to both positive event fixtures. Existing user/gifter identity, gift classification and batch-count assertions are unchanged.
- Test commit: `31a89f46e7b9fe60d1216794ca002e9a21a1f66a`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Raid-trigger identity regression uses canonical source and target broadcaster identities — December 30, 2026

- Audited the next adjacent router fixture against the production raid contract after the follow fixture failure. The old raid test used a descriptive source ID, omitted the target/source login and display-name envelope, and did not bind the actor to the source broadcaster or account/channel to the target broadcaster.
- Updated the positive fixture to use distinct numeric source/target IDs, matching event actor/channel/account identity, valid login/display-name fields and the viewer count. The negative source-ID case now uses a different numeric ID.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Malformed chat badges omit the role variable instead of publishing null — December 30, 2026

- Localcast full pytest on `22eee3daecb42d8d0a17f6b3cbe547e7573cbbad`: **1,218 passed, 1 failed**. The malformed/missing badge test expected a `role` key with a null value, but the action-context contract deliberately omits role information when badge evidence is missing or malformed. Only a valid bounded empty badge list establishes the ordinary viewer role.
- Changed the assertion to verify the `role` variable is absent. This preserves the security property that malformed or missing badges cannot be interpreted as viewer or elevated-role evidence.
- Test commit: `88ef741a4b4f69ce181f95e9c34db684a9553076`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Follow identity-filter regression supplies the required Twitch EventSub envelope — December 30, 2026

- Localcast full pytest on `0519c23c8888ef1ce917701309ff8f7690228670`: **1,213 passed, 1 failed**. The follow identity-filter fixture used a descriptive actor ID and supplied only `user_id`; production follow validation requires matching numeric broadcaster/channel scope, account binding, valid broadcaster/user login and display name, and a valid `followed_at` timestamp.
- Replaced the fixture with a complete broadcaster/chatter envelope and changed the actor-filter assertion to the canonical numeric actor ID. Production follow validation remains unchanged.
- Test commit: `0fab10f6896c3189c48ae3530be991481c594054`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Follow-trigger identity regression uses a complete Twitch EventSub envelope — December 30, 2026

- Full-suite run on `0519c23c8888ef1ce917701309ff8f7690228670`: **1,213 passed, 1 failed**. The follow identity-filter fixture used a non-numeric actor ID and omitted broadcaster/user login, display-name, and `followed_at` fields. The production matcher correctly requires the documented follow event identity envelope.
- Updated the positive fixture to bind channel/account/broadcaster identity, use matching numeric actor/user IDs, provide valid login/display-name values and an RFC3339 `followed_at`. The mismatch assertion now uses a different numeric Twitch ID.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Explicit gift-subtype regression supplies metadata required by action-context projection — December 30, 2026

- Localcast full pytest on `5df0fb0c45c6cd8b5aefb9334e825d94220b1fe9`: **1,211 passed, 1 failed**. The matcher accepted the explicit `channel.subscription.gift` subtype, but route context projection correctly withheld the action because the fixture omitted EventSub gift fields required to publish gift variables: `is_anonymous` and `total`. This was a fixture gap after matching, not subtype precedence failure.
- Added `is_anonymous=False` and `total=1` to the positive identified-gift event while retaining the conflicting payload `event_type` and explicit normalized subtype. Production projection remains fail-closed.
- Test commit: `72332f2cf5138ababc13ff4c08cc20d256b64cbe`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Explicit subscription-subtype regression uses a valid broadcaster-scoped EventSub envelope — December 30, 2026

- Localcast full pytest on `4364b6b85e12d07aba0cc3573b3055fc887a9c74`: **1,211 passed, 1 failed**. The test intended to verify that the normalized envelope's explicit `channel.subscription.gift` subtype cannot be overridden by a conflicting `data.event_type`, but its synthetic event omitted the required broadcaster ID/login/display name and valid account scope. The production subscription matcher correctly rejected that incomplete EventSub envelope before subtype precedence could be exercised.
- Added matching broadcaster/account identity and a numeric gifter identity to both the positive and contradictory-metadata cases. The conflicting payload subtype and contradictory `is_gift=False` assertion remain intact.
- Test commit: `e59b4ad3329b77ccd60ce1472db984f3037f0e5c`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Router fixture account scope is explicit only in delivery-deduplication cases — December 30, 2026

- Localcast full pytest on `180ff05a2ed52097bab79ba5e5cf93894ed5e822`: **1,205 passed, 1 failed**. The actor-context regression explicitly supplies an account ID and correctly receives a derived actor identity; the shared helper had also been changed to inject an account ID into every test event, changing unrelated identity semantics.
- Reverted the shared helper to account-neutral defaults and added an explicit optional `account_id` parameter. Only the delivery-identity/deduplication tests now supply the account scope required by `ProviderDeliveryIdentity`. The explicit actor-context test retains its authoritative identity assertions.
- Test commit: `94d49d83f715b16b1d32093384c91db516ff55ea`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Router actor-identity context regression checks canonical identity and null preservation separately — December 30, 2026

- Full-suite run on `180ff05a2ed52097bab79ba5e5cf93894ed5e822`: **1,205 passed, 1 failed**. The actor-context test expected `actor_identity` to be null for both a present canonical actor and a missing actor. The provider-neutral contract correctly derives a `ViewerIdentity` when both account and actor IDs exist; only the missing-actor case should remain null.
- Updated the regression to assert canonical actor/account identity in the present case, ensure payload spoofing does not replace it, and retain null checks across arguments/event/event metadata when actor ID is absent.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Delivery-retention regression commits successful queue-admission claims before eviction — December 30, 2026

- Localcast full pytest on `5dc900d09904f1639499f74b73769654f4b78c8a`: **1,202 passed, 1 failed**. The bounded-retention test routed three deliveries but never committed any claims. The router intentionally protects in-flight claims from eviction until the queue-admission boundary calls `commit_claim()`; exhausting capacity with only in-flight claims therefore correctly raises a temporary capacity error.
- Updated the retention regression to commit each successfully routed action before submitting the next delivery. This now tests LRU retention of completed admissions while preserving the no-eviction guarantee for in-flight work.
- Test commit: `fa156b75a12f2c063273c76e12094a1dc3dfd2de`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Router result assertions consume the documented action-ID tuple — December 30, 2026

- Localcast full pytest on `6bb09c6111072346f714b76a85b3dd8e1da01f19`: **1,200 passed, 1 failed**. The pay-it-forward route test indexed the first result tuple as though it contained an action dictionary (`item[0]["id"]`), but `NativeActionTriggerRouter.route()` returns `(action_id, ExecutionContext)`. The adjacent resubscription-month regression used the same stale result shape.
- Corrected both assertions to inspect the returned action ID string directly. Routing and execution-context behavior are unchanged.
- Test commit: `dccfbf656bd9977e9677d879b29d5b5421477d18`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Dedicated gift trigger fixtures use canonical Twitch participant IDs — December 30, 2026

- Full-suite run on `7942d3d34610d84847643e5eb4d3bee5d025d64d`: **1,198 passed, 1 failed**. The dedicated gift subscription fixture used labels such as `recipient-1` and `gifter-7` as Twitch user IDs. The runtime correctly validates EventSub user IDs as decimal strings, so these synthetic labels were rejected.
- Updated the positive recipient/gifter cases to canonical numeric IDs and retained a distinct numeric mismatch for the negative recipient-filter assertion.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Dedicated gift-subscription tests use valid Twitch recipient and gifter IDs — December 30, 2026

- Localcast full pytest on `7942d3d34610d84847643e5eb4d3bee5d025d64d`: **1,198 passed, 1 failed**. The dedicated gift-subscription test used descriptive recipient/gifter strings in platform user-ID fields, which the production Twitch identity validators correctly reject.
- Audited the complete dedicated gift subscription/gift-bomb test group. Converted positive recipient/gifter IDs and the negative mismatch ID to valid numeric Twitch IDs. The malformed-configuration regression now also uses a valid event envelope, so it reaches the configuration validation it intends to test.
- Test commits: `5384e2d37e896156afece7e2bdd7ef71742c9e83`, `67bcfb1a7934767870afa5134d42008f99363b78`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Router delivery-deduplication fixtures include provider account scope — December 30, 2026

- Localcast full pytest on `9b0e649101e385c7666346a4efb773b15de00716`: **1,197 passed, 1 failed**. The concurrent duplicate-delivery test used the shared Twitch event fixture without `account_id`. Provider delivery identity intentionally requires the adapter's explicit account scope and does not synthesize it from channel ID, so the router correctly left the fixture's events unkeyed and routed each one.
- Updated the shared router test helper to model the normal Twitch provider envelope by setting `account_id=channel_id`. Explicit tests for missing account identity continue constructing their own events and preserve the fail-closed/no-deduplication assertions.
- Test commit: `c85ed3b94fd4a199884bf45a28d4581dd7ce9056`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Cheer positive-path regressions model the complete Twitch identity contract — December 30, 2026

- Audited the remaining positive Cheer tests after the exact-identity failure. The broad range, broadcaster-filter, login-filter, display-name and unfiltered-payload fixtures also omitted required EventSub identity fields or the boolean anonymity flag. The production matcher intentionally requires broadcaster/channel binding, a consistent actor for identified cheers, and explicit anonymity state.
- Updated positive identified-cheer fixtures with the complete broadcaster/chatter envelope and `is_anonymous=False`; the anonymous positive fixture now explicitly sets `is_anonymous=True`. Negative malformed/missing identity cases remain negative.
- Test commits: `a51603f5deac9ace90033a2cd17db6d53224341c`, `85f08767d36631eb7aa3cf40c5bced51dbea6410`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Cheer identity and bit-range tests provide the required EventSub envelope — December 30, 2026

- Localcast full pytest on `df81ea482950846731392347dfebdf5ff41feb94`: **1,195 passed, 1 failed**. The exact-cheerer identity fixture omitted the broadcaster ID, anonymity flag and display name required by the production Cheer EventSub contract.
- Audited both adjacent positive Cheer tests and supplied the complete valid broadcaster/chatter envelope: matching broadcaster ID, numeric chatter ID matching the event actor, login, display name and `is_anonymous=False`. Negative missing-identity coverage remains unchanged.
- Test commit: `a608ed1877a04ec868c3663bbe2a05a808f0e352`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat-role exclusion regression binds actor ID to the authoritative Twitch chatter — December 30, 2026

- Localcast full pytest on `1c79352eef75bd6d954febb4f13547c0a9eea491`: **1,194 passed, 1 failed**. The chat-role exclusion fixture supplied `event.actor_id="viewer-1"` while its normalized Twitch payload identified `user_id="200"`. Role filters intentionally require the event actor ID to match the platform user ID, so the router correctly rejected the event.
- Bound the fixture actor and account to the Twitch broadcaster/chatter envelope (`actor_id="200"`, `account_id="100"`). The missing-identity negative case remains unchanged.
- Test commit: `8e3d4c99c57b881a8183f1d65353b5614d91dbdb`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Structured subscription-notice filters use valid platform identities — December 30, 2026

- Audited the adjacent structured notice-filter regression after the chat-notification participant test exposed malformed platform IDs. The structured notice fixture also used descriptive strings as Twitch user IDs while asserting subscriber/gifter ID matching.
- Replaced subscriber/gifter identifiers with numeric Twitch IDs and updated the negative mismatch case. Login/name matching and notice metadata assertions are unchanged.
- Test commit: `d90e9fd07f02e81966be30786d89146e06268d17`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat-notification participant filter regression uses valid Twitch user IDs — December 30, 2026

- Localcast full pytest on `ddd6ff4715fad5f1e022713bdbe3f24075110dc2`: **1,192 passed, 1 failed**. The notice participant filter test used non-numeric Twitch IDs (`recipient-1`, `gifter-7`) for fields validated by the platform user-ID contract. The matcher correctly rejected the malformed values.
- Replaced them with numeric Twitch IDs and aligned the positive/negative subscriber-versus-gifter assertions to those values. Production filter validation remains unchanged.
- Test commit: `91f375e55b84689e4294dc748dba7baa3ac6feb1`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat-notification action-variable regression uses valid Twitch user IDs — December 30, 2026

- Localcast full pytest on `a48ec0caa23ed07a56ae7ecb2858d0c3bf65a357`: **1,191 passed, 1 failed**. The notice-variable projection test used non-numeric identifiers (`recipient-42`, `gifter-7`) for Twitch user IDs. The production projection correctly validates Twitch user IDs as numeric platform identifiers, so it did not publish recipient/gifter identity from the malformed fixture.
- Replaced those fixture values with numeric IDs while preserving the assertions for recipient/gifter variables and tier/gift metadata. The test continues to exercise the normalized notice payload shape. Production identity validation remains unchanged.
- Test commit: `5843bc1a10f9c27103e078acb0cfd909ff48f472`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat notification action-variable test uses the argument-stack snapshot API — December 30, 2026

- Full-suite run on `75fa17e01204f874f8af2d9933ca4a9c6e93333d`: **1,191 passed, 1 failed**. The notice-variable projection test indexed `ExecutionArgumentStack` directly even though the runtime contract exposes values through `.snapshot()`. The router returned the expected action context; the assertion failed at the test-double/API boundary.
- Updated the test to read the immutable argument snapshot before asserting projected subscription and gift fields.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat command role-filter fixture binds the broadcaster account identity — December 30, 2026

- Full-suite run on `bc77ca735171fd93533c815b946f612fa3d4ccac`: **1,178 passed, 1 failed**. The role-filter regression included a matching channel ID and broadcaster ID in the payload, but omitted the normalized event's account identity. The newer routing contract preserves account attribution separately from the legacy channel fallback, and role-filter fixtures should carry the authoritative broadcaster account binding.
- Added `account_id="100"` to the Twitch command event fixture; the role checks still require the payload broadcaster ID, event channel ID and actor ID to agree.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat-command role filter regression supplies authoritative Twitch identity — December 30, 2026

- Localcast full pytest on `bc77ca735171fd93533c815b946f612fa3d4ccac`: **1,178 passed, 1 failed**. The VIP role test supplied only a role badge and a non-platform actor label; it omitted the Twitch `user_id` and `broadcaster_user_id` fields required by the production role authorization guard.
- Corrected the event to use a numeric Twitch actor ID matching `event.actor_id`, plus the channel-matching broadcaster ID. This tests that a valid authoritative VIP badge matches, while the moderator-negative case remains unchanged. Production authorization remains fail-closed.
- Test commit: `ebff61d4221c695d4e5114ea2cee25392c571cc0`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat-command projection test asserts trigger identity rather than action identity — December 30, 2026

- Localcast full pytest on `82139fc1e8fec6a5e9ed30f23e72782db39a2112`: **1,174 passed, 1 failed**. The failing test expected `commandTriggerIds` to contain the action ID (`track-action`), but the projection intentionally contains the matched trigger definition ID (`trigger-1`). The shared test helper explicitly assigns that trigger ID.
- Corrected the assertion to the actual trigger identity contract. Production projection is unchanged.
- Test commit: `b11159a4b16c0cf58ab01c383a704fbcca9072ab`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Chat command positional defaults test preserves supplied-index precedence — December 30, 2026

- Full-suite run on `cfc726158f8e738b5feef1868bba69d1edf135b8`: **1,168 passed, 1 failed**. The test supplied positional argument `play` at index 0 while configuring defaults `[\"search\", \"Unknown\"]`, but expected `search` at index 1. Runtime behavior is intentionally index-based: the supplied value overrides the default at index 0, and the unsupplied index 1 retains `Unknown`.
- Corrected the expected resolved positional list to `[\"play\", \"Unknown\"]`; the separate named-default assertion remains unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Chat-command contains-filter regression uses an actually empty argument string — December 30, 2026

- Localcast full pytest on `d62b9a28c41fccb464d906eab7646e29e52efe7b`: **1,160 passed, 1 failed**. The failing negative fixture paired `arguments_contains: "play"` with the message `!song play Daft Punk`, which correctly matches the production substring contract; the test labelled this as an empty-arguments case despite supplying arguments.
- Split the scenarios: retain a real non-matching substring case for the populated argument list, and add a separate `!song` event with no argument text to verify that the contains filter fails closed on empty arguments. Production matcher unchanged.
- Test commit: `0bb02aa5b453ad48e2390a18e36eccf91cdf9392`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Channel-update router test fixtures consistently model Twitch broadcaster envelopes — December 30, 2026

- Audited the channel-update router tests after the first full-suite failure. Several adjacent route-level fixtures also omitted `account_id` and/or `broadcaster_user_id`, although production routing intentionally requires the channel, account and broadcaster IDs to agree.
- Updated the title-filter fixture and the related metadata, identity-filter and content-label fixtures to include the normalized broadcaster envelope. The deliberately missing-display-name case still omits only that display name, preserving its negative assertion.
- Test commits: `1f3ad6575511f6d43eeb3c8d553381430d26ef2b`, `2ae8c4389dfdded9b1cd05d276a4c04af9149fed`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Channel-update title-filter regression supplies the required broadcaster envelope — December 30, 2026

- Localcast full pytest on `5cdcf393355cc6cdd1f04ddc5a34bf4dbf1ce961`: **1,155 passed, 1 failed**. `NativeActionTriggerRouterTests.test_channel_update_title_match_modes` supplied a channel ID and title but omitted the broadcaster account ID and `broadcaster_user_id` envelope field.
- Production routing intentionally requires `channel_id == account_id == broadcaster_user_id` and no actor identity for Twitch `channel.update` events. A separate envelope-identity test already asserts that contract; the title-filter fixture was invalid.
- Updated the fixture with matching broadcaster/channel/account identity. Production identity validation remains unchanged.
- Test commit: `1f3ad6575511f6d43eeb3c8d553381430d26ef2b`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 First timer deadline regression supplies the required runtime safety gate — December 30, 2026

- Full-suite run on `4d2b3c055d4b1f3b88fb96bd1b227a5e6f679255`: **1,136 passed, 1 failed**. The first-deadline test invoked `_tick()` on a newly constructed scheduler without installing the safety callback. The current scheduler correctly does no work until a runtime safety gate is configured, so no deadline was created.
- Added the required always-allow test gate before ticking; the assertion continues to verify the configured interval plus bounded jitter.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Timer definition-change tests mutate configuration during the admission safety check — December 30, 2026

- Localcast full pytest on `761c0bf1657a761e3486142015f17d0ce972b485`: **1,133 passed, 1 failed**. `test_definition_disabled_during_safety_check_is_not_submitted` mutated the action only on the second safety callback, but the mutation needed to occur during the first pre-admission callback. The second callback is the deferred worker guard, after the queue admission has already happened. The adjacent interval-edit test had the same off-by-one fixture.
- Changed both tests to mutate on the first callback. This now exercises the intended production path: after safety returns, the scheduler re-reads the latest definition and refuses admission if the action is disabled or its interval changed.
- Test commit: `ece2ac4a1706bcb3f63b3f7cbb10eb7bb0f56677`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Deferred timer safety exception regression uses the captured admission callback — December 30, 2026

- Full-suite run on `1d66c15a2e72c8722902d2a2bd6ebe1ef3c9784b`: **1,132 passed, 1 failed**. The test changed `_safety_check` after the deferred timer guard captured the original callback, so the guard never saw the injected exception and the expected submission did not occur.
- Reworked the fixture so the callback captured before admission returns true for the scheduler's admission check and raises only when the deferred worker guard invokes it. This directly verifies fail-closed exception handling.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Deferred timer safety regression captures the callback actually admitted — December 30, 2026

- Full-suite run on `351830f9be55081a9940e5c0522c9fcd6f0d5f95`: **1,131 passed, 1 failed**. The test replaced `scheduler._safety_check` after the timer's deferred guard had already captured the original callback as a default argument. The worker therefore correctly invoked the original always-true callback and never entered the test's blocking callback.
- Changed the fixture so the blocking callback is installed before timer admission; its first call permits the scheduler tick and its deferred invocation blocks until shutdown. This now tests the intended post-callback generation recheck without mutating an already-captured closure.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Queue bulk-cancel regression keeps the selected queue pending until cancellation — December 30, 2026

- Localcast full pytest on `d45a63ce1a2c64e32127d2928230ddf05bcc0add`: **820 passed, 1 failed**. `QueueBulkControlTests.test_clear_pending_cancels_only_selected_queue_and_preserves_running_jobs` submitted work to an active secondary queue with its own worker, then assumed the job remained pending. The secondary worker was free to execute it before `clear_pending()`; this was a race in the test setup, not evidence that production bulk cancellation failed.
- Paused only the secondary queue before submitting its pending job. The test now isolates the intended contract: clear one queue's pending work while preserving a running job and another queue's pending job.
- Test commit: `564fa5af7272efbafec18ad476fa0832ca769689`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Get Input dashboard cancellation is exercised through the real HTTP route — December 30, 2026

- Existing WSGI integration coverage already verified that the dashboard can list a waiting prompt and submit a response that unblocks the actual broker request. It also covered stale response rejection.
- Added the missing cancellation leg: a blocked action worker creates a prompt, the dashboard lists it, the HTTP cancel endpoint receives its prompt ID, and the worker returns `dismissed` without waiting for timeout. This verifies HTTP routing, broker state transition and worker release together.
- Test commit: `6df4230cb4df8c7df6204e759d2db14cecfc3d1b`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite run on `d45a63ce1a2c64e32127d2928230ddf05bcc0add` is in progress and predates this new cancellation regression; a subsequent run is required.

### P0 Native Action execution error test distinguishes logs from returned diagnostics — December 30, 2026

- Full-suite run on `b58f95f9791b88a6efef383ac8c62faa880bcdd6`: **965 passed, 1 failed**. The production boundary logs only the exception class for diagnostics while returning the fixed sanitized public error `Action execution failed unexpectedly.`; the regression incorrectly expected the exception class in the returned result.
- Corrected the assertion to verify the sanitized result, while retaining checks that the warning contains `RuntimeError` but never the sensitive exception message.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Core sub-action reference catalogue accepts documented key path depths — December 30, 2026

- Full-suite run on `c86356e73c24338f9bb1b406cd49ec94df25c7ae`: **873 passed, 1 failed**. The loader's key regex required exactly two path components after `core/`, but the actual 82-entry documentation index contains both the top-level `core/delay` key and deeper `core/points/admin/...` keys.
- Expanded validation to accept one through three non-empty lowercase/hyphen path components, retaining strict syntax, duplicate detection, and the reference-only execution status. Added a focused regression covering both shallow and deep documented keys.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Recovery-anchor restore regressions initialize their audit fixtures — December 30, 2026

- Localcast full pytest on `61dd71f264d137161ef132917557fe53bc5afabe`: **860 passed, 1 failed**. The symlink category regression passed. The next recovery-anchor restore test failed before exercising production behavior because it had been placed in `RecoveryAuditAnchorEvidenceTests` without initializing the `audit_store` and `anchor` fixtures that its body uses.
- Initialized the same isolated audit store and anchor in that test class setup. No production code or assertion was weakened.
- Test commit: `d862b005033fee937201deedd7b04d54e65f5e80`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Recovery-anchor evidence reports no-follow symlink rejection as an unsafe source — December 30, 2026

- Localcast full pytest on `96b36ee18d224144c8d3af09886a3333d015f425`: **859 passed, 1 failed**. The symlink evidence test confirmed the source was not followed, but `O_NOFOLLOW` correctly raised `ELOOP` and the evidence helper categorized that as a generic preservation failure. The contract distinguishes an unsafe source from an I/O failure.
- Updated the exception classification so `ELOOP` is reported as `source_unsafe`; no-follow behavior and source preservation are unchanged.
- Production commit: `654b3747712ee5bb2a5ce47157ce2e393daff286`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Shutdown journal-boundary regression checks lock ownership without racing worker contention — December 30, 2026

- Localcast full pytest on `0fc671b6444867587cf9049fa01b1933f82687ab`: **814 passed, 1 failed**. `ShutdownCancellationJournalBoundaryTests.test_shutdown_publishes_pending_cancellation_after_journal` used non-blocking acquisition to infer whether the shutdown thread held the scheduler condition. That assertion also failed when the independent worker briefly contended for the lock, despite `shutdown()` releasing its condition before journal I/O.
- Changed the test to inspect whether the current shutdown thread owns the condition lock, separating ownership from unrelated contention. Production shutdown sequencing remains unchanged.
- Test commit: `cf1d380c3cf583e5f51965bcbdeef6aed5dc0220`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P1 Commands/Redeems safe retry remains accepted when secondary audit persistence fails — December 30, 2026

- Traced the safe-retry flow from dashboard button through the HTTP route to dispatch. The delivery was queued before `append_audit_event()`; if that secondary audit write raised, the route returned an HTTP 500 even though the retry had already been accepted. The UI could therefore mislead the operator into treating an accepted retry as failed.
- Route now uses the established best-effort activity-audit helper and always returns HTTP 202 after a successful queue admission, with `audit_recorded` indicating the secondary audit result. Both dashboard retry surfaces show an explicit audit warning without misreporting delivery status.
- Added a WSGI HTTP regression that injects audit storage failure and verifies HTTP 202, `accepted: true`, `audit_recorded: false`, and exactly one dispatch admission.
- Production commit: `e8c4535b18ae7c139b3ecc2003ec938453c5daac`.
- Test commit: `ae492d8f92a8c4bb3eea7602f1031d09998dc4c2`.
- Dashboard feedback commit: `5f5599945650daf9f98e83e8fa878878cc70aa94`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Recovery audit corruption tests distinguish parser integrity errors from public degraded snapshots — December 30, 2026

- Localcast full pytest on `b3cf639ef91cc03eee50b58dd54176d74a396232`: **853 passed, 1 failed**. The deep-nesting regression reached the new parser guard, but asserted that the public `snapshot()` method raises. The established API intentionally catches anchor-integrity errors and returns `status: unavailable` so health/reporting callers remain fail-safe. The symlink regression had the same stale expectation.
- Updated both tests to assert `_read_locked()` raises `RecoveryAuditIntegrityError` at the parser/security boundary, and that the public snapshot reports `unavailable`. The symlink test still verifies the target is not modified.
- Test commit: `110e3ac8432d7265de6109b45a75d705f32173eb`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Same-size journal mutation regression makes metadata change deterministic — December 30, 2026

- Localcast full pytest on `ae34c44d35a5030d8699e1d50457354fd097396e`: **705 passed, 1 failed**. `JournalBoundedReadRaceTests.test_same_size_content_change_during_read_is_rejected` rewrote the journal with equal-length bytes, but relied on the filesystem clock advancing during the test. The reader's metadata guard therefore did not observe a changed timestamp on this run.
- Updated the test to set a deterministic future `mtime_ns` after the same-size rewrite. This tests the intended metadata-change guard without depending on filesystem timestamp granularity. No production code changed.
- Test commit: `a45d53cdeb988279b436b201b722037d2c22f042`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Recovery audit JSON nesting scanner preserves bracket characters in string values — December 30, 2026

- Added a regression proving that 2,000 opening-bracket characters inside a JSON string do not count as structural nesting. This guards against a naive byte-level scan rejecting legitimate string content.
- Test commit: `79b1bd10caaf3556b1250ae1b1469f71d3a80570`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite currently running against the preceding production revision; the new regression requires a subsequent run.

### P0 Recovery audit stores enforce an explicit JSON nesting bound — December 30, 2026

- Localcast full pytest on `3497811309ac2514fe38e11514bd62a6d7944a95`: **852 passed, 1 failed**. `RecoveryAuditAnchorStoreTests.test_deeply_nested_anchor_json_is_reported_as_integrity_error` showed that the standard JSON decoder accepted a deeply nested 2,000-container document on this runtime; relying on `RecursionError` alone did not enforce the intended defensive limit.
- Added a bounded, string/escape-aware structural scan that rejects JSON container nesting beyond 64 levels before decoding. Applied it to active checkpoint anchors and each checkpoint-history record. Existing schema, size, ownership and integrity checks remain in place.
- Production commit: `ae34c44d35a5030d8699e1d50457354fd097396e`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Recovery-audit depth regressions encode nested JSON values, not bracket text — December 30, 2026

- Full-suite run on `41464828c4aa90ef9a04b7ca905bc915923b2dac`: **852 passed, 1 failed**. The deeply-nested-anchor test constructed a JSON string containing 2,000 bracket characters, not a 2,000-level JSON array; parsing therefore succeeded as designed and did not exercise the parser's recursion/depth failure handling.
- Corrected both anchor and checkpoint-history fixtures to encode actual nested arrays (`[[...[0]...]]`). The existing bounded parser/error translation is now tested against real excessive nesting.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Queue worker journal test doubles accept the idempotency-aware record API — December 30, 2026

- Full Localcast pytest on `95843e48ec3e4440aaaaa439dc618b84d98bf5c0`: **828 passed, 1 failed**. The first worker-isolation assertion correction passed; execution advanced to `QueueWorkerIsolationTests.test_base_exception_persists_failed_terminal_transition`. Its in-memory journal double implemented the old positional-only `record(job_id, action_id, queue_id, state)` signature, while the production queue now supplies the optional keyword-only `idempotency_key` during admission.
- Updated all seven journal doubles in this test module to accept the current optional keyword. Their state-recording behavior is unchanged.
- Test commit: `0079075733ef64c95541fe3eaf4012043867ebed`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Queue worker fatal-runner regression matches the established sanitized error contract — December 30, 2026

- Full Localcast pytest on `d74a890f755069bd315ac7dd809533c4468eda27`: **827 passed, 1 failed**. `QueueWorkerIsolationTests.test_base_exception_from_runner_does_not_kill_worker_or_strand_jobs` expected `Action execution failed.`, while the queue worker correctly publishes the established generic sanitized message `Action execution did not complete successfully.`. Existing queue regression coverage asserts the latter exact contract.
- Updated the isolated worker test to assert the established public error string. Production worker behavior is unchanged; fatal runner exceptions remain contained and do not terminate the worker.
- Test commit: `5264ed157c296ccaa9c02da04f8005fe530c3f2f`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused worker-isolation tests and full suite pending.

### P0 Revision-exhaustion recovery test asserts constructor fail-closed behavior — December 30, 2026

- Full-suite run on `b1789d5b6e34e49074a8920b2b7e95c959245010`: **720 passed, 1 failed**. The revision-exhaustion fixture set a retained record to pending with the maximum revision, then constructed `ActionInvocationJournal` outside its `assertRaises`. Construction itself performs startup recovery and correctly failed closed before the test reached its explicit second recovery call.
- Moved construction inside the expected-error assertion and retained the byte-equivalent journal check to prove no write occurred.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Opaque invocation review acknowledgement fixtures use IDs present in their journal — December 30, 2026

- Full Localcast pytest on `49d5dcc913c25c2c087ba0a4d995011e4fdd37a8`: **716 passed, 1 failed**. The timestamp-order acknowledgement regression passed a hard-coded `interrupted-1` ID, but its shared fixture retains `private-job-123` and `private-job-456`. The journal correctly refused to acknowledge a non-existent ID.
- Corrected both job-ID acknowledgement fixtures to select `private-job-123`, preserving the opaque-reference checks and timestamp-order assertion. No production behavior changed.
- Test commit: `48200bef2317e5484fbbf1006ea66bead4b6ac8f`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Journal growth-race regression asserts the metadata-change rejection actually raised — December 30, 2026

- Full Localcast pytest on `e89118dd9a8cb264826e9d277ecc2341c251f13f`: **703 passed, 1 failed**. After the private-mode fixture correction, the growth-race test reached the intended production guard. It appends bytes after the initial read, so the reader detects the file's changed metadata and correctly raises `Invocation journal changed while being read.` The test still expected the older size-mismatch message, although the original bytes read remain at the initial size.
- Updated the assertion to match the stronger metadata-change rejection. No production code or security checks changed.
- Test commit: `d65c017cdbddabb7207bb08856fd6e0c99add947`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Bounded journal read race fixtures honor the hardened reader's private-file precondition — December 30, 2026

- Audited the remaining `JournalBoundedReadRaceTests` fixtures after the raw-descriptor run exposed another 0644 fixture. The three tests exercise read-time growth, same-size mutation and bounded reads; each must reach the intended read behavior rather than fail at the earlier permission gate.
- Set all three temporary active journal files to mode `0600` on POSIX. Production permission enforcement is unchanged.
- Test commit: `9ba25ea6432cdcb3668295199f6174970bb1d0ff`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Raw journal descriptor-close fault tests use private journal fixtures — December 30, 2026

- Full Localcast pytest on `307016eb4b9d46bb815bf038c2592fb4fcfedf00`: **701 passed, 1 failed**. `JournalRawDescriptorClosePrecedenceTests.test_fdopen_error_is_not_masked_by_fatal_raw_descriptor_close` attempted to test descriptor-close precedence, but its valid journal fixture was created with default permissions and the hardened reader rejected it before reaching the injected `fdopen` failure.
- Applied mode `0600` to both valid journal fixtures in this test class on POSIX. Production permission enforcement is unchanged.
- Test commit: `57e9c89f073c34211f90798207d8ef0685d9708e`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Journal stream-close fault-injection wrapper forwards the underlying file descriptor — December 30, 2026

- Full-suite run on `c02cecbd77a00e72231b864efbca12d27b20a63b`: **700 passed, 1 failed**. The stream-close regression wrapper implemented `read()` and `close()` but omitted `fileno()`. The hardened journal reader now uses the wrapped stream descriptor to compare file identity/metadata after reading, so the wrapper itself caused an `AttributeError` before the intended close-precedence assertion.
- Added transparent `fileno()` forwarding to the test wrapper; production file validation remains intact.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P1 Commands/Redeems safe-retry HTTP route integration coverage — December 30, 2026

- Added WSGI-level POST tests for `/api/v1/commands-redeems/retry-safe-delivery`.
- Success case verifies the route looks up the one-shot candidate by exact provider delivery ID, loads the latest saved profile, passes that profile to the dispatch service, returns HTTP 202 and records an aggregate audit event.
- Deleted-profile case verifies HTTP 409 and proves no replay is submitted and no success audit event is written.
- Test commit: `63a43d901106986b58c93799ea40427f8c04565c`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused and full-suite execution pending.

### P0 Malformed journal stream-close regression uses private journal permissions — December 30, 2026

- Full-suite run on `19d58eef658de9492ecada8572ae5fdffcdcaf78`: **699 passed, 1 failed**. The JSON parse/stream-close precedence test wrote its malformed journal with the default 0644 mode, so the hardened reader correctly rejected permissions before reaching JSON parsing and descriptor-close precedence.
- Set the malformed fixture to 0600 after writing it. This preserves the intended test of JSON parse error precedence when stream close raises a process-level exception.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Malformed journal stream-close regression respects private-file read policy — December 30, 2026

- Full Localcast pytest on `19d58eef658de9492ecada8572ae5fdffcdcaf78`: **699 passed, 1 failed**. The pre-restore backup inventory test that previously reported `changed_or_unreadable` now passes. The next failure was `JournalReadStreamClosePrecedenceTests.test_json_parse_error_is_not_masked_by_fatal_stream_close`: the fixture created its malformed journal with default umask permissions, while production correctly rejects group/world-readable journal files before parsing.
- Updated the test fixture to chmod the malformed journal to `0600` on POSIX, allowing the test to reach the intended JSON parse-versus-close exception precedence.
- Test commit: `a1c0025653f496f144a722c097925e1a46da3261`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Legacy pre-restore backup inventory fixture uses private evidence permissions — December 30, 2026

- Full-suite run on `e726a10f465e802c6c806a671a524187be401cec`: **667 passed, 1 failed**. The legacy checksum-inventory fixture wrote a file with the platform default mode (typically 0644), while the production evidence inventory intentionally refuses to checksum files with group/world permissions.
- Set the fixture's evidence file to mode 0600. The inventory still reports the legacy unanchored checksum category and verifies the file's metadata/content remain unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Restart integration test observes the constructor's single startup reconciliation — December 30, 2026

- Full Localcast pytest on `44cdc5d4730a341c507f5f428d80bd62d4558b01`: **653 passed, 1 failed**. The batch-shutdown regression instantiated `ActionInvocationJournal`, whose constructor correctly performs startup reconciliation, then called `reconcile_startup()` a second time and incorrectly expected the first-pass result. The second pass correctly returned `clear`.
- Updated the test to inspect the constructor's captured startup result via `snapshot()["recovery"]`, then verify all four retained invocations are durably marked `interrupted`. No production behavior changed.
- Test commit: `91209ac0fa6da79a618cf414d5a4bcbf8d254b1c`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Restart/shutdown journal wrapper forwards idempotency metadata — December 30, 2026

- Full-suite run on `39d55859d13803a461e68ad0f3e74783da06a2bc`: **653 passed, 1 failed**. The restart integration test wraps the production invocation journal to inject terminal-write failures, but its test double retained the old four-argument `record()` signature. The scheduler now correctly supplies `idempotency_key` for pending admissions, so the wrapper rejected the new supported keyword before exercising shutdown/restart recovery.
- Updated the test double to accept and forward keyword metadata while continuing to fail only terminal status writes.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Journal restart integration regression imports its thread synchronization primitive — December 30, 2026

- Full Localcast pytest on `64c02292c46aabfa01fabc2cafb87105b06e78ee`: **653 passed, 1 failed**. The batch-shutdown restart regression referenced `threading.Event()` without importing `threading`, so execution stopped before the production behavior was exercised.
- Added the missing test-module import. No production behavior changed.
- Test commit: `6e0a53e13e441d17655249ffe7840ba5cdaef396`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Fatal restore-temp cleanup test permits the cleanup directory sync — December 30, 2026

- Full-suite run on `41bd98b8eed309f865d3cfb00c82a1eac45bfeed`: **649 passed, 1 failed**. The fatal temp-file fsync test patched every `os.fsync` call to raise `SystemExit`, including the subsequent directory fsync performed after the temporary file had been successfully unlinked. The implementation correctly reported cleanup durability uncertainty rather than pretending cleanup had fully completed.
- Narrowed the injected fatal failure to the initial restore-temp file sync; the cleanup directory sync now calls the real fsync. This tests fatal initial-sync propagation while retaining the invariant that an unpublished temp file is removed.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Restore temporary cleanup preserves the initiating fatal sync error — December 30, 2026

- Full Localcast pytest on `41bd98b8eed309f865d3cfb00c82a1eac45bfeed`: **649 passed, 1 failed**. `JournalValidatedRestoreTests.test_restore_temp_is_removed_when_fatal_initial_file_sync_fails` showed that after the initial temporary-file fsync raised `SystemExit`, cleanup unlinked the unpublished temp but then attempted a second directory fsync. The injected persistent fsync failure masked the original fatal exception with `JournalRestoreTemporaryCleanupError`.
- Removed the directory fsync from unpublished-temp cleanup. The temp file was never renamed into the active journal; its deletion is cleanup, not a durable active-state transition. Unlink failures still produce the explicit cleanup error, while the original write/fsync exception is preserved.
- Production commit: `a11aea8524cecd95654abcd1025a47614915f6c9`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused restore tests and full suite pending.

### P0 Pre-restore backup close regression targets the backup descriptor — December 30, 2026

- Full-suite run on `960e76c2e9f90f0bb399934d53c6e8ccfd793d90`: **636 passed, 1 failed**. The test named for a backup descriptor close failure injected `SystemExit` on the first close call, which is the already-read source journal descriptor. The implementation correctly propagated that source-close failure before creating a backup; the test never reached the backup descriptor it intended to exercise.
- Corrected the fault injection to fail on the second close call, after the source descriptor closes normally and the backup bytes have been written and synced. The assertion continues to require a durability-uncertain result with complete retained backup evidence.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite rerun pending.

### P0 Journal candidate atomic-publication fixture contains a valid restore document — December 30, 2026

- Localcast full pytest on `fda8b80991a2cc12d6f5cfad32338e5aa8683e2f`: **630 passed, 1 failed**. `JournalCandidateAtomicPublicationTests.test_directory_sync_failure_reports_complete_visible_candidate` successfully found the published candidate and verified its digest, but inspection rejected its deliberately malformed `schema_version: 999` payload. That fixture contradicted the test's claim that the visible candidate is a valid restore source.
- Changed the shared candidate-publication fixture to use a structurally valid empty journal document. This preserves the atomic-write/fsync/rename fault injection and allows inspection to verify the complete candidate. No production validation was weakened.
- Test correction commit: `5ae0d3e67cbb786292fe9b0c07d9f04da39141ac`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 EventSub reconnect adoption preserves transferred subscription health without duplicate API calls — December 30, 2026

- Added a lifecycle regression that first reconciles a ready session, snapshots required/optional subscription health and retry state, then adopts Twitch's replacement session ID.
- The test asserts the replacement session remains ready, health/retry state is preserved, required and optional WebSocket transport specs are rebound to the new session ID, and the subscription client receives no additional create/reconcile calls.
- Test commits: `27f9ba50a5e83254011ea7a5e616867b11ededd5`, `ca8b6857842569a5a5c2a1173c4aa7203d8cc25a`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite and EventSub handoff integration pending.

### P0 Symlink journal evidence test accepts cleanup after rejected source — December 30, 2026

- Full Localcast pytest on `4e8df6639a22f00dd857cafc0ee58db7752de117`: **626 passed, 1 failed**. The symlink-source regression still required a recovery directory to exist after preservation rejected the symlink; production cleanup intentionally removes a newly created empty directory on failure.
- Updated the assertion to accept an absent directory or an existing empty directory, while retaining checks that the symlink target is unchanged and no evidence copy is made.
- Test commit: `3185db428773b7cb7c1c78f592204c2a2fdd0b47`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Oversized corrupt-journal evidence test accepts safe directory cleanup — December 30, 2026

- Full Localcast pytest on `e1698a091a5fcdce5c0b2ddccc0d8ce961aaf200`: **625 passed, 1 failed**. The oversized-source test still required an empty recovery directory even though the production cleanup contract removes a directory created by a rejected preservation attempt.
- Updated the assertion to accept either an absent directory or an existing empty directory, while still asserting that the oversized source is unchanged and no evidence copy exists.
- Test commit: `53bd2a0ae6644f321d1e19cc3f712e53ce4c5b11`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P1 Native Actions Get Input HTTP-to-worker integration coverage — December 30, 2026

- Added `NativeActionInputPromptHTTPIntegrationTests` to exercise the real WSGI routes with an `InputPromptBroker` and a waiting action worker: dashboard polling exposes the prompt, HTTP response reaches the blocked worker, and stale prompt IDs return HTTP 409.
- Test commit: `2c3f60f111ef8bf429b80af059f5ae64904fbcd1`.
- Status: IMPLEMENTED — NOT VERIFIED. The current full-suite run includes these tests; runtime result pending. Browser-driven dialog interaction remains unverified.

### P0 Startup recovery regression fixture uses the legal completion transition — December 30, 2026

- Full Localcast pytest on `d0effd23bc2067ce5d954a5876b232cc6ec3d74f`: **600 passed, 1 failed**. The startup-recovery test created a completed record with an illegal direct `pending → completed` transition, despite the journal state machine requiring `pending → running → completed`.
- Corrected the fixture to pass through `running`; no production state-transition rules were relaxed.
- Test commit: `11d3ed0f94012a9d3b705cb3734cb31e2bb7ee7a`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Invocation retention regression fixture follows the journal state machine — December 30, 2026

- Full Localcast pytest on `d7c41d6e8616b8196b371a2a45dfb96dabf8b737`: **598 passed, 1 failed**. The retention test attempted to transition an invocation directly from `pending` to `completed`, which is intentionally invalid; valid terminal completion requires `pending → running → completed`.
- Updated only the fixture to exercise the valid transition before testing retention priority. Production state-machine validation is unchanged.
- Test commit: `fc693566ec6772d3b196fec0fc72ca536b82ba99`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Journal symlink rejection preserves the unsafe-file validation contract — December 30, 2026

- Full Localcast pytest on `7d5fdaa2135a5d5424b7853fd620f2703cbee0cf`: **597 passed, 1 failed**. `ActionInvocationJournalTests.test_rejects_symlink_and_permissive_existing_file` exposed that the OS-level `O_NOFOLLOW` rejection surfaced as raw `OSError(ELOOP)`, while the journal's public validation contract reports an unsafe journal as `ValueError`.
- Updated `_read()` to translate only `errno.ELOOP` into the existing unsafe-file `ValueError`; all other I/O errors continue to propagate unchanged. Symlink following remains disabled.
- Production commit: `97e25035819ebf5e9312c47c850fe78d6cfcc955`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Corrupt-journal evidence rejection cleanup contract aligned in regression test — December 30, 2026

- Full Localcast pytest on `96da90e5a68c50563307b6e2a1b92df6fcd2a520`: **585 passed, 1 failed**. The production cleanup now removes a newly created recovery directory after a failed copy; an older close-error regression still unconditionally called `iterdir()` on that directory.
- Updated the assertion to accept the intended safe outcomes: directory absent, or an existing directory empty. It still verifies that no evidence file is left behind and that the original source is unchanged.
- Test correction: `4aae66d17dbd6b2aa89e3183da0a8b52a17a30b1`.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite pending.

### P0 Failed corrupt-journal evidence preservation leaves no newly created empty recovery directory — December 30, 2026

- Full Localcast pytest on `af5fa0ba96aaf2ba041de41673c7058b8f5b2155`: **584 passed, 1 failed**. `CorruptJournalEvidenceSourceStabilityTests.test_source_mode_change_during_copy_rejects_evidence` showed that a rejected source left behind an empty `journal-recovery` directory created before source validation.
- Production correction tracks whether this invocation created the directory and removes it on failure when still empty. Existing directories and any concurrent writer's files are preserved.
- Production commit: `a8f851322a679badb0f9983f41dee40370f25c53`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused evidence-preservation tests and full suite pending.

### P0 External archive canonical-identity regression fixture — December 30, 2026

- Full Localcast pytest on `ae6ed52091f35ed5e7d15071cf0023050480b461`: **580 passed, 1 failed**. The test initially failed constructor isolation because the archive was inside the active runtime directory. After moving it outside, the next run exposed a missing required `status` argument in the test's journal record call.
- Corrected the archive path to a sibling of the temporary runtime root and supplied the explicit `pending` status. Production archive isolation and record validation remain unchanged.
- Test commits: `14edc17a68100e17bed7193cb629d176095a57dd`, `af5fa0ba96aaf2ba041de41673c7058b8f5b2155`.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite rerun pending.

### P0 Startup archive-repair fixtures begin from an already bootstrapped archive — December 30, 2026

- Full Localcast pytest on `5b58ce849034b4ecb924a81d453a91dd0d53a23a`: **578 passed, 1 failed**. The startup-repair regression created keyed pending/running records before installing the external archive. On the next configured startup, the journal correctly refused to silently create a missing archive.
- Updated the startup-repair, canonical-identifier and startup-reconciliation fixtures to bootstrap a verified empty archive first, then admit keyed work. The retry test still injects one archive-write failure after the active journal commit and verifies the next startup repairs the archive without replaying work.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite and archive recovery tests pending.

### P0 Twitch EventSub reconnect adopts transferred subscriptions without resubmitting — December 30, 2026

- Cross-checked the reconnect flow against Twitch's official EventSub WebSocket contract: a `session_reconnect` URL carries the old session's subscriptions to the replacement connection; the old socket must remain open until the replacement receives its welcome. Recreating/reconciling every subscription during the handoff is unnecessary and risks consuming the 30-second grace window with API requests.
- Replaced the reconnect-time full `_subscribe()` call with an atomic session adoption under the existing notification/status lock order. It increments the session generation, binds the replacement session ID, preserves verified required/optional subscription health and retry state, and rebinds retained desired-spec transport IDs for later recovery. Fresh sessions after genuine disconnect still perform full subscription reconciliation.
- Extended the successful-handoff regression to assert no additional bot/broadcaster subscription calls occur and all retained desired specs point to the replacement session.
- Status: IMPLEMENTED — NOT VERIFIED. Focused EventSub handoff tests and full suite pending.

### P0 Archive bootstrap fixture exports before attaching the configured archive path — December 30, 2026

- The next fail-fast run on `b66a3421960e8191623652a6ffc08212734c7026` again reached the archive monotonicity fixture. The empty bootstrap export was requested after setting `idempotency_archive_path`; the export API correctly switched to reading the configured archive, which had not yet been installed.
- Reordered the fixture: export the empty journal first, then attach the archive path and pass that verified export to the bootstrap installer. This keeps the test on the supported bootstrap path and preserves fail-closed behavior for missing configured archives.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite rerun pending.

### P0 Idempotency archive monotonicity fixtures bootstrap before the first keyed admission — December 30, 2026

- Full Localcast pytest on `9e774ef3da6468852e3e21f7e358f2fa117d535d`: **574 passed, 1 failed**. The archive-conflict regression tried to construct a configured journal around an active journal that already contained an idempotency key while the external archive file did not yet exist. Startup correctly failed closed before the test could call its bootstrap method.
- Reworked the three archive-status monotonicity fixtures to bootstrap a valid empty external archive against an empty journal first, then admit keyed work and test stale/conflicting status snapshots. This preserves the production rule that a missing archive cannot be silently recreated once keyed runtime history exists.
- Status: IMPLEMENTED — NOT VERIFIED. Focused archive monotonicity and full-suite verification pending.

### P1 Get Input executor regression asserts its structured successful result — December 30, 2026

- Full Localcast pytest on `3773a15e5d0b99bb8bf401e3b63553e147c72cd2`: **562 passed, 1 failed**. `GetInputDefinitionAndServiceTests.test_service_executor_stores_response_and_success_in_execution_scope` expected a successful answer to return `None`, but the executor intentionally returns a `StepExecutionOutcome` containing the answer object (`answered`, input type and value) as well as writing the configured variables.
- Updated the regression to assert the structured result and both execution-scope variables. Timeout/dismissal paths continue to return no result and set the success variable false.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite verification pending.

### P1 Global-store executor regression isolates persistence from trigger queue dispatch — December 30, 2026

- Full Localcast pytest on `187ed9af67e0d9c54f031c229b8982a2bb0ff49b`: **530 passed, 1 failed**. The test's stated purpose is shared global-store persistence and writing execution variables, but it also implicitly dispatched a `global.variable.changed` event into the service's live trigger router and queue. That unrelated side effect returned a failure outcome in this isolated store test.
- Stubbed `dispatch_event` for this unit test only. Runtime global-change event dispatch remains enabled and is covered by the dedicated trigger-routing tests; the production safety interlock and identity checks remain unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the global-store regression and full suite.

### P0 Native Action history snapshot honors configured retention below the default page size — December 30, 2026

- Localcast full pytest on `3414536522570d4dcf4c1423bc8fd0af4ff46549`: **550 passed, 1 failed**. `ActionExecutionHistoryStoreTests.test_retention_is_bounded` configured retention to two records and then called `snapshot()`; the default limit of 100 was rejected as larger than the store's configured cap.
- Root cause was an API-default mismatch: a valid low-retention store could append and retain records but its ordinary snapshot call was unusable. The default now resolves to `min(100, max_records)`; explicitly supplied limits remain strictly validated.
- Production commit: `9d975febf8595af189bf27797e1ca2321b58bfff`.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite rerun pending.

### P1 User-global identity rejection test now supplies an actually incomplete identity — December 30, 2026

- Localcast full pytest on `cf2d90bb9dd7105e4d5f85536ae939baaf318d7d`: **542 passed, 1 failed**. The first failing test was `GlobalVariableStoreTests.test_user_scope_fails_closed_without_stable_identity`. Inspection of `validate_user_identity` showed that the fixture's first identity contained all four required non-empty fields, so it was valid under the documented store contract; the test incorrectly expected rejection.
- Corrected the negative fixture to provide an empty actor ID. The separate no-identity read assertion remains intact. No production validation was relaxed or changed.
- Test-only change: `63262faad853fb23739d126146c9cebdd26b6835`.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite rerun pending.

### P1 User-scoped global executor test uses the canonical ViewerIdentity key — December 30, 2026

- The next full Localcast run on `187ed9af67e0d9c54f031c229b8982a2bb0ff49b` advanced to **530 passed, 1 failed**. The first fixture correction supplied the required runtime safety callback; the subsequent failure exposed that the manually assembled `actor_identity` still used a colon-delimited key rather than the canonical JSON account-scoped key emitted by `ViewerIdentity.key`.
- Updated the test fixture to use the exact canonical key shape `["twitch","twitch","broadcaster-a","viewer-1"]`, while retaining the complete provider/platform/account/actor identity and explicit safety grant.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite verification pending.

### P1 Persistent global-write executor test supplies the required immutable viewer identity — December 30, 2026

- Localcast on `15849f0c0615219fd1f0aa209f320ca7ef996212`: **530 passed, 1 failed**. The first failure was `GlobalVariableStoreTests.test_action_service_executors_share_store_and_write_execution_variables`. The previous fixture correction added the runtime safety grant, but the context still supplied only compatibility fields (`platform/account_id/actor_id`) and omitted the required immutable `actor_identity` object.
- The production executor intentionally fails closed unless the normalized identity contract is present; no production change is warranted. Added the complete provider/platform/account/actor/key identity to the isolated executor fixture.
- Test-only change: `bddd532b6378332fe6ea58349754e14114f41caa`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.

### P1 Persistent global-write regression supplies the runtime safety grant — December 30, 2026

- Full Localcast pytest on `15849f0c0615219fd1f0aa209f320ca7ef996212`: **530 passed, 1 failed**. `GlobalVariableStoreTests.test_action_service_executors_share_store_and_write_execution_variables` constructed a persisted `global.set` executor context without the runtime safety callback. The executor correctly failed closed because persistent writes require an explicit current runtime safety grant.
- Updated the isolated executor test to provide an affirmative safety callback, preserving the intended test of shared global-store behavior without weakening the production interlock.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite verification pending.

### P1 Native Action file-tail admission fences the opened path against mutable definition changes — December 30, 2026

- Full Localcast pytest on `a36bf7e38a290e8aab4a1b01c1ec769e7b33a8de`: **527 passed, 1 failed**. `NativeActionFileTailSchedulerTests.test_path_edit_during_safety_check_fences_old_file_event` showed that a safety callback could mutate the shared definition snapshot's path after the scheduler opened the original file. The later check reread the mutated path from that same mutable object, incorrectly validating a stale file event against the replacement path.
- The scheduler now captures the configured path string before opening the file or invoking any callback, and uses that immutable snapshot for file identity, action context and the final current-definition fence. A path edit during safety validation now invalidates the stale event instead of admitting it.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite and focused file-tail scheduler regressions are pending.

### P1 Native Action file-tail rotation admission regression uses the typed execution-context API — December 30, 2026

- Localcast on `b75da543bf67f15233623e62cc530f63ddbb0622`: **525 passed, 1 failed**. Runtime-state diagnostics proved rotation was detected, the replacement line was read, the safety check passed, and the trigger was still current. Queue admission raised `TypeError`.
- Root cause was the test's submit callback indexing `ExecutionContext.arguments` as a dictionary. It is an `ExecutionArgumentStack`; callers must use `context.lookup("file_line").value`. Corrected the callback to use the typed API. This is a test-fixture contract correction; scheduler production behavior was not changed.
- Test-only change: `fc59c9054dbbeaba4b70f908703c8077b51c986d`.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite rerun pending.

### P1 Native Action file-tail rotation fixture uses a real line terminator — December 30, 2026

- The next Localcast run on `aa1ee4cdc9a93bd62a9356910c718ec2af3ee572` again reached the file-tail rotation regression: **525 passed, 1 failed**. The test now correctly appended the oversized record after watcher admission, but its replacement fixture encoded the two characters `\\n` instead of a newline, so no complete record could be submitted.
- Corrected the replacement bytes to contain an actual newline. Test-only change: `36bbb57e9b640483a925fa52f048120ecf1ae08d`.
- Status: IMPLEMENTED — NOT VERIFIED. Full-suite verification pending.

### P1 Native Action file-tail rotation regression observes only post-registration writes — December 30, 2026

- Full Localcast pytest on `98a26110e756f8b435cdc85d75ccb29435e8d79e`: **525 passed, 1 failed**. The file-rotation test expected an oversized-record discard state immediately after registering a watcher against a file that was already oversized.
- Runtime behavior intentionally starts a new tail at the existing file's EOF, skipping historical content. The test was therefore not feeding any bytes to the watcher. Corrected the fixture to register against an empty file, append the oversized record, then rotate the file and verify fresh content is consumed.
- Test-only change: `30449585ff7a0b38a8bc7f6be2c3c11695673614`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused file-tail tests and full-suite rerun pending.

### P0 Native Action JSON rename regression helper returns its execution context — December 30, 2026

- Full Localcast pytest on `7be0fd4b948692d1dbfa1deb2efadb2ebdc9ef40`: **520 passed, 1 failed**. `JsonObjectRenameKeyTests.test_rejects_missing_or_colliding_keys_without_overwriting_target` failed unpacking the helper result.
- Root cause: the same test class's successful-path test already expects `(result, context)`, but `_run()` returned only the result. Updated the helper to return both values; no production behavior changed.
- Test-only change: `e35d71f6dfd397358cfca543b69e70bd1b2f8e77`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast pytest rerun pending.

### P0 Native Action progress observer regression uses the supported injection point — December 30, 2026

- Full Localcast pytest on `c42e04d67e245b135f0138653572a354b7e42e2e`: **517 passed, 1 failed**. The failing regression passed `progress_callback` as an `execute()` keyword, but the public API exposes progress observers through `ExecutionContext.metadata["_native_action_progress"]`.
- Runtime inspection confirmed progress observer calls are already isolated with `except BaseException`; the failure was a stale test invocation, not a production defect.
- Updated the test to inject the fatal observer through the documented execution-context hook. Test-only change: `7d040dec7846c7d7cbcd1627b0720d595076f877`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused observer-isolation tests and full-suite rerun pending.

### P0 Native Action random-provider fatal exit containment — December 30, 2026

- Full Localcast pytest on `7ee53327fa1e1894e1fa81c63afddfca2dcc06eb`: **515 passed, 1 failed**. The first failing test was `RandomGroupSelectionFailureTests.test_random_group_contains_fatal_random_source_failure`; a custom random provider raised `SystemExit`, escaping the action engine.
- Root cause: the injectable random-source callback was guarded with `except Exception`, which does not contain process-exit exceptions derived directly from `BaseException`.
- Updated the callback boundary to re-raise `KeyboardInterrupt` but safely convert other fatal callback exits to the generic FAILED result, without exposing provider exception details.
- Production change: `3d41b20e83f6afdbb91cd3e3e134ab60498645f4`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast pytest rerun pending.

### P0 Native Action Random-group descendant regression uses deterministic selection — December 30, 2026

- The Localcast run on `ac6466aedb11b7a7a07829be2531a5a1f30d4936` passed 512 tests before `RandomGroupSkippedHistoryTests.test_random_group_records_all_descendants_of_unselected_branch` failed because the fixture relied on `random.SystemRandom` without injecting a deterministic source. The production selector correctly chose either eligible branch; the test's expected selected branch was not guaranteed.
- Injected a deterministic first-choice source into the regression so it specifically verifies that the unselected nested group's descendants are recorded as SKIPPED and never executed. No production random-selection behavior changed.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Random-group skipped-history tests and full-suite verification are pending.

### P0 Native Action Random groups validate and collect eligible branches in one pass — December 30, 2026

- The fail-fast suite reached `RandomGroupSkippedHistoryTests.test_many_comment_only_unselected_branches_share_one_visit_budget` after 510 passing tests. The bounded skipped-history traversal was correct, but Random-group admission traversed the entire 5,001-child list twice before selection (`any(...)` validation followed by a second eligible-list comprehension), then performed the bounded skipped traversal. This contradicted the one-validation-pass budget regression and wasted an O(n) pass.
- Combined branch-shape validation and eligible-child collection into one loop. Invalid definitions still fail closed before random selection; valid enabled children are collected once, then the post-selection skipped traversal uses the shared bounded visit/record budget.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Random-group skipped-history tests and full-suite verification are pending.

### P0 Native Action skipped-branch history is recorded after selected work — December 30, 2026

- A follow-up audit found the same history-budget ordering risk in Switch, weighted Random groups and Conditions: skipped-branch records were appended before selected children executed, so selected work could push the final history beyond `max_steps`.
- Reordered these interpreter paths to execute selected work first, then append skipped-branch records using the remaining record/visit budget while reserving the enclosing control-step record. Removed the condition-specific duplicate traversal helper in favor of the shared bounded recorder.
- Added regression coverage for Random-group and Condition actions with 10 selected child steps plus 100 unselected branches under a 64-record limit. The comment-only Random-group iterator fixture now records partial traversal on close, matching the bounded traversal contract.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Switch/Random/Condition history-budget tests and full-suite verification are pending.

### P0 Native Action Switch history budget also reserves the enclosing Switch record — December 30, 2026

- The post-fix run on `f0e8543bdab21ebc7bd3c999b9a847360e350303` still reported 65 records for a 64-step history cap. The first reservation correction accounted for the selected branch completion record but missed the enclosing Switch step, which is appended after branch traversal.
- Switch skipped-branch recording now reserves one slot for the enclosing Switch record and one additional slot when a branch is selected. This closes the remaining off-by-one while keeping skipped traversal bounded.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Switch history-budget and full-suite tests are pending.

### P0 Native Action Switch skipped records reserve the selected-branch history slot — December 30, 2026

- The fail-fast suite reached `SwitchSkippedBranchBudgetTests.test_unselected_switch_branches_share_one_traversal_budget` after 509 passing tests. Once the test fixture correctly measured the bounded second traversal, it exposed a real off-by-one in the action-history budget: `record_skipped` could consume all 64 records before the selected branch's own completion record was appended, yielding 65.
- Added an explicit reserved-record count to skipped-branch recording. Switch now reserves one history slot when a branch is selected, so skipped records plus the selected branch record never exceed the configured `max_steps` history bound. The traversal visit budget remains independently bounded.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Switch history-budget and full-suite tests are pending.

### P0 Native Action Switch skipped-branch budget regression measures partial iterator traversal — December 30, 2026

- The fail-fast suite reached `SwitchSkippedBranchBudgetTests.test_unselected_switch_branches_share_one_traversal_budget` after 509 passing tests. The production interpreter performs the expected bounded second traversal, but the test's `CountingBranches.__iter__` appended its count only after exhausting the entire 5,001-branch iterator. The production budget deliberately stops after the bounded visit count, so the second iterator never reached the fixture's append statement and the test falsely reported only one traversal.
- Updated the test iterator to record its partial count in `finally` when the bounded traversal closes. This preserves the regression's purpose: verify one full validation pass and one second traversal that stops at the shared execution/record budget without consuming the remaining thousands of branches.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Switch skipped-branch budget and full-suite tests are pending.

### P0 Native Action While authorization regression accounts for both execution fences — December 30, 2026

- The fail-fast suite reached `NativeActionFlowControlTests.test_while_rechecks_runtime_authorization_each_iteration` after 501 passing tests. The test revoked authorization on check three, but the interpreter correctly checks at the outer While step, at each loop iteration, and again at each child-step boundary. Revoking on check three therefore prevented the first child from running, contrary to the test's intended one-iteration-then-revoke scenario.
- Reworked the regression to revoke authorization after the first child action has actually run, rather than relying on a brittle hard-coded number of internal safety-check invocations. The next authorization boundary must cancel before another child side effect. No production authorization fence was weakened or removed.
- Localcast on `4eea7e9ed1f15f7f485a3fccb098952f2472d291` ran **501 passed, 1 failed**; the revised side-effect-based test did not execute because its diagnostic f-string was syntactically malformed (collection stopped with `SyntaxError` at `tests/test_action_execution.py:4588`). Corrected that assertion without changing the production authorization checks in `547dfa32965057e5e4fd660780ba7162a5544321`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused While/control-flow tests and the full suite are pending.

### P0 Native Action flow-stop steps now terminate through the interpreter-owned path — December 30, 2026

- The fail-fast suite reached `NativeActionFlowControlTests.test_core_break_stops_action_and_records_remaining_steps_as_skipped` after 482 passing tests. `flow.stop` and `logic.break` set the stop flag correctly but were omitted from the interpreter's terminal control-step recording/continue branch, so they fell through to the generic executor registry and returned UNSUPPORTED.
- Added both step types to the same interpreter-owned terminal handling used by loop break/continue and Switch. Successful flow stop now records its completion and lets the next iteration mark remaining steps skipped; malformed configuration still fails with its explicit diagnostic.
- Status: IMPLEMENTED — NOT VERIFIED. Focused flow-control tests and the full suite are pending.

### P0 Native Action case-insensitive string operators call the shared Unicode matcher — December 30, 2026

- The fail-fast suite reached `ConditionalStringOperatorExecutionTests.test_case_insensitive_string_operators_use_unicode_casefold_boundaries` after 472 passing tests. The native condition interpreter called `casefold_text_match`, a helper scoped inside Core executor registration, instead of the module-level `_casefold_text_match`; the call raised `NameError` and converted valid case-insensitive conditions into failed actions.
- Updated Contains, Starts With and Ends With case-insensitive condition branches to call the shared module-level helper. This preserves Unicode casefold expansion while requiring match boundaries to align with original characters.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Unicode condition tests and full-suite verification are pending.

### P0 Native Action Regex accepts mixed .NET named-capture spellings — December 30, 2026

- The fail-fast suite reached `ConditionalRegexExecutionTests.test_regex_match_supports_dotnet_named_capture_forms_and_exports_captures` after 464 passing tests. Runtime and schema had an extra guard rejecting patterns that mixed the two documented .NET named-capture spellings, even though the runtime translator correctly supports each form and the execution regression intentionally uses both in one expression.
- Removed the unsupported mixed-syntax restriction from both runtime execution and definition validation. Added mixed-form schema coverage while retaining rejection of backreferences, lookarounds, atomic/conditional groups, quantified groups, malformed patterns and excessive captures.
- Status: IMPLEMENTED — NOT VERIFIED. Focused regex schema/runtime tests and the full suite are pending.

### P0 Native Action list membership compares auto-typed numeric values consistently — December 30, 2026

- The fail-fast suite reached `ConditionalAutoTypeListParityTests.test_auto_type_is_applied_to_each_membership_candidate` after 449 passing tests. Auto-type parsed `"1e3"` as a finite float and `"1000"` as an integer, but list membership required identical Python types; mathematically equal numeric values therefore failed to match.
- Added one bounded comparison rule for membership candidates and list Contains: numeric int/float values compare numerically, while booleans remain distinct from integers and non-numeric values retain strict type matching. This preserves existing strict equality semantics for the explicit Equals operator.
- Status: IMPLEMENTED — NOT VERIFIED. Focused conditional auto-type/list tests and the full suite are pending.

### P0 Native Action control-flow dispatch restored after escaped-newline corruption — December 30, 2026

- The fail-fast suite reached `LoopFrameMetadataValidationTests.test_loop_control_rejects_malformed_frame_entry_without_crashing` after 442 passing tests. Inspection of the actual source showed the previous control-flow initialization edit had inserted literal backslash-n sequences into a Python comment. That commented out the `flow.stop` / `logic.break` branch header, causing subsequent `elif` dispatch to attach to the wrong conditional and loop-break to fall through as unsupported.
- Replaced the corrupted single physical line with the intended separate comment, outcome initialization, and `if` statement. This restores the full native control-flow chain; loop-break/continue, stop, Switch, groups, conditions and While dispatch now enter their intended branches.
- Status: IMPLEMENTED — NOT VERIFIED. Focused control-flow, group, condition and full-suite tests must pass on the corrected source.

### P0 Membership-group conditions require complete immutable identity — December 30, 2026

- The fail-fast suite reached `ConditionalActionExecutionTests.test_membership_group_condition_fails_closed_without_resolver_or_identity` after 437 passing tests. The membership resolver was invoked with only an actor ID; missing provider/account identity did not prevent a resolver from returning `True`, so a condition could grant membership based on an incomplete identity.
- Membership-group conditions now require a callable resolver, non-empty provider, broadcaster/account ID, and immutable actor ID before invoking the resolver. Lookup failure remains closed and membership operators remain restricted to `is_member` / `is_not_member`.
- The follow-up fail-fast run confirmed the incomplete-identity case is rejected. It also exposed a stale KeyboardInterrupt regression fixture that omitted the now-required provider/account identity and therefore never reached its resolver; the fixture now supplies a complete identity so process-control exception propagation is actually exercised.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the focused membership-condition batch and full suite on the latest develop revision.

### P0 Native Action weighted random groups initialize deterministic outcome state — December 30, 2026

- The fail-fast suite reached `NativeActionExecutionContractTests.test_random_group_runs_one_weighted_enabled_child` after 409 passing tests. A valid random group entered selection before assigning `outcome_status`; the later defensive invalid-branch guard read the uninitialized local and raised `UnboundLocalError`, failing an otherwise valid workflow.
- Random-group execution now starts from a deterministic completed state before validation. Invalid child definitions and weights still override that state with a safe failure; valid groups proceed to weighted selection and execute exactly one eligible child.
- Status: IMPLEMENTED — NOT VERIFIED. Focused random/sequential group and full-suite tests are pending.

### P0 Native Action Switch now completes its own dispatch path — December 30, 2026

- The fail-fast suite reached the malformed Switch-branch regression after 398 passing tests. Switch branch validation and selection ran, but the interpreter then fell through to the generic executor lookup because the Switch control-flow branch did not record its result and continue. Since `logic.switch` is interpreter-owned rather than a registered sub-action executor, every Switch action incorrectly ended as unsupported.
- Added the missing terminal handling: record the Switch step outcome, emit bounded progress state, return failures, and continue the sequence after successful selection. Invalid branch types now fail with the intended validation error; valid Switch branches no longer fall through to executor lookup.
- Backend commit: `c8403af25db32a939f7aefbcfd19eaad466814d7`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused Switch/control-flow tests and the full suite are pending.

### P0 Native Action execution rejects mutation of the protected nested action stack — December 30, 2026

- The fail-fast suite reached `NativeActionExecutionContractTests.test_engine_restores_nested_action_stack_after_executor_mutation` after 400 passing tests. The engine restored the caller's stack in `finally`, but only validated that the mutated stack remained structurally valid. An executor could replace the active frame with another valid action ID and the invocation would incorrectly report success.
- The post-execution integrity check now requires the original stack object and the exact expected parent-plus-current-action contents before accepting the result. The existing regression verifies a hostile executor cannot rewrite the caller's nested-action stack and that restoration still occurs.
- Status: IMPLEMENTED — NOT VERIFIED. Focused native action execution tests and the full suite are pending.

### P0 Native Variable Power dashboard/runtime mismatch resolved — December 30, 2026

- The previous full-suite failure was a real configuration-contract mismatch: duplicate nested `power_variable` definitions shadowed each other; the active registered executor consumed `exponent`, while the stale test and one new-action default supplied `amount`. Removed the shadowed implementation and aligned the UI default, executor limit, and regression fixtures to the documented `exponent` contract and ±1,024 range.
- Regression coverage now includes direct executor invocation and end-to-end execution for integer, fractional, negative and rejected complex/unbounded results.
- Commits: `8241054b9ab2cc8fcbfad22d0dc4d11a350086a5`, `7339154898d512c526b1126100356c8a2189e378`, `bb3b645da7fe5db2dc9480056629791c05d919a8`, `ccf5f0f7bad3848dcb54546582a2026aacf467bb`, `3bb44cd3a347ba35bf35b7b9c768a9dbcdf2e23a`.
- Localcast full pytest progressed from the Power Variable failure to 392 passed, then exposed an outdated clear-variable assertion; the assertion was updated to account for the engine-owned `last_result` and `step.clear.result` values. A subsequent run on `09b5ed3751291e09c369b1335cbc9ece5cc18e75` progressed to 398 passed and exposed a malformed-switch test using an empty executor registry, so its switch branch was never reached. The attempted test setup correction did not resolve the failure: Localcast on `7dc68bf6c70036ab197742b7d9d3cd34c1d3a761` still reported 398 passed, 1 failed. The returned StepExecutionRecord proved `logic.switch` fell through to the generic executor lookup because its special dispatch branch never emitted a result record and `continue`; a production fix now records the Switch outcome and exits the generic dispatch path. This fix is committed as `c8403af25db32a939f7aefbcfd19eaad466814d7`; post-fix pytest verification is pending.
- Status: IMPLEMENTED — NOT VERIFIED. Full suite must pass after the test setup correction. Browser action creation/save/reload remains unverified.

### P0 Native Action Get Variable Or Default now matches the dashboard destination contract — December 30, 2026

- Full pytest execution reached `NativeActionExecutionContractTests.test_core_variable_get_or_default_preserves_present_and_json_defaults` after 365 passing tests. The dashboard serialized `destination`, but the executor required `variable_name`, so a valid saved action failed at runtime. The executor also omitted the destination from its result metadata.
- Aligned the executor schema and write target with the dashboard: source `name`, output `destination`, JSON `default_value`; present values including null are preserved, and the fallback is used only when absent. Result metadata now includes the destination and fallback state.
- Backend commit: `82c3ae0c1716e4226130f66059dda9cc4f8add7d`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing full run failed on pre-fix revision `e277d4171028ab31870f9e639c27bd57331b05c9` after 365 passed. Post-fix focused and full pytest verification is pending.

### P0 Native JSON Get Object Path is non-destructive when lookup misses — December 30, 2026

- Full pytest execution reached the new missing-path regression after 277 passing tests. The lookup correctly reported `found=false` but overwrote an existing destination variable with an empty string. A missing object key or array index is a read miss, not a request to erase previously stored state.
- Updated `core.json.get-path` to write the destination only when the path resolves. The result metadata still reports `found=false` and `value=null`; the previous destination remains intact. Updated the two existing missing-path/source tests to assert the non-destructive contract.
- Commits: executor `0888b629fa83c0c8f9fda0a2f87249af199b930c`; regressions `dac84c184679bb15075bde53a7e95bcb143a030a`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing run used pre-fix revision `3e0a0d0a7133e094d59242384b85ebcf9f131ae4`; post-fix focused and full pytest verification is pending.

### P0 Reward redemption Add and Update events now reach Native Actions as well as Commands/Redeems — December 30, 2026

- Traced the legacy/native runtime event handler and found two independent dispatch defects. A successful Commands/Redeems admission returned from `_handle_event()` before the later Native Action dispatch block, so a redemption matching a command/redeem profile could never trigger its Native Action. Separately, the Native Action path passed the raw nested `redemption` object, which omitted normalized broadcaster and redeemer identity fields required by the trigger router.
- Removed the successful-admission early return so independent Native Action routing still runs after Commands/Redeems queue admission. Both Add and Update Native Action events are now rebuilt from the complete runtime envelope: broadcaster ID, redemption ID, redeemer ID/login/display name, user input, redemption timestamp, lifecycle status, and reward object.
- Added regressions proving an Add event is admitted to Commands/Redeems and dispatched to Native Actions with UUID reward identity, and that an Update event synchronizes status and dispatches a complete Native Action event.
- Status: IMPLEMENTED — NOT VERIFIED. Run the focused `NativeRewardRedemptionReconciliationTests` and all reward EventSub, router, provider-adapter and Commands/Redeems tests before marking either workflow verified.

### P0 Twitch UUID redemption recovery checkpoints now survive restart — December 30, 2026

- Extended the reward identity correction into EventSub's durable redemption-history checkpoint store. Two persistence boundaries still accepted decimal-only reward IDs, which meant a UUID-shaped reward could be admitted and processed but its Helix pagination cursor could not be saved or restored. A restart during recovery could therefore lose its checkpoint and repeat the history scan.
- Added one strict reward-ID validator for legacy decimal IDs and canonical UUIDs, used for both writing checkpoints and validating persisted history documents. Added a round-trip regression that writes a UUID checkpoint, inspects the durable document, and restores it into a new client.
- Status: IMPLEMENTED — NOT VERIFIED. Focused EventSub persistence tests and the full suite are pending.

### P0 Suspicious-user message and treatment-update workflows now follow their distinct Twitch EventSub schemas — December 30, 2026

- Cross-checked the official Twitch suspicious-user Message and Update EventSub payloads. The message event carries classification `types`, `shared_ban_channel_ids`, `ban_evasion_evaluation`, and the message body; the update event carries the moderator identity and a low-trust treatment status, but not the message-only fields. Twitch classification tokens are `manually_added`, `ban_evader`, and `banned_in_shared_channel`; evaluation values are `possible`, `likely`, and `unknown`. citeturn173590search0
- Tightened EventSub normalization to enforce the documented classification/evaluation enums, unique non-empty types, nullable shared-ban channel IDs, and Twitch login/display-name bounds. The Native Action router now accepts nullable shared-ban lists, validates the documented message enums, and exposes message-only classification/evaluation context only for message events.
- Corrected treatment-update context mapping to use `active_monitoring`, `restricted`, and `no_treatment`, expose moderator ID/login/display name, and attribute the normalized event actor to the acting moderator rather than the affected user. Runtime dispatch now recognizes `SuspiciousUserUpdate`. Removed message types and shared-ban fields from update previews because Twitch does not send them on that event.
- The action editor now hides message/classification/evaluation filters for update-only subscriptions, persists the ban-evasion evaluation filter, and generates distinct schema-correct Message and Update previews. The definition validator rejects message-only filters combined with update-only event selection.
- Added regressions for invalid EventSub classifications/evaluations, message-only filter compatibility, treatment-update context, and dashboard editor/preview coverage.
- Status: IMPLEMENTED — NOT VERIFIED. Focused EventSub, router, action-definition, dashboard JavaScript and full-suite tests must pass before this workflow is marked verified.

### P0 Native Action Get Argument Or Empty reports its destination and fallback state — December 30, 2026

- Full pytest execution reached `NativeActionExecutionContractTests.test_core_argument_get_or_empty_preserves_present_values` after 231 passing tests. The executor correctly wrote the argument (or empty-string fallback) to the configured variable, but its `last_result` omitted the destination variable name and whether the fallback was used, so downstream actions could not reliably inspect the operation.
- Added `variable_name` and `used_default` to the execution result while retaining the existing source name and found state. The configured variable continues to receive the actual value, including present null.
- Backend commit: `d86c27906eb39eb32c7009568e8b45de099f3821`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing full run failed on pre-fix revision `9d3df779c20ea204eb19c1549521f8f70d84c42f` after 231 passed. Post-fix focused and full pytest verification is pending.

### P0 Native Action Copy Argument Or Default now matches the dashboard contract — December 30, 2026

- Full pytest execution reached `NativeActionExecutionContractTests.test_core_argument_copy_or_default_preserves_present_and_json_defaults` after 226 passing tests. The dashboard serialized `name` and `variable_name` and wrote the result into execution variables, but the executor expected `source_name` and `target_name` and wrote into invocation arguments. The real UI configuration therefore failed execution.
- Aligned the executor with the dashboard and adjacent `Get Argument Or Default` contract: read the named invocation argument, preserve present values including null, apply the JSON fallback only when absent, write to the requested execution variable, and publish `found/used_default/value` result metadata.
- Backend commit: `9c94756cdfa359db7cff4f04df58b4905968071b`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing full run failed on pre-fix revision `353d22a031aeec962b9a728ad2933c42549b2734` after 226 passed. Post-fix focused and full pytest verification is pending.

### P0 Native Twitch charity trigger enforces amount range and currency contract — December 30, 2026

- Full pytest execution reached `NativeTwitchEventTriggerSchemaTests.test_native_event_trigger_filters_reject_invalid_contracts` after 197 passing tests and identified an accepted charity filter where `minimum_amount` exceeded `maximum_amount`.
- Added cross-field range validation and constrained currency codes to three uppercase letters. Existing regressions cover inverted amount ranges and malformed currency length; the validation now rejects the previously accepted inverted range.
- Backend commit: `4fa9c88b3d90cdcddf2cff425d1394303e7995ea`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing test run used the pre-fix revision `22d2a31485ecc1c501fa4fa820e637cfb794404b`; a post-fix full run is pending.

### P0 Native Twitch suspicious-user trigger editor and schema now agree on classification filters — December 30, 2026

- A full pytest run reached the suspicious-user trigger definition regression after 194 passing tests. The schema accepted arbitrary strings for singular `classification`, while Twitch documents a finite set of user types. The Actions editor also serialized three comma-separated classification filter fields (`classifications_any/all/none`) that the backend schema rejected outright. Its preview emitted a non-provider classification token.
- Aligned the complete workflow: singular and list filters now accept only Twitch's documented values (`manually_added`, `ban_evader`, `banned_in_shared_channel`); list filters require 1–32 unique values; editor-side validation enforces the same contract; preview uses a real provider classification. Definition and editor source-contract regressions cover the behavior.
- Commits: backend `8417feb93d3d7619b42208477cb00e9a6ef9a317`, schema/list support `cbd2ad5c760f4799115f3836fbf80c280ca2c774`, dashboard `6714c3a01cdba80ab4e6e2545b4f813764978bcf`, tests `9297706d6f3e3e493c09416e8623e2692fdf8c3f` and `65b617a8dd36cfab2d66dd9754d6ee9a7bee7e8a`.
- Status: IMPLEMENTED — NOT VERIFIED. The exposing run failed at `TwitchModerationDefinitionTests.test_twitch_suspicious_user_trigger_validates_identity_and_classification_filters` after 194 passed. Re-run full pytest on the post-fix branch and verify saved configuration routes against native EventSub payloads before completion.

### P0 Twitch custom reward IDs now match the documented UUID wire format end to end — December 30, 2026

- The official Twitch Channel Points redemption example uses a UUID-shaped `reward.id`, not a decimal-only ID. The EventSub normalizer and Native Action router had incorrectly required numeric reward IDs, so real Twitch UUID rewards were rejected before queue admission even though the Helix adapter, command/redeem service, and durable status store already supported UUIDs. citeturn498573view0
- Aligned EventSub normalization, Native Action matching, runtime reconciliation markers, action trigger definitions, and Helix reward catalog/mutation validation with the same accepted reward identity contract: legacy decimal IDs or canonical UUIDs. Redemption IDs remain opaque printable provider tokens, bounded at the EventSub boundary.
- Added UUID round-trip regressions for EventSub, Native Actions, action trigger validation, runtime sync markers, and durable redemption status. Updated invalid-ID fixtures to reject malformed text rather than incorrectly rejecting UUIDs.
- Status: IMPLEMENTED — NOT VERIFIED. Focused EventSub, provider adapter, action definition, router, status-store and Commands/Redeems tests must pass before this workflow is marked verified.

### P0 Native Twitch pinned-chat actions reject whitespace-corrupted message IDs — December 30, 2026

- Full pytest execution reached the pinned-chat definition regression after 157 passing tests. The production validator called `_bounded_text()` before checking the message ID; that helper strips surrounding whitespace, so a message ID ending in a newline was silently normalized and accepted instead of rejected.
- Changed pin, pin-duration-update and unpin definition validation to validate the raw message ID first, rejecting whitespace/control characters, oversized values and invalid Unicode before normalization. The existing pinned-message action regression covers the newline case.
- Backend commit: `69ee018e610ce6377dfd15a341ffd1ad0e2336de`.
- Status: IMPLEMENTED — NOT VERIFIED. The run that exposed the defect used the pre-fix revision and failed at `TwitchPinnedChatDefinitionTests.test_pinned_message_actions_reject_invalid_ids_and_durations` after 157 passed. A post-fix full run is still required; verify pin, duration update and unpin definitions plus provider execution and dashboard feedback before completion.

### P0 Twitch redemption ingress now accepts the complete documented status vocabulary — December 30, 2026

- Cross-checked the custom Channel Points redemption Add and Update EventSub payloads against Twitch's official reference. Twitch documents four possible status values: `unknown`, `unfulfilled`, `fulfilled`, and `canceled`. A new redemption can already be `fulfilled` when the reward skips the request queue; the previous normalizer rejected every Add event except `unfulfilled`, and rejected `unknown` on both event types. citeturn498573view0
- The EventSub normalizer now accepts all four documented statuses so valid notifications are acknowledged instead of retried as malformed. The Native Action router applies lifecycle-specific policy: Add events trigger only for `unfulfilled` or `fulfilled`; Update events trigger only for `fulfilled` or `canceled`. Unknown/non-terminal states remain ingested and observable but cannot execute an action.
- The durable redemption status store, Twitch provider callback validator, normalized runtime mapper, and Commands/Redeems status-sync service now accept all four documented states. Add events in `unknown` or `canceled` state are acknowledged and recorded but do not queue command/redeem responses; Add events in `fulfilled` state remain actionable for skip-queue rewards. Update events in `unknown` or `unfulfilled` state update the durable status snapshot without dispatching Native Actions.
- Legacy Streamer.bot redemption events that omit a status are normalized to `unfulfilled` for Add and `unknown` for Update, avoiding accidental loss of the legacy command/redeem path.
- The audit metadata status validator now accepts `UNKNOWN` as a documented state. Added EventSub normalization, durable status-store, runtime mapper, command/redeem service, and router regressions for all four values and lifecycle-specific side effects.
- Status: IMPLEMENTED — NOT VERIFIED. Run the focused EventSub, provider adapter, status-store, runtime, Commands/Redeems and router tests, then continue fail-fast full-suite execution.

### P0 Safe regex schema and runtime now agree on .NET named capture forms — December 30, 2026

- Fail-fast CI exposed a schema/runtime mismatch: the editor validator rejected .NET named capture syntax `(?<name>...)` and `(?'name'...)` even though the runtime already translates those forms to Python named groups and exports captures as variables. The schema guard now permits each documented form while continuing to reject backreferences, lookarounds, atomic/conditional groups, quantified groups, and excessive capture counts.
- Mixed angle/quote named-capture syntaxes in one pattern are explicitly rejected in both schema validation and execution, keeping the supported subset deterministic. Added no runtime capability beyond the existing capture-export contract.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_definitions.ConditionalRegexSchemaTests tests.test_action_execution.ConditionalRegexExecutionTests.test_regex_match_supports_dotnet_named_capture_forms_and_exports_captures tests.test_action_execution.ConditionalRegexExecutionTests.test_regex_match_rejects_unsafe_constructs_at_runtime`.

### P0 Regex validation now accepts safe .NET named captures while rejecting lookarounds — December 30, 2026

- Fail-fast CI reached the conditional-action schema tests and found the regex safety guard rejected every `(?<name>...)` construct because its generic `(?<` lookaround check ran before .NET named-capture normalization. The implementation already intended to support both .NET named-capture spellings, and the tests covered both.
- Narrowed the unsafe-construct guard to reject lookahead `(?=` / `(?!`, lookbehind `(?<=` / `(?<!`, atomic groups, conditionals, and numeric backreferences without rejecting a valid named group. The existing normalization still converts .NET named groups to Python's safe named-group form before compilation.
- Existing regressions cover both accepted named-capture syntaxes and rejected lookarounds/backreferences.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run `python -m unittest tests.test_action_definitions.ConditionalRegexSchemaTests`, then continue fail-fast full-suite execution.

### P0 Dashboard audit accepts the bounded numeric metadata emitted by real workflows — December 30, 2026

- A full Localcast pytest run reached `tests/test_action_audit_privacy.py::ActionAuditPrivacyTests::test_dashboard_workflow_audit_metadata_allowlist_matches_call_sites` and failed because the audit allowlist accepted several numeric fields emitted by current workflows but the value-type validator did not classify them as integers. The first failing call was the recovery metric `checked`; the same omission affected recovery counters, retry/archive counts, journal revisions, restored-record counts, entry/import counts and continuity card counts.
- Added these already-allowlisted metadata keys to the bounded integer/count validation path. They now receive the existing strict integer-type check (booleans excluded) and safe non-negative range validation; arbitrary keys and unbounded values remain rejected.
- This is a production audit-write defect: workflows could complete but then fail to append their audit event when metadata included one of these numeric values.
- Status: IMPLEMENTED — NOT VERIFIED. The failing run on `5c732224e5ed4abbfc0eef0be348aafbb3a8913c` reported 4 passed and 1 failed before reaching the rest of the suite. Re-run the full Localcast pytest suite on the new commit and inspect any subsequent failure before changing status.

### P0 Dashboard audit metadata schema now covers the registered workflow call sites — December 30, 2026

- Audited all 89 statically identifiable `append_audit_event()` call sites in `webapp.py` against the narrow event/metadata allowlists. Several real dashboard workflows would fail after completing their operation because their audit metadata keys were not registered: EventSub recovery counts, model/network settings, viewer-memory operations, invocation archive verification, file-watcher review, Commands/Redeems history and profile imports, and character-continuity saves.
- Registered the bounded metadata fields emitted by those paths with explicit type classes: integer counts/revisions, booleans, digest/hash fields, and bounded enum/text values. Added `event_id` to the raw-identifier sanitizer and `event_id_hash` to the accepted hash schema; raw identifiers remain hashed before persistence.
- Added a regression that writes representative records for every previously missing metadata family and asserts that all dashboard audit events persist. A source scan now reports no statically identifiable call-site metadata keys missing from the allowlist.
- Status: IMPLEMENTED — NOT VERIFIED. Run `python -m unittest tests.test_action_audit_privacy`, then dashboard endpoint tests for the listed workflows. The active Dell1 full-suite run predates this latest audit schema/test change.

### P0 Reward redemption identity filters now share the normalized Twitch display-name bound — December 30, 2026

- The next fail-fast run isolated the remaining invalid filter: the trigger definition validator accepted a 26-character redeemer display name, while EventSub normalization and the Native Action router both enforce a 25-character name bound. This mismatch let a definition save successfully even though the same identity could never pass the runtime matcher.
- Aligned the reward-redemption trigger definition's `user_name` bound to 25 characters. The same workflow now validates reward ID and redemption ID at 64 characters, reward title at 45, and viewer login/display-name identity before matching.
- The invalid-filter regression already covers a 26-character name; it now verifies the definition layer rejects the mismatch rather than deferring failure to runtime.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the focused reward-redemption definition and router tests, then continue fail-fast full-suite execution.

### P0 Native Twitch charity campaign lookup is now configurable in Actions — December 30, 2026

- Audited every registered Native Action sub-action type against the dashboard editor. `twitch.charity.campaign.get` was the one registered backend executor with no dashboard editor. The service already resolves the active campaign for an explicit or connected broadcaster and publishes the campaign object plus individual fields into execution-local variables; the Actions UI did not expose the configuration, leaving this supported read operation inaccessible without editing raw JSON.
- Added a dedicated editor for optional numeric broadcaster ID and output variable prefix, including client-side validation and clear permission/output behavior.
- Added server-side action-definition validation: only the supported configuration keys are accepted, broadcaster ID must be 1–32 decimal digits, and output variable prefix is bounded. The default matches the executor's existing `twitchCharityCampaign` output.
- Added dashboard source-contract and backend definition-validation regressions.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `node --check web/assets/js/app.js`, `python -m unittest tests.test_action_definitions.TwitchCharityCampaignSubactionValidationTests`; then `python -m unittest tests.test_action_definitions`. Tests were not executed in this session. Browser save/reload and a live charity campaign lookup into the configured output variables remain outstanding.

### P0 Twitch custom reward titles are bounded to the documented 45 characters across ingress and trigger matching — December 30, 2026

- Cross-checked the reward-redemption EventSub and Helix contracts. Twitch's Create/Update Custom Rewards API limits reward titles to 45 characters; the action-definition schema, EventSub normalizer, and Native Action trigger matcher now enforce the same bound. Reward and redemption identity filters are bounded to 64 characters at definition save and EventSub normalization; Twitch viewer login/display-name filters and normalized chat/redeemer participant names use the documented 25-character limit. The trigger matcher also rejects overlong configured title/identity filters rather than accepting values the provider cannot produce.
- Redemption status filters are normalized case-insensitively at definition save and matched against Twitch's documented status set. Status type is checked before normalization.
- Added EventSub regression coverage for a 46-character reward title. Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_definitions.ActionDefinitionTests.test_reward_redemption_trigger_filters_are_typed_and_bounded tests.test_action_trigger_router.NativeActionTriggerRouterTests.test_reward_redemption_status_filters_match_case_insensitively tests.test_twitch_eventsub.TwitchEventSubTests.test_reward_redemption_enforces_runtime_field_limits`.

### P0 Native Sub Counter rollover trigger is now configurable and previewable in Actions — December 30, 2026

- Traced the application-owned Sub Counter increment workflow. `action_service.py` emits a local `sub_counter.rollover` event when an increment crosses the configured threshold; the trigger catalogue, definition validator and router already supported the event and its channel/crossing filters. The Actions editor had no dedicated trigger editor or preview mapping, so users could not configure or test this supported workflow through the dashboard.
- Added a dedicated editor for optional channel/account identity and minimum/maximum crossings plus minimum total rollover count. Numeric values are validated as safe bounded positive integers and minimum cannot exceed maximum.
- Added a provider-shaped synthetic preview containing the event's channel ID, post-increment count, rollover count, threshold and crossings. Crucially, preview now labels this application-owned event with provider `local` (platform `twitch`) instead of incorrectly presenting it as a Twitch EventSub delivery.
- Added source-contract regression coverage for editor fields, range validation, event mapping and local provider identity.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `node --check web/assets/js/app.js`; integration commands: `python -m unittest tests.test_action_trigger_router tests.test_action_definitions`. Tests were not executed in this session; browser save/reload and an actual Sub Counter increment crossing a threshold to trigger a downstream action remain outstanding.

### P0 Reward redemption trigger validation now matches Twitch field limits and canonical statuses — December 30, 2026

- Fail-fast CI exposed a stale reward-redemption validation contract. The trigger schema accepted reward titles up to 100 characters although Twitch Channel Points reward titles are bounded to 45; it also compared status values case-sensitively despite the test and dashboard allowing lowercase input.
- The validator now caps `reward_title` at 45 characters, normalizes `unfulfilled` / `fulfilled` / `canceled` to Twitch's uppercase status values, and rejects non-text status values with a controlled `ValueError` rather than leaking an attribute error.
- Added an assertion that the normalized saved trigger contains `UNFULFILLED`. The next Dell1 run is queued after this correction.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the focused reward-redemption validation test, then continue fail-fast full-suite execution.

### P0 Native Twitch AutoMod trigger definitions now validate event-specific filters — December 30, 2026

- Closed the remaining API/backend gap in the AutoMod editor workflow. Trigger definition validation previously fell through to the generic config return for both AutoMod trigger types, so unsupported fields, malformed Twitch identities, invalid levels and hold/update-inappropriate filters could be saved and only fail later at runtime.
- Added explicit schema validation for both event types. Broadcaster/viewer IDs must be decimal Twitch IDs; logins must follow Twitch syntax; message predicates and display names are bounded; hold-only category/level and update-only approved/denied status are enforced as separate schemas.
- Added definition-level positive and negative regressions for both variants.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `python -m unittest tests.test_action_definitions.AutoModTriggerDefinitionValidationTests`, followed by `python -m unittest tests.test_action_definitions`. Tests were not executed in this session.

### P0 Native Twitch AutoMod trigger catalogue now matches editor and router filter contracts — December 30, 2026

- Continued the AutoMod workflow trace from the new Actions editor into the machine-readable trigger catalogue. The catalogue omitted broadcaster/viewer identity and most message predicates that the router already enforces. It also advertised category/level filters and template fields for decision-update events even though normalized update payloads intentionally omit hold-only category/level data.
- Updated the hold catalogue entry with broadcaster/viewer identity, all five message predicates, and hold-only category/level filters. Updated the decision entry with shared identity/message predicates and decision status only; removed misleading update template paths for category/level.
- Added a catalogue contract regression that checks the two event families against their actual router-supported fields and normalized payload shape.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `python -m unittest tests.test_trigger_catalogue.AutoModTriggerCatalogueContractTests`, followed by `python -m unittest tests.test_trigger_catalogue`. Tests were not executed in this session.

### P0 Native Twitch AutoMod message triggers now have usable dashboard filters and provider-shaped previews — December 30, 2026

- Traced both catalogue-supported AutoMod trigger types through the native EventSub subscription, normalizer, provider adapter and trigger router. Backend matching already supported broadcaster and affected-viewer identity, message text predicates, hold category/level, and update decision status. The Actions editor had no dedicated AutoMod branch, leaving these trigger types configurable only through raw JSON.
- Added a dedicated editor for hold and update triggers. Shared filters include broadcaster/viewer identity and message contains/equals/starts-with/ends-with/not-contains. Hold-only filters expose category and bounded integer level (0–100); update-only filters expose approved/denied status. Serialization emits only keys supported by the selected event family.
- Corrected preview fixtures to match normalized contracts. Hold previews include message fragments, message ID, held timestamp, category and level. Update previews omit hold-only fields and include only the decision status. Both use configured message text and status/category/level values.
- Added source-contract regression coverage for editor fields, family-specific serialization and both preview payload shapes.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration commands: `python -m unittest tests.test_action_trigger_router tests.test_twitch_eventsub tests.test_twitch_provider_adapter`. Tests were not executed in this session; browser save/reload and real moderator-scoped AutoMod EventSub delivery remain outstanding.

### P0 Chat-command named argument defaults reject duplicate aliases and escaped control sequences — December 30, 2026

- Fail-fast CI reached the command-trigger definition suite and exposed an invalid-default case that was not rejected. Named argument defaults are normalized case-insensitively; duplicate keys that differ only by case must be rejected rather than silently overwriting one another. Both named and positional defaults now reject escaped newline/carriage-return/tab sequences as well as literal control characters, with bounded values and entry counts retained.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `python -m unittest tests.test_action_definitions.ActionDefinitionTests.test_chat_command_validates_named_argument_defaults tests.test_action_definitions.ActionDefinitionTests.test_chat_command_validates_positional_argument_defaults`. CI job `d81ac6ee0c62def32176cd0023ebebf3` tested the preceding revision.

### P0 Native Twitch chat-settings preview now exercises configured settings — December 30, 2026

- Traced the chat-settings editor filters into the preview fixture. The editor allowed operators to select exact booleans and duration values, but every preview hard-coded settings to disabled/null. Consequently, a saved trigger filtering for enabled follower mode, slow mode, or non-moderator delay was previewed with contradictory values.
- Fixture now uses configured boolean and duration filters, with valid disabled/null defaults for unconstrained values. Includes the native non-moderator chat-delay fields.
- Added a source-contract regression covering representative booleans and all duration fields.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_action_trigger_router tests.test_twitch_eventsub`. Tests were not executed; browser preview and provider delivery remain outstanding.

### P0 Native Twitch chat message moderation preview distinguishes hold from decision update — December 30, 2026

- Traced the Actions editor's two supported variants against `normalize_chat_message_moderation_notification()`. The editor exposed both `channel.chat.user_message_hold` and `channel.chat.user_message_update`, but preview generation always emitted the hold event. The update normalizer requires a valid decision status, which the hold fixture did not contain.
- Preview now honors the configured normalized event type. Decision-update fixtures include the configured moderation status (or a valid approved default); both variants use configured message text and retain the bot identity and message fragments required by the normalizer.
- Added a source-contract regression for event selection and update-only status.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_twitch_eventsub.TwitchChatMessageModerationNormalizationTests tests.test_action_trigger_router`. Tests were not executed in this session; browser preview and real EventSub delivery remain outstanding.

### P0 Native Twitch unban, warning and chat-clear preview variants — December 30, 2026

- Traced the three existing editor workflows against the native EventSub normalizers and trigger router. Each editor exposed both lifecycle variants, but preview generation always used the default event. This meant selecting appeal resolution, warning acknowledgement, or clearing one user's messages still previewed appeal creation, warning send, or whole-chat clear.
- Preview routing now uses the selected normalized EventSub event type. Fixtures reflect the corresponding normalized payload: unban resolution status/text/moderator identity; warning acknowledgement's base participant payload (the normalizer does not add send-only warning details); and target-user identity only for clear-user-messages.
- Added source-contract regression coverage for all three event families and their variant-specific fields.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_action_trigger_router tests.test_twitch_eventsub`. Browser preview execution and real EventSub matching remain outstanding. Tests were not executed in this session.

### P0 Native chat-command viewer identity filters are now accepted and enforced end to end — December 30, 2026

- Fail-fast CI exposed a schema mismatch: `action_definitions.py` validated `user_id`, `user_login`, and `user_name` in the chat-message trigger but omitted them from the chat-command allowlist, despite the validation test and trigger-router contract expecting those filters.
- Added bounded viewer identity fields to chat-command definitions. Twitch user IDs must be decimal IDs; logins are normalized case-insensitively and must follow Twitch login syntax; display names are bounded.
- Updated `NativeActionTriggerRouter` to accept those fields, validate them again at runtime, and apply the existing Twitch identity matcher so a chat command only fires for the configured viewer and the normalized payload actor must match the envelope actor.
- Existing regression `test_chat_command_filters_exact_viewer_identity` exercises matching and mismatching IDs, logins, and display names; definition tests cover accepted and malformed viewer filters.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_definitions.ActionDefinitionTests.test_chat_command_aliases_roles_arguments_and_viewer_identity_are_validated tests.test_action_trigger_router.NativeActionTriggerRouterTests.test_chat_command_filters_exact_viewer_identity`, followed by `python -m unittest tests.test_action_definitions tests.test_action_trigger_router`. CI job `8ef156c8132dc76e63644968eb16afee` tested the preceding revision.

### P0 Dashboard audit allowlist now covers action identities and registered operation events — December 30, 2026

- The first fail-fast CI traceback exposed a concrete dashboard defect: `_append_audit_event_locked()` rejected the privacy-safe `action_id_hash` field even though manual action execution and definition save/duplicate/delete routes emitted it. The event allowlist also omitted many operation names that the dashboard itself calls, including native action definitions, queue policy changes, file watchers, reusable sub-action sets, and Commands/Redeems workflows.
- Added explicit registered event names for the static dashboard audit call sites and known finite dynamic families (membership-group actions, custom-reward actions, and native queue pause/resume). Added allowlisted identity-hash metadata keys and strict 16- or 64-character lowercase hexadecimal validation; raw action identifiers remain rejected.
- Added a regression proving native action-definition audit records accept a hashed identity but reject a raw action ID. The original privacy test's 64-character hash is also accepted.
- Extended the public audit boundary to hash known raw identifiers (character/profile/channel/reward/redemption/path/checkpoint/user/group/set/action IDs and names) before either ordinary or recovery audit persistence. The allowlist now validates privacy-preserving hashes, SHA-256 fingerprints, bounded aggregate counts, strict booleans, bounded migration labels, and finite status/kind/reason/backend values; empty non-object metadata no longer bypasses object validation.
- Remaining verification is endpoint-level: exercise each registered dashboard audit event and confirm that no mutation reports failure after committing solely because its audit record was rejected.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_audit_privacy`, then dashboard API tests covering action definitions, file watchers, reusable sets, memberships, rewards, and Commands/Redeems. CI job `8ef156c8132dc76e63644968eb16afee` is testing the preceding revision; the new privacy regression is on the current `develop` head.

### P0 Native Twitch moderation trigger previews honor configured lifecycle — December 30, 2026

- Traced the new moderator/VIP/Shield Mode/suspicious-user editor settings through the preview builder. The editor persisted lifecycle choices, but preview generation always used the default event variant. A configured remove/end/update trigger was therefore previewed as add/begin/message, so preview feedback did not represent the saved workflow. Suspicious-user preview fixtures also ignored configured treatment and classification filters, and Shield Mode end previews omitted the end timestamp.
- Updated preview event selection to use the configured lifecycle suffix for moderator, VIP, Shield Mode and suspicious-user triggers. Shield Mode end fixtures now include `ended_at`; suspicious-user fixtures incorporate configured status, message text and classification predicates so the sample can exercise the chosen filters.
- Added a source-contract regression for lifecycle routing and configured fixture fields.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_action_trigger_router`. Browser preview execution and real EventSub matching remain outstanding. Tests were not executed in this session.

### P0 Native Twitch moderation role and suspicious-user trigger configuration — December 30, 2026

- Traced the moderator, VIP, Shield Mode and suspicious-user triggers through catalogue definitions and the native router. The router already accepted lifecycle filters, affected-user/moderator identity, low-trust status, moderator-only message matching and classification predicates, but the Actions editor did not expose dedicated configuration for any of these four trigger types. As a result, catalogue-visible native moderation triggers were largely unusable beyond their defaults.
- Added lifecycle selectors and identity filters for moderator add/remove, VIP add/remove and Shield Mode begin/end. Added suspicious-user message/update selection, treatment status, user identity, moderator-only message matching, exact classification and any/all/none classification lists. Classification list input is normalized and validated before save.
- Added source-contract regression coverage for all four editor branches and their supported filter keys.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_action_trigger_router`. Browser save/reload and real moderator-scope EventSub delivery remain outstanding. Tests were not executed in this session.

### P0 Native Twitch dedicated subscription gift trigger configuration — December 30, 2026

- Traced the three dedicated catalogue trigger types through the catalogue, native router aliases and dashboard editor. The router already supports individual gift recipients (`channel.subscribe` with `is_gift=true`), gift-batch events (`channel.subscription.gift`) and Pay It Forward notice variants. The catalogue exposed all three, but the Actions editor had no dedicated branches; new definitions therefore had no usable controls for recipient/gifter identity, tier or batch-size constraints.
- Added recipient identity and tier configuration for Gift Subscription; gifter identity, tier and validated inclusive minimum/maximum batch counts for Gift Bomb; and clear event semantics for Pay It Forward. Existing configuration is read back into each editor and serialized using the router's supported keys.
- Added a source-contract regression for all three editor branches.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; integration command: `python -m unittest tests.test_action_trigger_router`. Browser save/reload and real EventSub matching remain outstanding. Tests were not executed in this session.

### P0 Stop request now fences event admission and every final output boundary — December 30, 2026

- Found a lifecycle race in which `stop()` waited to acquire the event-execution lock before publishing `stop_event`. An event consumer blocked on reply/action/command queue capacity could therefore prevent Stop from publishing cancellation, while background reply or Twitch mutation workers could still pass final checks during the wait.
- Added an early `_stop_requested` signal, set before Stop waits for the execution fence and cleared only when a new runtime session starts. Event admission, event-consumer waits, command/redeem backpressure, Native Action admission, reply-queue backpressure, inference startup, chat output, action output, and native Twitch mutation session checks now treat this signal as a terminal stop fence.
- Reply-queue waits and action/command admission waits observe the signal and release the event consumer, preventing Stop from deadlocking behind a saturated downstream queue. Final provider-effect checks also reject work during the interval before `stop_event` is committed. A Twitch mutation whose request was already in flight is reported as an unknown outcome rather than misclassified as never dispatched.
- Added regression coverage for early Stop output interlocks, reply-queue wait interruption, and native Twitch mutation outcome classification.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_stop_request_blocks_native_action_and_chat_output_before_stop_event tests.test_headless_runtime.HeadlessRuntimeTests.test_reply_queue_backpressure_is_interruptible_by_stop_request`, followed by `python -m unittest tests.test_headless_runtime tests.test_action_service`. The current CI job predates this fix.

### P0 Native Twitch subscription trigger catalogue exposes only real normalized EventSub variants — December 30, 2026

- Re-audited the actual `develop` branch after the prior editor correction. The Actions editor listed the four native normalized subscription variants, but the machine-readable trigger catalogue still advertised three synthetic variants (`community_gift`, `gift_upgrade`, `prime_upgrade`) that the native EventSub adapter never emits. This made the catalogue disagree with the actual provider contract and could mislead API consumers or catalogue-driven clients.
- Updated the catalogue's `channel.subscription.event_types` choices to the four native normalized EventSub event types: `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message`, and `channel.subscription.end`.
- Added a regression asserting the exact published choices and rejecting the stale synthetic names.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_trigger_catalogue.NativeSubscriptionCatalogueEventTypeTests` and `python -m unittest tests.test_trigger_catalogue`. Tests were not executed in this session.

### P0 Addressed Twitch chat replies now backpressure on a full inference queue — December 30, 2026

- Traced the final chat-ingress path through `HeadlessChatbotRuntime._handle_event()` to `_queue_reply()`. The runtime previously returned `False` and discarded an addressed message as soon as the bounded reply queue reached the configured `max_pending_replies` limit. EventSub had already received a successful callback result because the message was admitted to the earlier runtime event queue.
- `_queue_reply()` now retains the current message while waiting on the reply queue's `not_full` condition, rechecking session generation and stop state before admission. This applies backpressure to the runtime event consumer so the upstream bounded event queue fills and the EventSub callback can use its retryable pending-admission path for subsequent messages. If the reply worker is unavailable, the message is rejected with a specific output diagnostic instead of waiting forever.
- Added an interruptible `_stop_requested` signal that is published before Stop waits for the event-execution fence. A producer blocked on reply capacity exits promptly when Stop is requested, avoiding a shutdown deadlock.
- Added regressions for capacity release, preserved reply admission, and Stop interruption.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_reply_queue_waits_for_capacity_without_dropping_admitted_chat tests.test_headless_runtime.HeadlessRuntimeTests.test_reply_queue_backpressure_is_interruptible_by_stop_request tests.test_headless_runtime.HeadlessRuntimeTests.test_reply_queue_enforces_configured_limit_across_concurrent_producers`, followed by `python -m unittest tests.test_headless_runtime`. The current CI job predates this fix.

### P0 Native Twitch Shoutout dual-direction filter execution — December 30, 2026

- End-to-end trace of the new dashboard configuration exposed a backend matching defect: when a trigger subscribed to both `create` and `receive`, configuring the target identity for create and source identity for receive caused both variants to fail. The matcher previously attempted to match all three direction-specific identity groups against every event, although Twitch payloads intentionally omit the opposite-direction fields.
- Updated matching to apply target + moderator identity filters only to create events and source identity filters only to receive events. Configured filters remain strict on their applicable event direction.
- Added router integration regressions proving a single dual-direction trigger can carry both identity configurations and match both payload shapes, while mismatches on the applicable direction still reject.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_trigger_router.TwitchShoutoutDirectionalIdentityConfigurationTests` and `python -m unittest tests.test_action_trigger_router`. Tests were not executed in this session; no local checkout/Python test environment is available.

### P0 Native Twitch Shoutout trigger editor and directional previews — December 30, 2026

- Traced native Shoutout EventSub normalization and router matching. The backend supports create/receive variants, direction-specific source/target identities, moderator identity on create, and viewer-count bounds. The dashboard had only a generic create-shaped preview and no dedicated editor; its legacy preview keys did not match the router's supported identity filter keys.
- Added a dedicated editor for both event variants, exact source/target/moderator identity filters, and inclusive minimum/maximum viewer bounds with integer/range validation. Preview now selects the requested event family and emits the correct directional Twitch payload: create includes target and moderator fields; receive includes source fields and omits create-only fields.
- Added source-contract regressions for all filters and directional preview behavior.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `node --check web/assets/js/app.js`, and `python -m unittest tests.test_action_trigger_router`. Browser verification must save/reload create and receive filters and test matching with real normalized events. No tests or browser checks were executed in this session.

### P0 Native Actions event dispatch retries bounded scheduler saturation — December 30, 2026

- Traced `NativeActionService.dispatch_event()` through `_dispatch_event_snapshot()` to `ActionQueueScheduler.submit()`. The scheduler already supported blocking admission, but provider-triggered actions used its nonblocking default. On queue saturation, the router released unadmitted action claims and raised; the runtime logged a failure and discarded the already-acknowledged provider event. If several actions matched, earlier actions could already have been admitted, so the old runtime message incorrectly implied that nothing was queued.
- Added an optional, validated event-level queue-wait budget to `NativeActionService.dispatch_event()`. One monotonic deadline is shared across every matched action and passed to the scheduler's existing condition-based blocking admission. The runtime retries the same normalized delivery after retryable queue timeouts for up to 30 seconds; durable trigger claims and scheduler idempotency keys keep previously admitted actions from being repeated. Terminal scheduler-history exhaustion is explicitly marked non-retryable.
- Updated failure reporting to state that admission was incomplete and earlier matched actions may already be running, rather than claiming that the whole event was not queued.
- Added regressions for scheduler blocking arguments, runtime retry of the same provider delivery, and terminal queue failure reporting.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_service.OfflineLifecycleExecutionPolicyTests.test_event_dispatch_passes_one_bounded_queue_wait_budget_to_scheduler`, `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_native_action_queue_saturation_retries_same_delivery tests.test_headless_runtime.HeadlessRuntimeTests.test_native_action_queue_admission_failure_is_reported_as_action_activity`, followed by `python -m unittest tests.test_action_queue tests.test_action_service tests.test_headless_runtime`. The current CI job predates this fix.

### P0 Native Twitch Shared Chat trigger editor and preview — December 30, 2026

- Traced Shared Chat EventSub normalization and router matching. The backend supports begin/update/end, host broadcaster identity, participant identity matching against the session participant list, and a minimum participant threshold; the dashboard exposed the trigger type but had no dedicated filter editor or event-specific preview.
- Added the full editor for event family, host identity, participant identity and minimum participant count, with bounded integer validation. Added synthetic provider-shaped begin/update/end payloads; end events correctly omit the active participants list, while begin/update carry participant records.
- Added regression coverage for all editor filters and preview payload distinctions.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `node --check web/assets/js/app.js`, and `python -m unittest tests.test_action_trigger_router`. Browser verification must save/reload each event family and confirm participant filters against a session containing multiple broadcasters. No tests or browser checks were executed in this session.

### P0 Native Twitch Guest Star trigger is configurable and previewable in Actions — December 30, 2026

- Traced the supported Guest Star EventSub path from provider normalization through router filtering and the Actions dashboard. The native provider and router support session begin/end, guest updates and settings updates, with filters for session/guest identity, guest state/slot, layout, slot count and settings flags; the editor had no Guest Star-specific configuration or preview support.
- Added a dedicated editor for all four normalized event families and the router's supported filter keys. Slot count is validated as an integer from 1 to 6; settings flags preserve explicit true/false values. Added provider-shaped synthetic preview fixtures for session begin/end, guest update (including nullable-schema companion fields) and settings update.
- Added source-contract regressions for editor fields and preview event shapes.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `node --check web/assets/js/app.js`, and `python -m unittest tests.test_action_trigger_router`. Browser verification must save/reload each event filter and exercise all four synthetic event variants. No tests or browser checks were executed in this session.

### P0 Native Commands & Redeems queue saturation now applies upstream backpressure — December 30, 2026

- Traced native chat-command and reward-redemption dispatch after the provider callback has already admitted the normalized event to the runtime event queue. A second bounded `BoundedDispatchQueue` could return `queue_full`; the runtime then logged and discarded the already-acknowledged event. The durable dedupe claim was correctly released, but EventSub could not retry because its callback had already succeeded at the earlier runtime-queue boundary.
- Added a condition-based `wait_for_capacity()` to the bounded dispatch queue and exposed it through `NativeDispatchService`. The runtime now retries the same verified delivery identity while queue capacity is saturated, rechecking session generation and stop state on every attempt. This holds the event consumer at the admission boundary, allowing the upstream runtime queue to fill and EventSub's existing bounded pending-admission path to apply backpressure to subsequent events. It checks queue capacity before submitting so ordinary waits are not counted as dropped events; a concurrent producer race is retried after the capacity notification. If the dispatch worker pool has no live consumers, admission fails explicitly as `dispatch_workers_unavailable` instead of spinning.
- Applied the same helper to native chat commands and reward-redemption creation. Redemption status updates use their separate status ledger path and are unchanged.
- Added queue-capacity wait/timeout coverage and a runtime regression proving a chat command rejected once as `queue_full` is retried with the identical EventSub delivery ID and admitted after capacity opens. Also corrected two native chat-command test fixtures to include the explicit broadcaster `account_id` required by the normalized-event contract.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_command_redeem_queue.BoundedDispatchQueueTests.test_wait_for_capacity_observes_full_queue_and_consumer_dequeue`, `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_command_admission_waits_for_dispatch_capacity tests.test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_chat_message_routes_custom_prefix_into_command_dispatch tests.test_headless_runtime.HeadlessRuntimeTests.test_native_twitch_command_permission_is_rechecked_before_handler`, followed by `python -m unittest tests.test_command_redeem_queue tests.test_command_redeem_service tests.test_headless_runtime`. The current CI job predates this fix.

### P0 Native Twitch chat-notification trigger preview uses the configured notice filters — December 30, 2026

- Traced the Actions editor's synthetic preview path for `channel.chat.notification`. The editor persisted exact notice types, anonymity, tier, gift/upgrade state and subscriber/gifter identities, but the preview fixture always emitted `notice_type: "announcement"` and omitted the configured notice metadata. A subscription trigger configured for `sub`, gift, upgrade or participant filters could therefore report NO MATCH against its own generated preview, making the test workflow misleading.
- Updated the synthetic EventSub fixture to derive its notice type and supported filter fields from the saved editor configuration, including anonymous notices and subscriber/gifter identity. The preview remains synthetic and does not enqueue or execute an action.
- Added a regression to `tests/test_action_editor_coverage.js` asserting that all supported chat-notification filter values feed the preview fixture.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js` and `node --check web/assets/js/app.js`; then browser-verify at least a subscription notice, anonymous notice and paid/Prime upgrade filter. No tests or browser checks were executed in this session.

### P0 Native Twitch Cheer trigger is configurable in the Actions dashboard — December 30, 2026

- Audited the normalized Twitch trigger catalogue against the Actions trigger editor. The router already matched `channel.cheer` and supported broadcaster/cheerer identity, message substring and inclusive minimum/maximum bit filters, but the dashboard had no Cheer-specific configuration branch. Operators could add a Cheer trigger but could not configure the filters the backend supports.
- Added a dedicated Cheer editor with broadcaster and cheerer identity fields, message matching, and bounded whole-number bit thresholds. Anonymous cheers are explicitly accounted for: identity filters remain optional because anonymous deliveries have no user identity. Serialization uses only keys accepted by `NativeActionTriggerRouter`, and rejects invalid ranges before save.
- Added a source-contract regression for the editor fields, supported keys and bit-range validation.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `node --test tests/test_action_editor_coverage.js`, `python -m unittest tests.test_action_trigger_router`, then `node --check web/assets/js/app.js`. Browser verification must create a Cheer trigger, save/reload its filters, and preview both anonymous and identified cheer events. None of these checks were executed in this session.

### P0 Native Twitch redemption operations preserve confirmed outcomes when local audit storage fails — December 30, 2026

- Traced redemption status changes, status recovery checks and pending-delivery recovery retries from the Commands & Redeems dashboard through the authenticated API to the native Twitch adapter.
- Found that each provider operation could succeed before its follow-up local `append_audit_event()` write. A filesystem error then escaped the route as an HTTP failure, even though Twitch had already changed or confirmed the redemption. This was especially unsafe for fulfil/cancel because the dashboard treated the operation as unacknowledged and initiated status recovery.
- Added a best-effort audit boundary for redemption operations. The API now returns the confirmed provider result plus `audit_recorded` independently; audit failures are logged and surfaced as warnings without misreporting provider state. The dashboard carries this warning through single fulfil/cancel, bulk operations and status verification.
- Added focused regressions for audit persistence failure, exact metadata recording, API result/audit separation and dashboard feedback.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_webapp.TwitchRedemptionMutationAuditTests`, then `python -m unittest tests.test_webapp.NativeCommandRedeemWorkspaceIntegrationTests tests.test_webapp`. Run `node --check web/assets/js/commands-redeems.js` and browser-verify single and bulk fulfil/cancel plus Verify status with audit storage forced unavailable. Tests and browser verification were not executed in this session.

### P0 Native Twitch provider preserves retryable EventSub queue rejections — December 30, 2026

- Traced EventSub's explicit admission contract through `TwitchEventSubWebSocketClient._handle_frame()`, `NativeTwitchProviderAdapter._receive_normalized_event()`, and `HeadlessChatbotRuntime.queue_normalized_provider_event()`. The runtime returns `False` only when it has not admitted an event (for example, both bounded queue tiers are exhausted or the runtime generation is stale). EventSub treats that exact result as safe no-admission and retains the delivery for bounded retry.
- The adapter converted every `False` result into `RuntimeError`. EventSub therefore classified a known no-admission result as an ambiguous callback failure, marked the provider delivery terminal, and suppressed its retry. This defeated the transport's pending-admission recovery path precisely under queue pressure.
- The adapter now propagates explicit `False` results for ordinary events and redemption events. Redemption reservations are removed before returning `False`, so no status ledger is committed for work the runtime did not admit. Raised callback exceptions still propagate as ambiguous failures; successful admissions still persist the redemption ledger after runtime admission.
- Updated adapter regressions to assert the retryable `False` contract and corrected an inconsistent attempt-count assertion in the adjacent raised-exception regression.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_twitch_provider_adapter.NativeTwitchProviderAdapterTests.test_false_runtime_admission_propagates_chat_rejection_for_retry`, `python -m unittest tests.test_twitch_provider_adapter tests.test_twitch_eventsub_delivery_retry`, followed by `python -m unittest tests.test_twitch_eventsub tests.test_headless_runtime`. The current CI run predates this fix.

### P0 Native Twitch chat ingress accepts documented GIF message fragments — December 30, 2026

- Compared `normalize_chat_notification()` with Twitch's current `channel.chat.message` EventSub reference. Twitch documents five fragment types: `text`, `cheermote`, `emote`, `mention`, and `gif`. The normalizer accepted only the first four, so a valid chat message containing a GIF fragment was rejected before runtime admission. This could silently discard an otherwise valid incoming chat event.
- Added `gif` to the accepted fragment-type set. The existing strict fragment JSON validation, UTF-8/size bounds, and preservation behavior still apply to GIF metadata.
- Extended `test_chat_notification_preserves_typed_message_fragments` with a documented GIF fragment and its ID/URL metadata.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `python -m unittest tests.test_twitch_eventsub.TwitchEventSubTests.test_chat_notification_preserves_typed_message_fragments tests.test_twitch_eventsub.TwitchEventSubTests.test_chat_notification_rejects_malformed_or_oversized_fragments`, followed by `python -m unittest tests.test_twitch_eventsub` and the focused native chat ingress/runtime tests. The full CI job currently running predates this fix.

### P0 Native Twitch chat-notification trigger editor exposes actual EventSub notice filters — December 30, 2026

- Traced native chat notice delivery from `twitch_provider_adapter.py` through the `ChatNotification` runtime payload and `channel.chat.notification` trigger matcher.
- Found that the backend already normalized and matched a broad set of Twitch notice types (subscription, gift/paid/Prime upgrades, pay-it-forward, shared-chat notices, raid, charity and other chat notices), and supported anonymity, tier, gift/upgrade state and participant identity filters. The Actions editor had no `channel.chat.notification` configuration branch, so operators could add the trigger but could not configure any of these filters in the dashboard.
- Added a dedicated editor with a multi-select of exact Twitch notice types, chatter anonymity, subscription tier, gift/upgrade flags, upgrade type, subscriber identity and gifter identity. `readConfig()` persists supported values using the same keys consumed by the existing router.
- Added a dashboard source-contract regression covering the notice catalogue, filter controls and config serialization.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `node --test tests/test_action_editor_coverage.js`. Then run `python -m unittest tests.test_action_trigger_router` and browser-verify selecting notice types and participant filters, saving, reloading, and previewing a synthetic notice. No tests were executed in this session.

### P0 Correct native Twitch subscription trigger catalogue to match actual EventSub contracts — December 30, 2026

- Re-audited the previous subscription-editor change against the actual native adapter output boundary rather than the trigger router's synthetic acceptance map.
- Found that the three recently exposed values — `channel.subscription.community_gift`, `channel.subscription.gift_upgrade` and `channel.subscription.prime_upgrade` — are not Twitch EventSub subscription event types and are never emitted by `twitch_provider_adapter.py`. The adapter normalizes only `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end`. The router had incorrectly accepted the three synthetic names, so the prior editor expansion advertised filters that could never match a real native delivery.
- Removed the unsupported event aliases from the router and removed them from the dashboard selector. The editor now exposes only the four event types actually normalized by the native adapter.
- Replaced the prior synthetic-variant routing regression with coverage asserting the four real normalized variants match and the three unsupported names do not. Updated the dashboard contract test to enforce the same provider-backed catalogue.
- This supersedes the earlier roadmap entry claiming seven normalized variants. The earlier implementation was a false capability and is not considered complete.
- Status: IMPLEMENTED — NOT VERIFIED. Required commands: `python -m unittest tests.test_action_trigger_router` and `node --test tests/test_action_editor_coverage.js`. Then browser-check the four real options and save/reload behavior. Tests were not executed in this session.

### P0 Native Twitch subscription trigger editor exposes all normalized EventSub variants — December 30, 2026

- Traced subscription trigger configuration from the Actions editor through `channel.subscription` matching in `action_trigger_router.py` and the normalized EventSub event map.
- Found that the editor's event-type selector exposed only new subscriptions, gift subscriptions, resubscription messages and subscription ends. The backend and trigger catalogue already supported community gift batches, gift upgrades and Prime upgrades, but an operator could not select those three event types when narrowing a subscription trigger. This made a valid native Twitch filter impossible to configure through the UI.
- Added all three missing normalized event values to the selector and increased its visible size to show all seven supported choices. Existing `readConfig()` continues to persist the selected exact event names; no backend behavior or matching semantics were changed.
- Added a dashboard contract regression asserting all seven event types are selectable and visible.
- Status: IMPLEMENTED — NOT VERIFIED. Required command: `node --test tests/test_action_editor_coverage.js`. Then run the focused trigger routing suite: `python -m unittest tests.test_action_trigger_router`. Browser verification should create a subscription trigger, select each of the three newly exposed variants, save, reload, and confirm the selections persist. Tests were not executed in this session.

### P0 Native Twitch reward management preserves confirmed provider mutations when local audit storage fails — December 30, 2026

- Traced the dashboard's create/update/delete reward workflow from `commands-redeems.js` through `/api/v1/commands-redeems/rewards` to the native Twitch adapter and back to the frontend.
- Found that Twitch could successfully create, update, or delete a reward, after which `append_audit_event()` could raise a local filesystem error. The route then returned an HTTP failure even though the remote mutation was already committed, leaving the operator with a misleading failure and encouraging an unsafe duplicate retry.
- Added a best-effort post-mutation audit boundary. The API now returns the confirmed Twitch result with `audit_recorded: false` when local audit persistence fails, and logs the audit failure. Provider mutation failures retain their existing error handling; audit failure is not misrepresented as provider failure.
- Updated the reward manager to display a clear warning after confirmed create/update/delete operations when local audit persistence failed, rather than silently discarding the API's audit-health field.
- Added focused tests for successful audit recording, audit storage failure, the route's separate provider-result/audit-health response, and frontend warning feedback.
- Status: IMPLEMENTED — NOT VERIFIED. Required host command: `python -m unittest tests.test_webapp.TwitchRewardMutationAuditTests`, followed by `python -m unittest tests.test_webapp.NativeCommandRedeemWorkspaceIntegrationTests tests.test_webapp`. No test execution is claimed because this session has no repository checkout or Python test environment.

### P0 Native Action chat delivery preserves process-control exceptions — December 30, 2026

- Traced native `chat.send` and `chat.reply` execution from the action executor to the injected provider sender. The executor intentionally converts ordinary transport exceptions to an `unknown` delivery outcome because Twitch may have accepted a public message before acknowledgement failed. However, the catch used `BaseException`, so `KeyboardInterrupt` and `SystemExit` were also swallowed and converted into an ordinary failed action, blocking operator interruption and orderly process shutdown.
- Narrowed the boundary to `Exception`. Ordinary transport failures still produce the existing non-retryable unknown outcome; process-control exceptions now propagate to the worker/runtime lifecycle.
- Added `NativeActionServiceTests.test_chat_send_preserves_process_control_exceptions` for both `KeyboardInterrupt` and `SystemExit`.
- Status: IMPLEMENTED — NOT VERIFIED. Required host command: `python -m unittest tests.test_action_service.NativeActionServiceTests.test_chat_send_preserves_process_control_exceptions`, then `python -m unittest tests.test_action_service`. No test execution is claimed because this session has no repository checkout/Python test environment.

### P1 Sub-counter persistence rejects excessively nested JSON with a domain error — December 30, 2026

- Traced the application-owned sub-counter read path from the action/API store into `SubCounterStore._read()`. The file is size-bounded, but a small JSON document can still exceed Python's decoder recursion limit. The previous direct `json.loads()` call leaked `RecursionError` instead of returning the store's documented invalid-data failure, unlike the membership-group store's bounded malformed-state handling.
- Wrapped UTF-8 decoding and JSON parsing failures (`UnicodeDecodeError`, `JSONDecodeError`, `RecursionError`) as the stable `ValueError("Sub-counter data is invalid.")` domain error. This preserves fail-closed behavior and prevents pathological persisted state from escaping as an unclassified runtime exception.
- Added `SubCounterScopeTests.test_excessively_nested_sub_counter_json_is_reported_as_invalid`.
- Status: IMPLEMENTED — NOT VERIFIED. Required host command: `python -m unittest tests.test_sub_counter.SubCounterScopeTests.test_excessively_nested_sub_counter_json_is_reported_as_invalid`, then `python -m unittest tests.test_sub_counter`. No test execution is claimed: the current session has no repository checkout, and outbound GitHub access from the container is unavailable.

### P0 llama.cpp readiness contains recursive model-inventory decode failures — December 30, 2026

- Traced dashboard/runtime readiness through `llama_check()`: it first confirms the llama.cpp `/health` endpoint, then decodes `/v1/models`. The existing error boundary handled request, JSON-value and type errors, but not `RecursionError`. A pathological deeply nested model-inventory response could therefore escape the diagnostics function and break whichever dashboard/API request was collecting readiness, despite the health endpoint having succeeded.
- Added a dedicated `RecursionError` boundary. The service remains reported as reachable, but readiness is `degraded`, the model list is empty, and the detail is bounded and actionable. No model is falsely reported ready.
- Added `LlamaReadinessTests.test_reports_degraded_when_model_inventory_json_exceeds_recursion_limit`.
- Status: IMPLEMENTED — NOT VERIFIED. Required host command: `python -m unittest tests.test_webapp.LlamaReadinessTests.test_reports_degraded_when_model_inventory_json_exceeds_recursion_limit`, followed by `python -m unittest tests.test_webapp.LlamaReadinessTests` and the broader webapp suite. Tests could not execute in this session because the repository working tree and Python test environment are not mounted.

### P0 Core llama.cpp inference rejects arbitrarily large integer timeouts without conversion overflow — December 30, 2026

- Traced timeout validation in `llama_chat_completion()`. The previous finite-value check called `math.isfinite(timeout)` for both integers and floats. Python converts integers to float for this operation, so a sufficiently large integer raised `OverflowError` before the intended bounded-timeout `ValueError` contract could run.
- Removed the unnecessary float conversion. The existing numeric type check and inclusive 1–600 range comparison reject oversized integers, NaN and infinities without network access; booleans remain explicitly rejected.
- Added an oversized-integer regression (`10 ** 10000`) to `test_completion_rejects_invalid_timeouts_before_network_request`.
- Status: IMPLEMENTED — NOT VERIFIED. Required host command: `python -m unittest tests.test_llama_runtime.LlamaRuntimeTests.test_completion_rejects_invalid_timeouts_before_network_request`, followed by `python -m unittest tests.test_llama_runtime` and the relevant headless-runtime inference tests. Tests were not executable in this session because no repository working tree or Python project environment is mounted.

### P0 Core llama.cpp inference validates timeout contract before network access — December 30, 2026

- Traced runtime inference from `HeadlessChatbotRuntime._llama_inference()` into `llama_chat_completion()` and the shared runtime settings contract. The settings validator constrains `request_timeout` to 1–600 seconds, but the lower-level inference client accepted arbitrary values and passed them directly to Requests. Direct callers and future call paths could therefore pass booleans, strings, negative values, NaN, infinity, or unbounded values, causing late transport exceptions or invalid socket timeouts instead of a deterministic configuration error.
- `llama_chat_completion()` now enforces the same finite 1–600 second bounds before URL validation or any HTTP request, while preserving finite fractional timeouts for the smoke-test/helper API. Added regressions for invalid types/ranges/non-finite values (asserting no request is sent) and a valid fractional timeout.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_llama_runtime.LlamaRuntimeTests.test_completion_rejects_invalid_timeouts_before_network_request tests.test_llama_runtime.LlamaRuntimeTests.test_completion_accepts_finite_fractional_timeout_within_runtime_bounds`, followed by `python -m unittest tests.test_llama_runtime` and the runtime inference tests in `tests.test_headless_runtime`.

### P1 Commands & Redeems event-roll identity enforces canonical UTF-8 byte bounds — December 30, 2026

- Traced event identity validation at both the service admission boundary and `EventRollStore.values_for_event()`. The service already restricts provider delivery IDs to plain strings of at most 256 UTF-8 bytes, but the public roll-store method independently accepted `str` subclasses and measured the 256-character limit in code points. A direct caller could therefore generate/store rolls under an identity that the authoritative dispatch path would reject, and multibyte IDs could exceed the intended storage/key bound while appearing within the character limit.
- The roll store now requires an exact built-in `str`, validates strict UTF-8 encoding and enforces the same 256-byte limit as service admission before any cache access or random generation. Extended the existing event-ID regression with a 258-byte multibyte ID and a `str` subclass; the existing valid-ID retry assertion remains.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_event_roll_cache_rejects_control_and_unencodable_event_ids`, followed by `python -m unittest tests.test_command_redeem_profiles` and `python -m unittest tests.test_command_redeem_service`.

### P1 Commands & Redeems event-roll cache preserves retry identity after post-replace directory fsync failure — December 30, 2026

- Followed `EventRollStore.values_for_event()` through the cross-process lock, cache lookup, random generation, atomic `_write()` replacement and retry lookup. Unlike the adjacent `ProfileStore`, the event-roll writer still propagated a parent-directory `fsync()` failure after `os.replace()` had committed the generated roll. The first dispatch could therefore be reported as failed while the roll was already present; a retry would happen to reuse it, but the caller received an ambiguous exception and could not distinguish a committed cache update from a pre-commit failure.
- The event-roll writer now emits a `RuntimeWarning` for directory-sync failure after replacement and returns normally, preserving the already committed event-scoped random values. File write/fsync and replacement failures remain hard failures. Added a regression which fails only the directory fsync and verifies the subsequent retry returns the exact persisted roll without invoking the random generator again.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_event_roll_directory_fsync_failure_keeps_committed_retry_value`, followed by `python -m unittest tests.test_command_redeem_profiles` and command/redeem dispatch integration tests.

### P1 Commands & Redeems profile save reports post-replace durability uncertainty without masking commit — December 30, 2026

- Traced `ProfileStore.save()` through `_write()`. The profile document is atomically committed by `os.replace()`, but on POSIX a subsequent parent-directory `fsync()` failure propagated as an ordinary write failure. The API caller could therefore be told the save failed even though the new profile and revision were already visible on disk; retrying with the old revision then produced a conflict. This was an ambiguous-success contract defect in the dashboard profile workflow.
- `_write()` now treats directory-fsync failure after successful replacement as durability uncertainty: it emits a `RuntimeWarning` and returns success, matching the membership store's established post-replace behavior. File write/fsync and `os.replace()` failures still propagate as genuine pre-commit failures. Added a regression that fails only the second fsync, asserts the warning, verifies `save()` returns revision 1, and reloads the committed profile from disk.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_profile_store_directory_fsync_failure_reports_uncertain_durability_after_commit`, followed by `python -m unittest tests.test_command_redeem_profiles` and command/redeem dashboard integration tests.

### P1 Membership group store rejects unencodable Unicode before persistence — December 30, 2026

- Traced membership-group writes from `create_group()` and `add_member()` through `_value()` into `_save()`. The validator normalized text and rejected control characters but allowed lone UTF-16 surrogate code points. `_save()` writes JSON with `ensure_ascii=False` through a UTF-8 text stream, so these accepted values later raised `UnicodeEncodeError` during persistence rather than being rejected as invalid input. Persisted JSON containing an escaped lone surrogate also passed JSON decoding and was not rejected by `_load()`'s `_value()` validation.
- `_value()` now verifies UTF-8 encodability and normalizes `UnicodeEncodeError` into the field's existing `ValueError` validation contract. Added regressions for a lone-surrogate group name, member display name, and persisted group name; write-path tests assert the member was not partially added.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_membership_groups.MembershipGroupTests.test_unencodable_unicode_is_rejected_before_membership_persistence tests.test_membership_groups.MembershipGroupTests.test_persisted_unencodable_group_name_is_rejected`, followed by `python -m unittest tests.test_membership_groups`.

### P0 Native Twitch addressed-reply queue freezes mutable settings snapshot — December 30, 2026

- Traced addressed chat reply admission through `_queue_reply()` into `_reply_worker_loop()` and `_generate_and_send()`. The queue stored the exact dictionary returned by `settings_provider()`. If that provider exposed a shared mutable settings object, dashboard edits or another in-process writer after queue admission could rewrite the already-admitted reply's prompt, chat-output permission and other generation settings before the worker consumed it. This violated the queue's intended point-in-time admission snapshot.
- `_queue_reply()` now deep-copies the freshly validated settings dictionary before evaluating admission policy and storing it. Snapshot failures fail closed with bounded output diagnostics/activity and do not enqueue the reply. Added a regression that mutates nested prompt/trait settings and output permission after admission, then verifies the queued work retains the original values.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_reply_queue_freezes_nested_settings_at_admission`, followed by `python -m unittest tests.test_headless_runtime`. Verify dashboard edits concurrent with a queued addressed reply on the project host before claiming the end-to-end reply workflow complete.

### P0 Native Twitch chat action context excludes raw provider payload aliases at every depth — December 30, 2026

- Re-traced `_handle_event()`'s normalized `channel.chat.message` projection. The existing projection removed `raw_payload` aliases only from `reply_data`; the general top-level provider-data copy and recursively cleaned nested objects still admitted `raw_payload`, `rawPayload`, and `Raw-Payload` fields into user-configurable Native Actions. These fields are transport/debug envelopes, not supported action context, and can carry opaque provider payloads beyond the explicitly projected chat fields.
- Added a shared alias detector and applied it recursively in `_strip_sensitive_provider_fields`, to the top-level provider-data projection, and to `reply_data`. Ordinary provider context remains preserved; credential filtering remains unchanged. Extended the chat-action projection regression with top-level and nested raw-payload aliases while asserting safe sibling fields remain.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_native_chat_action_event_preserves_reply_badges_and_roles`, followed by `python -m unittest tests.test_headless_runtime`. No live Twitch delivery or outbound action execution is claimed.

### P1 Commands & Redeems post-admission history preserves process-control exceptions — December 30, 2026

- Rechecked the committed service regression `test_process_control_exception_from_history_write_is_not_swallowed` against production. The test explicitly expected `SystemExit` to propagate, but `NativeDispatchService._submit_locked()` caught `BaseException` around the optional history append and silently returned a successful admission result. This was a real test/implementation contract contradiction in a user-facing dispatch path.
- Narrowed the history persistence handler to `Exception`. Ordinary history-store failures still latch degraded health without changing the already accepted queue admission; `KeyboardInterrupt`/`SystemExit` now propagate. Extended the regression to assert the event remains queued exactly once and history health is degraded after the interruption.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_service.NativeDispatchServiceTests.test_process_control_exception_from_history_write_is_not_swallowed`, followed by `python -m unittest tests.test_command_redeem_service` and the command/redeem runtime + queue integration suites. The environment has not executed these repository tests.

### P1 Commands & Redeems permission resolver nested-context isolation — December 30, 2026

- Traced `DispatchGate.reserve()` and `DispatchGate.inspect()` authorization callbacks. Both passed `dict(context)`, which only copied the top-level mapping. A permission resolver could mutate nested role lists or user/source metadata in the original event context after authorization, changing the data subsequently passed to the dispatch handler. The existing top-level-only regression did not expose this aliasing.
- Both authorization paths now pass `copy.deepcopy(context)` to the resolver. Deep-copy failures remain fail-closed through the existing ordinary-exception handling, while process-control exceptions continue to propagate. Expanded the existing regression to mutate nested dictionaries and lists and assert the caller's context and handler input remain unchanged for dispatch, and that inspect does not mutate its input.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_runtime.DispatchGateTests.test_permission_resolver_cannot_mutate_dispatch_identity_or_context`, followed by `python -m unittest tests.test_command_redeem_runtime` and the queue/service integration suites.

### P1 Commands & Redeems authorization preserves process-control exceptions — December 30, 2026

- Traced both `DispatchGate.reserve()` and `DispatchGate.inspect()` through the permission-resolver boundary. Both caught `BaseException`, converting `KeyboardInterrupt` and `SystemExit` into ordinary `permission_unverified` denials. This hid operator/process shutdown signals during authorization for subscriber, VIP, moderator, and broadcaster-gated commands/redeems.
- Narrowed both catches to `Exception`: normal resolver failures remain fail-closed, but process-control exceptions now propagate. Added coverage for both exception types through both reserve and inspect; the reserve case also verifies no in-flight reservation is stranded.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_runtime.DispatchGateTests.test_permission_resolver_preserves_process_control_exceptions`, followed by `python -m unittest tests.test_command_redeem_runtime`.

### P1 Commands & Redeems invalid scheduler identity concurrency — December 30, 2026

- Traced bounded dispatch worker claiming in `BoundedDispatchQueue.process_one_available()`. When a `profile_key` callback failed, every affected envelope received the same `("invalid-profile-key",)` claim. This contradicted the documented per-envelope fallback and serialized otherwise unrelated malformed-identity deliveries behind one worker, reducing pool throughput during identity resolver failures.
- Changed the fallback claim to include the queued envelope object's identity, keeping claims unique per envelope while retaining the safe behavior that no invalid profile can collide with a valid profile key. Added a concurrent regression that requires two invalid-key envelopes to enter processing before either is released.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_queue.BoundedDispatchQueueTests.test_invalid_profile_key_fallback_does_not_serialize_unrelated_events`, followed by `python -m unittest tests.test_command_redeem_queue` and `python -m unittest tests.test_command_redeem_runtime`.

### P0 Native Twitch chat sender metrics preserve process-control exceptions — December 30, 2026

- Traced `TwitchChatSender.send_chat()` after Helix has returned a confirmed send. Metrics persistence was wrapped in `except BaseException` to ensure a metrics adapter could not change the provider result. That also swallowed `KeyboardInterrupt` and `SystemExit`, preventing process shutdown/interruption during post-send metrics I/O.
- Narrowed the catch to `Exception`: ordinary metrics failures still cannot overwrite the already confirmed send result, while process-control exceptions propagate. Updated the existing fatal-fsync regression to cover both `KeyboardInterrupt` and `SystemExit` and assert the HTTP send was already made exactly once (no retry).
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_twitch_chat_sender.TwitchChatSenderTests.test_fatal_metrics_fsync_failure_propagates_after_confirmed_chat_send`, followed by `python -m unittest tests.test_twitch_chat_sender`. The confirmed provider send remains authoritative; no live Twitch test is claimed.

### P0 Native Twitch provider event intake preserves process-control exceptions — December 30, 2026

- Traced provider callback intake through `HeadlessChatbotRuntime._queue_event()`. The JSON snapshot validation boundary caught `BaseException`, so `KeyboardInterrupt` and `SystemExit` were treated as malformed provider events, logged, and silently converted into ordinary dropped-event results. This prevented orderly process interruption from propagating when event intake was running on the controlling thread.
- Narrowed the boundary to `Exception`, preserving ordinary malformed-payload handling while allowing process-control exceptions to propagate. Added regression coverage for both `KeyboardInterrupt` and `SystemExit`.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_headless_runtime.ProviderEventIntakeProcessControlTests`, followed by `python -m unittest tests.test_headless_runtime`. No live Twitch delivery is claimed.

### P0 Native Twitch chat action-context opaque raw payload alias exclusion — December 30, 2026

- Traced provider chat reply context projection into `NormalizedEvent.data`. The projection removed only the exact key `raw_payload` from `reply_data`, while the same provider field under camelCase (`rawPayload`) or hyphenated (`Raw-Payload`) spelling would be copied into Native Actions context. Those values can contain opaque transport payloads that the action contract intentionally excludes.
- The projection now normalizes key spelling before comparing the compact `rawpayload` name. Extended the existing integration regression with camelCase and hyphenated raw-payload aliases; its existing exact output assertion verifies none are forwarded.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_native_chat_action_event_preserves_reply_badges_and_roles`, followed by `python -m unittest tests.test_headless_runtime`. No live Twitch delivery is claimed.

### P0 Native Twitch chat action-context camelCase token redaction — December 30, 2026

- Traced provider chat payload handling through `_strip_sensitive_provider_fields()` before data is exposed to Native Actions. The redactor normalized camelCase keys and compared their compact form, but its sensitive-name set omitted the compact forms `accesstoken` and `idtoken`. Consequently `accessToken` and `idToken` values survived sanitization in reply metadata, user context, and message fragments even though their snake_case equivalents were removed.
- Added both compact aliases to the denylist and extended the existing native-chat context integration regression with camelCase secrets at all three nesting points, asserting none reach the action context.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_headless_runtime.HeadlessRuntimeTests.test_native_chat_action_event_preserves_reply_badges_and_roles`, followed by `python -m unittest tests.test_headless_runtime`. No live Twitch delivery is claimed.

### P1 Commands & Redeems safe-retry UTF-8 identity length consistency — December 30, 2026

- Traced provider event identity validation from initial dispatch to exact safe-retry lookup. The canonical `_valid_delivery_identity()` limit is 256 UTF-8 bytes, while the new direct lookup and HTTP boundary only limited Python character count. A 129-character multibyte ID (for example `é` repeated 129 times) passed the HTTP route and direct lookup even though it could never be a valid retained delivery identity, yielding a misleading not-authorized result instead of validation failure.
- Reused `_valid_delivery_identity()` in the service lookup and enforced the same UTF-8 byte ceiling in the API before dispatch lookup. Added service and API contract regressions for multibyte IDs exceeding 256 bytes.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_service.NativeDispatchServiceTests.test_safe_retry_candidate_rejects_event_ids_over_utf8_byte_limit`, `python -m unittest tests.test_command_redeem_service`, `python -m unittest tests.test_webapp.CommandRedeemSafeRetryProfileRefreshApiTests.test_safe_retry_rejects_multibyte_event_id_over_utf8_limit`, and `python -m unittest tests.test_webapp.CommandRedeemSafeRetryProfileRefreshApiTests`.

### P1 Commands & Redeems safe-retry API rejects unencodable event IDs — December 30, 2026

- Followed the safe-retry request path from JSON payload validation to `safe_retry_candidate()`. The service rejects lone Unicode surrogate code points because they cannot be UTF-8 encoded for the event fingerprint, but the HTTP route's earlier validation checked only ASCII controls and DEL. A JSON-escaped lone surrogate therefore passed the API boundary and raised `ValueError` during direct lookup, escaping the route and becoming an internal-server-error response instead of a client validation error.
- The API now applies the same surrogate rejection before invoking dispatch. Added a route regression ensuring this validation precedes exact grant lookup.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_webapp.CommandRedeemSafeRetryProfileRefreshApiTests.test_safe_retry_rejects_surrogate_event_id_before_dispatch_lookup`, followed by `python -m unittest tests.test_webapp.CommandRedeemSafeRetryProfileRefreshApiTests`.

### P1 Commands & Redeems safe-retry API lookup beyond bounded candidate list — December 30, 2026

- Traced the history retry action through the authenticated API into `NativeDispatchService`. The API searched `safe_retry_candidates(limit=100)` for the requested event ID. That method deliberately returns only the 100 soonest-expiring candidates; with more than 100 retained grants, a valid candidate omitted from the list could not be retried even when its exact event ID and grant were valid.
- Added `safe_retry_candidate(event_id)` for direct exact-ID lookup with matching expiry, in-flight and metadata rules. The retry API now uses that lookup rather than scanning the bounded list. Added a service regression with 125 active grants proving the 125th candidate remains directly retrievable, and updated the webapp contract test to require exact lookup.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_service.NativeDispatchServiceTests.test_safe_retry_candidate_finds_grant_beyond_list_limit`, `python -m unittest tests.test_command_redeem_service`, and `python -m unittest tests.test_webapp.CommandRedeemSafeRetryProfileRefreshApiTests`.

### P1 Twitch chat routing reuses validated settings for stream context — December 30, 2026

- The headless chat path correctly captured settings before command/redeem admission, but then called `_remember_stream_context()` without that snapshot. That helper performed two more settings-provider reads, allowing a backend failure after successful admission to abort routing before the chat message was recorded/processed.
- Chat now passes its validated settings snapshot into stream-context recording. Non-chat event paths retain the fresh-read behavior and revalidation after topic extraction.
- The existing regression `test_native_chat_reuses_validated_settings_snapshot_through_routing` asserts that no third settings lookup occurs and the event reaches native action dispatch.
- Status: IMPLEMENTED — NOT VERIFIED. Requires the focused test and full `tests/test_headless_runtime.py` run.

### P1 Commands & Redeems history safe-retry identity matching — December 30, 2026

- Traced the history-page safe-retry action from the saved profile selector to the candidate list. The profile store and retry cache treat profile IDs case-insensitively (`casefold()`), but the dashboard matched the history row's retry candidate using strict JavaScript string equality. If an operator changed only the profile ID's casing, the backend still recognized the same profile and retained delivery, but the history page could hide its per-record safe-retry action.
- Added a bounded string identity comparator using lowercase profile IDs and applied it to the history candidate match. Added a dashboard contract regression asserting the case-insensitive comparator is used at the action's candidate lookup.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_dashboard.CommandRedeemDashboardTests.test_history_safe_retry_matches_case_insensitive_profile_identity`, followed by `python -m unittest tests.test_command_redeem_dashboard` and browser verification of a case-only profile-ID change with an eligible retained delivery.

### P1 Commands & Redeems retry-safe rolls use canonical profile identity — December 30, 2026

- Traced retry-safe random-value cache keys against profile-store identity semantics. Profile lookup/save/delete treats profile IDs case-insensitively, but `EventRollStore` previously keyed persisted rolls with the original profile-ID casing. Editing only the casing of a profile identity between a delivery and its retry therefore produced a cache miss and a new random value for the same provider event, breaking retry stability.
- Cache keys now casefold profile IDs consistently with the profile store. Existing pre-change case-sensitive keys are migrated to the canonical key on first retry, preserving already-generated values across upgrade. Added regressions for casing changes and legacy cache-key migration.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_retry_reuses_roll_when_profile_identity_casing_changes tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_retry_migrates_legacy_case_sensitive_roll_key`, followed by `python -m unittest tests.test_command_redeem_profiles`.

### P1 Commands & Redeems random-roll cache rejects malformed provider event IDs — December 30, 2026

- Traced retry-safe random-roll persistence from `values_for_event()` through JSON cache serialization and reload. Event IDs were checked only for non-empty trimmed content and length. Control characters could therefore be accepted into a cache key, persisted successfully as escaped JSON, and then cause the next `_read()` to reject the entire cache because persisted keys explicitly forbid control characters. Lone surrogates could instead fail UTF-8 encoding during cache writes. A malformed provider delivery ID could consequently poison all subsequent random-roll lookups.
- Event IDs now reject leading/trailing whitespace, ASCII control characters, DEL and surrogate code points before cache access. Added a regression covering newline, DEL, lone surrogate, padded and empty IDs, followed by a valid retry to prove the cache remains usable.
- Regression fixture was corrected against the actual profile schema to include a valid Twitch-scoped command identity and required display name/template fields; this is fixture construction only, not a test execution result.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_profiles.CommandRedeemProfileTests.test_event_roll_cache_rejects_control_and_unencodable_event_ids`, followed by `python -m unittest tests.test_command_redeem_profiles`.

### P1 Provider credential redaction normalization correction — December 30, 2026

- Corrected the denylist to include compact normalized spellings as well as underscore-separated spellings, so camelCase fields such as `apiKey` and `proxyAuthorization` are removed after key normalization.
- Extended the native chat-action regression to cover camelCase proxy authorization in addition to API keys and cookie fields.
- Status: IMPLEMENTED — NOT VERIFIED. Re-run the focused native chat-action regression and then the full headless runtime test module.

### P1 Native Actions user-global default creation respects scope capacity — December 30, 2026

- Traced `GlobalVariableStore.get(..., scope="user", create_if_missing=True)` and found that `_target()` called `setdefault()` to allocate a missing user namespace before the capacity check tested whether that namespace was absent. The subsequent `user_key not in document["user_globals"]` condition was therefore always false for the newly allocated scope, allowing default creation to exceed `MAX_USER_SCOPES`.
- Moved the new-scope capacity check ahead of `_target()` allocation. Existing scopes can still create defaults at capacity; new scopes fail without writing an empty namespace. Added a regression with a patched two-scope limit and verified the rejected third lookup does not increase the stored scope count.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_action_global_variables.GlobalVariableStoreTests.test_get_create_default_enforces_user_scope_capacity_before_allocation`, followed by `python -m unittest tests.test_action_global_variables`.

### P1 Native provider context API credential and cookie redaction — December 30, 2026

- Extended recursive provider-context redaction beyond OAuth token/password fields to API keys, proxy authorization and cookie/set-cookie values. This protects nested native-action context such as chat fragments, user objects and reply metadata from carrying additional common credential forms into action arguments/history.
- Extended the native chat-action regression with mixed-case and hyphenated credential keys to verify normalization catches provider naming variations.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m pytest -q tests/test_headless_runtime.py::HeadlessRuntimeTests::test_native_chat_action_event_preserves_reply_badges_and_roles`, followed by the full headless runtime test module.

### P1 Native Actions condition global resolver process-control propagation — December 30, 2026

- Audited the condition execution path after confirming membership and runtime safety resolvers already preserve process-control exceptions. Two persisted-global resolver boundaries still caught `BaseException`: global condition-name lookup and `%token%`/`~token~` expansion. A resolver-triggered `KeyboardInterrupt` or `SystemExit` was therefore silently converted into an ordinary missing-value condition failure instead of reaching the worker/runtime shutdown boundary.
- Both resolver boundaries now catch `Exception`, preserving normal operational fail-closed behavior while allowing process-control exceptions to propagate. Added focused regressions for `KeyboardInterrupt` during global-name lookup and `SystemExit(17)` during expected-value token expansion.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_action_execution.ConditionalGlobalResolverProcessControlTests`, followed by `python -m unittest tests.test_action_execution`.

### P1 Native Actions skipped-branch history budget accounting — December 30, 2026

- Found that `record_skipped()` calculated its remaining output budget by subtracting both `counter[0]` and `len(records)`. Executed steps already contribute to both values, so every prior executed step was charged twice and valid skipped-branch history was truncated even when the overall result remained under `max_steps`.
- Split the limits: traversal visits are bounded by remaining execution steps, while emitted skipped records are bounded by remaining result-record capacity. Added a regression with 20 preceding actions and 30 unselected Switch branches under a 64-step budget; all 30 skipped branches must appear in history.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_action_execution.SwitchSkippedBranchBudgetTests.test_prior_execution_does_not_double_charge_skipped_branch_record_budget`, followed by `python -m unittest tests.test_action_execution`.

### P0 Native Twitch EventSub rejected-notification payload isolation — December 30, 2026

- Found that `_handle_frame` serialized a retry copy of each normalized event before calling the consumer, but `_serialize_pending_event` retained the original nested `event.data` object by reference. A consumer that mutated the event and then explicitly returned `False` could therefore corrupt the queued retry payload, despite the code's promise to preserve the original notification.
- The retry envelope now deep-copies normalized event data before consumer invocation. Added a regression where the first callback mutates nested event data and rejects admission, then the retry verifies it receives the untouched original payload.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_twitch_eventsub.TwitchEventSubConnectionHealthDiagnosticsTests.test_rejected_normalized_event_retry_keeps_original_nested_payload`, followed by `python -m unittest tests.test_twitch_eventsub`.

### P1 Membership group store malformed JSON nesting — December 30, 2026

- The durable membership store normalized malformed JSON, Unicode and filesystem errors into a controlled `ValueError`, but deeply nested JSON can raise `RecursionError` directly from `json.loads`. That exception bypassed the store's documented invalid-state boundary and could escape startup or action membership lookups as an unclassified failure.
- Added `RecursionError` to the state-load normalization boundary and a regression using 1,500 nested JSON arrays.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_membership_groups` on the development host.

### P1 Native Commands & Redeems compatibility gate commit outcome — December 30, 2026

- Found a mismatch in `DispatchGate.evaluate()`: it ignored the boolean result of `commit()` and returned `(True, "accepted")` even when the reservation token had been lost. This compatibility API could therefore report admission without consuming the intended cooldown/rate-limit budget.
- It now returns `reservation_lost` when commit fails and attempts to release any remaining reservation, matching the fail-closed behavior of `dispatch()`.
- Added a regression that forces commit failure, asserts rejection, then verifies a subsequent evaluation is not stranded in-flight.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_command_redeem_runtime` on the development host.

### P0 Native Twitch redemption recovery failure metrics deduplicate journal-backed admissions — December 30, 2026

- Root-cause review of partial journal commits found that a failed `commit_pending_delivery` was counted once by durable journal recovery and again when the same delivery remained in the in-memory admission map. The operator health API could report two failures for one redemption.
- Recovery now snapshots durable pending delivery IDs and only adds an in-memory persistence failure when that delivery is not already represented in the durable journal. Journal-backed failures remain counted by the journal recovery result.
- Added a regression that forces the initial commit, in-memory retry and durable-journal retry to fail, then asserts one pending delivery and exactly one `OSError` failure.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_twitch_provider_adapter` on the development host.

### P0 Native Twitch redemption recovery pending-count deduplication — December 30, 2026

- Reviewing the in-memory recovery addition against its partial-write case found that the same delivery ID can exist simultaneously in the in-memory pending map and the durable journal (stage succeeded, commit failed). Health and reconciliation previously added collection sizes, overstating pending work and potentially reporting a phantom extra delivery.
- Added one shared count helper that unions durable and in-memory delivery IDs; health snapshots and reconciliation accounting now use unique IDs. The durable-store and event locks are acquired sequentially, not nested.
- Added regression coverage for one ID present in both stores, including recovery to zero.
- Status: IMPLEMENTED — NOT VERIFIED. Requires python -m unittest tests.test_twitch_provider_adapter on the development host.
- Production, regression and roadmap changes committed on develop.

### P0 Native Twitch redemption recovery health includes retained admissions — December 30, 2026

- Follow-up review found the recovery health accessor overwrote the reconciliation snapshot's pending count with only the durable journal size. A runtime-admitted redemption retained in memory after a failed first journal write was therefore invisible to the dashboard/health API (reported as zero pending), even though the reconciliation worker could retry it.
- Health now reports durable journal entries plus retained in-memory admissions, taking the two locks separately to preserve the established lock ordering.
- Extended the ledger-write failure regression to assert the pending count is one before recovery succeeds.
- Status: IMPLEMENTED — NOT VERIFIED. Requires `python -m unittest tests.test_twitch_provider_adapter` on the development host.
- Production and regression changes committed on `develop`; focused tests remain unexecuted.

### P0 Native Twitch redemption persistence after ambiguous EventSub callback failure — December 30, 2026

- Found a lost-redemption recovery gap: when the runtime accepted a redemption event but the subsequent durable status-ledger write failed, the adapter retained the event only in `_pending_redemption_deliveries`. EventSub deliberately checkpoints callback exceptions as ambiguous terminal outcomes, so a provider retry is not guaranteed; the reconciliation worker previously retried only the on-disk journal and never drained this in-memory queue.
- Redemption recovery now retries a bounded batch of retained runtime-admitted events before replaying the durable journal. It removes an in-memory copy only after the delivery is committed, and it recognizes a commit completed by journal replay so it cannot enqueue the runtime event twice.
- Added a regression that forces the first durable stage write to fail, confirms the runtime callback ran once, then executes recovery and asserts the status and delivery ledger commit without a second callback.
- Status: IMPLEMENTED — NOT VERIFIED. The focused provider-adapter test and full adapter suite have not been executed in this environment.
- Required host command: `python -m unittest tests.test_twitch_provider_adapter`.

### Correction — Native Twitch chat fragment recursion boundary — December 29, 2026

- Reviewing the 1,200-level regression against the full public mapper revealed that the earlier serialization-only handler was not the first failing operation: `normalized_twitch_event_to_runtime()` deep-copies mapped event data before fragment serialization, and that copy itself can raise `RecursionError`. The previous entry overstated the reachability of its handler.
- Added a catch at the actual deep-copy boundary and normalize the failure to a bounded `ValueError` ("supported nesting depth"). Updated the regression assertion to verify this public-boundary result. The inner fragment serializer also retains its own recursion normalization for nesting that reaches that stage. The fixture was increased from 1,200 to 1,500 levels after a local reproduction confirmed JSON serialization still accepts 1,500 nested objects while `copy.deepcopy` raises `RecursionError`; this isolates the previously missed copy boundary.
- Source, regression and roadmap are present on `develop`; tests remain unexecuted in this environment.
- Status: IMPLEMENTED — NOT VERIFIED.
- Commits: `9544956` (public mapper boundary), `ab50e16` (assertion).

### P1 Native Twitch chat fragment recursion validation — December 29, 2026

- The normalized chat-event mapper validates a bounded list of message fragments and serializes it to enforce the aggregate UTF-8 size limit. An emote/cheermote/mention metadata object can contain extra nested JSON fields; sufficiently deep nesting caused `json.dumps` to raise `RecursionError`, which previously escaped the mapper instead of producing its documented invalid-fragments `ValueError`.
- The fragment serialization boundary now normalizes recursion failures alongside type, value and Unicode errors. This keeps malformed provider data inside the event validation contract, allowing the adapter's normal invalid-event handling to reject it instead of leaking an unexpected runtime exception.
- Added a regression with a valid emote identity and 1,200 levels of extra nested metadata, asserting a normalized fragment validation error.
- Status: IMPLEMENTED — NOT VERIFIED. Focused mapping test and full Twitch provider adapter suite have not been executed in this environment.
- Commits: `ae20ab4` (mapper), `8bae248` (regression).

### P1 Native Twitch chat metrics malformed-depth handling — December 29, 2026

- The durable Twitch chat delivery-metrics reader normalized malformed JSON, encoding and filesystem errors but did not catch `RecursionError`. A bounded (under 4 KiB) metrics file containing deeply nested JSON could therefore escape the reader and prevent sender construction or dashboard health reads.
- The reader now treats excessive JSON nesting as an unreadable metrics snapshot and returns the existing empty, identity-free counters, matching its fail-closed handling for other corrupt metrics documents.
- Added a regression that injects a parser `RecursionError` while reading a valid, private metrics file and verifies sender construction and health retrieval return the empty metrics schema rather than raising. A standalone check showed the standard Python JSON parser accepts 1,500 nested arrays; the original depth-based fixture was therefore replaced rather than claiming it exercised the exception path.
- Status: IMPLEMENTED — NOT VERIFIED. Focused test and Twitch sender suite have not been executed in this environment.
- Commits: `0ef1f47` (reader), `72a8aaa` (initial fixture), `ab03a7d` (corrected regression).

### P0 Dashboard API queue timeout cancellation — December 29, 2026

- Fixed the dashboard's four-request concurrency queue so an API request whose timeout expires while waiting for capacity is removed from the FIFO queue and rejected before `fetch()` is called. Previously, timed-out waiters remained queued and could later be dispatched with an already-aborted signal; the UI also described this pre-submission timeout as an unconfirmed backend outcome.
- The API helper now passes its abort signal into queue admission, checks the signal before dispatch, and distinguishes queue-capacity timeout (not submitted) from a timeout after request submission. Live waiters still receive transferred capacity without changing the active-request count.
- Added Node regression tests for cancellation/removal, live waiter handoff, and already-aborted admission in `tests/test_action_editor_coverage.js`.
- Isolated Node reproduction executed successfully for all three queue behaviors. The committed dashboard test file and full frontend/backend suites have not been executed against the repository in this environment.
- Status: IMPLEMENTED — NOT VERIFIED.
- Commits: `9760611` (dashboard queue), `607be39` (regressions).

### P1 Native Action configuration Unicode validation — December 29, 2026

- Moved UTF-8 byte-size encoding inside the JSON-config validation boundary. With `ensure_ascii=False`, a lone surrogate can pass `json.dumps` but fail during UTF-8 encoding; previously that raw `UnicodeEncodeError` escaped the validator's normalized “JSON-compatible values” error.
- Added a regression using a lone surrogate in a sub-action config.
- Status: IMPLEMENTED — NOT VERIFIED. Tests have not been executed in this environment.
- Commits: `1328967` (validator), `0981d3e` (test).

### P1 Native Action configuration recursion-error handling — December 29, 2026

- Action-definition validation now converts `RecursionError` during JSON-compatible sub-action config normalization into the same bounded `ValueError` used for other invalid config values. Previously, a deeply nested API-supplied config could escape the validation boundary before schema-specific checks.
- Added a regression using a 10,000-level nested config value passed through `validate_action_definition`.
- Status: IMPLEMENTED — NOT VERIFIED. Tests have not been executed in this environment.
- Commit: `85f111c` (validator), `8ba2cbd` (test).

### P1 Native Action import recursion-error handling — December 29, 2026

- Group-import and full-store-backup validation now normalize `RecursionError` raised while serializing oversized-depth package structures into their documented `ValueError` validation errors. The same handling covers canonical integrity serialization.
- Added regression coverage for both import formats using deeply nested action-list entries. This closes a separate boundary from persisted-store JSON parsing: API-supplied Python objects can reach package serialization before individual action schema validation.
- Status: IMPLEMENTED — NOT VERIFIED. Tests have not been executed in this environment.
- Commits: `b6c93a4` (validators), `aef6689` (tests).

### P1 Native Action store malformed JSON depth handling — December 29, 2026

- The persisted action-store reader now converts `RecursionError` from deeply nested JSON into the same bounded `ValueError` contract used for other unreadable store files. Previously, a syntactically valid but excessively nested document could escape the JSON parsing boundary as an uncaught runtime exception.
- Added a regression using a 10,000-level nested unknown JSON field and asserting the store reports the document as unreadable.
- Status: IMPLEMENTED — NOT VERIFIED. The focused test has not been executed in this repository-only environment.
- Commits: `6de46eb` (store), `75212ee` (test).

### P1 Native Action timer fatal-exit handling — December 29, 2026

- Changed the timer worker's iteration boundary to catch ordinary `Exception` failures while allowing process-control exceptions such as `SystemExit` and `KeyboardInterrupt` to terminate the worker. Previously, catching `BaseException` swallowed those signals and could leave a timer worker alive after its owning thread requested termination.
- Added a regression using a definition store that raises `SystemExit`; it verifies the worker exits and reports a stopped scheduler.
- Status: IMPLEMENTED — NOT VERIFIED. Tests were not executable in this repository-only environment.
- Commits: `2fe5fd7` (service), `043e140` (test).


### P0 Twitch provider adapter import blocker — December 29, 2026

- Fixed a malformed string literal in channel-point redemption input validation that prevented `twitch_provider_adapter.py` from importing. Because `headless_runtime.py` imports this adapter, the syntax error blocked collection of the runtime regression suite.
- Control-character validation now explicitly permits tab, carriage return and newline while rejecting other C0 control characters.
- Verified on the project host after pulling `7109f12f7`: adapter/runtime `py_compile` succeeded and `HeadlessRuntimeTests::test_native_addressed_chat_binds_fragments_and_message_id_for_reply_queue` passed (1 passed). This confirms the handler hands the incoming message ID and viewer identity to reply-queue admission; inference and outbound Twitch delivery remain unverified.

### P0 Native Twitch addressed-chat reply routing — December 29, 2026

- Fixed an unbound local in the ordinary chat path: the handler used `message_data` for fragments and the incoming message ID without first binding it from the EventSub payload.
- A valid non-command Twitch chat message could therefore raise before trigger evaluation, preventing addressed messages from entering the reply queue and preventing non-addressed messages from completing normal transcript/activity handling.
- The handler now binds the validated message object once and uses its fragments/message ID for trigger detection and threaded reply admission.
- Added a regression test that routes an addressed native Twitch message through the event handler and verifies viewer identity and the incoming message ID reach the reply queue.
- Focused test execution is pending.

### P1 Native Action membership conditions — December 29, 2026

- Fixed a valid-condition execution path that read the condition outcome before initialization. This raised `UnboundLocalError` before recording the first step, so membership-group conditions (including verified Twitch actor membership) failed with only the generic action error.
- Valid condition evaluation now begins from a deterministic successful outcome; invalid configuration and lookup/comparison failures still override it and fail closed.
- Unexpected engine exceptions now emit only their exception class to the native execution logger. Exception text and action/provider payloads are deliberately excluded.
- Regression coverage includes verified viewer identity flowing through dispatch into a membership resolver, and a separate assertion that unexpected exception diagnostics do not leak exception text.
- Verified on the project host after pulling `f22daf44d`: `MembershipGroupContainsActionTests::test_dispatch_event_carries_verified_viewer_identity_into_membership_resolver` passed (1 passed). The test confirms the dispatch context retains the verified Twitch actor identity and the membership condition completes.

### P1 Native Action announcement template interpolation — December 29, 2026

- Fixed Twitch chat announcement interpolation to pass the execution argument and variable scopes required by the shared template resolver.
- The previous call passed an ExecutionContext as a single scope and failed before the announcement provider was invoked; this also broke the existing interpolation/safety regression.
- Focused Native Action regression execution is pending.

### P1 Native Action moderation ban template interpolation — December 29, 2026

- Fixed the permanent moderation action to interpolate its reason using the execution context's argument and variable scopes, matching the timeout executor's contract.
- The previous two-argument call raised before invoking the provider callback, causing ban actions to report an unknown outcome without attempting the requested moderation operation.
- Existing regression coverage asserts that timeout, ban and unban each reach the provider exactly once and that fatal transport outcomes remain ambiguous/non-retryable. Focused test execution is pending.

### P1 Dispatch shutdown backlog correctness — December 29, 2026

- Fixed `stop_workers()` returning success when all consumer threads had exited even though the bounded dispatch queue still contained admitted events. It now distinguishes thread termination from a completed drain and returns `False` whenever queued work remains. It still finalizes the dead generation so operators/runtime can start a replacement worker generation and process the retained backlog.
- Added a regression that simulates a dead consumer with an admitted queued event, asserts shutdown reports incomplete, then starts a replacement worker and verifies the event is processed exactly once.
- Commits: `8473253` (service), `56b7bcd` (test). Tests not executed.


### P1 Native Action timer scheduler shutdown regression — December 29, 2026

- Fixed `NativeActionTimerScheduler.stop()` joining its worker with an undefined `numeric_timeout` name. The method validates the supplied timeout and clamps it to five seconds, but the join path referenced a variable that did not exist, raising `NameError` during normal shutdown and lifecycle races.
- The existing concurrent start/shutdown regression and invalid/oversized shutdown timeout tests exercise this path; rerun the Native Action service suite after pulling this change.
- The December 29 full `tests/test_action_service.py` run remains red (88 failures, 158 passes, 106 passing subtests). The failures are not treated as one defect: further triage must separate production regressions from stale fixtures/assertions, and safety/identity checks must not be weakened to make tests pass.


### P1 Native Action service test-fixture corrections — December 29, 2026

- Corrected the service regression suite's missing module-level `ExecutionContext` import and updated two assertions to inspect the structured outcome's `error` field rather than a nonexistent `message` field.
- Corrected Twitch identity validation fixtures so the newline, tab and surrogate cases contain the actual invalid characters they are intended to test, rather than literal backslash escape text.
- These are test-harness corrections only; production identity validation and safety interlocks were not relaxed.


### P1 Native Action service terminal-job test polling — December 29, 2026

- Updated Native Action service tests that poll for job completion to request `snapshot(include_completed=True)`. The default snapshot intentionally omits terminal jobs; polling it could miss a fast completion and falsely report that no job was admitted or that a job never reached a terminal state.
- This is a test-observation correction. Production queue retention and the default active-job diagnostics contract remain unchanged.

### P1 Native Action ban interpolation regression coverage — December 29, 2026

- Added a focused service-level regression proving permanent ban reasons interpolate both event arguments and action variables before the native Twitch moderation callback.
- The test also asserts the immutable actor ID and fully rendered reason delivered to the provider.
- Commit: `fb624ae` (test). Focused test execution remains pending.

### P1 Native Action timer shutdown timeout regression coverage — December 29, 2026

- Added focused tests proving invalid timeout values are rejected without changing scheduler state.
- Added a regression proving arbitrarily large Python integer timeouts are clamped before the worker join, avoiding float-conversion overflow.
- Production shutdown behavior is unchanged; tests have been added but not executed.
- Commit: `ca5521d`.


### P1 Twitch identity validation — December 29, 2026

- Tightened the shared Twitch numeric-ID validator to reject zero-valued identities (`0`, `000000`) as well as malformed/non-ASCII values. This prevents a placeholder zero identity from reaching moderation authorization or transport paths.
- Added constructor regression coverage for zero-valued broadcaster IDs.
- Commits: `b4bdbdd` (runtime), `805242e` (test). Tests not executed in this environment.

### P1 Native Action redemption lookup identity validation — December 29, 2026

- Redemption lookup now validates the resolved redemption ID after template interpolation, rather than validating only the saved template expression.
- This prevents a trigger-supplied identity containing control characters from reaching the Twitch lookup callback.
- Added a regression test proving malformed interpolated identities are rejected before provider I/O; execution on the user's host is pending.


### P1 Twitch identity validator syntax correction — December 29, 2026

- Corrected a missing closing parenthesis introduced in the preceding numeric-ID hardening change. The validator edit would otherwise prevent `twitch_moderation.py` from importing; this correction restores valid module syntax.
- Commit: `af30f4e`. Python tests/import checks have not been executed in this environment.

### P1 Native Action shutdown timeout validation — December 29, 2026

- Reject shutdown timeouts larger than the platform's `threading.TIMEOUT_MAX` before lifecycle state or schedulers are changed.
- Python thread joins can raise `OverflowError` for out-of-range timeouts; validating only finiteness and non-negativity could leave the service marked stopped after an invalid request.
- Existing regression coverage checks that an oversized timeout is rejected without stopping the service; execution on the user's host is pending.


### P1 Twitch acknowledgement stream interruption handling — December 29, 2026

- Fixed four Twitch action paths (slow mode, chat color, chat mode, and unban) that failed to classify requests.RequestException raised while reading a successful HTTP acknowledgement. These paths now return an ambiguous unknown delivery result instead of leaking a transport exception after the action may already have succeeded.
- Added a regression for an interrupted unban response stream and verified the response cleanup expectation in the test.
- Commits: 2b5e004 (runtime), a6b2fcc (test). Tests not executed in this environment.

### P1 Native Action regression contract refresh — December 29, 2026

- Updated regression fixtures to use the documented `${name}` interpolation syntax, canonical membership identity keys, stable sub-action identifiers, and the revision document returned by definition saves.
- Updated tests to exercise typed execution outcomes and bounded signal-variable names rather than legacy `None` returns or invalid-name assumptions.
- Corrected queue-admission test doubles to accept the current idempotency/source-event arguments.
- The full service suite must be rerun after these fixture corrections; no passing status is inferred from edits alone.


### P1 Twitch acknowledgement JSON depth handling — December 29, 2026

- Hardened five successful-response parsers (raid acceptance, blocked-term creation, AutoMod settings, Shield Mode, and permanent ban) to classify Python JSON recursion failures as unverified/unknown outcomes. A bounded 16 KiB response can still be deeply nested enough to trigger RecursionError; that exception previously escaped the delivery contract after a side effect may have completed.
- Added a regression using a deeply nested permanent-ban acknowledgement and asserted an unknown result plus response cleanup.
- Commits: ed82d39 (runtime), 716ddbc (test). Tests not executed in this environment.


### P1 Chat reply definition round-trip diagnostics — December 29, 2026

- Improved the chat-reply definition validator's fail-closed error so it reports only the unsupported configuration key names (never their values). This is diagnostic instrumentation for the save/read round-trip failure exposed by the Native Action service suite; it is not a completion claim.
- Remaining verification: rerun the focused native chat-reply tests and use the reported key names to correct the schema or the stale fixture at the source. Keep the existing strict reply-parent identity checks intact.


### P1 Native threaded chat reply definition round-trip — December 29, 2026

- Fixed a production schema idempotency defect: the first validation pass normalized every chat output with `platform: "twitch"`, but the second validation pass for `chat.reply` rejected that same normalized field. As a result, a saved reply action could not be loaded for execution.
- The reply validator now accepts only Twitch as the platform, normalizes it consistently, and allows the normalized field on subsequent reads. Existing verified-parent-message requirements remain unchanged.
- Regression verification: rerun the two `native_chat_reply` service tests after pulling this commit; live Twitch delivery remains unverified.


### P1 Native Action service fixture contract corrections — December 29, 2026

- Corrected follow-event fixtures to carry valid RFC3339 timestamps. The trigger router intentionally rejects malformed or missing event timestamps; the previous `occurred_at=None` fixtures never exercised delivery deduplication or queue admission.
- Adjusted the transport safety regression to revoke authorization at the final sender-side check rather than before the transport callback is reached.
- Updated the sub-counter assertion to the store's documented rollover remainder semantics.
- Strengthened points-award fixtures with provider, platform, account, and actor identity; strengthened redemption-update acknowledgement fixtures to match the verified provider contract; and changed the reward-create fixture to use a canonical Twitch numeric reward ID.
- These are test-contract corrections only. The affected tests still need to be run on the development host before they can be considered verified.


### P1 Subscription lifecycle replay fixture identity — December 29, 2026

- Corrected the cross-event-type subscription replay regression fixture to use a real Twitch broadcaster/account ID, a numeric actor ID, and the broadcaster identity required by the Native Action subscription trigger contract.
- Added the Twitch subscription subtype fields used by the gift and resubscription payload variants. The test continues to assert one admission for the shared delivery identity; production validation and deduplication are unchanged.
- Focused verification pending on the development host.


### P1 Native Action event projection validation — December 29, 2026

- Fixed the trigger router's invalid-event projection path: malformed provider payloads now skip the affected action instead of returning a boolean from the list-returning router API and causing dispatch to fail with a type error.
- Strengthened the subscription lifecycle alias regression fixture with the required Twitch EventSub anonymity and subscription-message fields. This keeps validation strict while testing delivery-ID deduplication across lifecycle aliases.
- Verification pending: focused action-service regression batch on the developer's host.


### P0 Runtime regression-suite fixture repair — December 29, 2026

- The full `tests/test_headless_runtime.py` run completed with 149 failures, 239 passes and 98 passing subtests. Initial failure aggregation showed 34 failures caused by `CompatibilityDeduplicationScopeTests` lacking the shared runtime fixture and two failures caused by `NativeCommandRedeemAIPromptTests` lacking it.
- Added explicit `make_runtime()` helpers to those isolated test classes, delegating to the established `HeadlessRuntimeTests` fixture. This repairs test setup only; it does not change runtime authorization or provider lifecycle behavior.
- Other failures remain under investigation. In particular, legacy runtime action tests still reference the removed `execute_allowed_action` API, and provider-contract, settings-failure, and Twitch identity/scope failures require separate diagnosis. The 149-failure baseline is not considered resolved.

### P1 Runtime diagnostics survive settings backend failures — December 29, 2026

- Fixed a dashboard/diagnostics failure where `snapshot()` called the settings provider without an error boundary. A settings-store exception therefore broke the entire status snapshot, masking already-recorded command/redeem authorization failures.
- Snapshot collection now reads settings outside the runtime state lock, reports `offline_mode: null` when the setting cannot be verified, and exposes bounded `settings_available` / exception-class-only `settings_error` fields. It does not leak backend exception text or imply that offline mode is enabled or disabled.
- Added regression assertions to the AI command settings-failure test.
- Corrected the announcement mutation test fixture to include the explicit `moderator:manage:announcements` grant required by the production pre-dispatch authorization check. The runtime authorization guard remains strict.
- Project-host regression execution is pending.

- Twitch's current official API reference and scope table were checked for the moderation boundaries: announcements require `moderator:manage:announcements`, message deletion requires `moderator:manage:chat_messages`, and chat settings changes require `moderator:manage:chat_settings`. The affected regression fixtures now carry the matching grant; production checks are unchanged.


### Compatibility and Twitch authorization test maintenance (2026-12-29)

- Removed two compatibility-event admission tests that referenced a deleted helper class and a runtime admission method that no longer exists. These tests described a retired compatibility ingestion path, not the current native Twitch EventSub pipeline; they must not be used as evidence of a live admission regression.
- Updated the remaining native Twitch authorization fixtures in `CompatibilityDeduplicationScopeTests` to use numeric broadcaster IDs, matching Twitch's user-ID contract and the runtime's identity validation.
- Added the exact `moderator:manage:announcements` scope to the announcement test grant. Production authorization checks remain strict and unchanged.
- These are test-maintenance changes only. They do not establish live EventSub delivery, Ollama inference, or bot-account chat delivery. Focused tests still need to be rerun on the development host.


### P1 Reward redemption lookup authorization fixture (2026-12-29)

- The focused runtime batch exposed one remaining fixture omission: the redemption lookup adapter had no broadcaster OAuth grant, while the production read path correctly requires a current, connected broadcaster grant with either `channel:read:redemptions` or `channel:manage:redemptions`.
- Added a connected broadcaster grant carrying `channel:read:redemptions` to that test fixture. The runtime's scope and active-session checks were not weakened.
- The focused batch then needs to be rerun on the development host; no live Twitch API request was made by this fixture correction.

- Redemption lookup regression fixture: the cross-broadcaster rejection case now uses a syntactically valid numeric Twitch broadcaster ID, so it reaches the active-session identity fence and asserts the intended `PermissionError` rather than failing earlier input validation. This is a test-fixture correction; production validation remains strict.


- Redemption lookup session-fencing regression: the test expects `ConnectionError` when the active Twitch session is replaced during an in-flight Helix read. Pre-dispatch inactive-session checks remain `PermissionError`; post-dispatch results are discarded and reported as a connection/session-change failure. No live Twitch request was made.


### P1 Native Action file variable interpolation regression — December 29, 2026

- Added focused service regressions for `%variable%` expansion in both single-line and multi-line file reads, including the ordering of interpolation before automatic type normalization.
- These tests cover the corrected replacement-string escaping in the native file reader. Host execution is pending; no passing status is inferred from the commit.
- Commit: b75e1e1 (tests).


### P1 Native Action multiline file-read regression fixture correction — December 29, 2026

- Corrected the new multi-line file-read regression fixture to write an actual newline between records. The prior fixture used a literal backslash followed by `n in the file, so the reader correctly returned one string and the test incorrectly expected two parsed lines.
- Production file parsing was not changed for this test-fixture defect. The focused regression must be rerun on the development host; no pass is inferred from this commit.
- Commit: bfd3d9a (test).


### P1 Runtime action tests aligned with the Native Action service boundary — December 29, 2026

- The first fail-fast runtime traceback exposed six legacy tests still calling the removed `HeadlessChatbotRuntime.execute_allowed_action()` / Streamer.bot `DoAction` path. That path is not the V2 Native Actions execution architecture.
- Replaced those obsolete tests with runtime integration regressions for the current `submit_native_action()` boundary: an enabled action is admitted to and completed by the Native Action service while the stream/runtime interlocks permit it; disabling action execution rejects submission before queue admission.
- Queue concurrency, cooldown/idempotency and execution-boundary behavior remain covered at the Native Action service layer. This change does not restore the retired API or weaken runtime safety.
- Host execution is pending; this is a test-contract correction, not evidence that the full runtime suite passes.
- Commit: 3029534 (tests).


### P1 Addressed-chat inference diagnostic test setup — December 29, 2026

- The fail-fast runtime traceback exposed that the inference-failure and empty-response tests did not stub model discovery. Their minimal settings fixture omits a configured Ollama model, so model discovery failed before the mocked inference and response parsing were reached; both tests therefore tested model-discovery failure instead of their named scenarios.
- Updated both tests to provide a deterministic model ID and assert the intended inference/response-extraction calls occur. Production error classification and model discovery behavior are unchanged.
- Host verification is pending; this correction does not claim successful Ollama connectivity or live Twitch delivery.
- Commit: 27b9359 (tests).


### P1 Addressed-chat empty-response test uses canonical activity field — December 29, 2026

- The next fail-fast traceback reached the intended empty-response branch and confirmed its diagnostic, but the test then indexed `snapshot()["activity"]`. The runtime snapshot exposes the bounded activity timeline as `recent_activity`; other tests and the dashboard already use that canonical field.
- Corrected the regression assertion to read `recent_activity`. No production behavior was changed.
- Development-host verification remains pending; no full-suite or live Twitch success is inferred.


### P1 Addressed-chat inference exception test uses canonical activity field — December 29, 2026

- The next fail-fast run passed the empty-model-response regression and exposed the same stale snapshot key in the adjacent inference-exception test. Its diagnostic assertion already confirms `retryable_failure / ollama_inference_failed`; only the activity assertion incorrectly reads `activity` instead of `recent_activity`.
- Corrected the test fixture assertion only. Production inference error reporting was not changed.
- Host rerun pending.


### P1 Native Twitch chat reply tests honor the provider lifecycle contract — December 29, 2026

- The next fail-fast runtime traceback found a generic `unittest.mock.Mock` being registered as a provider adapter. `ProviderRegistry.register()` intentionally requires the runtime-checkable `ProviderAdapter` lifecycle contract (identity, connect, disconnect, capabilities and send_chat); a generic mock does not satisfy that boundary.
- Replaced the generic mocks in the reply-threading and rejected-delivery runtime tests with small concrete contract-conforming test adapters. Their `send_chat` methods remain observable mocks, preserving assertions about the outgoing reply-parent ID, channel ID and rejection diagnostics.
- Production registry validation was not weakened. Host verification is pending; this does not establish live Twitch delivery.
- Commit: 8d21bea (tests).


### P1 Superseded native Twitch connection callback regression uses current lifecycle API — December 29, 2026

- The next fail-fast runtime run found a stale test still invoking the removed Streamer.bot-era `_connection_status` callback. The runtime now fences native Twitch adapter lifecycle callbacks through `_native_twitch_status(..., generation=...)` and queue admission through the matching connection generation.
- Reworked the regression to deliver both stale `stopped` and `connected` callbacks plus a stale event from generation 1 while generation 2 is active, then verify the current connection/session is unchanged and generation-2 event admission still works.
- This is a test-contract correction; host verification is pending and no live Twitch connection is claimed.
- Commit: 02acc2f (tests).


### P1 Runtime lifecycle regressions migrated off retired Streamer.bot callback — December 29, 2026

- Follow-up source search found three more runtime tests calling the removed `_connection_status` method. Updated the status-callback failure test, reconnect/session invalidation test, and in-flight event-reaction connection-loss test to exercise `_native_twitch_status`, which is the current native EventSub lifecycle boundary.
- The stale-generation regression separately verifies old adapter callbacks and queued events cannot mutate the replacement connection.
- These are test-contract updates only; host test execution is pending and no live Twitch delivery is claimed.
- Commits: 02acc2f and be0861b (tests).

### P1 Runtime tests aligned with native Twitch capability ownership — December 29, 2026

- The next fail-fast runtime run exposed tests still calling the retired generic refresh_capabilities()/provider_adapter interface. Native Twitch capability discovery now occurs from the accepted _native_twitch_status("connected") lifecycle transition and is read through ProviderRegistry.capability_snapshot(); the old manual refresh path is not part of the current runtime contract.
- Removed seven tests that exclusively exercised the retired capability-refresh implementation, including its obsolete command-subscription retry scheduling assumptions. Retained the current retry-reset regression used by runtime shutdown.
- Corrected the connected-status regression: _native_twitch_status intentionally does not call the old runtime-level on_status callback because ProviderRegistry.connect() installs the generation-fenced lifecycle reporter. The test now verifies state transition and absence of duplicate notification rather than expecting the retired callback to fire.
- These are test-contract corrections only. The targeted and full runtime suites must be rerun on the development host; no live Twitch connection or delivery is claimed.
- Commit: 75b2d87 (tests).


### P1 Native Twitch event routing settings failure — December 29, 2026

- The fail-fast runtime suite exposed an uncaught settings-provider exception at the top of `_handle_event`, before the existing command/redeem admission guard could record its retryable authorization diagnostic. For native Twitch chat, routing now uses the safe online classification only long enough to reach that guarded admission boundary; if settings remain unavailable, the command/redeem path records the failure and returns without dispatch or addressed-chat inference.
- Other event classes are rejected when runtime settings cannot be read, because their online/offline route cannot be determined safely. Malformed/non-object settings are treated as unavailable. The exception detail is not exposed to the event payload or dashboard.
- Production fix committed; rerun the focused command-admission regression and the full runtime suite on the development host. No live Twitch delivery is claimed.

### Follow-up: settings failure must bypass duplicate-check lookup

- A failing settings provider was still called a second time by the duplicate-event check after the initial native-chat routing fallback, allowing the exception to escape before command admission could report it.
- Native Twitch chat now skips the settings-dependent duplicate check only when the initial routing-settings lookup has already failed. The native command/redeem admission boundary remains responsible for recording the retryable authorization diagnostic and rejecting the command; events whose routing settings cannot be classified still fail closed.
- Regression verification: pending host run. This is code-side handling only; no live Twitch delivery is claimed.

### Test fixture correction: provider lifecycle contract

- The concurrent-snapshot regression fixture registered a structural adapter without the required `send_chat(OutboundMessage) -> DeliveryResult` method. `ProviderRegistry` correctly rejected it under the runtime-checkable `ProviderAdapter` contract.
- Added the missing inert send method to the test adapter; production contract enforcement is unchanged. Host verification pending.

### Test fixture correction: stream conversation history

- The stream-history test relied on the retired `runtime.connection` mock to imply a working outbound transport. The runtime now requires its native Twitch adapter and a confirmed delivery result before treating a reply as publicly sent.
- The test's subject is history continuity, not transport delivery, so it now enables Offline Test Mode and verifies generated assistant turns remain in transient in-memory context without attempting a public send. Outbound authorization behavior is unchanged.
- Host verification pending; no live Twitch delivery is claimed.

## 2026-12-29 event reaction test contract corrections

- Updated the event-reaction identity regression to assert Twitch Follow's documented `data.targetUser` actor and separate `data.broadcaster` channel context. The production guidance was already correct; the previous test incorrectly expected `data.user`.
- Updated the AdBreakStarting prompt regression to supply the policy's schema-normalized `lengthSeconds` field and assert the emitted `ad_length_seconds` detail. The prior fixture supplied an unsupported `duration` key and expected a detail the production sanitizer intentionally does not emit.
- These are test-fixture/expectation corrections only; production event identity and payload validation were not weakened or changed.
- Host verification pending; no live Twitch event reaction is claimed.


### Regression verification — native event-reaction delivery (2026-12-29)
- Replaced the obsolete connected-delivery test's legacy `runtime.connection.request("SendMessage")` expectation with the current native Twitch adapter contract: `send_chat(OutboundMessage)` must return a schema-valid `DeliveryResult(provider="twitch", platform="twitch", status="sent")` before the event reaction is counted as sent.
- The regression now asserts the exact outbound message and bot/internal flags at the adapter boundary. This verifies the runtime's current transport contract without claiming a live Twitch send.


### Regression verification — empty event envelope accounting (2026-12-29)
- Missing `data` is a supported compatibility envelope and is normalized to an empty object. A structurally valid but unknown event is accepted and increments the handled-event counter; malformed non-object payloads remain rejected and increment the dropped-event counter.
- Updated the regression assertion to verify this distinction rather than expecting an accepted event to be uncounted.


### Regression verification — PP-check announcement trigger suppression (2026-12-29)
- Suppressed the exact generated PP-check result announcement and expanded template forms before addressed-chat trigger evaluation. These are announcements, not viewer prompts, even when Twitch reply metadata points at the bot.
- Preserved normal direct replies to the bot; the regression suite covers both announcement forms and ordinary reply triggering.
- Host test execution pending; no live Twitch delivery is claimed.


### Regression verification — follow-age adapter replacement test fixture (2026-12-29)
- Corrected the follow-age adapter-replacement regression to use a canonical numeric Twitch broadcaster ID. Production validation remains strict; the test now reaches the intended adapter-swap race assertion.
- Host execution pending; no live Twitch API call is claimed.

- Follow-up fixture sweep also replaced placeholder broadcaster strings in the adjacent recent-follower and follow-age scope tests with a numeric Twitch ID, so those tests reach their intended permission and adapter boundaries.


### Regression fixture corrections — recent followers and native transport (2026-12-29)

- Corrected the recent-follower cursor validation case to pass an actual newline character. The prior fixture passed the two printable characters backslash and n, which are valid in Twitch's opaque printable-ASCII pagination cursor and therefore did not exercise the rejection branch.
- Removed a test patch against the retired StreamerBotConnection module symbol. The native runtime no longer imports that compatibility transport; the regression now verifies the observable contract directly: legacy URL settings do not prevent native adapter startup and runtime.connection remains unset.
- These are test-only contract corrections; no production validation or transport behavior was relaxed. Host verification pending, and no live Twitch API or chat delivery is claimed.


### Regression fixture correction — native adapter dependency injection (2026-12-29)
- Updated the legacy-configuration runtime test double to accept the broadcaster and moderation OAuth client dependencies injected by the current native adapter constructor. The test remains focused on confirming legacy Streamer.bot URL settings are ignored; it does not pretend to exercise OAuth behavior.
- Host execution pending; no live Twitch connection or chat delivery is claimed.

### Native runtime regression fixture follow-up
- Updated the legacy Streamer.bot URL compatibility test to assert successful native Twitch adapter startup and the absence of the retired runtime `connection` attribute, rather than dereferencing that removed compatibility surface. This remains a code-side regression test; it does not represent a live Twitch connection check.

### Ad-break normalized payload regression
- Corrected the headless runtime regression assertion to verify the normalized `duration_seconds` field (mapped from Streamer.bot's documented `lengthSeconds`) and requester identity. The normalized event intentionally does not leak raw provider envelope fields such as `meta` or `lengthSeconds`.

### Ad-break event-reaction fixture identity
- Corrected the ad-break action/reaction regression fixture to include the explicit `meta.account_id` binding required by native action dispatch. Production continues to fail closed rather than infer an account identity from the broadcaster/channel ID.

### Ad-break reaction fixture consistency
- Updated the expected event-reaction payload in the ad-break pipeline regression to include the same explicit account binding present in the dispatched provider envelope. The test now checks the complete unchanged reaction payload rather than omitting a field supplied by the fixture.

### Flat Streamer.bot AutoMod event normalization
- Fixed the native runtime bridge for flat Streamer.bot AutoMod event envelopes. It now maps provider camelCase fields (`messageId`, `heldAt`, participant objects) into the canonical Native Actions payload (`message_id`, `held_at`, explicit broadcaster/user/moderator identities) and excludes transport metadata. Nested canonical `automod` payloads remain supported.
- Expanded the regression to assert message, user, moderator, broadcaster, hold timestamp and provider-metadata isolation. This is code/test coverage, not a live Streamer.bot event exercise.

### Provider capability failure fixture contract
- Updated the capability-discovery failure regression adapter to implement the complete structural `ProviderAdapter` lifecycle contract (`connect`, `disconnect`, and `send_chat`). The test continues to inject a fatal exception specifically from `capabilities()`; registry admission is no longer bypassed by an invalid adapter fixture.

### Runtime diagnostics — expose cached native capability details
- Added the runtime snapshot's `capabilities` mapping alongside `capability_status`. The dashboard/diagnostic snapshot now exposes the same bounded capability details maintained by the runtime, including an empty mapping when provider capability discovery fails, instead of raising a missing-key error for consumers that inspect the advertised status.
- Capability discovery remains isolated from connection state: a capability failure does not mark a healthy provider disconnected. Regression execution is pending on the host; no live Twitch verification is claimed.

### Native chat action context credential scrubbing
- Fixed a credential-leak boundary in normalized Twitch chat events sent to Native Actions. Provider context is now detached and recursively scrubbed of access/refresh/ID tokens, authorization values, client secrets, passwords and secret fields before the event is dispatched; ordinary chat, reply metadata, badges, roles and message fragments remain available.
- Expanded the regression to place credentials inside both reply and user context and assert they are absent after normalization. Host execution is pending; this is not live Twitch verification.

### Native chat credential-scrubbing bypass closure
- Closed a bypass in the initial credential scrub: explicit normalized fields (`user`, `reply`, `reply_data`, and `message_data`) were being rebuilt from original provider dictionaries after the sanitized provider-field copy. Those explicit branches now pass through the same recursive scrubber, so credentials cannot re-enter the Native Actions payload through overrides.
- Regression coverage now includes credential-like fields in reply, user, and nested message-fragment data. Host test execution remains pending; no live Twitch claim is made.


### P0 Native Twitch chat reply context excludes opaque raw payloads — December 30, 2026

- The normalized Native Actions chat context already recursively removed credential-like keys from reply metadata, but an opaque `reply_data.raw_payload` wrapper remained as an empty object after its nested secret fields were stripped. This contradicted the regression contract that raw provider payloads are not propagated into the action context.
- The normalized `reply_data` now omits the `raw_payload` field entirely while retaining the typed parent-message metadata. The existing `test_native_chat_action_event_preserves_reply_badges_and_roles` assertion covers this behavior alongside credential stripping and preservation of badges/roles.
- Status: IMPLEMENTED — NOT VERIFIED. Requires the focused headless-runtime regression and then the full `tests/test_headless_runtime.py` batch.

- Native chat action context now explicitly carries the provider `first_message` boolean alongside badges, roles, and color; a regression test covers preservation.


### P1 Native Twitch chat ingress avoids analytics settings re-read

- The settings-snapshot regression still observed a third provider read after command admission. The remaining read was in best-effort usage analytics: `_record_usage(record_chat_received)` independently queried the settings provider even though chat ingress already held a validated snapshot.
- `_record_usage` now accepts an optional validated settings snapshot, and native chat ingress supplies its existing snapshot. Other analytics call sites retain their independent lookup behavior.
- The existing `test_native_chat_reuses_validated_settings_snapshot_through_routing` now exercises the complete ingress path, including analytics, and expects exactly the two intentional reads (routing and command admission).
- Status: IMPLEMENTED — NOT VERIFIED. Requires the focused test and then the fail-fast headless runtime suite on the development host. No live Twitch delivery is claimed.
- Commit: 48b650a (runtime).


### Native addressed-chat authenticated bot identity regression fixture

- The authenticated-bot-login regression was unintentionally exercising the real Commands/Redeems admission store before reaching the routing behavior it intends to test. Its minimal settings fixture does not configure command admission, so an unrelated admission outcome could prevent the chat-routing assertion from running.
- The test now explicitly returns the command dispatcher’s ordinary-chat result (`not_a_command`), matching the focused native addressed-chat routing regressions. Production command admission behavior is unchanged.
- Status: IMPLEMENTED — AWAITING HOST TEST. This isolates the bot-login fallback regression; it does not claim live Twitch verification.


### Native Twitch chat action message-type normalization

- The authenticated-bot-login regression reached the expected native chat route but exposed an incomplete normalized action context: the provider's `message_type` was retained only inside `message_data`, while the normalized event contract and regression expect the typed field at the top level too.
- Native chat action events now expose a validated string `message_type` at the normalized top level while retaining the complete sanitized provider message under `message_data`. This preserves provider detail and makes the typed discriminator directly available to Native Actions.
- Status: IMPLEMENTED — AWAITING HOST TEST. No live Twitch delivery is claimed.


### Native command permission regression uses authenticated runtime context

- The headless suite exposed a stale unit fixture invoking the permission resolver as an unbound class method and asserting that bare role strings grant privilege. The production resolver is intentionally instance-bound: elevated chat roles require an active native Twitch adapter, configured broadcaster identity, matching channel and actor IDs, and a normalized command context.
- Updated the regression to construct that trusted runtime context for positive subscriber/VIP/moderator checks, retain negative checks for missing/mismatched role evidence, and shut down the runtime action service. The production fail-closed permission boundary is unchanged.
- Status: IMPLEMENTED — AWAITING HOST TEST. No live Twitch role lookup is claimed.


### Native command reply threading regression fixture
- The first-chunk reply-threading test constructed its execution envelope with `SimpleNamespace` but omitted the standard-library import, causing collection-time execution to fail before exercising production behavior. Added the missing test import; no runtime behavior or reply-threading contract changed.


### Native non-command chat fixture correction
- The exactly-once native-action dispatch regression contained duplicate `bits` keys (`100` followed by `0`) in one Python dictionary. Python correctly retained the latter, contradicting the assertion that the normalized payload preserved 100 bits. Removed the accidental duplicate and kept the intended 100-bit fixture. Production normalization is unchanged.


### Native lifecycle actor-versus-target assertions
- The broad native prediction/poll/lifecycle test treated every `user_id` payload field as the event actor. That is incorrect for moderator-issued events: `ChannelWarningSent`, `ChannelWarningAcknowledged`, `UnbanRequestResolved`, and `SuspiciousUserUpdate` identify the moderator as actor while retaining the affected/requesting user separately. Narrowed the generic assertion to events where the subject user is actually the actor; retained explicit moderator-actor assertions and the suspicious-user target assertion. No production normalization changed.


### Native provider startup validation message
- The broadcaster-identity startup guard already fails closed with actionable guidance to connect the broadcaster account or configure its numeric Twitch user ID. Updated the regression's stale regex, which expected the older wording `broadcaster user ID`. Runtime behavior is unchanged.


### Native startup rollback adapter fixture
- The rollback regression's fake native adapter omitted `send_chat`, so the provider registry correctly rejected it against the full `ProviderAdapter` protocol before the intended simulated `connect()` failure. Added an inert `send_chat` method that fails if unexpectedly invoked. The test now reaches the startup/rollback path it intends to exercise; production protocol enforcement is unchanged.


### Follow-up correction: startup rollback fixture target
- The prior adapter-fixture edit matched a different `FakeNativeAdapter` occurrence, leaving `test_native_startup_rollback_reports_workers_that_fail_to_stop` unchanged. The reported failure correctly exposed that missed target. Added the required inert `send_chat` method to this exact fixture; this allows `ProviderRegistry` protocol validation to pass so the test reaches its intended simulated `connect failed` rollback path. No production code changed.


### Native startup rollback retained-provider fixture
- The companion rollback regression, `test_native_startup_rollback_retains_provider_when_workers_remain_live`, had a separate local `Adapter` fake that also omitted `send_chat`. As with the preceding rollback test, the registry's runtime-checkable `ProviderAdapter` protocol correctly rejected the fake before the intended connection-failure/worker-retention assertions. Added an inert `send_chat` guard to this exact fixture. This is test-only; the production adapter contract and rollback behavior are unchanged.


### Schema-less Twitch SuspiciousUserUpdate handling
- The headless regression suite was treating synthetic `moderator_user`, `requestor_user`, `requester_user`, `actor` and flat moderator-ID fields as a documented actor contract for `Twitch.SuspiciousUserUpdate`. The current official Streamer.bot WebSocket event page explicitly has no payload schema; the existing event policy correctly says the payload must remain opaque and non-reactive.
- Removed this event from native action-trigger normalization so guessed identities and fields cannot trigger user-configured actions. Replaced the synthetic actor-mapping assertions with a regression covering all those plausible shapes and asserting no native action dispatch. This is a fail-closed protocol correction, not an actor-priority workaround.
- Status: IMPLEMENTED — AWAITING HOST TEST. No live event behavior is claimed.


### Native Actions loop-control dispatch follow-up
- Localcast full pytest on `505ebf97930c0a9d760571c78f4cf48aaf1474e5`: **442 passed, 1 failed**. The membership resolver interrupt regression now passes; the remaining failure is `LoopFrameMetadataValidationTests.test_loop_control_rejects_malformed_frame_entry_without_crashing`, which expected `FAILED` but received `UNSUPPORTED`.
- Root cause: `logic.loop-break` and `logic.loop-continue` were validated in the built-in control-flow branch, but only `logic.switch` was routed through the common result-recording/dispatch-termination path. Malformed loop-control steps therefore fell through to the generic executor registry.
- Updated the built-in dispatch guard to include both loop-control step types. Production change: `14a22c0f811a45b71d6d4076ca73024b6e1adb40`.
- Status: IMPLEMENTED — NOT VERIFIED. Post-fix Localcast run pending; no claim of green suite or complete Native Actions integration.


### Native Actions regex named-capture compatibility
- Localcast full pytest on `e160a949dcd9e56d3590f38ff259748cb13934a0`: **464 passed, 1 failed**. The failing regression uses both supported .NET named-capture forms, `(?<name>...)` and `(?'name'...)`, in one pattern and expects named and indexed captures to be exported.
- Root cause: runtime regex validation rejected mixed .NET named-capture syntaxes even though both are independently translated to Python named groups and no safety requirement requires forbidding their combination.
- Removed the unnecessary mixed-syntax rejection; the existing safe-subset checks, input/pattern bounds, group cap, and named-group translation remain.
- Production change: `4455f0eb5d2e6c45a7fc8ff292a35a62dedba7fe`.
- The follow-up Localcast run on `75fb8ec7f2c6d8addb6994df9cd29e9d586907c7` reached the capture assertions with **464 passed, 1 failed**; the regex action itself returned COMPLETED. The failure was a stale test API call (`ExecutionVariableScope.get`, which does not exist), not a regex runtime failure. Updated the regression to use the supported typed `lookup(...).value` API for all capture assertions. Test-only correction: `daaf8bc6abcf86d27f152e311ec05bc2a752c5a5`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused regex regressions and full-suite rerun pending.


### Native Actions case-insensitive membership list handling
- Localcast full pytest on `99f23aa054512d336ea5dd1c4534fe6fedddd34c`: **470 passed, 1 failed**. The failing Unicode casefold regression returned FAILED before evaluating membership.
- Root cause: with `auto_type=false`, expected arrays were preserved only for case-sensitive `one_of` / `not_one_of`. Case-insensitive membership candidates were instead stringified as one scalar, violating the operator's list contract.
- Extended the disabled-auto-type list-preservation path to `one_of_ignore_case` and `not_one_of_ignore_case`; the existing Unicode `casefold()` comparison remains unchanged.
- Production change: `1e05a88654cf7493406c186f3136ce5a5683ef64`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused conditional-string regressions and full-suite rerun pending.


### Native Actions Unicode casefold matcher visibility
- Localcast full pytest on `f17c2ed922a0390d823cd39166321ccb6ede0fb4`: **472 passed, 1 failed**. The case-insensitive string operator regression raised a `NameError` when invoking `casefold_text_match`.
- Root cause: the Unicode boundary-aware matcher was nested inside the core executor registry factory, so it was available to text sub-actions but not to the separate conditional execution engine.
- Extracted the matcher as a module-level helper, retained the registry-local wrapper for existing text actions, and routed condition operators through the shared helper. Existing Unicode expansion-boundary behavior is preserved.
- Production change: `81ec4811f0611dd74c8e760d097ae8d0e91cd250`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused conditional-string tests and full-suite rerun pending.


### Native Actions While authorization cadence
- Localcast full pytest on `1db1ab9857b720afda68866f56d9820246713354`: **501 passed, 1 failed**. `NativeActionFlowControlTests.test_while_rechecks_runtime_authorization_each_iteration` showed that no loop-body step ran before authorization was revoked.
- Root cause: authorization was checked at the While step boundary, again inside the iteration, and then again at the first child step boundary. This double-counted the first iteration and caused valid work to be cancelled before its first body action.
- Removed the redundant While-internal check. The interpreter still checks authorization at every step boundary, including the first body step on each iteration; the next iteration is therefore stopped before further work after revocation.
- Production change: `5e48ee2fc44717307a7f8ac45eaed7870b906e7b`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused While authorization tests and full-suite rerun pending.


### Idempotency archive status-monotonicity regression fixture
- Localcast full pytest on `f2805736302811fc26b867b9c1fc9db76aa42307`: **574 passed, 1 failed**. The failing test constructed the active invocation journal at the temporary-directory root and the configured idempotency archive beneath that same root's `external/` directory.
- The production constructor correctly rejects an archive stored anywhere inside the active runtime data directory; this is a deliberate isolation/security invariant, not a production defect.
- Moved the three status-monotonicity test fixtures' active journal into a dedicated `runtime/` subdirectory while retaining the archive in the sibling `external/` directory. Production validation is unchanged.
- Test-only commit: `2286106b2b2506c3a0e46e3a31509bd20c31de17`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun on the updated `develop` revision pending.


### P0 Startup archive retry regression fixture uses an external archive directory
- Localcast full pytest on `8d93e7dd6c841671fa53d8da40c067a0058d58e0`: **578 passed, 1 failed**. The next failure was `StartupArchiveSynchronizationRetryTests.test_next_startup_repairs_archive_after_first_sync_failure`; its active journal lived at the temporary-directory root while the external archive was a child of that same directory.
- The production constructor correctly rejects archives inside the active runtime data directory. Moved this fixture's active journal into a sibling `runtime/` directory, preserving the external archive under `external/`. No production validation was relaxed.
- Test-only commit: `a75ff7c6660a205ea2c5fd5ff5899a5c880c1626`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Native Actions raid numeric-range regression fixture contract

- Localcast full pytest on `81e04cf02d6a29c274a2427983d3a8a2a236c1ab`: **1,222 passed, 1 failed**. The failing `test_numeric_range_filters_fail_closed_on_invalid_bounds` built a raid event using the obsolete `from_broadcaster_user_id` shape and a non-numeric actor ID, omitting the normalized source/target identities and destination account binding required by the production raid matcher.
- Corrected only the fixture to use source channel `200`, target/channel/account `100`, and actor `200`. The production fail-closed raid identity contract is unchanged.
- Test-only commit: `9ac3f94eadaa2fd253db5ac7de833d85e3cc2d96`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun job `263703e9d40b736d77f72a28e7e1d35a` is running; no pass claim until its result is available.


### OBS event-name surrogate regression uses an actual lone surrogate

- Localcast full pytest on `9ac3f94eadaa2fd253db5ac7de833d85e3cc2d96`: **1,223 passed, 1 failed**. The failing `test_obs_event_property_filters_preserve_json_scalar_types` intended to reject a lone UTF-16 surrogate in an OBS event identifier, but the fixture used the literal six-character escape text `\\ud800`; that is valid ordinary text, not a surrogate code point, so the production identifier validator correctly accepted it.
- Replaced that test value with `"bad" + chr(0xD800)`, ensuring the regression actually exercises the invalid Unicode scalar. Production validation is unchanged.
- Test-only commit: `f271eac3547c2b911e644f147212fadd9e0ad606`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### OBS trigger identifier validation test respects normalized-event Unicode boundary

- Follow-up Localcast run on `63228a1b23718864577652e605181cf97fa6027b`: **1,223 passed, 1 failed**. The first correction generated a real lone surrogate, but `NormalizedEvent.__post_init__` correctly rejects surrogate code points in provider data before the router is called. The test was therefore failing at event construction, not at the router validation it intended to cover.
- Reworked the regression to use a valid normalized OBS event and supply each malformed identifier only in the action trigger configuration. This reaches the router's own fail-closed configuration validation while preserving the provider event contract.
- Test-only commit: `676ae4b1d3797a7b70a6ef60da5e16a6d8dd82f0`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Twitch chat actor mismatch regression asserts the fail-closed output shape

- Localcast full pytest on `c81bb458c23e10a7ecd7738ad162e12e7ee91e12`: **1,249 passed, 1 failed**. The failing regression confirmed mismatched payload user identity is not exported, but then asserted both that `role` was absent and that the absent key returned `None`, causing a `KeyError` before the remaining identity assertions.
- Corrected the test to consistently assert absence for omitted `role`, `userId`, and `user` fields. The first rerun still failed because `userId` retained a contradictory `assertIsNone` lookup; the second correction now asserts the actual omitted-field contract. No production code changed.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending; this correction is test-only and does not establish Twitch chat integration completion.


### Twitch founder badge subscriber-role regression asserts router return contract

- Localcast full pytest on `19598325c8bc2f97c0fc23fb6125213344c4a572`: **1,250 passed, 1 failed**. The founder-badge role regression attempted to read `.id` from the first route result element. The production router contract returns `(action_id: str, ExecutionContext)` tuples, so the assertion raised `AttributeError` before checking the intended role-filter behavior.
- Corrected the test to compare the returned action ID string directly. Production routing and role-filter behavior are unchanged.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending; this test correction alone does not establish Twitch chat integration completion.


### Twitch follow routing rejects non-ASCII numeric identity fixtures

- Localcast full pytest on `8a4c0861b818b9582e675746ec995972bc6819c2`: **1,252 passed, 1 failed**. The failing test expected a follow action to route despite full-width Unicode digits in both normalized channel/actor IDs and the EventSub broadcaster/user IDs.
- The production `channel.follow` matcher explicitly requires ASCII decimal Twitch user IDs and matching broadcaster/channel scope before routing. This is the fail-closed provider contract; malformed identities must not trigger actions. Updated the regression to assert no route is produced. No production code changed.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Native Actions generic Twitch subscription envelope classification

- Localcast full pytest on `8acf6309438874d57612f4dcee66f56a4ccfc860`: **1,255 passed, 1 failed**. The failing regression demonstrated that a legacy generic `channel.subscription` envelope with `is_gift: false` could route against a non-gift trigger even when its optional `event_type` metadata contained the unsupported value `channel.subscription.gifted`; the positive legacy case without subtype metadata also failed to route.
- Root cause: the router validated the type of the configured `is_gift` flag but did not compare it with the legacy envelope's classification, and it did not reject unknown subtype metadata on generic subscription envelopes.
- Added fail-closed validation for optional generic-envelope subtype metadata and exact boolean classification matching when legacy subtype metadata is absent. No test expectations were weakened.
- Production change: `057e73cbacf70b15ac013e1bf2ea4ac31989ef17`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun job `5c2aec35c98d265e1e312057de6d1db3` is running; integration verification pending.


### Native Actions generic Twitch subscription envelope — verification result

- Localcast job `5c2aec35c98d265e1e312057de6d1db3` on production revision `057e73cbacf70b15ac013e1bf2ea4ac31989ef17` completed **FAILED**: **1,255 passed, 1 failed** in 38.26s.
- Exact failure: `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_unknown_generic_subscription_subtype_fails_closed_without_claiming_delivery`, line 2696. The malformed subtype is rejected and leaves the delivery cache empty; the subsequent valid legacy generic event still returns no route where `non-gift` is expected.
- Inspection traced the event through `route()`, the accepted event map, early generic-envelope checks, and the subscription-specific matcher. The positive legacy case is still rejected despite absent subtype metadata and an explicit boolean `is_gift: false`; the precise rejecting predicate has not yet been isolated.
- The previous diagnosis was incomplete: the production change rejects the malformed subtype, but it does not restore the valid legacy route. No further production change is made on this evidence.
- Status: IMPLEMENTED — NOT VERIFIED. This remains a blocker for Native Actions subscription routing; integration verification pending.


### Native Actions Get Input advances queued prompts immediately after a response

- Traced the dashboard response/cancel flow in `web/assets/js/app.js`. `send()` closed the completed dialog and immediately called `poll()` while its `mutating` guard was still true. `poll()` therefore returned without fetching the next queued prompt, leaving the operator waiting for the next 1.5-second interval.
- Changed the send lifecycle to clear the mutation guard in `finally` and only then start the next prompt poll after a successful response/cancel. Failed submissions retain the current prompt and display the API error as before.
- Production change: `3f502d6cbdf4eca3b08c0cd3b46c25d31d94fcbb`.
- Status: IMPLEMENTED — NOT VERIFIED. Browser-level prompt sequencing and JavaScript syntax/test execution have not been run in this environment; the available Localcast runner executes pytest only. Backend/API integration tests do not establish this frontend behavior.


### Router regression verification checkpoint — December 30, 2026

- Localcast job `9b92981f6cb2e00267f87d1149834174` tested revision `6be7ff9bb958e4826d2b3496fd9774320df98b9d` and failed fast after **1,263 passed, 1 failed**.
- The previous generic subscription regression and the stream lifecycle / matched-trigger context tests now passed in this run. The stream lifecycle and context fixtures were brought into line with the current normalized-event contract; the ban reason-filter cases now use distinct action IDs so delivery deduplication cannot mask later filter assertions.
- Remaining exact failure: `tests/test_action_trigger_router.py::DeliveryClaimRetentionTests::test_ban_and_unban_triggers_filter_moderation_identity_and_ban_details`, line 2872. The failing assertion is in the positive reason-filter loop. Production matching behavior has not yet been isolated for this case; no production matcher change is claimed.
- Status: BLOCKED — WITH EVIDENCE for this router test batch. Continue by isolating the exact reason-filter variant and its route result before changing production code.


### Twitch goal-type filter fixtures now satisfy the normalized goal contract

- Localcast job `9eef0f95585dfacfd848a7429ef1f2f1` on revision `a625e8deff09796a477669e4336e04ff24c47603` failed fast after **1,295 passed, 1 failed**. Exact failure: `TwitchGoalTypeFilterValidationTests.test_goal_type_filter_matches_valid_value`.
- Both goal-type test events were incomplete: they omitted the broadcaster ID and mandatory goal fields, and incorrectly supplied an actor ID. The production goal matcher correctly rejected them before evaluating goal-type configuration.
- Test-only correction commit: `f460ea52e2030654c42104e397920187214109c3`; both positive and negative filter fixtures now use complete broadcaster-scoped normalized goal events.
- Full Localcast rerun job `4c9a6ca995f4200dfde596a443afce79` queued against the updated `develop` branch. Status: IMPLEMENTED — NOT VERIFIED pending run result.


### Twitch Hype Train contribution-filter fixtures use broadcaster-scoped envelopes

- Localcast job `4c9a6ca995f4200dfde596a443afce79` on revision `4d4614f6efa27098e5c296674ecffcd0617db74e` failed fast after **1,301 passed, 1 failed**. Exact failure: `TwitchHypeTrainContributionValidationTests.test_valid_contribution_filter_matches`.
- The positive event (and both negative-control events) omitted `broadcaster_user_id` and supplied `actor_id`, while the production Hype Train matcher requires the broadcaster ID to match channel/account and requires no actor. Thus the invalid-filter cases could pass for the wrong reason and the valid case was rejected before contribution matching.
- Corrected all three fixtures to carry broadcaster ID `100` and `actor_id=None`; contribution payload and filter assertions remain unchanged. Test-only commit: `1a03029e2b5a755ded4ca532ddded1f50a5c3ee7`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Hype Train event-counter tests now reach counter validation

- Localcast job `880560eba1610305b31a115509baf682` on revision `548bd483b652695ddac1fe9f9b804e8555c68975` failed fast after **1,302 passed, 1 failed**. Exact failure: `TwitchHypeTrainEventCounterValidationTests.test_omitted_optional_level_and_total_remain_valid`.
- The optional-counter positive event and adjacent negative/payload-validation events used actor ID `200` and omitted `broadcaster_user_id`. The production matcher correctly requires broadcaster ID to match channel/account and actor to be absent, so those tests never reached their intended counter/contribution assertions.
- Corrected the affected event-counter, contribution-payload and malformed-type fixtures to use broadcaster ID `100` and `actor_id=None`; malformed values and assertions remain intact. Test-only commit: `801c483b10a199e3ca9313f941b962fbfc4e12d7`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Prediction top-predictor regression constructs the normalized event envelope

- Localcast job `858392534922f433374dba9b3bdebb63` on revision `1de127240455ab8d4bb9e65012c85126760c88b8` failed fast after **1,309 passed, 1 failed**. Exact failure: `TwitchPredictionTopPredictorIdentityValidationTests.test_end_event_rejects_malformed_predictor_login` raised `TypeError` because its `NormalizedEvent` omitted required constructor fields `platform`, `channel_id`, `actor_id`, `occurred_at`, and `delivery_id`.
- Added the canonical Twitch platform/channel/account scope, no actor, timestamp and delivery ID to the fixture. The malformed predictor login assertion is unchanged; production code is unchanged.
- Test-only commit: `c49446fb36a977f969fddb57b8f6c7e800d98666`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Prediction top-predictor test invokes the repository's native matcher

- Localcast job `a8f6677b7f11488182059a4c6957a3a7` on revision `1074bdb5384ac3cae581b242851b2f6028d6f94a` failed after **1,309 passed, 1 failed**. Exact failure: `TwitchPredictionTopPredictorIdentityValidationTests.test_end_event_rejects_malformed_predictor_login` raised `NameError: matches_trigger is not defined`.
- The test module exposes `NativeActionTriggerRouter`, whose `_matches(trigger, event)` is the established matcher entry point. Replaced the stale, undefined helper call with `NativeActionTriggerRouter()._matches(...)`. The malformed-predictor assertion remains unchanged; production code unchanged.
- Test-only commit: `7151a7087380db34d2a29e0be79bad65b8876231`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch prediction counter tests exercise valid normalized envelopes

- Localcast job `6722deb43ec9091bc15a494e342739c6` on revision `9e5cfd6222c02aca487d46aa2647523d504cfd63` failed after **1,312 passed, 1 failed**. Exact failure: `TwitchPredictionOptionalPayloadValidationTests.test_zero_and_omitted_outcome_counters_are_supported` expected an action route from events that omitted the required broadcaster identity, prediction ID/title, lifecycle timestamps, and the two complete outcomes required by Twitch's normalized prediction contract.
- The neighboring invalid-counter and malformed-outcome tests had the same incomplete-envelope flaw, allowing unrelated validation to satisfy their negative assertions. Rebuilt all three tests around a complete broadcaster-scoped progress event with two complete outcomes; invalid counter values remain the only malformed field in the counter test. The positive test now verifies zero and ordinary counters without adding thresholds. No production code changed.
- Test-only commit: `98767610f729cb0d95dfddd243d5e60f24aea5b1`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Prediction fixture helper avoids unittest's reserved `_outcome` attribute

- Localcast job `97f59d6bd20d0ed0cef46a3e57a8eb03` on revision `144adb7220fde9fc4855095e43b9c1f902aebaf5` failed after **1,310 passed, 1 failed**. Exact failure: `TwitchPredictionOptionalPayloadValidationTests.test_present_outcome_counters_are_validated_without_thresholds` raised `TypeError: '_Outcome' object is not callable` because `unittest.TestCase` already defines `_outcome` as its internal result state.
- Renamed the fixture helper to `_prediction_outcome`; test payload/assertions unchanged. Test-only commit: `83dc2abb499f3b201a59b8c6ca83789246da7142`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch subscription tier tests use a valid broadcaster-scoped envelope

- Localcast job `843c07997b2e6675740e504fdf5794c9` on revision `d58c42c376ccb5ed47957f4e73e3563389d78430` failed after **1,317 passed, 1 failed**. Exact failure: `TwitchSubscriptionEventTierValidationTests.test_supported_event_tiers_and_omitted_legacy_tier_remain_valid` expected routing from synthetic generic subscription events that omitted required broadcaster ID/login/display name. The positive cases also supplied a noncanonical generic subtype in the legacy event_type field.
- Both invalid-tier and positive tier tests now share a complete broadcaster/redeemer identity envelope. Positive cases use the supported `channel.subscription.message` subtype with `is_gift=False`; the legacy no-tier case omits subtype metadata entirely. Invalid tier values remain the only malformed field in their test.
- Test-only commit: `f9cee77ef6d96f3e999208cdb99c4e3657f94351`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription tier fixture diagnostic isolates matcher rejection

- Localcast job `0eef0f0ff01dc763af7c2dd2cc0c2eef` on revision `37e1b686322022b2b45a7e33716efec5e0dab1e6` failed after **1,317 passed, 1 failed** at `TwitchSubscriptionEventTierValidationTests.test_supported_event_tiers_and_omitted_legacy_tier_remain_valid`, despite adding broadcaster and redeemer identity fields.
- Added a direct `NativeActionTriggerRouter._matches` assertion with the exact event data in its failure message before the route assertion. This isolates matcher contract rejection from queue/context creation and will identify which subcase/payload is still invalid. Diagnostic-only test commit: `1a32dd6eb09372e5812d6108f66e484ac3783eda`.
- Status: IMPLEMENTED — NOT VERIFIED; next full run is diagnostic.


### Subscription route diagnostic compares pre- and post-sanitization event data

- Localcast job `2a87021082410551cb5f37e8ce7c8c37` on revision `af854cdb6fef60b99f9702d8b62a30748f9cf1ce` failed after **1,317 passed, 1 failed**. The direct matcher assertion passed, but `route()` still returned no action, indicating the rejection occurs after the direct matcher invocation or after event sanitization.
- Instrumented the router's matcher call to capture the actual event data seen by `route()` and included the candidate action in the assertion message. Diagnostic-only commit: `c2d8f7c0fd7eb568ef583eaf1424467acadba03b`.
- Status: IMPLEMENTED — NOT VERIFIED; next full run is execution-path diagnostic.


### Subscription route diagnostic captures matcher result and envelope metadata

- Localcast job `9f38bbadfc2ad41a9492d76a96d0ab49` on revision `180484509f380c9044258ae1ef53005c18dfea59` failed after **1,317 passed, 1 failed**. The first instrumentation confirmed `route()` invokes the matcher with the same visible event payload and a valid enabled action definition, but did not capture the matcher return value or normalized envelope metadata.
- Expanded the diagnostic wrapper to record the exact trigger, provider, event type, channel/account/actor IDs, payload and matcher result at the route boundary. Diagnostic-only commit: `af853f25cba5756c7a5912aaf0e1714470d1fdf3`.
- Status: IMPLEMENTED — NOT VERIFIED; next full run identifies the precise predicate divergence.


### Native Actions now route legacy subscription events with omitted tier

- Localcast job `f23b5c084788fd77f2842f1cc695efff` on revision `0412a2e620181b7d51df0da374b5e977c7420bc9` failed after **1,317 passed, 1 failed**. The execution-path diagnostic proved the trigger matcher returned `True` inside `NativeActionTriggerRouter.route()`, but the action was then discarded by the subscription context-projection branch.
- Root cause: the matcher correctly treats tier as optional, but route projection unconditionally `continue`d unless tier was one of `1000/2000/3000`. Thus a valid legacy generic subscription envelope with no tier matched but never reached the action queue. Removed that redundant guard; invalid supplied tiers remain rejected by the matcher, and tier-derived variables are emitted only when a valid tier exists.
- Completed the subscription message fixtures with the required cumulative/duration/message payload, and removed temporary route instrumentation. Production commit: `77d4c01448b5a0bf5e1a270aa5047943a5d35f4a`; test commit: `1f20d1185f0fdc6e8d54c7f4a4337da2b7b4c102`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite and adjacent EventSub/runtime integration reruns.


### Subscription projection fix passed the matcher but positive test still fails later in routing

- Localcast job `c8c87a9cd6fbb6dbe4809f9b6f149777` on revision `a482ec581d87be997958a3c165949905f2ca53cb` failed after **1,317 passed, 1 failed** at the subscription tier positive test. Removing the unconditional tier guard did not yet produce a route, so the projection path still has another rejection condition or the fixture is incomplete.
- Added the exact `data` case to the assertion failure message to identify whether the failure is a specific subtype or the generic legacy case. Diagnostic-only commit: `85d7b4c9b3506b53c02eaf3f55693b15bc50fd17`.
- Status: IMPLEMENTED — NOT VERIFIED; investigate this same workflow from the remaining projection predicates rather than repeating the tier edit.


### Legacy generic subscription route test isolates matcher versus projection

- Localcast job `d48eb47e26e86dec3620ee5aadf26378` on revision `bc2302326386b3679bc3da5d2280bcac508bbe71` failed after **1,317 passed, 1 failed**. The failing subcase is specifically the legacy generic envelope with no subtype and no tier (`data={}` before common fixture fields are merged).
- Added a direct matcher assertion for that exact event before calling `route()`. This distinguishes the matcher's generic-envelope compatibility gate from the later Native Action projection path. Diagnostic-only commit: `417ea2da34ea0eab1742cd5c5d97b2df024938d9`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun.


### Omitted-tier compatibility case now models the legacy subtype envelope

- Diagnostic Localcast job `6b8c6661a67c3e5c7e89c1c9c53f7713` on revision `fe222e8190b4050ce8f3beb363f7e2c0f5f4a10f` showed the matcher rejects the generic `channel.subscription` envelope when subtype metadata is absent, even with `is_gift=False`. That generic shape is not the intended legacy tier-omission case; the compatibility contract carries the concrete subtype in `data.event_type`.
- Changed the final positive case to a legacy generic envelope with `event_type="channel.subscription.message"` and no `tier`, preserving the complete message payload. This specifically exercises the route projection defect fixed in `77d4c014` without asserting unsupported generic subtype semantics. Test-only commit: `6cd0ef92713ae4fb624b5b3d9948829fb5694a86`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Reward-redemption payload tests now include the full required Twitch envelope

- Localcast job `a342994e78a0173f9a917bad9438d32a` on revision `332e317317936eef83fe02335acc4daa1a01b577` failed after **1,319 passed, 1 failed** at `TwitchRewardRedemptionPayloadValidationTests.test_valid_reward_payload_matches_without_cost_threshold`.
- Production matching correctly requires the complete normalized redemption contract: redemption UUID/token, broadcaster and redeemer identity, user input, RFC3339 redeemed timestamp, lifecycle status, and reward `id/title/prompt/cost`. The tests supplied only `reward` and `status`, and the positive case used cost 0 although the contract requires at least 1. Rebuilt invalid and positive cases with a valid complete envelope; each negative case now varies only its intended reward field, and positive decimal/UUID reward IDs use cost 100. Production code unchanged.
- Test-only commit: `0082ec0a1e1cf0e31d9d74d585a7f3d7fe0b3f4d`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Redemption update/status/lifecycle tests share the complete Twitch event envelope

- Localcast job `d75eaef3e9887927d8a6980ac39b59ef` on revision `15a761b3e8380e5636e4f748cdd9f4f3c5c7522c` failed after **1,320 passed, 1 failed** at `TwitchRewardRedemptionUpdateIdentityTests.test_status_update_requires_a_valid_redemption_id`. As with the preceding reward test, the fixtures omitted required broadcaster/redeemer names, user input, redeemed timestamp, and reward prompt; the reward cost/ID were also not consistently valid.
- Added a shared `redemption_event` fixture builder for update identity, status/input validation and lifecycle-variable tests. It supplies the complete normalized envelope and merges intentional invalid values into otherwise valid fields. The missing-status test explicitly omits status; invalid input/cost cases now assert strict event rejection rather than expecting partial action contexts. Status lifecycle cases use add/update event types consistent with allowed states.
- Test-only commits: `737be149712e9a3bd8ff9bd053888e052baf5a73`, `5665ebe4893e4d463a5ad3f8dd874ab0a8fab174`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Redemption input length test expectation matches the actual string length

- Localcast job `ab2092d62010e551d5586337c118bc88` on revision `7d75ebcaff162ddcf2baff4cf113ea8e354871a6` failed after **1,327 passed, 1 failed**. Exact failure: `TwitchRewardRedemptionLifecycleActionVariableTests.test_redemption_input_metadata_distinguishes_empty_and_nonempty_input` expected length 13 for `"Dance please"`, which is 12 characters (5 + 1 + 6).
- Corrected only the expected value to 12. Production behavior and payload remain unchanged. Test-only commit: `bcabf5a5a197f572d624571347586ceb6ff21d95`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Malformed redemption input is rejected before action-context projection

- Localcast job `a4619f67ad3d4b84675515cfb2ddab7d` on revision `a777f5b8ea2924053950322ba241dc0da590c2e8` failed after **1,328 passed, 1 failed**. Exact failure: `TwitchRewardRedemptionLifecycleActionVariableTests.test_redemption_input_metadata_omitted_for_invalid_input_type` indexed an action context for a list-valued `user_input`, but the normalized redemption contract requires a string and the router correctly rejected the event entirely.
- Updated the assertion to expect no routed action for malformed input rather than expecting a partial context. Test-only commit: `c5ab5888fc25182c6943fb5ffed2d24421fd0a45`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Redemption lifecycle status aliases use matching add/update trigger types

- Localcast job `eb1fc74a1c191027ba1409a76a6683bf` on revision `4cb4e9e25433115f0f0afa172e3e03da0c6a7661` failed after **1,329 passed, 1 failed** at `TwitchRewardRedemptionLifecycleActionVariableTests.test_redemption_status_exposes_boolean_and_terminal_aliases`. The unfulfilled case is an add event, while fulfilled/canceled are update events; the test routed all three through the update trigger type, so the valid add event correctly did not match.
- Aligned each event with its corresponding trigger type. Also made the status-flag casefold check choose update for `Canceled` as well as lowercase `canceled`. Test-only commit: `813c81816fc6085a63fe36b5559bd26e3c4b9fbb`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Redemption lifecycle status assertion handles canonical case-insensitive status

- Localcast job `9e06d92aed6d2542a4962109ef380fad` on revision `6531028b11cac42ab8bee0b3bd1ab39101e4e6a6` failed after **1,332 passed, 1 failed**. The test correctly routed `"Canceled"` as an update event but its assertion branch compared the original value to lowercase `"canceled"`, incorrectly expecting the add-only flag behavior.
- Changed the assertion branch to compare `status.casefold()`; production behavior unchanged. Test-only commit: `e9bf63668c548e2a00c80483c6e47d661ad2414d`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Case-insensitive canceled redemption status uses update-only lifecycle assertion

- Localcast job `9e06d92aed6d2542a4962109ef380fad` on revision `6531028b11cac42ab8bee0b3bd1ab39101e4e6a6` failed after **1,332 passed, 1 failed** in `TwitchRewardRedemptionLifecycleActionVariableTests.test_status_flags_are_exclusive_and_case_insensitive`. The fixture correctly used an update event for `Canceled`, but the assertion compared the raw string to lowercase `"canceled"`, incorrectly expecting no `redemptionStatusUpdated` flag.
- The current `develop` test now checks `status.casefold() == "canceled"`, matching the event contract. This is a test assertion correction only; no production behavior change. It is included in the follow-up revision after `6531028`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite run on the current head.


### Redemption status alias test indentation corrected after compile-time failure

- Localcast job `3d3ab63cd438f24c256876bf5e2d4cef` on revision `575167516cefcf01b02cd1c9477ab984b06e7e67` stopped during collection with `IndentationError` at `tests/test_action_trigger_router.py:4049`. The trigger-type adjustment had over-indented the event construction under its `subTest` block.
- Corrected indentation only; no test behavior changed. Test-only commit: `b7db5754293ca5c904ed28acaa0ce3201df7193c`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Redemption status alias test indentation repaired

- Localcast job `3d3ab63cd438f24c256876bf5e2d4cef` on revision `575167516cefcf01b02cd1c9477ab984b06e7e67` stopped during collection: `IndentationError` in `tests/test_action_trigger_router.py` line 4049. The diagnostic subTest wrapper had introduced inconsistent indentation; no tests executed in that run.
- Replaced the complete status-alias test method with consistently indented code, retained a subTest per status and added an explicit route-count assertion with payload context. Test-only commit: `a6a030cc69abcea43c12f47e94976514b75dcaa7`.
- Status: IMPLEMENTED — NOT VERIFIED; focused/full suite rerun pending.


### Reward string boundary fixtures now satisfy the normalized redemption contract

- Localcast job `8b769c02b680fe6728a8145cd97a7867` on revision `b7db5754293ca5c904ed28acaa0ce3201df7193c` passed collection and failed after **1,333 passed, 1 failed** at `TwitchRewardRedemptionStringBoundaryTests.test_maximum_reward_id_and_title_lengths_are_accepted`.
- The boundary tests supplied only reward/status and omitted required normalized envelope fields. They also used `"r" * 64` as a supposedly valid reward ID even though the Twitch ID contract accepts numeric IDs or UUIDs, not arbitrary letters. Rebuilt the cases with the shared complete `redemption_event` fixture, 65/64-digit numeric IDs, 46/45-character titles, valid prompt and positive integer cost. Test-only commit: `c5b164d63b50b5131cf9046283c00eb80cc8f078`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription actor validation fixtures include broadcaster and message envelopes

- Localcast job `50918f85dbe79fa0aa16fb2bf3fc029d` on revision `9da7626199bb594520144083b46a1108d694a226` failed after **1,336 passed, 1 failed** at `TwitchSubscriptionActorPayloadValidationTests.test_valid_mixed_case_login_and_omitted_identity_remain_supported`.
- Both positive and negative actor identity cases omitted mandatory broadcaster identity and subscription-message payload fields. The router correctly rejected the event before reaching the actor-field validation. Rebuilt the class around a complete broadcaster-scoped message envelope; malformed actor fields are now the only invalid values, and the second positive case still omits optional redeemer identity fields.
- Test-only commit: `6dad9587f4be175891eff0085875168006a2aa8b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription actor payload tests now include broadcaster scope

- Localcast job `50918f85dbe79fa0aa16fb2bf3fc029d` on revision `9da7626199bb594520144083b46a1108d694a226` failed after **1,336 passed, 1 failed** at `TwitchSubscriptionActorPayloadValidationTests.test_valid_mixed_case_login_and_omitted_identity_remain_supported`.
- The subscription matcher requires a valid `broadcaster_user_id` matching `event.channel_id`; both positive and negative actor tests omitted that required EventSub envelope. Added a reusable `subscription_event` fixture with broadcaster identity, valid baseline user identity, subtype, gift flag, tier, counters and message. Actor-specific cases override only the intended fields. Test-only commit: `461470ef3dee8d86153323c4dbe134f19221077f`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription counter validation tests use valid broadcaster-scoped envelopes

- Localcast job `aeb163b3e3a85eaef45e0df6a1119c72` on revision `461470ef3dee8d86153323c4dbe134f19221077f` failed after **1,340 passed, 1 failed** at `TwitchSubscriptionOptionalCounterPayloadValidationTests.test_zero_and_omitted_subscription_counters_remain_valid`.
- The counter tests were another older fixture family omitting mandatory `broadcaster_user_id`, which the matcher requires to equal `event.channel_id`. Reused `subscription_event` for both malformed-counter and positive zero/omitted-counter cases so each case isolates its intended counter field. Test-only commit: `21cee7760549b71da6d95dfa530d25168c116feb`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription counter tests preserve mandatory message fields while varying counters

- Localcast job `aeb163b3e3a85eaef45e0df6a1119c72` on revision `461470ef3dee8d86153323c4dbe134f19221077f` failed after **1,340 passed, 1 failed** at `TwitchSubscriptionOptionalCounterPayloadValidationTests.test_zero_and_omitted_subscription_counters_remain_valid`.
- The positive and invalid counter fixtures omitted broadcaster identity and mandatory subscription-message fields. In addition, the no-counter case omitted `cumulative_months` and `duration_months`, which are mandatory for a subscription message; only `streak_months`, `total`, and `cumulative_total` are optional. Rebuilt tests with complete broadcaster/redeemer/message envelopes, kept cumulative/duration present in the omission case, and varied each invalid counter independently.
- Test-only commit: `e0e30b87a80eeb5e533c851ede1e1cda63cd530f`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription zero-counter case keeps required month counters positive

- Localcast job `67cef33a6da6813d6b40ced0bfe439bf` on revision `e0e30b87a80eeb5e533c851ede1e1cda63cd530f` failed after **1,340 passed, 1 failed** at `TwitchSubscriptionOptionalCounterPayloadValidationTests.test_zero_and_omitted_subscription_counters_remain_valid`.
- The complete envelope exposed a contract distinction: `cumulative_months` and `duration_months` are mandatory positive counts for subscription-message events; `streak_months`, `total`, and `cumulative_total` may be zero or omitted. Updated the positive zero case to retain required counts at 1 while testing zero on the optional counters. The omission case already keeps mandatory defaults. Production code unchanged.
- Test-only commit: `a0ebe99962b70c44c16739091df66acacb5d10d9`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription counter positive case needs matcher/projection isolation

- Localcast job `b40a8a034529f10e3149a0a54dc82a0c` on revision `a0ebe99962b70c44c16739091df66acacb5d10d9` failed after **1,340 passed, 1 failed** at the positive zero/omitted subscription counter test even after keeping required cumulative/duration counts positive.
- Added a direct `_matches` assertion and included the exact counter payload in the route assertion message. This determines whether the remaining rejection is counter validation or the subsequent action-context projection. Diagnostic-only commit: `1a67c767ed2e4e783a74bcb33e5eb269448fe22d`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun.


### Subscription message counter matcher now agrees with projection requirements

- Localcast job `b40a8a034529f10e3149a0a54dc82a0c` on revision `a0ebe99962b70c44c16739091df66acacb5d10d9` failed after **1,340 passed, 1 failed** at `TwitchSubscriptionOptionalCounterPayloadValidationTests.test_zero_and_omitted_subscription_counters_remain_valid`. The route matcher accepted zero cumulative/duration/streak counters, but the later action-context projection correctly rejected a subscription message with those values. Thus `_matches()` and `route()` disagreed about the same event.
- Production fix: for `channel.subscription.message`, matcher now requires cumulative and duration months in `1..10,000,000`, and an optional streak in `1..cumulative_months`, matching the projection's existing contract. Updated tests to verify zero values remain accepted only for optional legacy `total`/`cumulative_total`, omitted streak is valid, and zero required/present streak counters are rejected. Commits: production `34fc3021b1c7e1f9cb1468f15e54001e645f9e6c`; tests `8ae70562a2019f15d7210d961d01d816730439b3`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite and EventSub-to-action integration rerun.


### Native subscription projection now accepts zero streak-month counts

- Localcast job `702069a230c13fa89e7f20b2e11b7e50` on revision `61eed6b3a28dc8bdb9a4d857174437bf290506e4` failed after **1,340 passed, 1 failed**. The added direct `_matches` assertion passed, proving the counter payload satisfied trigger matching; `route()` then discarded it during subscription-message context projection.
- Root cause: matcher validates present subscription counters as nonnegative integers (zero allowed), but the projection branch required `streak_months >= 1`. Changed projection validation to allow `0 <= streak_months <= cumulative_months`, aligning the action-routing stage with the matcher and optional counter contract. Production commit: `9d44cbeba0d8a4a2e38e8888893060f63479e895`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch notice identity isolation tests snapshot execution arguments

- Localcast job `c0e5b638ae0fd8ab02ec6603ec6428ba` on revision `f00542bfca483ae3f031124377de9a1d5540ee5a` failed after **1,342 passed, 1 failed** at `TwitchNoticeIdentityIsolationTests.test_non_raid_notice_user_does_not_populate_raid_variables`. The test indexed `ExecutionArgumentStack` directly, but that object exposes a snapshot API rather than mapping subscription.
- Updated both watch-streak and raid notice tests to call `.arguments.snapshot()` before key assertions. Production code unchanged. Test-only commit: `7d8f32bf29fdc77d18bdc73acf407daedbd58e8c`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Raid notice identity fixture uses Twitch's numeric user ID format

- Localcast job `0bc3acb2dc67d2c6bcfd2c678faf64b1` on revision `23d5f4c8e1ac95948cd40d8709f6fcf35d77bc40` failed after **1,343 passed, 1 failed** at `TwitchNoticeIdentityIsolationTests.test_raid_notice_exposes_raid_identity`.
- The test used `raider-2` as the raid actor and nested raid `user_id`. Twitch user IDs are numeric strings; the production router correctly withheld `raidUserId` for that malformed identity. Replaced the fixture and expected ID with numeric `300`. Test-only commit: `1bca3bf20e1566c8cb8744c3a32600ccebeae6ac`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Raid notice identity fixture includes broadcaster identity

- Localcast job `0bc3acb2dc67d2c6bcfd2c678faf64b1` on revision `23d5f4c8e1ac95948cd40d8709f6fcf35d77bc40` failed after **1,343 passed, 1 failed** at `TwitchNoticeIdentityIsolationTests.test_raid_notice_exposes_raid_identity`. The test's raider ID had been corrected to a numeric Twitch user ID, but the event still omitted broadcaster login/display name; the production notice projection requires a valid broadcaster envelope before exposing raid identity.
- Added `broadcaster_user_login="streamer"` and `broadcaster_user_name="Streamer"` to the fixture. The raider identity and assertions remain unchanged. Test-only commit: `f57bb38c54fb6296f1bcae19f66fb235c846d697`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Account-scoped follow filter tests now use valid Twitch follow payloads

- Localcast job `65f132281535a913361f6611d01a296e` on revision `f57bb38c54fb6296f1bcae19f66fb235c846d697` failed after **1,345 passed, 1 failed** at `AccountScopedTriggerFilterRoutingTests.test_account_id_filter_matches_only_the_verified_event_account`.
- Both follow events used a nonnumeric channel ID and empty data. Native follow matching correctly requires a numeric broadcaster/user ID, bounded login/display names and an RFC3339 `followed_at`. Added a shared complete follow-event fixture; the account-specific and missing-account scenarios remain unchanged. The no-fallback case now uses a valid channel ID of `100` and an `account_id` filter of `100`, ensuring a buggy channel-ID fallback would incorrectly match. Test-only commit: `59c1eea7be009be3345aade6dabdc955b7ae520b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Native Action common trigger scope filters now constrain routing

- Localcast job `65f132281535a913361f6611d01a296e` on revision `f57bb38c54fb6296f1bcae19f66fb235c846d697` failed after **1,345 passed, 1 failed** at `AccountScopedTriggerFilterRoutingTests.test_account_id_filter_matches_only_the_verified_event_account`.
- Root cause: `_matches()` allowed and validated common `platform`, `channel_id`, `account_id`, and `actor_id` keys but never compared them to the normalized event. These saved trigger settings therefore had no effect. Added exact comparisons for all four fields; `account_id` uses only the explicit `event.account_id` and does not fall back to `channel_id`. Added focused positive/negative coverage for platform, channel and actor scope; the existing account tests cover explicit account match and missing-account fail-closed behavior.
- Commits: production `0d246b64dcf420efb7dcc494a2b65b5c40fc6486`; tests `5b5205b45cd34e4f5686333db396e47c6c067200`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite and native EventSub route integration rerun.


### Common scope filter tests isolate generic events from Twitch EventSub schema

- Localcast job `43c14fae4b7de75874113c7ce606b9d7` on revision `141a80700d00905b1f1392261fc015d85faf7d87` failed after **1,346 passed, 1 failed** in the new platform/channel/actor scope test. The fixture used a Twitch `channel.follow` event with arbitrary nonnumeric channel/account IDs and an empty payload, so the existing Twitch EventSub schema correctly rejected it before common-scope filtering.
- Reworked the account/platform/channel/actor scope tests to use a valid generic `custom.event` envelope with a declared event name. This keeps the test focused on the common filters without weakening native Twitch event validation. Test-only commit: `c2ded5247da4733510ca3257e509c369fdbe0ca1`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Custom-event trigger event_name filter is accepted by saved-trigger validation

- Localcast job `aab30d605b7e5a4364e518fd3a614d24` on revision `8ca34eecc5805be3df00200e2a48a86dc061066d` failed after **1,345 passed, 1 failed** at the account-scope test after switching it to a generic `custom.event` envelope.
- Root cause found while tracing the route: `_matches()` had a `custom.event` event-name predicate, but its allowed-config-key table fell through to `common_keys` and rejected `event_name` before that predicate could run. Added `event_name` to the allowed keys for `custom.event`. Production commit: `2980d85c2e96d5f30ff9618d4574e15634ce67c4`.
- The generic scope test now exercises an actual custom event with a matching event-name filter and verifies common filters. Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Custom Event triggers now accept common scope filters

- Localcast job `aab30d605b7e5a4364e518fd3a614d24` on revision `8ca34eecc5805be3df00200e2a48a86dc061066d` failed after **1,346 passed, 1 failed** in `AccountScopedTriggerFilterRoutingTests.test_account_id_filter_matches_only_the_verified_event_account`. The test had been moved to a valid internal `custom.event` envelope, but the trigger config allowlist permitted only `event_name`; it rejected the common `account_id` filter before the common scope matcher could evaluate it.
- Expanded the Custom Event allowlist to include `common_keys` alongside `event_name`. This makes platform/channel/account/actor scope filters available to custom events, consistent with the shared scope-filter contract. The existing account-specific, missing-account, and platform/channel/actor tests exercise the full route. Production commit: `a813227fd5a415a7dd8e347a3e587b0d5db2ce74`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Account scope test adds direct matcher diagnostic

- Localcast job `32a829995446b8efbb0de932ebd5d84e` on revision `1075b5535eeac18385b993ad1dcc96564b9bbf19` failed after **1,345 passed, 1 failed** at the positive account filter route assertion, even after `custom.event` accepted `event_name`.
- Added a direct `_matches()` assertion with the complete normalized event and trigger definition in the failure message before the route assertion. This isolates saved-trigger validation/matching from downstream action-context creation. Diagnostic test commit: `5d3486da8269e999e310945f3e94d7a85acaab62`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun; do not make further speculative edits until matcher result is known.


### Common scope filter diagnostic identifies individual failing predicate

- Localcast job `2eda85f0ae15cae34ccb34a87e4acb0c` on revision `11733e51877bbced10fa418720effcf12c97bcfc` passed the direct account matcher assertion and the account route, but failed in the separate platform/channel/actor filter test after **1,346 passed, 1 failed**.
- Added a direct matcher assertion inside the per-key subTest to identify whether `platform`, `channel_id`, or `actor_id` is the rejecting predicate before investigating route execution. Diagnostic-only commit: `15779b7f6c4883b87e74306d835be7a6755cf95a`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun.


### Common scope filter tests use fresh routers to avoid delivery deduplication

- Localcast job `2eda85f0ae15cae34ccb34a87e4acb0c` on revision `11733e51877bbced10fa418720effcf12c97bcfc` failed after **1,346 passed, 1 failed** at `AccountScopedTriggerFilterRoutingTests.test_platform_channel_and_actor_filters_are_enforced`.
- Direct `_matches` assertion passed. The test reused one router and one delivery ID for three independent positive scope-filter cases; the first successful route correctly claimed the delivery, so subsequent positive routes were suppressed by deduplication. Changed each route assertion to use a fresh router, keeping the same event/filter semantics and preserving the deduplication contract. Test-only commit: `b8447c751ed56b7b3ed5617795bb54e73be9352b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Common scope filter test now uses unique delivery IDs per independent route

- Localcast job `7a45acea1fa8b217a5013197125b2d32` on revision `ad82eac45a3ac711180c6b219344e7480467d9fc` showed the direct `_matches()` assertion passes for each of the platform/channel/actor filters, but the second `route()` call returned no action after **1,346 passed, 1 failed**.
- Root cause: the test reused one router and one delivery ID across multiple logically independent route calls. The router correctly deduplicates already-seen deliveries, so later assertions were suppressed even though their matchers returned true. Each case now uses a distinct delivery ID via `dataclasses.replace`. Test-only commit: `c9a7accfceeab84e7bbaf067a01fe4dbddacd007`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Scope test edit restored unrelated delivery-deduplication assertion

- Localcast job `e3d80a9b8fb69dddc6a43422e2f22e09` on revision `ae678782fd73a63ff4130af9da2f20595ea9201b` failed after **1,227 passed, 1 failed** with `NameError: scoped_event is not defined` in the pre-existing `test_provider_delivery_identity_deduplicates_but_missing_identity_does_not`.
- The scope-test edit had accidentally replaced an unrelated `router.route(event, definition)` occurrence elsewhere in the file. Restored that test and completed the scope loop correctly: unique delivery IDs for positive and negative checks, same router instance, and explicit matcher assertions. Test-only commit: `79452637a22905aad1bbf465b23106479b0acca8`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Negative ad-break EventSub fixture includes the required normalized actor field

- Localcast job `aa608742cb48a0e0df7360440d62d5e1` on revision `91dba18eec9a6cbf55eaf4b5933eb43910446422` failed after **1,347 passed, 1 failed** at `AdBreakTriggerRoutingTests.test_ad_break_trigger_does_not_match_other_channels_or_event_families` because its `NormalizedEvent` constructor omitted required `actor_id`.
- Added `actor_id="requester-2"` to the negative other-channel envelope. This restores the normalized event shape while keeping the channel mismatch under test. Test-only commit: `b91f0506c9f99c49d112edd203805eef6ce209fd`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Ad-break routing tests construct complete Twitch envelopes

- Localcast job `aa608742cb48a0e0df7360440d62d5e1` on revision `91dba18eec9a6cbf55eaf4b5933eb43910446422` failed after **1,347 passed, 1 failed**. Exact failure: `AdBreakTriggerRoutingTests.test_ad_break_trigger_does_not_match_other_channels_or_event_families` omitted required `actor_id` from its `NormalizedEvent` constructor. The positive ad-break fixture also used nonnumeric broadcaster/requester IDs, contrary to the production Twitch identity contract.
- Both ad-break fixtures now use numeric broadcaster/requester IDs, matching channel/account scope, valid broadcaster/requester login/display names, timestamps and duration. The positive filter values and negative other-channel scenario remain intact. Test-only commit: `f4960ad847b34b564f913e3336cfc99ea22927a8`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Ad-break cross-family negative test reuses a complete event envelope

- Localcast job `08d1c720b070445c8078e713e67b2845` on revision `e772cab9a825494cd2bdb96785d3da9b64f3c46b` failed after **1,347 passed, 1 failed** because the ad-break test called nonexistent `self.event()` when constructing its negative `channel.follow` event.
- Replaced that call with `dataclasses.replace(event, event_type="channel.follow", delivery_id=...)`, preserving the complete existing normalized event while changing only the event family and deduplication identity. Test-only commit: `194d4289c714a5982c28ecad39e018a3506cad23`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Ad-break cross-channel and cross-family negatives use valid events

- Localcast job `08d1c720b070445c8078e713e67b2845` on revision `e772cab9a825494cd2bdb96785d3da9b64f3c46b` failed after **1,347 passed, 1 failed** because the negative ad-break test called `self.event()`, a helper belonging to another test class. The next revision used `replace(event, event_type="channel.follow")`, but the other-channel event still used nonnumeric Twitch IDs and omitted requester/broadcaster identity, making that negative assertion pass for unrelated validation failures.
- Replaced both negative fixtures with complete valid Twitch events: another broadcaster/requester pair with numeric IDs and full identity, plus a valid follow event for the cross-family case. The configured channel mismatch is now the sole reason the ad-break negative event is rejected. Test-only commit: `fda9f7f3286c8a576fcd2ac6d5fcb53a36f8c09b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Viewer identity tests align with provider-neutral and explicit-account contracts

- Localcast job `6e248b702297588a4104fcd9aa41029c` on revision `a9dce4a91d2cfb987674d5f8036e92e65b6071f7` failed after **1,357 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_non_twitch_channel_scope_is_not_inferred_as_account_identity`.
- The test used `channel.follow` for a YouTube event even though follow is Twitch-native and correctly rejects non-Twitch providers. The adjacent explicit/legacy Twitch identity tests also had incomplete follow envelopes and asserted the old, incorrect channel-ID fallback for missing account IDs. Rebuilt explicit and legacy cases with valid Twitch follow payloads and numeric identities; legacy now correctly expects `account_id=None`. Changed the non-Twitch case to a provider-neutral chat-message event, preserving the assertion that channel scope is not an account identity. Test-only commit: `5ac17392df18b075037d1147b1969ddfbace0136`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Channel-follow Native Action trigger remains provider-neutral

- Localcast job `6e248b702297588a4104fcd9aa41029c` on revision `a9dce4a91d2cfb987674d5f8036e92e65b6071f7` failed after **1,357 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_non_twitch_channel_scope_is_not_inferred_as_account_identity`.
- Root cause: `channel.follow` was included in the Twitch-only trigger set and its matcher unconditionally required Twitch broadcaster/user IDs, logins, and follow timestamp. This contradicted the existing provider-neutral follow contract (the test explicitly verifies a YouTube follow event routes without inferring account identity). Removed `channel.follow` from the Twitch-only set and scoped the Twitch EventSub payload validation to Twitch events only; other providers use their normalized `channel.follow` envelope. Production commit: `4170dd97f11fdcd35442996b3f28a147489d3ca8`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite and provider-adapter integration rerun.


### Twitch legacy account context alias remains a compatibility projection

- Localcast job `ba287d2d56917a5f0fd04f938906e2e0` on revision `ecd0926c554a65f46b436229fe252291092ba2a0` failed after **1,357 passed, 1 failed** because the revised identity test expected `account_id=None` on a legacy Twitch event without explicit account identity.
- The production context projection intentionally preserves a Twitch-only legacy `account_id=channel_id` compatibility alias for old EventSub consumers; canonical `actor_identity` remains absent unless explicit account identity exists, and the shared scope-filter matcher still compares only `event.account_id` (never the channel fallback). Restored the legacy alias assertion to `"100"`; the separate non-Twitch test continues to assert no channel-to-account inference. Test-only commit: `8b665de5bdc373225ad44e57293bab4b7a7c302a`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Legacy Twitch account_id projection retains documented channel-scope alias

- Localcast job `ba287d2d56917a5f0fd04f938906e2e0` on revision `ecd0926c554a65f46b436229fe252291092ba2a0` failed after **1,357 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_routed_context_carries_canonical_viewer_identity_only_with_explicit_account`.
- The failing assertion expected `account_id=None` for a legacy Twitch envelope without explicit account_id. That contradicted the documented compatibility behavior and two existing tests: legacy Twitch events expose `channel_id` through the historical `account_id` action variable, while canonical `actor_identity` remains `None` unless explicit account identity exists. Current `develop` test asserts that contract (`account_id == "100"`, `actor_identity is None`). Test correction is present in current head `f8bd16c6330f62bdeaaf5cbd8eab98e20a02210d`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Restore Twitch-native guard for channel.follow after invariant test failure

- Localcast job `8b66d5b54f0e67b8e292a01817197256` on revision `f8bd16c6330f62bdeaaf5cbd8eab98e20a02210d` failed after **1,206 passed, 1 failed** at `NativeActionTriggerRouterTests.test_eventsub_routes_are_twitch_native_except_shared_chat_triggers`: the repository invariant explicitly requires every native EventSub route, including `channel.follow`, to be Twitch-only.
- The preceding `channel.follow` provider-neutral change was based on an older test revision; the current test now exercises non-Twitch generic chat-message scope, not non-Twitch follow. Reverted the change: restored `channel.follow` in `TWITCH_NATIVE_TRIGGER_TYPES` and restored its fail-closed Twitch EventSub envelope validation. Production revert commit: `58b635ed4ac7cca972aa4d3f0345db8cdc0d7a60`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch Follow trigger is restored to the native provider guard set

- Localcast job `8b66d5b54f0e67b8e292a01817197256` on revision `f8bd16c6330f62bdeaaf5cbd8eab98e20a02210d` failed after **1,206 passed, 1 failed** at `NativeActionTriggerRouterTests.test_eventsub_routes_are_twitch_native_except_shared_chat_triggers`. The contract audit found `channel.follow` was missing from `TWITCH_NATIVE_TRIGGER_TYPES`, despite being a Twitch EventSub event and having Twitch-specific payload validation in `_matches`.
- Restored `channel.follow` to the native trigger set so the shared early provider guard applies consistently. Production commit: `b9e61614d6def59cbc73195a05ad0a16c2ef0b57`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription subtype gift/resub routing fixtures carry complete Twitch EventSub payloads

- Localcast job `a1c49de6430292aeafb66c81312cdeb4` on revision `1889eff8ffe5572e135ea059ec90758bef16de49` failed after **1,359 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_subscription_subtype_filter_supports_gift_and_resub_message`.
- Both fixtures omitted required broadcaster identity; the gift event additionally omitted `is_anonymous`, positive `total`, and valid numeric gifter ID; the resub message omitted valid subscriber identity, positive cumulative/duration months, and message object. Rebuilt both with the shared `subscription_event` envelope builder and valid Twitch fields. Test-only commit: `f4a458269fa8886a1bc22ba2f3174a882a68f325`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription subtype filter fixtures use complete Twitch gift and resubscription envelopes

- Localcast job `a1c49de6430292aeafb66c81312cdeb4` on revision `1889eff8ffe5572e135ea059ec90758bef16de49` failed after **1,359 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_subscription_subtype_filter_supports_gift_and_resub_message`.
- The gift fixture used a descriptive `gifter-1` instead of a numeric Twitch user ID and omitted broadcaster identity, gifter login/display name, `is_anonymous`, and the required positive gift `total`. The resubscription fixture likewise omitted broadcaster identity, canonical user identity, positive month counters and the message object. The router correctly rejected the incomplete gift before evaluating `event_types`.
- Rebuilt both events as valid Twitch normalized envelopes, preserving the intended positive subtype match and cross-subtype negative assertions. Test-only commit: `300bfce08f5d2e9021efc8874d8b9966d2bc9aaf`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Gift subtype fixture omits the generic legacy is_gift field

- Localcast job `66f223fe3765b1cb97fcf3cc7a91d513` on revision `7810d1f52326e81ec87c7a160aece1a7f8ae5f9a` failed after **1,359 passed, 1 failed** at the gift positive route assertion. The shared `subscription_event()` fixture supplied `is_gift=False` by default for all subtype events. That legacy flag is valid for generic `channel.subscribe` envelopes, but Twitch's `channel.subscription.gift` batch event has an authoritative gift subtype and does not carry this boolean; the matcher correctly rejects contradictory `is_gift=False` metadata.
- Extended the fixture helper with an explicit `omit_fields` option and removed `is_gift` only from the canonical gift event. The resubscription message retains its required `is_gift=False` field and complete message/counter envelope. Test-only commit: `7fe83020cdc56f6f554751f32cfa69facd986ba4`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription gift matcher diagnostic isolates the rejection boundary

- Localcast job `66f223fe3765b1cb97fcf3cc7a91d513` on revision `7810d1f52326e81ec87c7a160aece1a7f8ae5f9a` failed after **1,359 passed, 1 failed** at the positive gift-subscription route assertion, despite the fixture now carrying the full broadcaster/gifter identity, anonymity flag and gift count.
- Added a direct `NativeActionTriggerRouter._matches()` assertion with the complete payload in its failure message before `route()`, to determine whether rejection is in trigger validation or the subsequent action-context projection. Diagnostic-only commit: `6095da68e8de55829efcdbc1886776c6187390db`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun.


### Subscription end and new-subscription filter fixtures use valid broadcaster and viewer identity

- Localcast job `ea63ec22e6dcdc895d11ddbb8abe2f04` on revision `094a09b28f45e02e9889d22583080abe22caac26` failed after **1,360 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_subscription_trigger_can_match_only_subscription_end_events`.
- The end-event fixture omitted the required broadcaster ID/login/display name and used nonnumeric `user-1` for the Twitch viewer/actor. The adjacent negative `channel.subscribe` fixture had the same malformed identity contract, so its rejection could occur before the configured event-type filter.
- Rebuilt both with the shared canonical subscription-envelope helper, matching broadcaster/account scope, numeric user/actor ID, login/display name, tier and `is_gift` metadata. The end test remains the positive case and the new-subscription test remains the cross-event negative. Test-only commit: `4fc8bb16485ac342136ad37f9d926310d7131b42`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Subscription-end routing test uses complete normalized EventSub envelope

- Localcast job `ea63ec22e6dcdc895d11ddbb8abe2f04` on revision `094a09b28f45e02e9889d22583080abe22caac26` failed after **1,360 passed, 1 failed** at `SubscriptionEventTypeFilterRoutingTests.test_subscription_trigger_can_match_only_subscription_end_events`.
- The legacy fixture omitted broadcaster ID/login/name and used a nonnumeric actor ID; route projection requires the full broadcaster scope and valid subscriber identity. Rebuilt it with `subscription_event`, numeric actor `200`, matching broadcaster scope, and the complete end-event payload. Test-only commit: `907987fd544d81f592319b2d73955bc457b826e8`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### AutoMod hold identity fixture supplies the complete moderator and message envelope

- Localcast job `7becbbc971184980ebb0c1b2561425f1` on revision `907987fd544d81f592319b2d73955bc457b826e8` failed after **1,361 passed, 1 failed** at `TwitchAutoModIdentityFilterTests.test_automod_hold_broadcaster_and_user_identity_filters`.
- The hold fixture included broadcaster and affected-user identity but omitted Twitch's required moderator identity tuple, message ID, and `held_at` timestamp. The production matcher correctly rejected the incomplete EventSub envelope before evaluating configured identity filters.
- Added canonical numeric moderator identity, login/display name, UUID message ID, and RFC3339 held timestamp. Test-only commit: `5b2b9debe4722e3657b9dd23fbc52dd3164ee8a8`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Normalized AutoMod hold/update events now map to native Twitch Action triggers

- Localcast job `7becbbc971184980ebb0c1b2561425f1` on revision `907987fd544d81f592319b2d73955bc457b826e8` failed after **1,361 passed, 1 failed** at `TwitchAutoModIdentityFilterTests.test_automod_hold_broadcaster_and_user_identity_filters`.
- Root cause: `_matches()` had complete validation and filter logic for `twitch.automod.message.hold` and `.update`, and the router had native Twitch provider guards, but `EVENT_TRIGGER_TYPES` had no mapping from normalized `automod.message.hold` / `.update` event names to those trigger types. Added both normalized aliases to the event map. Production commit: `f2ab909aec9d3c8a1ae65cab1f56fe73dcfcc449`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite and EventSub adapter integration rerun.


### AutoMod identity filter cases no longer collide on delivery deduplication

- Localcast job `668cbcc63d0037d289e4e4d8d0203d50` on revision `2bb6d31682567377c211aa771b03c8f2745917c6` failed after **1,361 passed, 1 failed** in `TwitchAutoModIdentityFilterTests.test_automod_hold_broadcaster_and_user_identity_filters`.
- Root cause: the test reused one router and the same provider delivery ID across six independent positive identity-filter cases. The router correctly deduplicates a previously handled delivery, so subsequent positive cases were suppressed. Each positive/negative case now uses a fresh router instance; production routing unchanged. Test-only commit: `270e92b068e524fbc0f7dc8498140ef614515d0e`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### AutoMod hold regression adds direct matcher evidence before route admission

- Localcast job `668cbcc63d0037d289e4e4d8d0203d50` on revision `2bb6d31682567377c211aa771b03c8f2745917c6` failed after **1,361 passed, 1 failed** in the AutoMod broadcaster/user identity route assertion even after its fixture included moderator identity, message ID and held timestamp.
- Added a direct `NativeActionTriggerRouter._matches()` assertion for the first broadcaster-ID filter, with the full event payload in the failure message. This isolates schema/filter matching from route-level admission and delivery bookkeeping before any further production changes. Diagnostic test commit: `8a7bc99714bebe3dfad6051c4375f66059fd5a9c`.
- Status: IMPLEMENTED — NOT VERIFIED pending diagnostic rerun.


### AutoMod hold/decision regression suite uses complete schema-specific envelopes

- Localcast job `127f2e6bd79524e792075b3a360cd969` on revision `de3eb9d3f447b90f22ac21bf2cabc4f3fc84a6c7` failed after **1,362 passed, 1 failed** at `TwitchAutoModLevelParityRegressionTests.test_hold_level_accepts_eventsub_upper_bound`. The earlier direct matcher diagnostic now confirms the identity-filter hold fixture is valid; the next level-parity fixture still omitted moderator identity, message ID, and held timestamp, so it was rejected before the configured level boundary was reached.
- Introduced a schema-aware `automod_event()` fixture helper for hold versus decision events and migrated the AutoMod identity, level, decision, text-filter, malformed-filter, channel-mismatch, and actor-mismatch cases. The helper supplies all required broadcaster/moderator/user identity, message ID and message content; hold events add category/level/held_at, while decision events add status and omit hold-only fields. Each independent route assertion now uses a fresh delivery identity/router so the delivery deduplicator cannot mask filter behavior. Test-only commit: `0f1de2e388de33596c1db7eb5cc9620d7b7e2291`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Hype Train broadcaster identity test uses a complete progress event and distinct delivery identities

- Localcast job `e8a5f14a8b8549a1304fb8229af4410d` on revision `7c85a48da9efa784f32e06e1754cc41d300bbce1` failed after **1,367 passed, 1 failed** at `TwitchHypeTrainTriggerTests.test_hype_train_broadcaster_identity_filters`.
- The test reused one router/event delivery ID for three independent positive identity-filter assertions. Once the first matching route claimed the delivery, later valid filter cases were suppressed by the intended deduplicator. The progress envelope also lacked `progress`, `goal`, and `started_at`, so it did not model the full normalized event used by adjacent Hype Train routing tests.
- Added the missing progress fields and gave each positive/negative route assertion its own delivery ID and router. Direct account/actor mismatch checks remain direct matcher assertions. Test-only commit: `d2eb39eb94fe8e925cfb65e9f580bc92c018c0eb`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Hype Train contribution identity/display-name tests use complete envelopes and numeric Twitch identities

- Localcast job `d4923e30d8aaac58740168a0e82c9846` on revision `bbad103e751ffb993b1ffe7d87063943d7af5b5b` failed after **1,368 passed, 1 failed** at `TwitchHypeTrainTriggerTests.test_hype_train_contribution_display_name_filter`.
- The contribution display-name fixture had no broadcaster scope, train counters/progress/goal/start time, and used nonnumeric IDs such as `viewer-a`/`viewer-b`. The router correctly rejected the event before reaching the configured contribution display-name predicate. The adjacent contribution matcher and malformed-data tests had the same incomplete-envelope/identity problems and reused delivery identities for multiple route assertions.
- Added `hype_train_event()` to produce complete broadcaster-scoped progress/end events, migrated all Hype Train trigger/contribution tests to numeric Twitch contributor IDs, and gave each independent route assertion a unique delivery identity. Invalid filter cases now use otherwise valid contributions, while the missing-contribution case retains a complete end-event envelope. Test-only commit: `a10f77593e700069dedbe4a97e2e6673cbad1d77`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll and prediction broadcaster identity tests use complete EventSub payloads and distinct deliveries

- Localcast job `d515bb6c89a870b45a7c5ec7b66cd636` on revision `58100ef78db19d2ca69dcb9f69aeca41efb7cc0e` failed after **1,372 passed, 1 failed** at `TwitchPollPredictionBroadcasterIdentityTests.test_poll_broadcaster_identity_filters`.
- The poll identity fixture omitted the required poll ID/title/status, start/end timestamps, voting configuration and choices. It also reused one router and delivery ID for multiple positive identity assertions, so subsequent matching routes would be deduplicated. The adjacent prediction identity fixture had the same repeated-delivery issue and lacked required prediction ID/title, start/lock timestamps and valid outcome records.
- Added complete `poll_event()` and `prediction_event()` fixtures, including canonical broadcaster scope and all schema-required payload fields. Each positive/negative identity filter route now uses an isolated delivery ID and router; direct account/actor mismatch checks remain matcher-level assertions. Test-only commit: `9044e573216e4933680695d2b40d30764f5534e1`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll lifecycle matcher now derives the event kind before status validation

- Localcast job `4914ea2fa80e09e3b1a958fcff7fb5d9` on revision `10a45a93b5c3321a5da66e1481a31899730fd008` failed after **1,372 passed, 1 failed** at `TwitchPollPredictionBroadcasterIdentityTests.test_poll_broadcaster_identity_filters` with `UnboundLocalError: cannot access local variable 'kind' where it is not associated with a value`.
- This was a production defect, not a fixture issue: the poll matcher selected required status values from `kind` without assigning it in the poll branch (the prediction branch derives its own kind). Added `kind = event.event_type.rsplit(".", 1)[-1]` immediately before lifecycle status validation. The complete poll EventSub helper added in the preceding commit now reaches this production branch. Production commit: `13dbd007ad6b0ae0f4833299fa40e35bc5ab8cea`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll triggers now enforce configured broadcaster identity filters

- Localcast job `4ffd0247e46cf2855f6cfcda8e45f845` on revision `68794fc86c9e8aafffc7bfdd1889e8b4e8e99eae` passed the poll `kind` lifecycle branch after the preceding fix, then failed after **1,372 passed, 1 failed** at the negative broadcaster identity cases: a mismatching broadcaster filter still routed an action.
- Root cause: unlike the adjacent prediction matcher, the poll matcher validated that the normalized broadcaster ID matched channel/account scope but never called `_matches_twitch_identity_filter()` for configured broadcaster ID/login/display name. Added the same shared identity-filter enforcement used by prediction and other broadcaster-scoped triggers. Production commit: `25b1370638ae6704202301a472e118bcfbf4c011`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll lifecycle and choice filter tests use full provider-shaped poll events

- Localcast job `c344b0838f34d24430303e36ad13dc5c` on revision `bf54e72c3bde0d46cf3ea6a6c403aaf3bd0b227a` passed the poll broadcaster identity checks after the production matcher fixes, then failed after **1,374 passed, 1 failed** at `TwitchPollTriggerTests.test_poll_choice_filters_match_same_choice_and_threshold`.
- The choice-filter fixture omitted broadcaster/account scope, poll ID/title/status/timestamps, voting settings, and the complete choice records (including channel-points and bits vote counts). The lifecycle and malformed-choice tests nearby used the same incomplete poll envelope, which could reject before the targeted status/choice predicate.
- Extended `poll_event()` for begin/progress/end schemas and migrated lifecycle, choice-match, mismatch, malformed-filter and missing-choice tests to complete events. Choice vote totals now reconcile with `total_votes`; independent route assertions use distinct delivery IDs. Test-only commit: `5a9817342ede5a9210a6b8355063fdee4de10783`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Prediction lifecycle and outcome filter tests use complete begin/progress/end schemas

- Localcast job `9da3800932de8fecf71937e5ffeeee79` on revision `14356bc02a4f0ac95d6b5b6c222dc44ba7f4ee7d` passed the poll identity and lifecycle/choice tests, then failed after **1,377 passed, 1 failed** at `TwitchPredictionTriggerTests.test_prediction_lifecycle_and_outcome_thresholds`.
- The end-event fixture omitted broadcaster scope, prediction ID/title, start/lock/locked/end timestamps, and complete outcome records with unique IDs, titles, colors, points and user counts. It therefore failed the strict native schema before the end/winner/threshold filters were evaluated. The neighboring winning-outcome and outcome-filter tests had the same incomplete payloads (including one-outcome fixtures that violate the provider minimum of two).
- Extended `prediction_event()` to model begin/progress/lock/end lifecycle fields and migrated lifecycle, winning outcome, outcome threshold and malformed-filter cases to valid two-outcome payloads. Each independent route assertion now uses a unique delivery identity. Test-only commit: `3ebd57c4eafe4f533db747fad5a81782673d3004`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Prediction end fixture includes the required top_predictors collection

- Localcast job `fc23ca0f49227269ea603536e59327eb` on revision `ce3d26ffb622b46d782d742e23259754fcba874b` failed after **1,377 passed, 1 failed** at `TwitchPredictionTriggerTests.test_prediction_lifecycle_and_outcome_thresholds`.
- The lifecycle fields and outcome records were valid; tracing the end-event matcher showed it also requires the `top_predictors` collection, even when no predictor is present. The fixture helper omitted this required empty collection, so the end event was rejected before winner/threshold filters.
- Added `top_predictors: []` to generated prediction end envelopes. Test-only commit: `ce639f3981d58d05990093bb0387596e540ec6da`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Goal identity and progress tests use complete goal envelopes with isolated routes

- Localcast job `ce2130432e21e08507dd717682190047` on revision `da33722385652c5203c48eca6e38e3dcd0aa25e9` passed the prediction lifecycle/outcome tests after adding the required `top_predictors` collection, then failed after **1,382 passed, 1 failed** at `TwitchGoalBroadcasterIdentityFilterTests.test_goal_broadcaster_identity_filters_and_payload_fixture`.
- The goal identity fixture omitted the required goal ID, description and start timestamp; its adjacent progress/threshold fixture was similarly incomplete. The identity test also reused a router/delivery ID across multiple positive filter assertions, which could suppress valid subsequent cases.
- Added `goal_event()` with broadcaster identity, goal ID/type/description, current/target amounts and start time. Migrated broadcaster identity and progress/threshold tests; each independent route assertion now uses a distinct delivery ID and router. Test-only commit: `31d76eec76d150380654a43d2fbb4915df947140`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Channel update identity and metadata tests isolate deliveries and preserve valid envelopes

- Localcast job `c8e81e9ad74ce67e63ab1c6ad24adf96` on revision `e9d313a71946fc33ab1115f8a5b331a2da8b9bcb` passed the goal identity/progress tests, then failed after **1,384 passed, 1 failed** at `TwitchChannelUpdateTriggerTests.test_channel_update_broadcaster_identity_filters`.
- The channel-update identity test reused one router and delivery ID for three independent positive identity filters, so the intended delivery deduplicator suppressed the later valid routes. Neighboring metadata/content-label tests also reused deliveries, and malformed-label tests omitted otherwise-required broadcaster scope, allowing earlier schema rejection to mask the target predicate.
- Added `channel_update_event()` with broadcaster identity, category, language, title and label defaults; migrated metadata, identity, all-required-label and malformed-label tests. Each independent route now has a unique delivery identity and fresh router, while malformed-label cases vary only the targeted field. Test-only commit: `9c25857fd268f308e6cd6b3d87a4899ce5e3411c`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Charity campaign broadcaster identity fixture now matches the Twitch start contract

- Localcast job `11eaf69eb77574d32b4d88826e8f3a18` on revision `4765a516b3b5a6f4fc53b0f882b654a02d8f17db` passed the previously failing goal broadcaster identity test (including the direct matcher assertion) and then failed after **1,388 passed, 1 failed** at `TwitchCharityBroadcasterIdentityFilterTests.test_charity_campaign_broadcaster_identity_filters`.
- Root cause was a malformed start-event test fixture: the matcher requires a campaign identifier and `target_amount` for `channel.charity_campaign.start`; the fixture supplied neither and instead supplied `current_amount`. It also omitted explicit normalized `account_id` and reused one delivery ID through a single router, which would mask later positive identity assertions via deduplication.
- Rebuilt the fixture with `id` and `campaign_id`, a valid USD `target_amount`, explicit `account_id` and isolated delivery IDs/routers for each positive and negative broadcaster identity case. Test-only commit: `eb04d1043e5cebf703436493d8e4a182477ec337`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Charity donation filter fixtures now include the complete canonical campaign/donor envelope

- Localcast job `1556826427eab76d16a02931dcbf9eac` on revision `5683052c437204504fe3778714533947d900b54e` passed the charity campaign start broadcaster identity test, then failed after **1,389 passed, 1 failed** at `TwitchCharityTriggerTests.test_charity_donation_currency_and_amount_filters`.
- The failing donation fixture contained only the amount. The production matcher correctly requires broadcaster identity, parent `campaign_id`, donor `user_id`, and a canonical amount envelope before evaluating currency/amount filters. Neighboring donor identity and progress-event tests were similarly incomplete, so they could pass/fail before reaching their intended predicates.
- Added `charity_donation_event()` with canonical campaign and donor fields, explicit normalized broadcaster/account/actor identity, and valid amount metadata. Migrated donation currency, amount, donor login/ID, display-name, missing-name, and non-donation donor-filter cases to complete provider-shaped events and isolated delivery identities. Test-only commit: `0cbf5ed8c133fe0b21bd73bde9c507865b96c8d7`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Stream marker routing fixture includes all required EventSub marker fields

- Localcast job `2fdae74f26cb1a9e4b7a547c615607ee` on revision `cd7c0e2341cc087f26a28e26d2533b1a01f75593` passed the charity start identity and donation filter tests, then failed after **1,393 passed, 1 failed** at `TwitchStreamMarkerTriggerTests.test_stream_marker_description_and_position_filters`.
- The marker fixture omitted the required broadcaster ID, marker ID, and `created_at` timestamp. The production matcher correctly rejected the incomplete normalized EventSub payload before applying description/position predicates. The low-position negative assertion also reused the same delivery ID on the same router.
- Replaced it with a complete broadcaster-scoped marker envelope and separate delivery identity/router for the negative threshold case. Test-only commit: `aa49687904e67f7a8edc13f989acd9120bd5d498`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Stream lifecycle identity and metadata fixtures include normalized broadcaster account scope

- Localcast job `8054d0a848b97e2668ef08007437440f` on revision `d86932b4e3cc56dc19a4841c0420cef07be7b17c` passed the stream marker and charity test cases, then failed after **1,395 passed, 1 failed** at `StreamLifecycleBroadcasterIdentityFilterTests.test_stream_lifecycle_matches_broadcaster_id_login_and_display_name`.
- The online stream fixture omitted `account_id`, while the production matcher explicitly requires broadcaster ID to equal channel ID and account ID, with no actor. The identity assertions also reused the same delivery ID on a single router, which would deduplicate later attempts.
- Rebuilt stream lifecycle identity and metadata fixtures with explicit broadcaster account scope, valid online/offline fields, and a fresh event/router per assertion. This also fixes adjacent stream ID/type tests that omitted account scope and reused delivery IDs. Test-only commit: `bff77d48e80c1a23f276cc9570d738ac6355d82e`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Shoutout create moderator identity fixture matches Twitch's complete create schema

- Localcast job `340fb15e9ccf134e896b30ddec848f81` on revision `410e7f5f2504b13f0c6cfb5a55f1fb8a68b17008` passed stream lifecycle identity/metadata checks, then failed after **1,398 passed, 1 failed** at `NativeShoutoutTriggerTests.test_shoutout_create_moderator_identity_filters`.
- The create fixture used a nonnumeric moderator ID (`moderator-1`) and omitted required broadcaster identity, target display name, moderator display name, and `started_at`. Twitch identity validation correctly rejected the malformed envelope before checking the configured moderator filter.
- Replaced it with a complete broadcaster-scoped create event, canonical numeric moderator/target IDs, required login/display-name fields and timestamp. Positive and negative cases now use distinct delivery identities and routers. Test-only commit: `673c7fcdfa1f8326639df57823b9e1490d477fa9`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Shoutout create/receive lifecycle tests now use complete broadcaster and directional identities

- Localcast job `731370902338b31ea0366c672d888238` on revision `335f38d23ffaf069c0906e63b2f7ccdc9ce9bd4c` passed the stream lifecycle tests and shoutout moderator identity test, then failed after **1,399 passed, 1 failed** at `NativeShoutoutTriggerTests.test_shoutout_lifecycle_viewer_and_target_filters`.
- The older create lifecycle fixture omitted broadcaster ID/login/display name, moderator identity, target display name, and start timestamp. The adjacent receive fixture omitted broadcaster identity, source display name and start timestamp. Both therefore failed strict Twitch EventSub validation before the targeted viewer/target/login filters.
- Rebuilt both create and receive fixtures with complete directional EventSub identity envelopes, numeric Twitch IDs and unique delivery IDs/router instances for positive and negative checks. Test-only commit: `c21a196fcc7b15452db8d206ae6f923ed4b0cdf9`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Shared Chat update test uses valid broadcaster/host identities and participant records

- Localcast job `2bdf324a4a3dda9d1aa73672be4ff403` on revision `cbf7a10045a08a7f1006b638343d7336a3abd25c` passed the shoutout lifecycle and moderator identity tests, then failed after **1,401 passed, 1 failed** at `NativeSharedChatTriggerTests.test_shared_chat_lifecycle_host_and_participant_filters`.
- The shared-chat update fixture omitted the required broadcaster identity envelope; the configured host ID was present but the event broadcaster ID was absent, so the strict Twitch matcher rejected it before host/participant-count predicates. Empty participant objects were accepted structurally but did not represent realistic provider records.
- Added broadcaster and host ID/login/display-name fields and two valid participant records. Positive and negative cases now use separate delivery IDs and router instances. Test-only commit: `89e91dca05770bfae439b27284e15cca4b7ee69a`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Chat settings fixture supplies the required normalized actor identity field

- Localcast job `6a4292171d593e4c6a7de9834b86dfce` on revision `6a9f6a09f8869c366d4cca6533e5d4c7f843d14a` passed the shared-chat lifecycle test, then failed after **1,402 passed, 1 failed** at `TwitchChatSettingsActionTriggerTests.test_chat_settings_trigger_matches_exact_boolean_and_duration_filters` during fixture construction.
- The test instantiated `NormalizedEvent` without its required `actor_id` argument; this was a fixture construction error, not a production chat-settings matcher failure.
- Added explicit `actor_id=None` for the broadcaster-level chat-settings update event. Test-only commit: `181db729487570683e6654be94c2aa0359714089`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Chat settings matcher accepts nullable Twitch duration fields only for disabled modes

- Localcast job `302bfc557042bdd9608f79873a27e417` on revision `0a822cf21d64249a20e25fedd813bd226d042ef8` passed the shoutout/shared-chat tests and reached `TwitchChatSettingsActionTriggerTests.test_chat_settings_trigger_matches_exact_boolean_and_duration_filters`; after **1,402 passed**, the valid event was rejected because `follower_mode_duration_minutes` was explicitly `null` while `follower_mode` was false.
- Unlike the prior missing-`actor_id` fixture-construction issue, this exposed a production contract mismatch: Twitch can return null duration values when a duration-based mode is disabled. The matcher previously rejected every present non-integer duration, including that valid nullable state.
- Updated validation so each nullable duration is accepted only when its associated mode is explicitly false; non-null values still require bounded non-boolean integers, and null with an enabled/unknown mode fails closed. Production commit: `be410186367aada5fef56496e143b6830697ce21`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Moderator/VIP role fixtures use canonical numeric Twitch user identities

- Localcast job `570c4015fd45acad30d14f10e4ac492c` on revision `9656271778f68303008a28b98d70e8f7598b9198` passed the chat settings test after the nullable-duration matcher change, then failed after **1,403 passed, 1 failed** at `TwitchModeratorRoleActionTriggerTests.test_moderator_role_trigger_filters_lifecycle_and_user`.
- The role fixtures used nonnumeric IDs such as `moderator-1` for Twitch moderator/user/actor identity. `_is_twitch_user_id()` correctly rejects these values before evaluating role lifecycle filters. The adjacent VIP and Shield Mode fixtures repeated the same invalid identity pattern.
- Replaced moderator and VIP fixture identities with numeric Twitch IDs consistently across events, actor envelopes and configured filters. Test-only commit: `c81f6d1cd1fc133911d67d5b220d36fae89c3fd7`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Suspicious-user broadcaster/user identity tests isolate each normalized delivery

- Localcast job `48d5147831ad182cef1d973659464550` on revision `8c467b98d1db68b313726918fb8df70dc2a89932` passed the moderator/VIP role identity cases, then failed after **1,407 passed, 1 failed** at `TwitchSuspiciousUserBroadcasterAndDisplayNameFilterTests.test_broadcaster_and_suspicious_user_display_name_filters`.
- The test reused one router and one delivery ID across six positive and six negative identity assertions. Since the router deduplicates delivery IDs after successful admission, later assertions did not independently exercise their configured identity predicates. The event also represented the message as a plain string while Twitch's suspicious-user message contract exposes structured text.
- Rebuilt the event with a structured message payload, complete broadcaster/suspicious-user identities and one delivery ID/router per assertion. Added a direct matcher assertion before route integration so a future mismatch can be localized to matching versus action admission. Test-only commit: `7dc79101b899b1ebdbe82ec732c74025f7600adc`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Suspicious-user classification filter fixtures use only supported Twitch classifications

- Localcast job `a3a5e9ba0b1f49c88f392771304d44e6` on revision `5a23612153fd233a5edfeb4f2cc7384ad4c75ea8` passed the broadcaster/user identity test (the new direct matcher checks and route assertions both succeeded), then failed after **1,408 passed, 1 failed** at `TwitchSuspiciousUserActionTriggerTests.test_suspicious_user_classification_set_filters`.
- The positive `classifications_any` test included `unknown`, which is not one of Twitch's supported suspicious-user classifications (`manually_added`, `ban_evader`, `banned_in_shared_channel`). The matcher correctly rejects unsupported configured classification values. The test also reused a single delivery ID/router for every case, so later assertions were deduplicated.
- Replaced `unknown` with supported-but-absent `ban_evader` for the negative intersection cases, and gave each positive, negative, ban-evasion and malformed-filter assertion its own event delivery/router. Test-only commit: `59cf521808b67ee54defeaf8e700ddd4d30e0ad3`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Suspicious-user ban-evasion evaluation filter is now admitted by trigger configuration validation

- Localcast job `b169c2c14424a69381fd5f0435cc1c6a` on revision `509fbffb941db0630868378380a9b578ac360839` passed the suspicious-user classification set assertions, then failed after **1,408 passed, 1 failed** at the positive `ban_evasion_evaluation="unknown"` route assertion.
- Root cause was a production allowlist omission: the suspicious-user matcher implemented and validated `ban_evasion_evaluation` later in its predicate, but the earlier allowed-config key set omitted it, rejecting every trigger that configured this supported filter before its predicate could execute.
- Added `ban_evasion_evaluation` to the `channel.suspicious_user` config allowlist; invalid values still fail the existing matcher validation. Production commit: `faa04685f2621dc6dd586fdc51e925e22018069f`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Suspicious-user message predicate tests use complete broadcaster envelopes and distinct deliveries

- Localcast job `7c653023ae9ef9664f948f61b7e5e49a` on revision `2ac0a126223dc7e7a8fa58b57cbfd5e2cbef4a76` passed the suspicious-user classification set tests and the new ban-evasion allowlist path, then failed after **1,409 passed, 1 failed** at `TwitchSuspiciousUserActionTriggerTests.test_suspicious_user_message_filters_support_all_match_modes`.
- The message-filter fixture omitted the required broadcaster ID/login/display-name envelope and reused a single delivery ID/router for every predicate case. The adjacent general suspicious-user message test had the same missing broadcaster envelope and would also fail once reached.
- Added a shared complete normalized message/update fixture with broadcaster and user identities, valid low-trust status/classification, and a fresh delivery/router for each positive, negative, malformed and update-without-message assertion. Test-only commit: `9c3cb4c374735b871a548f4b4658c3ffa9d67288`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Unban-request create/resolve fixtures now include broadcaster identity and isolated text-filter events

- Localcast job `7e1b1e1a8a1c172940be12ce14a5b04f` on revision `b56614847d3a85e16e91cc598518a9a723fdd7f7` passed the suspicious-user message and classification tests, then failed after **1,410 passed, 1 failed** at `TwitchUnbanRequestActionTriggerTests.test_unban_request_filters_create_and_resolution`.
- The first create fixture omitted required `broadcaster_user_id`, which the matcher checks alongside the channel ID before request/user/status/text filters. The adjacent create/resolve text filter tests also reused the same router and delivery ID for multiple successful routes, causing deduplication to invalidate subsequent predicate checks.
- Added a shared complete broadcaster-scoped create/resolve fixture with user/moderator identity, request status, timestamps and the appropriate text fields. Every positive/negative filter case now has an isolated delivery/router. Test-only commit: `d3ead09b4021a173f6543743740b4fa2d9ab8642`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Warning identity filter parity test isolates each acknowledge delivery

- While normalizing the adjacent Twitch identity filter tests, the warning acknowledge test was found to route nine positive and nine negative assertions through one router using one delivery ID. That made later assertions dependent on the router's idempotency cache rather than the configured identity predicates.
- Reworked the test to create a fresh canonical broadcaster/target/moderator acknowledge envelope and unique delivery/router for each identity assertion. The send-event negative case remains a separate delivery. Test-only commit: `67a7ed596b21d3de385ff1f18ae2b7cff7297b64`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Unban-request text-filter route regression remains unresolved

- Localcast job `829d2244b84fa8a6affc4156fd4a1bcc` on revision `079e7496054920e2b6a4aaadc0459d2585c4823b` failed after **1,414 passed, 1 failed** at `TwitchUnbanRequestActionTriggerTests.test_unban_request_text_filters_support_all_match_modes` (assertion at `tests/test_action_trigger_router.py:6218`).
- The neighboring `test_unban_request_filters_create_and_resolution` passes against the same `_event()` fixture and verifies `message_contains="UNBAN"`, while the first positive case in the failing test uses the same event payload, event type and predicate. Production matcher code maps create-message filters to `event.data["text"]` and compares case-insensitively; no defensible production change has yet been isolated from this evidence.
- Stopped fixture churn rather than altering assertions or weakening validation. Status: BLOCKED — WITH EVIDENCE pending focused reproduction of the direct matcher versus router admission path. Exact failing command in Localcast: `pytest -q --disable-warnings --maxfail=1`; local focused reproduction: `pytest -q tests/test_action_trigger_router.py::TwitchUnbanRequestActionTriggerTests::test_unban_request_text_filters_support_all_match_modes`.


### Unban-request negative substring filters no longer run the positive contains predicate

- Diagnostic Localcast job `3234825257603d69b9c03facd1627a1b` on revision `ff205800635a83ca482eb6fc1907e851b7981194` failed after **1,414 passed, 1 failed**. Added a direct `NativeActionTriggerRouter._matches()` assertion ahead of route admission; it isolated the failure to the matcher itself: `message_not_contains='spam'` returned false for `text='Please unban me today'`.
- Root cause: the unban-request loop checked `key.endswith("_contains")` before its `_not_contains` branch. Since `message_not_contains` also ends with `_contains`, the positive contains predicate ran first and rejected the correct negative-filter match. Same defect affected `resolution_not_contains`.
- Corrected the positive predicate to exclude keys ending in `_not_contains`; the negative predicate remains unchanged. This is a production matcher fix, not a fixture or assertion relaxation. Commit: `f012efd75c580e1e1306fcda49eccb5fa60e6421`.
- Status: IMPLEMENTED — NOT VERIFIED. Full Localcast rerun pending.


### Twitch warning send/acknowledge regression supplies broadcaster scope

- Localcast job `62c73da2ce541fc12750bb7c9bdc358a` on revision `f95354e4f136d7b8b2deab1208d4afb13c40ce54` passed the unban-request text-filter suite (the negative contains matcher fix advanced the run beyond it), then failed after **1,418 passed, 1 failed** at `TwitchWarningActionTriggerTests.test_warning_send_and_acknowledgement_filters`.
- The synthetic warning-send event contained target user identity and reason but omitted the required `broadcaster_user_id`. The production warning matcher correctly requires broadcaster ID to equal normalized channel scope before evaluating event subtype, target and reason filters.
- Added canonical broadcaster ID/login/display-name fields and retained the target user identity/reason under test. Test-only commit: `707d63b159c1e02d70c485e9d2d07f7b303e798b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch chat-clear user-message fixture includes required broadcaster and target identity

- Localcast job `820259b3d376ff90ab9b543cb31829d3` on revision `4fec334d6e1f281dbfdca402e3d2336e83b85ad5` passed the warning-send/acknowledgement test after the broadcaster-scope fixture correction, then failed after **1,419 passed, 1 failed** at `TwitchChatClearActionTriggerTests.test_matches_full_chat_and_user_message_clear_events`.
- The user-message-clear fixture omitted `broadcaster_user_id`, which the matcher requires to equal channel scope, and omitted the target display name despite modelling the target's normalized identity. The test stopped before checking the configured target ID and event subtype.
- Added canonical broadcaster ID/login/display name and target ID/login/display name. Test-only commit: `e4dd858478cfcd560feb048a93f16fb78c658a18`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch moderation router regressions progressed through unban, warning and chat-clear workflows

- Localcast job `62c73da2ce541fc12750bb7c9bdc358a` on revision `f95354e4f136d7b8b2deab1208d4afb13c40ce54`: **1,418 passed, 1 failed** at the warning fixture; the unban-request matcher regression passed after the `_not_contains` precedence correction.
- Localcast job `820259b3d376ff90ab9b543cb31829d3` on revision `4fec334d6e1f281dbfdca402e3d2336e83b85ad5`: **1,419 passed, 1 failed** at the chat-clear fixture; the warning send/acknowledge regression passed after adding broadcaster scope.
- Added canonical broadcaster and target identity to the chat-clear fixture in commit `e4dd858478cfcd560feb048a93f16fb78c658a18`.
- Later CI attempts were pinned to intermediate commits during the parallel retirement of legacy Streamer.bot modules and stopped during test collection because stale tests imported modules removed by that in-progress cleanup (`streamerbot_diagnostics`, `streamerbot_protocol`, `streamerbot_request_policy`). The current branch tree has removed those legacy test paths; a fresh current-head full run is needed before promoting the chat-clear change.
- Status: IMPLEMENTED — NOT VERIFIED pending a current-head full-suite run.


### Native Twitch event controls replace the retired external-host catalogue

- Replaced the external automation-host event editor with a static LocalCast native Twitch inventory covering the normalized event types emitted by the current Twitch provider adapter. Each row has independent **Listen** and **React** controls; the full inventory defaults to Listen enabled and React disabled.
- `ChatMessage`, `StreamOnline` and `StreamOffline` remain pinned on because the existing settings contract requires them for normal chatbot operation. React remains a separate opt-in, subject to the master event-reaction and outbound-chat permissions.
- The Listen setting is LocalCast's saved event-reaction/context eligibility gate. It is not an API-level EventSub subscribe/unsubscribe control: native EventSub transport subscriptions and their health/recovery remain owned by the Twitch provider runtime.
- Added migration from the retired 30-entry event list and original three-event starter list, including aliases for prior reaction selections. Aligned dashboard, runtime and settings defaults to the native inventory.
- Replaced the stale `streamerbot_protocol.NormalizedEvent` test fixture with the current provider-neutral `NormalizedEvent` contract, and updated stream-context helpers to consume its `provider` and `occurred_at` fields.
- CI on revision `a8d8ecbaabd510522a59ca2c5cf1b4337e97fb4f` stopped at collection because `tests/test_stream_events.py` still imported the removed `streamerbot_protocol` module. The fixture and stream-context contract were corrected in `dc4f1289f24fe12628299dfc7e0e7caed1cfd897`; current-head CI is pending.
- Status: IMPLEMENTED — NOT VERIFIED pending current-head regression run and live Twitch acceptance.


### Retired desktop-entrypoint compatibility test removed with its deleted shim

- Current-head Localcast job `cbe6c0e9026b0a4c42a9a53b033041a6` on revision `dc4f1289f24fe12628299dfc7e0e7caed1cfd897` stopped during collection: `tests/test_desktop_entrypoint_retired.py` imported `streamerbot_ai`, but the legacy launcher shim had already been removed as part of the documented retirement cleanup.
- The test only asserted behavior of the removed shim (`Chatbot`/`Settings`/`NormalizedEvent` absent and legacy `main()` exits with migration guidance). With the shim intentionally deleted, that compatibility contract is no longer an executable product surface. Removed the orphan test rather than reintroducing retired code. Commit: `67a855370c5760090a275f728059eeee0bdffe07`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Native chat-clear target display-name filter now reaches the identity matcher

- Localcast job `b1d362f1554255b7f5955dc73c67f32a` on revision `b4ce918bd9dbfd92c960365b7121bbeac12c8534` passed **1,422 tests** before failing at `TwitchChatTargetDisplayNameFilterTests.test_clear_user_messages_target_display_name_filter`.
- Root cause was a production omission in `channel.chat.clear`: the matcher validated the target display name's shape and the trigger config allowlist admitted `target_user_name`, but the final `_matches_twitch_identity_filter` call passed only target ID and login. A mismatching configured display name was therefore silently ignored and the action routed.
- Added `target_user_name` to the identity matcher call, aligning chat-clear with the already-supported chat-message-delete target identity filter. Production commit: `f8635f7b8f227e02aba007c41f34c1bdfb24f353`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch chat message-delete fixture now includes broadcaster scope

- Localcast job `119dbcf7a89c6cc3beb4f5526cd01a7d` on revision `4705550313a15179f554294d2ec33b926502888c` passed **1,424 tests** before failing at `TwitchChatMessageDeleteActionTriggerTests.test_matches_deleted_message_filters`.
- The synthetic delete event included target ID/login and message ID but omitted `broadcaster_user_id`, which the production matcher requires to equal channel scope before target identity and message ID filters can run.
- Added canonical broadcaster ID/login/display name and target display name to the fixture. Test-only commit: `e14f57e8f32c969b87eaa3967ff7306960c8c046`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch chat user-message moderation fixtures now carry broadcaster-scoped message identity

- Localcast job `e33c1fc7f5ec822a0c93b91e77413c5d` on revision `abba1255e84ace2c8ef661c4930f09c3d5ae0b80` passed **1,431 tests** before failing at `TwitchChatMessageModerationTriggerTests.test_hold_and_update_filters`.
- The failing hold/update fixtures lacked the broadcaster identity and message ID required by the production moderation matcher. The first fixture set was updated with broadcaster scope and message IDs; the adjacent identity-filter fixture also lacked broadcaster scope and a message ID, so that path was normalized as well.
- Test-only commit for the identity-filter fixture: `157f95410ec3709522cf8316a3101f8ce35102c0`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch chat moderation user display-name filters now reach the identity matcher

- Localcast job `3d931a51421be3b7196e9f8f497e8e01` on revision `93a969ea13ecbab56ae0e19df80a3036bca1f936` passed **1,449 tests** before failing at `TwitchChatMessageModerationTriggerTests.test_moderation_display_name_filter_matches_case_insensitively_and_fails_closed`.
- Root cause: `channel.chat.message_moderation` validated optional `user_name` payload shape and allowed `user_name` in trigger configuration, but its final identity matcher call supplied only user ID and login. A mismatching configured display name was therefore ignored and the action routed.
- Added `user_name` to `_matches_twitch_identity_filter`, matching the same user identity contract used by other Twitch moderation triggers. Production commit: `a16f4240ce172b5de8380821f9bcf25c77ed9021`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Native Twitch Raid reaction guidance now respects the raider-only EventSub contract

- Localcast job `934d6fe7ac0aadf9cdb92d7e3e4b8ddf` on revision `a16f4240ce172b5de8380821f9bcf25c77ed9021` passed **1,449 tests** before failing at `StreamEventTests.test_native_twitch_raid_guidance_uses_raider_not_receiver`.
- The new native Twitch regression supplied the documented `raider` object, but `event_reaction_guidance()` fell through to the older direction resolver that only understands legacy `fromBroadcaster`/`toBroadcaster` aliases. It returned direction-unknown instead of the native EventSub raider contract. The separate payload guidance already described the raider-only schema, but reaction guidance had not been migrated.
- Added a Twitch `Raid`-specific branch that explicitly treats `data.raider` as the sending channel/user, keeps receiver identity unknown, and prohibits inferring raid direction/receiver from channel context. Existing legacy direction resolution remains for other event names. Production commit: `7913e9a42baa65491b02e42f9c7573b7518399cc`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Docker build inputs track the retired command/redeem module removals

- Current-head Localcast job `d14398b50545d81d646a6fe3729083fa` on revision `b659a78011abef5b8129b359a265a0c006db11d7` stopped at the Docker COPY-source regression guard: `tests/test_00_no_external_streamerbot_runtime.py::NoExternalStreamerbotRuntimeTests::test_dockerfile_copy_sources_exist`.
- The Dockerfile still listed four removed modules (`command_redeem_catalog.py`, `command_redeem_dispatch.py`, `command_redeem_observer.py`, `command_redeem_subscriptions.py`). The current tree retains the active command/redeem service, runtime, queue, history, dedupe, migration and profile modules; the missing paths are not present in the repository tree.
- Removed only those four stale COPY sources; retained the existing runtime module list. Production/deployment correction commit: `f30ee6e9d588a9b3644511b2dda5b6946559f8e1`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused deployment guard and current-head full pytest run.


### Follow-up correction: Listen and React are truly independent

- Removed the temporary pinned-on treatment for ChatMessage, StreamOnline and StreamOffline. Every native Twitch event now has its own independently editable Listen control; defaults remain all Listen on and all React off. React remains disabled in the editor when that event's Listen control is off.
- Split the runtime gates: `_event_is_listened` controls whether event facts can be admitted to stream context; `_event_reaction_is_enabled` additionally requires the master reaction permission and that event's explicit React selection. A Listen-only event can therefore be processed for context without authorizing an AI/public reply.
- Added regression coverage for Listen-only context admission and for rejecting context when Listen is off even if React is selected.
- Renamed remaining browser-side backup globals and export schema identifiers to LocalCast names; removed stale external-host product aliases from the shipped browser runtime.
- Current full-suite CI is being rerun against the latest develop revision. Live Twitch receipt and bot-account send are not claimed verified by CI.


### Twitch protocol audit follow-up

- Checked the current official Twitch Chat and EventSub references against the native client. `channel.chat.message` is a bot-user subscription; the Helix send contract uses `broadcaster_id` plus the selected sender's `sender_id`, and HTTP 200 alone is not delivery confirmation: `data[0].is_sent` and `drop_reason` determine the result. `twitch_chat_sender.py` already follows that acknowledgement contract and avoids retrying ambiguous post-send failures.
- `channel.follow` v2 requires `moderator:read:followers` and the authorizing user ID to match `moderator_user_id`; when authorization is from the broadcaster, Twitch explicitly requires the broadcaster ID in that condition. Updated the EventSub session to use the verified broadcaster subscription client/ID when available, with bot-as-moderator fallback. Added a focused test.
- `channel.raid` v1 accepts exactly one of `from_broadcaster_user_id` or `to_broadcaster_user_id`. LocalCast subscribes to the configured target broadcaster (incoming raids), validates that target, and retains both source and destination identities for correct direction guidance. The UI's single Raid entry therefore means incoming raids, not outgoing raid-start notifications.
- `stream_events_json` is a per-event LocalCast processing/context gate, not a transport subscription list. It now applies on the next event and no longer triggers an unnecessary native runtime restart. Actual EventSub transport subscription health remains reported by the Twitch provider runtime.


### Native subscription action routing correction

- Fixed the EventSub event-to-action-trigger routing table: native `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end` notifications now map to the `channel.subscription` Native Action trigger. The previous table accepted only the non-native generic `channel.subscription` envelope, so real Twitch subscription events could be received but would never match the action. Added regression coverage for all native lifecycle subtypes and a delivery-ID replay across distinct subtypes.
- Full CI is being rerun against the latest develop revision after this correction; do not treat earlier failed runs against stale revisions as verification of the fix.


### Native event settings are no longer exposed as raw JSON in Advanced settings — December 30, 2026

- Kept `stream_events_json` as the persisted backend setting and the data source for the Listen controls.
- Root cause of the remaining visible JSON: the global textarea CSS rule set `display:block`, overriding the browser's default `[hidden]` behavior on the four backing textareas. Added an explicit global `[hidden]{display:none!important}` rule.
- Masked all four event JSON keys in Advanced settings (Listen selections, React selections, per-event guidance and cooldowns) as owner-managed placeholders. Values remain in hidden backing fields for persistence and the visual event editor.
- Added a focused UI regression asserting the raw value is not rendered.
- Verification: the full pytest run at `d1edf37e0957a796f7e68dd16c34fefcf47b27c2` reached **1,258 passed, 1 failed**. It stopped at the unrelated `tests/test_action_trigger_router.py::NativeActionTriggerRouterTests::test_reward_redemption_rejects_ids_and_input_outside_eventsub_bounds` assertion. The UI regression file was collected before that failure; no full-suite pass is claimed. A final escaped-newline guard was added to the test after this run.
- Status: IMPLEMENTED — NOT VERIFIED. Browser verification on the user's Docker deployment remains pending.


- Follow-up verification: focused regression now covers all four managed keys and the CSS hidden-attribute override. This fix is IMPLEMENTED — NOT VERIFIED until the focused CI batch and browser deployment check pass.


### Retired the redundant Event categories page — December 30, 2026

- Removed the Stream → Event categories navigation entry and its placeholder system panel. The page contained no category controls or discovery behavior; it only repeated that native Twitch events are configured in Events & reactions.
- Removed the unused category-visibility renderer and its app wrapper from the browser runtime. The native Twitch event inventory, Listen/React controls, per-event guidance/cooldowns and persisted settings are unchanged.
- Added a focused UI regression proving the redundant panel and renderer are absent while the canonical Events & reactions editor remains present.
- Status: IMPLEMENTED — NOT VERIFIED pending focused test execution and dashboard browser verification.


### Twitch EventSub Hype Train subscriptions use current API version — December 30, 2026

- Audited the reported EventSub failures against Twitch's current official EventSub reference. The client was requesting all three `channel.hype_train.*` event types with version `1`; Twitch currently requires version `2` for begin, progress and end. This is a concrete request-contract defect consistent with the reported HTTP 400 family failure.
- Updated the subscription contract to version `2`. The notification normalizer continues accepting version `1` during transition so already-active legacy subscriptions do not become unreadable before the next session reconciliation replaces them.
- Added a focused regression asserting the current subscription version. Not yet executed; live Twitch acceptance is also pending.
- Other reported 400/403 families remain under audit. A 403 must be tied to the exact authorizing token and required scope; it is not treated as fixed by this change.
- Status: IMPLEMENTED — NOT VERIFIED.


### Moderator EventSub authorization identity alignment — December 30, 2026

- Audited moderator-scoped EventSub contracts. The broadcaster OAuth client was issuing contracts with `moderator_user_id` set to the bot ID for shield mode, AutoMod, warnings, unban requests and suspicious-user events. Twitch requires the moderator ID in these contracts to be the user represented by the authorizing user token.
- Aligned those contracts to the broadcaster ID, matching the broadcaster account used by this subscription client. This avoids submitting a broadcaster-authorized request that claims a different moderator identity.
- Status: IMPLEMENTED — NOT VERIFIED. Requires focused tests and a live Twitch subscription attempt to confirm the affected families are accepted.

### Scheduled Twitch ad warning uses an exact five-minute deadline — December 30, 2026

- Root cause of timing drift: the runtime polled Twitch's authoritative next_ad_at schedule every 15 seconds and dispatched immediately when a poll first observed 300 seconds or less. The announcement could therefore be late by nearly one polling interval.
- Changed the scheduler to calculate the remaining time from Twitch's absolute next_ad_at timestamp and return a bounded wait to the five-minute deadline. The worker now wakes at that deadline instead of waiting for the next fixed 15-second tick; it continues refreshing the schedule while the ad is further away so schedule changes are picked up.
- The upcoming warning remains a one-time event at five minutes; AdBreakStarting remains a separate native EventSub event for actions when the ad actually begins. No repeated public chat countdown messages were added.
- Added a regression proving that a schedule 301 seconds away waits one second and dispatches at 300 seconds, rather than firing early or waiting for the next 15-second poll.
- Production commit: b9208dd1278a5c791e0029712ae557abf0fa1e4d. Regression commit: dc10415fa103e27cd1e79e305e2aeca769fff606.
- Latest available full-suite run before these commits: revision a5da17551c227b18fa0304485fa56a8501e18d4f, 1,512 passed, 1 failed at tests/test_action_trigger_router.py::TwitchSubscriptionUpgradeStateTests::test_upgrade_events_confirm_subscribed_state_without_end_state. This run does not include the ad scheduler changes.
- Status: IMPLEMENTED — NOT VERIFIED pending a current-head test run and live Twitch timing verification.


### Twitch EventSub rejection diagnostics now classify bounded provider messages — December 30, 2026

- The live dashboard still showed widespread optional EventSub failures after deployment: http_400 across subscriptions, follows, rewards, polls, predictions, goals, charity, moderation and other families; some authorization-sensitive families still reported http_403. Chat notifications and stream lifecycle were enabled, so the socket and core session were alive.
- Root cause of the diagnostic blind spot: _create_subscription discarded Twitch's rejection body and retained only the HTTP status. That prevented distinguishing unsupported versions, malformed conditions, transport/session errors and authorization identity requirements.
- Added bounded parsing of the Twitch rejection response and maps known message patterns to fixed safe diagnostic labels. Provider message text, IDs and other response data are never copied into the exception or dashboard. Unknown responses retain the HTTP status classification.
- Added focused regression tests for known categories, unknown-body fallback, response closure and non-disclosure.
- CI job 5e0eed0542420199bb19e762e254b427 queued against the latest develop revision; verification pending.
- Status: IMPLEMENTED — NOT VERIFIED. This change improves diagnosis; it does not claim the currently failing live subscriptions are repaired. After deployment, a fresh EventSub session/retry is needed to capture the new safe reason labels and fix the specific rejected contracts.


### Bot-scoped chat EventSub subscriptions use the bot's own OAuth identity — December 30, 2026

- Source trace found four chat EventSub families were being submitted with `user_id` set to the bot ID while the request was authenticated with the broadcaster OAuth token: `channel.chat.message_delete`, `channel.chat.user_message_hold` / `channel.chat.user_message_update`, `channel.chat.clear` / `channel.chat.clear_user_messages`, and `channel.chat_settings.update`.
- Twitch's official Chat EventSub reference requires the user access token identity to match the `user_id` condition for these subscriptions. The implementation violated that contract by routing these bot-scoped conditions through the broadcaster subscription client. (Official reference: https://dev.twitch.tv/docs/eventsub/reference/chat)
- Moved those four families to the bot subscription client and outside the broadcaster-grant guard. They now remain eligible whenever the bot grant is present, even if broadcaster authorization is absent. Their condition retains the bot user ID, now paired with the matching bot token.
- Added regression coverage asserting all four families use the bot client, retain the bot identity, and are attempted without a broadcaster grant.
- CI job 48b4a5afccf199379ba5bf0f05712d93 queued against the current develop head; verification pending.
- Status: IMPLEMENTED — NOT VERIFIED. This directly repairs a proven identity/token mismatch; remaining red families still need diagnosis from their safe Twitch rejection categories and scope/version contracts.


### Separate Twitch EventSub sessions for bot and broadcaster authorization — December 30, 2026

- Root cause confirmed against Twitch's Create EventSub Subscription API: a WebSocket session cannot accept subscriptions created by different Twitch users. The previous implementation connected with the bot token, then submitted broadcaster-owned subscription requests with a second token against that same session; Twitch rejects this with HTTP 400. Official API contract: https://dev.twitch.tv/docs/api/reference/eventsub
- Implemented independent WebSocket workers: the bot session owns required chat, chat notifications, stream lifecycle and bot-scoped chat events; the broadcaster session owns broadcaster-authorized events (subscriptions, redemptions, ads, moderation and related families). Both workers send normalized notifications through the same runtime callback.
- The bot worker defers broadcaster-only families when the second grant is available. The broadcaster-only worker skips required bot chat and chat-specific subscriptions, and aggregates only its own family health. Dashboard diagnostics merge both workers' optional family status and recovery histories.
- Manual retry and retained-delivery recovery now target both sessions. Provider shutdown and startup rollback stop both workers; broadcaster grant revocation removes the secondary worker without stopping bot chat.
- Regression tests cover worker creation with distinct token providers, bot-only and broadcaster-only subscription selection, shared callback routing, health merging and lifecycle ownership.
- Latest CI before the final test-fixture correction: 1,527 passed, 1 failed. Failure was an incomplete `channel.shoutout.receive` test fixture missing documented source broadcaster identity and viewer count; the fixture now includes those required EventSub fields. New CI job b6c3397d51421f0ec0942efef2db759d queued against develop.
- Status: IMPLEMENTED — NOT VERIFIED. Focused integration and full suite must pass; live Twitch verification must confirm subscriptions become enabled on both sockets.


### EventSub dual-session verification follow-up — December 30, 2026

- Added explicit adapter diagnostics regression coverage proving bot and broadcaster family statuses are merged and broadcaster worker state is exposed.
- Full CI job 9eecd2b60cdffccf5fb51ddb6b1bf4af reached 1,533 passed before stopping on a stale moderation fixture that expected a normalized unban event to route despite a broadcaster/channel identity mismatch. The source correctly rejects mismatched scope; the test was corrected on develop (commit 485f897).
- Full CI job f28a44a7b5842c960340c611260d2f95 reached 1,534 passed before stopping on an incomplete AutoMod hold fixture. The production normalizer requires moderator identity fields and a valid held_at timestamp; the fixture now includes those required EventSub fields (commit 92647e8).
- Earlier failures in this run were likewise corrected against production contracts: shoutout.receive lacked source broadcaster identity/viewer_count; malformed raid viewer counts were expected to route despite fail-closed validation; and ban actor_id incorrectly identified the moderator rather than the affected user.
- New full CI job 7de8b64b6f70d74d48cc02b0c9c44645 queued against develop after these corrections. The EventSub/provider-adapter test modules have not yet been reached because the runner stops at the first failure.
- Status remains IMPLEMENTED — NOT VERIFIED. Do not deploy this architecture as verified until the focused EventSub/provider tests and full suite pass, then confirm both sessions and live subscription delivery against Twitch.


### Membership action-context integration defect found during verification — December 30, 2026

- CI job 55819c807d74bbbb22327b38649f26d8 reached 1,539 passed before failing `TwitchModeratorVipMembershipContextTests.test_moderator_and_vip_lifecycle_variables` because `userId` was omitted from action arguments.
- Root cause was production code, not the fixture: `normalize_moderator_role_notification` sets `NormalizedEvent.actor_id` to the affected `user_id`, and the trigger matcher already requires that identity match, but the action-context projection incorrectly required `event.actor_id is None`. Changed the projection to require `event.actor_id == user_id`, aligning the output boundary with the normalizer and matcher.
- Commit: ae29848bf0683d79ad73a95dc907f685079fe149.
- New full CI job 0276fc21e6b188a8a7a79ae632b28a0d is running against that commit. The previous action-router fixture mismatches have been corrected against normalizer contracts; verification still pending.


### Additional EventSub-adjacent action-router validation follow-up — December 30, 2026

- CI job 0276fc21e6b188a8a7a79ae632b28a0d reached 1,542 passed before failing `TwitchChatSettingsActionContextTests.test_chat_settings_rejects_mismatched_identity_and_malformed_values`. The test expected an action to fire for a chat-settings event whose payload broadcaster ID disagreed with the authoritative channel/account IDs; the router correctly rejects that cross-channel event. Updated the test to assert fail-closed behavior.
- Completed the AutoMod decision fixture so hold events include hold-only category/level/held_at fields and decisions include only status, with the moderator and participant identities required by the production normalizer.
- Membership context production defect fixed in commit ae29848: normalized membership events use the affected user as actor_id, so context projection now requires that exact identity instead of incorrectly requiring None.
- Latest CI job 11c3e01c8af66a0e332e88ea6045233f queued after these changes. Full suite and EventSub/provider adapter tests remain unverified.


### Moderator OAuth routing for moderator-scoped EventSub families — December 30, 2026

- Source review of Twitch's official AutoMod and Channel Moderation EventSub references showed several families require moderator-specific scopes and the moderator identity in their condition. The moderator account had its own OAuth grant, but EventSub previously used only the broadcaster token for these requests.
- The broadcaster EventSub session now receives a separate moderator subscription client only when the moderator grant's user ID matches the broadcaster ID. Moderator-scoped families are routed through that token: AutoMod messages, moderator roles, warnings, unban requests, suspicious users, shield mode and shoutouts. Different user identities are never mixed into one WebSocket session.
- Added the read scopes needed for those subscriptions to the moderator authorization request: moderator:read:automod_settings, moderator:read:shoutouts, moderator:read:shield_mode, moderator:read:suspicious_users, moderator:read:unban_requests and moderator:read:warnings. Existing manage scopes remain. The moderator account must be reauthorized once to grant newly requested scopes.
- Updated the Connections page copy to explain that the moderator grant also authorizes moderator-scoped EventSub notifications.
- Adapter and EventSub tests now assert same-user moderator-token routing and reject mixing a different moderator identity.
- CI job 75de64214c98f71a579e8e92894123fe reached 1,545 passed before stopping at an AutoMod action-router test whose fixture omitted the required broadcaster/moderator/user/message envelope and expected an unsupported status value. Twitch documents only approved/denied for AutoMod message updates; the fixture now covers valid approved/denied payloads and asserts invalid status is rejected. Correction commit: 38ae3488cb9d2044d05689c12ee3a49141ebd9e5.
- A fresh CI run was requested after the moderator routing changes but the runner connection timed out; verification is still pending.
- Status remains IMPLEMENTED — NOT VERIFIED. Do not mark the EventSub workflow complete until CI reaches the new EventSub/provider-adapter tests and live Twitch verifies the separate bot/broadcaster sessions and moderator-scoped subscriptions.


### AutoMod update held timestamp was incorrectly rejected by action routing — December 30, 2026

- CI job 6f14391fa3057762e6877c6dc712cc77 reached 1,547 passed before failing `TwitchAutoModDecisionContextTests.test_automod_events_publish_message_decision_and_hold_timestamp`: `automodHeldAt` was missing for the update event.
- Root cause was a production contract mismatch. Twitch's AutoMod Message Update EventSub payload includes `held_at`, but the action trigger matcher rejected any update containing `held_at`. The matcher now requires a valid RFC3339 `held_at` for both hold and update events, while continuing to reject hold-only `level` and `category` fields on updates and rejecting unsupported status values.
- Added/updated tests for valid update timestamps and fail-closed invalid payloads. Production commit 9486dcf50dc420a7fbeed1e0f5ea89d93db9f95e; test commit 1b3e1c6db61401b23d67dffd2b465a6fe262254e.
- New full CI job d33b56aa5d44f95f6da314f2bb75e883 queued against develop; verification pending.


### Twitch EventSub moderator-token routing and subscription diagnostics — December 30, 2026

- The broadcaster EventSub socket now accepts a distinct moderator subscription client. Moderator-scoped families (AutoMod messages, warnings, unban requests, suspicious users, shield mode, moderator roles and shoutouts) use that client when the moderator grant belongs to the same broadcaster identity; the socket remains broadcaster-owned and all normalized events share the same runtime callback.
- The moderator OAuth request now includes the corresponding read scopes plus `moderation:read`. The runtime refuses to attach a moderator grant when its status reports missing requested scopes, preventing a partially authorized token from being treated as ready.
- Added adapter coverage asserting the same-user moderator token is attached to the broadcaster worker. Updated the broadcaster-only EventSub fixture to provide its own subscription methods. These tests are part of the current full CI run.
- During full-suite verification, stale action-router fixtures failed against the router's existing strict normalized-event contract. Corrected the AutoMod decision timestamp fixture, moderation lifecycle event identities, and canonical moderation trigger names/payloads. Latest CI run `be8f66dd8719db28effe278ba98e2669` is queued against develop commit `2017d9a57e498910a7cbb9260ccc8964edac3cfa`; previous run reached 1,549 passed before stopping on the incomplete canonical moderation payload fixture.
- Status: IMPLEMENTED — NOT VERIFIED. No live Twitch subscription attempt has yet confirmed that the red families recover. The broadcaster and moderator grants may need to be reauthorized to grant the newly requested scopes. The remaining HTTP 400 rejections still require provider-side response evidence and contract-by-contract validation; do not mark the EventSub workflow complete based on these code changes.


### EventSub authorization and action-router verification progress — December 30, 2026

- The dual-session moderator OAuth routing remains IMPLEMENTED — NOT VERIFIED. The broadcaster EventSub session now receives moderator-scoped subscriptions through a same-user moderator token; moderator read scopes include `moderation:read`, AutoMod, warnings, unban requests, suspicious users, shield mode and shoutouts. Missing requested moderator scopes prevent the partial grant from being treated as ready.
- Full CI job `7b2c3b9daea8744b1cb8b5adddb0b27c` exposed a real action-router numeric-bound defect: Hype Train `total` and contribution totals accepted values above the supported 10,000,000,000 bound. Production validation now enforces that upper bound (commit `5cb3f149`).
- Full CI job `f4ab537ec389033a211046cd1c7637e6` reached 1,587 passed before failing a stale stream-marker fixture that expected 86,401 seconds to be invalid. The same test module explicitly verifies the supported maximum is 2^31-1, so the failing fixture was corrected to test 2^31 instead (commit `7f1fecc`).
- Other focused fixture repairs align older tests with complete normalized EventSub envelopes (warning, AutoMod, unban, membership, shared chat, shoutout, cheer, ad break, follow, subscription, channel update and redemption). These changes do not relax production validation.
- Current full CI job `ea819f718bd7514f276cd3424338802f` is queued against develop after the latest test corrections. The EventSub/provider adapter tests have not yet been reached. No live Twitch subscription recovery has been verified; the 400 rejections remain unresolved until the actual Twitch response details can be observed after deployment.


### Per-family OAuth selection correction — December 30, 2026

- Follow-up review found that requiring every moderator-requested scope before using the moderator token was too coarse. EventSub now selects the broadcaster or moderator token separately for each moderator-scoped family by checking the exact required scope in that token's granted scope list.
- AutoMod messages use the moderator grant when it has `moderator:manage:automod`; warnings, unban requests, suspicious users, shield mode, shoutouts and moderator-role events use whichever same-user grant actually has their corresponding read scope. The moderator OAuth request no longer adds redundant read scopes already requested by the broadcaster grant; this avoids unnecessary permission expansion and consent churn.
- Added `TwitchEventSubPerFamilyAuthorizationSelectionTests` to verify that each family uses the token that carries its required scope. The full CI job `d47b1950495ac4f86819808a0853dbeb` is running against commit `3cf00e85d3ab53b5d476d9aed2438eb2dc220146`; it does not yet include this per-family selection test or the latest scope correction. A new full run is required after that job finishes.
- EventSub remains IMPLEMENTED — NOT VERIFIED. HTTP 400 rejections have not yet been resolved or rechecked against a live Twitch connection.


### Ban timeout fixture corrected to match Twitch payload semantics — December 30, 2026

- Dell1 full-suite run `cd72d2c475fa7e779327d5d3784cd6cc` reached 1,685 passing tests before stopping at `TwitchBanUnbanPayloadValidationRegressionTests.test_ban_accepts_rfc3339_timezone_offset_timestamps`.
- The failing test used `is_permanent: true` together with a non-null `ends_at`. That is a contradictory fixture: a timed ban with an expiry must be represented as non-permanent. The RFC3339 offset timestamps themselves are supported by the production parser; the fixture now sets `is_permanent: false` while retaining the timezone-offset timestamp assertions.
- This is a test-contract correction, not a relaxation of production validation. Focused and full-suite reruns are required.
- Status: IMPLEMENTED — NOT VERIFIED.


### Shield-mode actor identity regression fixture corrected — December 30, 2026

- Full Localcast CI job `32f4a8ae52f4e603afb107a1af34e54d` on revision `aa160a95382cc775f75b926684cd56dd103fc4d2` reached 1,722 passed before stopping at `TwitchModeratorVipShieldPayloadRegressionTests.test_shield_mode_requires_actor_to_match_moderator`.
- Root cause was test-only: `NormalizedEvent` is a frozen dataclass, but the test attempted to mutate `event.actor_id` twice. The regression now uses `dataclasses.replace` to construct mismatched and matching immutable events, preserving the intended negative and positive assertions. Production routing was not changed.
- Test correction commit: e3e285a2e75bc58abb1d5f5f876ccec93d423fdd.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Chat-settings event-type regression fixture corrected — December 30, 2026

- Full Localcast CI job `64bb35481c5d17d9c76b840e5ddb63be` on revision `76c8e7d8cfef472323f9f6533a8a6bee92b0b91f` reached 1,729 passed before stopping at `TwitchChatSettingsPayloadValidationRegressionTests.test_chat_settings_rejects_wrong_event_type`.
- Root cause was another test-only mutation of frozen `NormalizedEvent.event_type`. The test now uses `dataclasses.replace` to create the deliberately unsupported event type. Production validation is unchanged.
- Test correction commit: bc3d772f9b1158ad8a507521afc0b69cf61ec41b.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Frozen-event test mutations removed from remaining trigger regressions — December 30, 2026

- A source scan after the chat-settings fixture failure found eight additional tests assigning to frozen `NormalizedEvent.event_type`, plus cheer identity tests assigning `actor_id` and `account_id`.
- Replaced those mutations with `dataclasses.replace` constructions. Assertions and production behavior are unchanged. This consolidates the same test-fixture root cause rather than waiting for each test to fail sequentially.
- Test correction commit: b32c5006302c6b288dd92ecc3e1b8e3800aa97ca.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite execution.


### Charity donation campaign fixture completed — December 30, 2026

- Full Localcast CI job `d54e5c8455e4f45f83078b4e9cd705e9` on revision `3f9647873078071249ffb2c3d5fdcabf63247cc3` reached 1,734 passed before failing `TwitchShoutoutCharityPayloadScopeRegressionTests.test_charity_accepts_valid_donation`.
- Root cause: this separate charity donation fixture omitted the required parent `campaign_id`; it also lacked the broadcaster login used by the shared identity-filter contract. The fixture now supplies both. Production validation was not changed.
- Test correction commit: 00fa516a8dd09cc6311c575af43d71d85e9b9129.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Hype Train normalized account identity fixture corrected — December 30, 2026

- Full Localcast CI job `b5f3751d27caf97f78db8f8e496f88b6` on revision `4533d63e6b6118250fe9d482f645c893c0d0f7db` reached 1,741 passed before failing `TwitchHypeTrainPayloadScopeRegressionTests.test_hype_train_accepts_valid_rfc3339_offset_timestamps`.
- Root cause: the shared Hype Train fixture supplied the broadcaster channel and payload identity but omitted the normalized envelope's required `account_id`. The matcher intentionally requires `event.account_id == broadcaster_user_id`; the offset timestamp itself is accepted by the RFC3339 parser. The fixture now supplies `account_id="100"`, preserving production validation and the timestamp assertions.
- Fixture correction commit: 06316182c1bc3aff732d9044f64a94adb1e6b10c.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll voting positive fixture corrected — December 30, 2026

- Full-suite job `fa164c2340dad80d9e8af5e3b17ac471` on revision `e0a3819c658ab4664aa7e2f7bc670363afb7654d` failed at 1,752 passed on `TwitchPollVotingPayloadValidationTests.test_poll_accepts_valid_voting_configuration_and_counts`.
- Root cause: the positive fixture replaced the valid two-choice poll with one choice and retained `total_votes=0` while the choice carried three votes. Twitch poll payloads require at least two choices and consistent total/choice counts. The fixture now has two choices and `total_votes=3`; production checks and assertions are unchanged.
- Fixture correction commit: d309671c15abd5d94066306f0071b5bcf5adaf16.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Goal lifecycle timestamp fixture corrected — December 30, 2026

- Full-suite job `e0656a1262c37cb9d2e09697d61f6ed2` on revision `4f0eaabe2a7024fe7060283e4cf6c6d5bcfb4899` stopped at 1,755 passed on `TwitchLifecycleTriggerTimestampContractTests.test_goal_lifecycle_timestamps`.
- Root cause: the timestamp test helper built only a broadcaster ID and timestamps. The goal matcher correctly requires the complete Twitch goal event payload (`id`, `type`, `description`, `current_amount`, `target_amount`, and `started_at`) before it can validate timestamp variants. The helper now provides those required fields, while each test still overrides the timestamp under examination. Production validation and assertions are unchanged.
- Fixture correction commit: c5ded94d1d09e43939d3c63c736c6bde6309e841.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll lifecycle timestamp fixture corrected — December 30, 2026

- Full-suite job `db0baa6a4b335ab261a78b7363ff02ed` on revision `8e88410e18efb3dab5dbce7d6fba679753775050` stopped at **1,756 passed, 1 failed** in `TwitchLifecycleTriggerTimestampContractTests.test_poll_lifecycle_timestamps`.
- Root cause: the shared timestamp helper still contained only a goal payload. Poll and prediction matchers correctly reject incomplete event envelopes. Expanded the helper with valid poll title/status/voting/choices and prediction title/outcomes/locks timestamp fields, while preserving the deliberately varied timestamp values in each assertion. No production code or assertions changed.
- Fixture correction commit: `f0f4c2e55f1771f90d6bdec5c2f53fefe1370f1d`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Timestamp helper Python boolean typo corrected — December 30, 2026

- Full-suite job `2d280fc0e72c5712d01017669e8bb98c` on revision `49dc2bacf81c4e0f36cab732b676a245820d88a6` reached **1,755 passed, 1 failed**. The expanded timestamp helper used JSON-style `false` literals in Python, causing a `NameError` when the goal timestamp test constructed its event.
- Corrected both voting flags to Python `False`. This is a test fixture syntax correction; production and assertions remain unchanged.
- Correction commit: `748eeae37ff3bd8c7022753812ba157dba856a15`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Poll timestamp fixture choice schema correction — December 30, 2026

- Full Localcast CI job `e0864a75385306de0b9ce6172b9a463b` on revision `d4173cbfd34c0fb31f57e015756671c6adff0d57` reached **1,756 passed, 1 failed** at `TwitchLifecycleTriggerTimestampContractTests.test_poll_lifecycle_timestamps`.
- Root cause: the timestamp test's shared poll choices omitted the required `channel_points_votes` and `bits_votes` integer fields. The production matcher validates the exact Twitch choice schema; the test's positive poll event was therefore rejected before timestamp behavior could be exercised.
- Added both zero-valued vote fields to each choice. No production validation or assertions were changed.
- Test fixture correction commit: `a0815a16205891bcc7775289c70605a078409784`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Poll/prediction payload-scope regression fixtures aligned with Twitch schemas — December 30, 2026

- Full Localcast CI job `871a3c3d9b02b9f5abbdc582757fd9a4` on revision `b672a8fd27775c519981c8297ee3d093728f1265` reached **1,761 passed, 1 failed** at `TwitchPollPredictionGoalPayloadScopeRegressionTests.test_poll_accepts_valid_progress`.
- Root cause: this older scope-regression helper used abbreviated poll/prediction payloads that the production matcher correctly rejects. Poll choices lacked complete vote counters; poll metadata omitted the title, timestamps and voting configurations. Prediction omitted title, timestamps, second outcome and outcome color.
- Replaced the abbreviated positive fixtures with complete normalized poll and prediction payloads. Negative scope and unknown-event assertions are unchanged; production code is unchanged.
- Fixture correction commit: `4f87423e2fdef6e49871a978e7d6d89927b81059`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Ad-break fixture normalized identity alignment — December 30, 2026

- Full Localcast CI job `2b7b06d3db427ea356681edcac27135a` on revision `67eb28fa6a76d1e8c8ce52b0ab51558270a51b71` reached **1,767 passed, 1 failed** at `TwitchStreamMarkerAdBreakScopeRegressionTests.test_ad_break_accepts_valid_scoped_event`.
- Root cause: the fixture included a requester ID in the EventSub payload but omitted its normalized actor identity, and omitted the explicit broadcaster `account_id`. The production matcher correctly requires requester ID/actor ID and broadcaster channel/account identity to agree.
- Updated only the fixture envelope to use the payload requester as `actor_id` and channel ID as `account_id`. Negative assertions and production validation are unchanged.
- Fixture correction commit: `e44b4466fe7f4d415015adabaa8f88f716982573`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Incoming raid normalized identity fixture correction — December 30, 2026

- Full Localcast CI job `d96c5c49490e181e0c4d9c31f5308690` on revision `b9a7419a17947f0866fab06d01c880c8d9cfce09` reached **1,777 passed, 1 failed** at `TwitchCheerRaidPayloadRegressionTests.test_raid_accepts_valid_source_or_target_scoped_event`.
- Root cause: the raid test helper used legacy source/target field names and left normalized `actor_id` and `account_id` unset. The production matcher correctly requires canonical `from_broadcaster_user_id` / `to_broadcaster_user_id`, source actor identity, target account identity, and a channel ID matching the target broadcaster. The fixture now supplies those normalized identities and separately verifies both source- and target-channel deliveries; a third-channel delivery remains rejected.
- Test-only correction commit: `2f65be24ab61386ebec6cc40b3094d8e3b6156d3`. Production validation and assertions were not weakened.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Incoming raid target-channel routing assertion correction — December 30, 2026

- Full-suite job `e2d0fa7f87fe6dc827c1d6a68fa9453d` on revision `9fc9ae9ff856ddc812290a8a628bdb02d2bef03c` reached **1,777 passed, 1 failed**. The first canonical fixture correction exposed a mistaken test expectation: the router intentionally admits an incoming raid only for the target broadcaster channel. A source-channel-scoped normalized event is not an accepted action event for this target-channel workflow.
- Changed the regression to assert target-channel acceptance and explicit source/third-channel rejection. Production routing is unchanged. Test commit: `1a8198f15ac63b84755abcaa4ea7425f9df86f11`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Channel update scope regression fixture now includes the normalized account identity

- Localcast job `743037614bdae752f59357b2e45d7da0` on revision `6844931951c5ede722b3a8881eb6a8826f7972ec` failed after **1,780 passed, 1 failed** at `TwitchChannelUpdateScopeRegressionTests.test_channel_update_accepts_valid_scoped_update`.
- Production matcher requires a Twitch channel-update envelope to have `channel_id` and `account_id` both equal to the payload `broadcaster_user_id`, with no actor. The fixture had the correct broadcaster/channel ID but omitted `account_id`, so the positive assertion never reached the title filter. Added the explicit normalized account identity to the fixture; production matching and assertions were not weakened.
- Test-only commit: `7adf0676bed4d0fbf55947f206812555307e19c2`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Reward-redemption update fixture binds the full broadcaster and redeemer envelope — December 30, 2026

- Localcast job `39050a78c16fdd5cabdb2dcd661917dc` on revision `e5c2ec1b4d125d1de61685586e6eed54422b7157` failed after **1,784 passed, 1 failed** at `TwitchRewardRedemptionPayloadValidationRegressionTests.test_redemption_accepts_valid_update`.
- The shared fixture omitted the normalized broadcaster `account_id`, redeemer `actor_id`, and required `redeemed_at` timestamp; the payload also lacked the canonical broadcaster login/display name. The production validator requires all these fields before testing the update status. Completed the shared fixture with canonical broadcaster/redeemer identities, account binding and RFC3339 redemption timestamp. Production matcher and assertions are unchanged.
- Test-only commit: `3128df3e11e3c02d96c67f938a8f6f622bffb0c9`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Reward-redemption update regression root cause — December 30, 2026

- Full-suite job `e88a62d75abfa4cc57fb17b6b5aaf7ca` on revision `08bbb0f5f0bca0ae8c9c2bb02477773207ca782c` again failed at `TwitchRewardRedemptionPayloadValidationRegressionTests.test_redemption_accepts_valid_update` (**1,784 passed, 1 failed**).
- Inspection of the complete production matcher identified the actual mismatch: update notifications are valid only in terminal `fulfilled` or `canceled` states, but the positive update fixture and configured status were both `unfulfilled`. The previous fixture enrichment did not address this status contract. Updated the positive case to use `fulfilled`; negative cases and production validation remain unchanged.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Guest Star settings trigger regression fixture — December 30, 2026

- Full-suite job `b22712b39ddc8b6a3bc1f6631fbd0926` on revision `aacac96a9647a54b7eb80fdde12ece8b97dd5a80` failed at `TwitchStreamAndPollEnumTypeRegressionTests.test_guest_star_settings_trigger_matches_without_session_id` (**1,798 passed, 1 failed**).
- The production Guest Star matcher requires the normalized event `account_id` to equal the broadcaster ID. The positive settings fixture omitted `account_id`, unlike the adjacent dispatch-contract fixture. Added `account_id="100"` to the positive matcher fixture; production scope enforcement is unchanged.
- Test-only commit: `30e117891589cde59231b809b2485f7ffdec2f42`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Guest Star guest-update scope fixture follow-up — December 30, 2026

- Full CI job `5e869e89095da003e185d9a01b495689` on revision `c5c3393229d46ecaad75e01658b03c01e37bdacc` progressed to **1,799 passed, 1 failed**, then stopped at `TwitchStreamAndPollEnumTypeRegressionTests.test_guest_star_trigger_matches_moderator_scoped_event_and_filters`.
- The positive guest-update fixture had the same missing normalized broadcaster `account_id` as the preceding settings fixture. Production requires both channel and account scope to match the broadcaster; the guest remains the actor (`actor_id=guest_user_id`). Added the missing account identity without changing production validation or weakening assertions.
- Test-only commit: `de7d7f9649fc57b591482ebae37c31da63f17618`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### AutoMod malformed optional status routing correction — December 30, 2026

- Full Localcast CI job `63119cdba04bf623c18dbe539f084a1a` on revision `bbd986a0c3cd28ff0be797e23909f35477a2bb1f` stopped at **1,806 passed, 1 failed** in `NativeAutoModActionContextValidationTests.test_malformed_automod_status_is_omitted_from_action_context`.
- Root cause: the trigger matcher treated optional AutoMod update `status` as a mandatory routing prerequisite, preventing the existing action-context sanitizer from omitting malformed optional values. The test event also omitted the required RFC3339 `held_at` timestamp.
- Changed production routing to preserve structural validation and required timestamp validation while allowing optional status to reach the existing allowlisted context projection. The regression fixture now includes a valid held timestamp and retains malformed list/object status cases. Configured status filters still fail closed when the event value does not match.
- Production commit: `9e37dde420492eaae20cdc408146bf8aef7e32e2`; regression fixture commit: `050103bf818d48711e693dd6ef0f5dc391cbb1d8`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.

- Follow-up trace: the first production edit removed the later payload-shape status requirement but a duplicate earlier update-specific status gate remained. Full matcher-path inspection identified and removed that second gate; configured status filters still compare exact values and fail closed. Follow-up production commit: `33fc9e9d28dc590ed088e05536ad8625ad555832`.

- Verification job `01238bf976494eca58eb9ecf6107a009` on `56cabe529c8400acfcd27233749745cc0af28832` failed at **1,394 passed, 1 failed**. The next assertion showed the intended distinction: malformed non-string optional status values should be omitted, but an unsupported string decision such as `pending` remains invalid. Restored rejection for unsupported strings only, while retaining permissive routing for malformed non-string optional values. Production follow-up: `6f985e02b1202a3349945587b5b7a5009b2049b1`. Status remains IMPLEMENTED — NOT VERIFIED pending rerun.

- Verification job `78ac693a4afe91ee3725a8cebed3bf16` on `eed2bfc664deefafa0dacaa18b562c9a3d8c00d2` failed at **1,807 passed, 1 failed** in `NativeAutoModHeldTimestampTests.test_only_valid_timezone_aware_rfc3339_held_at_is_exposed`. The test's direct normalized event omitted the required moderator identity tuple, message ID and complete message envelope, and its contract checks context sanitization rather than transport payload admission. Rebuilt it with the existing complete `automod_event` helper and kept held_at validity enforced by the provider normalizer; the action-context projection exposes only valid RFC3339 timestamps. The router no longer rejects a normalized event solely because this optional context field is malformed. Production commit: `dd31d9ca0a614878bd42eea02d53a917a0ced81e`; fixture commit: `e590f9475b55c2e151cab67858b990e76fc05065`. Status remains IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Specific global-variable trigger event admission — December 30, 2026

- Full Localcast CI job `79ba2f5b2c02a38fd3674bfa0397cd1c` on revision `effd7b07d5945c6e66221a5f12529da5f08b7147` stopped at **1,810 passed, 1 failed**: `CanonicalEventMetadataContextTests.test_global_variable_specific_triggers_enforce_event_scope_and_operation`.
- Root cause traced across the trigger-type admission table and matcher: `EVENT_TRIGGER_TYPES` contained trigger-to-event aliases for specific global-variable triggers, but the normalized incoming `global.variable.changed` event's reverse admission set omitted those specific trigger types. The matcher therefore returned before validating the event's scope/operation metadata.
- Added the specific created/updated/deleted/user-updated trigger types to the incoming `global.variable.changed` event admission set. Existing matcher checks still enforce global/user scope, exact operation, valid persisted flag, and complete user identity; no validation was relaxed.
- Production commit: `86fac3607bb278219a4ac060a5efc7627407d8cd`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.


### Global-variable malformed-name regression fixture uses an actual newline — December 30, 2026

- Full Localcast job `e0f91a530e57a42e23a464d3147ce57a` on revision `e957ba00e819acc1642bc5720eacb0ab35fe094d` reached **1,811 passed, 1 failed** at `CanonicalEventMetadataContextTests.test_global_variable_triggers_reject_malformed_event_metadata`.
- Traced the failing parameter in the test source: the purported newline name was encoded as the two literal characters backslash + `n` (Python source `"bad\\\\nname"`), not an embedded newline. The production validator correctly rejects control characters; changing production to reject otherwise valid backslashes would impose an unsupported variable-name restriction.
- Corrected the regression input to a Python newline escape (`"bad\\nname"` in source), so the runtime value contains the actual newline the test intends to reject. No production validation or assertions were weakened.
- Fixture correction commit: `0dd126f6ea32de02fe2bd8eae5efc6c3828f5e63`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### User-global variable identity regression now contains an actual newline — December 30, 2026

- Continued source-level audit of the global-variable malformed-metadata regressions after the prior full-suite failure. The invalid `user_identity.platform` case used source text `"twitch\\\\n"`, which evaluates to a literal backslash and `n` rather than a control character. That does not exercise the production control-character rejection boundary.
- Corrected the case to `"twitch\\n"` in Python source, producing an actual newline at runtime. The production identifier validator remains unchanged.
- Test-only commit: `f3475acf9031459ab3c8d5352bc84e79d268e524`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run against this revision.


### Guest Star settings native trigger provider admission — December 30, 2026

- Full Localcast verification job `c85d19420287552f759dfe0c25f0c8ab` on `f41fee7dd770bfc1d1d8bb9cfb02cabb5f25cd12` reached **1,812 passed, 1 failed** at `CanonicalEventMetadataContextTests.test_native_twitch_trigger_context_exposes_canonical_metadata`.
- Root cause: `channel.guest_star_settings.update` was present in the event-to-trigger mapping but absent from `TWITCH_NATIVE_TRIGGER_TYPES`. The provider guard rejected the valid Twitch-native event before context projection.
- Added the exact EventSub event type to the native Twitch provider-only set. Existing test verifies canonical metadata projection and spoofed metadata replacement; no validation was relaxed.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite rerun.


### Guest Star settings metadata-context fixture now matches the normalized EventSub schema — December 30, 2026

- Full Localcast job `c85d19420287552f759dfe0c25f0c8ab` on revision `f41fee7dd770bfc1d1d8bb9cfb02cabb5f25cd12` reached **1,812 passed, 1 failed** at `CanonicalEventMetadataContextTests.test_native_twitch_trigger_context_exposes_canonical_metadata`.
- Traced the direct matcher path: settings-update events require both boolean settings fields, a supported `group_layout`, and a bounded slot count. The context-projection fixture supplied only `slot_count`, so the strict production matcher correctly rejected it before context projection.
- Added the two documented boolean settings and valid `group_layout="tiled"` to the fixture. Production validation is unchanged.
- Fixture commit: `a4cac9b3d6b99d7422d659c284c7f39fb0da42f6`.
- Status: IMPLEMENTED — NOT VERIFIED pending a current-head full-suite run.


### Guest Star settings-update triggers admitted by canonical event type — December 30, 2026

- Full-suite job `0625a3c131df38a74879dc49718a6fd3` on revision `6cc88414b7c79f9efde07e39c89d02c36eb278b0` failed at `NativeActionTriggerRouterTests.test_every_twitch_native_trigger_rejects_foreign_provider_events` (1,236 passed, 1 failed).
- Traced the `StopIteration` to an actual missing reverse-admission mapping: `channel.guest_star_settings.update` was in the native Twitch trigger type set and had a matcher branch, but absent from `EVENT_TRIGGER_TYPES`. Consequently valid settings updates were rejected before the matcher could run.
- Added the canonical event-type mapping to `channel.guest_star`. This is a production routing fix, not a fixture change.
- Commit: `8d435af469fd0fed094e709cb4efe436200b6e14`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite verification.


### Guest Star settings trigger taxonomy correction — December 30, 2026

- Localcast CI job `757aa2c8fae2a26d1fe895152a813d6f` on revision `3f3ecdc524c63c4341ce64e7ed38c4834b240319` failed at **1,236 passed, 1 failed** in `NativeActionTriggerRouterTests.test_every_twitch_native_trigger_rejects_foreign_provider_events`.
- Root cause: `channel.guest_star_settings.update` is a normalized EventSub event type, not a native Action trigger type. It was incorrectly inserted into `TWITCH_NATIVE_TRIGGER_TYPES`, whose members are trigger types, causing the reverse-map test to find no event mapping for it. The canonical event-to-trigger mapping already correctly routes it to `channel.guest_star`.
- Removed the event name from the trigger-type allowlist and removed the duplicate identical event mapping. No event admission or payload validation was weakened; the actual `channel.guest_star` trigger remains Twitch-only.
- Production commit: `e16812ff7b8789bcbeddcc670d9baed7892285c5`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Guest Star trigger taxonomy correction follow-up — December 30, 2026

- Full Localcast CI job `6344c8082390704637e3bcb4a25648e9` on revision `87a6c673d10e89a05beb7b3b478b787065c509e0` failed at **1,236 passed, 1 failed** in `NativeActionTriggerRouterTests.test_every_twitch_native_trigger_rejects_foreign_provider_events`.
- Root cause of the repeated `StopIteration`: the previous edit did not actually remove the separate `channel.guest_star_settings.update` entry from `TWITCH_NATIVE_TRIGGER_TYPES`; the native trigger set still contained an EventSub event name, for which the test correctly found no reverse trigger mapping. The event-to-trigger mapping to `channel.guest_star` and matcher branch remain valid and were preserved.
- Removed the remaining incorrect trigger-set entry. This is the actual production correction; the earlier commit `e16812ff7b8789bcbeddcc670d9baed7892285c5` did not complete that removal.
- Production commit: `d56f5f265924132a8cd41720da366d955026f1c7`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Canonical EventSub metadata optional identity regression — December 30, 2026

- Full-suite job `2eab91a2ca2650f537502bd8a8430278` on revision `731f58fbcad42b3da9a272cb791ad8eee5dfb277` stopped at **1,812 passed, 1 failed**: `CanonicalEventMetadataContextTests.test_native_twitch_trigger_context_exposes_canonical_metadata`.
- The context projector inserted null placeholders for optional `actor_identity`, `broadcaster_login`, and `broadcaster_name`. The established contract keeps the canonical nullable `actor_id`, but omits optional identity objects/names when the normalized event does not supply them. Updated the projector to retain that sparse contract while preserving broadcaster scope checks.
- Production commit: `46b00ad143a9d5de9a5926c486778ea8a58f2b52`.
- Status: IMPLEMENTED — NOT VERIFIED; focused and full-suite verification pending.


- Follow-up verification of the metadata correction exposed an additional contract: when broadcaster identity fields are present but the broadcaster ID conflicts with channel scope, the projected login/name keys must remain explicitly `null` (not be omitted). Updated the projector to distinguish absent metadata from supplied-but-untrusted metadata.
- Follow-up production commit: `cb6cc1c1f24dfb03ed350bc23ffba4667f5d6693`.
- The failed run `c9e7de154976cf2cf613322b0a060bf1` stopped at `1,181 passed, 1 failed` on `1708b8c33b1a34a0219526424de9bdffc0e552af`; exact failure: `NativeActionTriggerRouterTests.test_broadcaster_names_are_not_trusted_when_payload_id_disagrees` (missing explicit-null keys). Status remains IMPLEMENTED — NOT VERIFIED pending rerun.


### Canonical actor identity null metadata contract — December 30, 2026

- Dell1 full-suite run `db5d2c9d1bcf3295c771dffd8242844f` on `6f4a42199d6ab5720d904f6b1ec4b349e9b687fa` stopped at **1,233 passed, 1 failed**: `NativeActionTriggerRouterTests.test_event_context_actor_id_is_canonical_and_preserves_null`.
- Root cause: `event_meta.actor_identity` was omitted when no authoritative actor identity existed, while the established action-context contract and regression test require an explicit null. The top-level and event payload already preserve null. Restored the same explicit-null behavior in event metadata; no untrusted actor data is copied from payload fields.
- Production commit: `8ff093c455595d8a0411baa00dcbf256e4242f92`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### EventSub metadata projection: distinguish absent broadcaster names from untrusted supplied names — December 30, 2026

- Full Localcast job `a7754eacb7a12519412b463720725d9d` on revision `1a7515c5e581e5ab5e51d91a8b3d31373ee25e15` stopped at **1,812 passed, 1 failed** in `CanonicalEventMetadataContextTests.test_native_twitch_trigger_context_exposes_canonical_metadata`.
- Full-path inspection found two distinct contract cases: (1) canonical `actor_identity` is always present in event metadata, explicitly null when unavailable; (2) broadcaster login/name keys are projected only when the provider supplied those fields, with explicit null retained if a supplied identity fails broadcaster/channel scope validation. Previously the projector incorrectly added null login/name keys merely because `broadcaster_user_id` was present.
- Corrected the production projector and aligned the Guest Star metadata fixture with the explicit-null actor identity contract. Production commit: `39fc8ff861a664b2b19bc1a70287b94bc5470d4e`; test commit: `263a431c5d6ffc7b6cd9ac724ab0cea2f4c5a99b`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch poll total-vote range fixture — December 30, 2026

- Full Localcast CI job `58c3c3896c541e0ee7c33743fb4ca5b5` on revision `bc71853207adbcb5516535d03bc249f8064c4e25` reached **1,821 passed, 1 failed**: `TwitchPollMaximumVoteFilterTests.test_total_vote_range_is_inclusive_and_rejects_outside_values`.
- Root cause: this test hand-built a poll event with a single choice, omitted the poll ID/title and timestamps, omitted the required voting configuration, and supplied an actor ID even though poll lifecycle events are broadcaster-scoped with no actor. The production matcher correctly rejected the malformed event before reaching vote-range evaluation.
- Replaced the partial event with the existing `poll_event()` normalized-event helper and supplied two complete choices whose vote totals reconcile with `total_votes`. No production validation or assertions were relaxed.
- Test fixture commit: `c5524e12e8eefc78c150fe54fa81196c2c075025`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Twitch prediction threshold fixtures — December 30, 2026

- Full Localcast CI job `3c0f5a4e70cb2f271839ab80539d99c7` on revision `bb073789eadb09c13e54d62c5080bd157a902eb1` reached **1,822 passed, 1 failed**: `TwitchPredictionMaximumThresholdTests.test_aggregate_maximum_thresholds_and_reversed_ranges_fail_closed`.
- Root cause: both prediction threshold tests manually constructed partial lifecycle events, omitted the required prediction ID/title/start/lock timestamps and outcome colors, and set an actor ID even though prediction lifecycle events are broadcaster-scoped. The matcher correctly rejected them before evaluating thresholds.
- Replaced both partial fixtures in this class with the existing complete `prediction_event()` helper and retained the threshold values/assertions. No production validation was relaxed.
- Test fixture commit: `e3199c189dc3f25395549e58c3d5aef775a4d234`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Twitch ban moderator display-name filter fixture identity — December 30, 2026

- Localcast CI job `6aa05f64832359ec2579b49fbe4639de` on revision `d27210efd66edacb405595c2927850ca60d6f2f3` stopped after **1,830 passed, 1 failed** at `TwitchModeratorDisplayNameParityTests.test_ban_trigger_can_filter_moderator_display_name`.
- The synthetic ban event set normalized `actor_id="300"` (the moderator) while the ban matcher contract requires the normalized actor to equal payload `user_id="200"` (the banned target). The production matcher rejected the event before reaching the moderator display-name filter. Changed only this fixture's actor identity to `200`; the moderator remains `moderator_user_id="300"` and the display-name filter assertion is unchanged.
- Test-only commit: `ae1cc721a8200ec5f135698a0e94e6ee56f9fe72`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Twitch shoutout moderator display-name fixture lifecycle — December 30, 2026

- Full-suite job `a3e12df99678dfb40a4a1067eead3efa`, revision `1d020d755e8a6d301d4ddeb77d52af022dd746af`: **1,831 passed, 1 failed**. Failure: `TwitchModeratorDisplayNameParityTests.test_shoutout_can_filter_moderator_display_name`.
- Traced the rejection to the create-event contract: the fixture omitted required RFC3339 `started_at`. The production matcher correctly rejected the incomplete event before checking moderator identity. Added the required timestamp; kept the display-name filter and expected result unchanged.
- Test-only commit: `780b4ec64a1c9205cae94739dc1a080c64b1308e`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Twitch shoutout create envelope identity fixture — December 30, 2026

- Full-suite job `45e201fd44024f778a12ac306eacf794`, revision `1f486bbc7a6dacfb433e1b5b5e14b2a873113aba`: **1 failed, 1,831 passed**; stopped at `TwitchModeratorDisplayNameParityTests.test_shoutout_can_filter_moderator_display_name`.
- The prior fixture completion exposed a second contract mismatch: Twitch shoutout-create is broadcaster-scoped EventSub, so normalized `actor_id` must be `None`; moderator identity remains in payload fields. Changed only the fixture envelope identity. Required timestamp remains present and assertions unchanged.
- Test-only commit: `e640873d5f181f17956131bfe0dfb714f8b2b8e7`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Twitch follow timestamp parity fixture — December 30, 2026

- Full-suite job `0e41fde848788a44d5aa8022b53bc3e9`, revision `2e958295f9e76436b808dfd4f06861ab847540ed`: **1,832 passed, 1 failed** at `TwitchFollowTimestampParityTests.test_accepts_rfc3339_offset_and_utc_follow_timestamps`.
- Root cause: both independent timestamp cases reused the same EventSub `delivery_id`; router deduplication correctly suppressed the second delivery. Changed the fixture to derive a distinct delivery ID per timestamp. Production deduplication and assertions unchanged.
- Test-only commit: `27da39d933305624f6930dba1b72a7d80b906338`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Native Twitch shoutout envelope validation — December 30, 2026

- Full-suite job `6f572be1d82ce31550f2d01eff0e4d6d` at revision `27da39d933305624f6930dba1b72a7d80b906338` reached **1,835 passed, 1 failed**.
- Failure: `TwitchShoutoutTimestampParityTests.test_requires_start_timestamp_and_validates_cooldown_chronology`. The router accepted shoutout-create events without a valid RFC3339 `started_at`, and did not validate optional cooldown timestamps against the start time.
- Added native Twitch shoutout envelope validation for broadcaster scope, create/receive directional identity fields, moderator actor identity on create, viewer count, required RFC3339 start timestamp, optional cooldown timestamp chronology, and configured identity/viewer filters.
- Production change commit: `6fb4bab9649abdd48518d7223588134c880cb5d1`.
- Status: IMPLEMENTED — NOT VERIFIED. Focused and full-suite tests must execute on the new revision.


### Shoutout receive actor-scope regression fixture — December 30, 2026

- Full-suite job `b8f7677283dce5d6d9d13fd052636296` at revision `6fb4bab9649abdd48518d7223588134c880cb5d1` stopped at **1,527 passed, 1 failed**: `TwitchShoutoutActionVariableTests.test_shoutout_receive_exposes_broadcaster_and_stream_start`.
- The receive fixture assigned normalized `actor_id="200"` even though Twitch shoutout receive is broadcaster-scoped and the matcher correctly requires no normalized actor. The source broadcaster remains represented by `from_broadcaster_user_id` in the payload.
- Corrected only the fixture to `actor_id=None`; action-variable expectations and production validation remain unchanged.
- Test fixture commit: `8a071f5f524129021afacbb625b6135b4306dfb2`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Shoutout moderator display-name fixture follows normalized EventSub actor — December 30, 2026

- Localcast CI job `05045f6a2fc0e764ca6fcee0f5f8ede8` on revision `7cb15b051d419591ef622516d2c0a15dc3731bdb` stopped after **1,831 passed, 1 failed** at `TwitchModeratorDisplayNameParityTests.test_shoutout_can_filter_moderator_display_name`.
- Traced the full path: `normalize_shoutout_notification()` sets `actor_id` to `moderator_user_id` for `channel.shoutout.create`; the action matcher correctly enforces that canonical actor identity before evaluating the moderator display-name filter. The manually constructed regression fixture incorrectly set `actor_id=None`, so it never reached the filter assertion.
- Changed only the fixture actor to `300`, matching its existing `moderator_user_id`. The moderator display-name match/mismatch assertions and production validation are unchanged.
- Test-only commit: `cb2a4a940767628ee3bd1391963bbf9c41927174`.
- Status: IMPLEMENTED — NOT VERIFIED pending a new full-suite run.


### Cheer authenticated broadcaster identity validation — December 31, 2026

- Dell1 full-suite run `7b0a5775a9807865953d9694976fb00a` on revision `cebe2f34ee5ac460f4c9dcc91749b387c7d68c92` reached **1,842 passed, 1 failed** at `TwitchCheerIdentityParityTests.test_rejects_actor_and_account_identity_mismatches`.
- The production cheer matcher bound the payload broadcaster ID to `channel_id` but did not also bind it to the authenticated `account_id`. An event envelope for a different authenticated account could therefore pass the cheer route if its channel and payload IDs agreed.
- Added the missing account-to-broadcaster equality requirement. Existing regression assertion for an account mismatch now exercises the production guard; anonymous and identified cheer actor rules remain unchanged.
- Production commit: `dbd5591b449de190c6ec9294b53659aefec861c4`.
- Status: IMPLEMENTED — NOT VERIFIED pending focused and full-suite execution.


### Cheer action fixture authenticated broadcaster envelope — December 31, 2026

- Dell1 full-suite run `a8420dbdcb02de1ae354466b7c72c319` on revision `ebbe531a8fbccf20a28a0910d8121b0e80941ce2` reached **1,223 passed, 1 failed** at `NativeActionTriggerRouterTests.test_cheer_trigger_filters_exact_cheerer_identity`.
- The preceding production fix now correctly requires the normalized authenticated `account_id` to match the channel/broadcaster ID. This hand-built action-router fixture omitted `account_id`, so it no longer represented a valid authenticated EventSub envelope. Added `account_id="123"` to the fixture; production identity validation is unchanged.
- Test-only commit: `bb267a388ee5190c567fa73c51c8fdd9a43dcc9d`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Cheer bit-filter fixture authenticated envelope — December 31, 2026

- Follow-up Dell1 full-suite run `cc0c1c3d0398828135c622a715f96821` reached **1,224 passed, 1 failed** at `NativeActionTriggerRouterTests.test_cheer_trigger_matches_bit_range_and_message_filters`.
- The second hand-built cheer fixture also omitted the authenticated broadcaster `account_id` required by the production envelope validation. Added the matching account ID; no production checks were relaxed.
- Test-only commit: `1beea23ef9332083e2b3cb7ee43a3c529f517640`.
- Status: IMPLEMENTED — NOT VERIFIED pending full-suite rerun.


### Twitch shoutout subscription identity and scope correction
- Full CI run `ec27d5ba236151f7660fd34d8d95dcab` reached 1,774 passing tests before exposing an incomplete anonymous-cheer fixture; the fixture omitted the authenticated broadcaster `account_id`. Corrected the fixture without weakening production identity validation.
- Moderator-family subscription token selection now requires the token store's authenticated `user_id` to equal the broadcaster/moderator identity in the EventSub condition. It accepts documented read **or** manage alternatives for shoutouts, shield mode, warnings, unban requests and suspicious-user events; automod and moderator-role subscriptions retain their respective required scopes. It no longer silently falls back to a token with unknown identity or insufficient scope.
- Added regression coverage for manage-only authorization and rejection of a correctly scoped token belonging to another Twitch user. Full suite verification is pending.

- Follow-up CI run `25b100bbfcfd1dfb68bf75f2ec72099e` stopped at 1,845 passed, 1 failed in the charity amount precision test. The valid test event omitted the now-required `campaign_id`; completed that fixture while preserving the production campaign-identity check. The run was pinned before the latest scope changes, so a fresh full-suite run is required.


### Community subscription gift notice flag parity — December 31, 2026

- Dell1 full-suite run `02c135fe595756bceebb1a24b6fce291` at revision `85712266c8f5b38abdf605cbf54801f337966f83` reached **1,864 passed, 1 failed**. The failing regression test showed `community_sub_gift` was exposed as both `isCommunityGift` and `isGift`.
- Root cause: notice-type mapping correctly selected the specific `isCommunityGift` flag, but a later redundant branch unconditionally added the generic `isGift` flag to every gift-notice subtype. Removed that duplicate assignment; the specific notice-type mapping remains the single source of semantic classification.
- Production commit: `7ad6a29520f09690d95f0b6b2855f274d49d9ad9`.
- Status: IMPLEMENTED — focused and full-suite verification pending.


### Shoutout manage-only reconciliation client selection — December 31, 2026

- Continued review found a second authorization-path defect in the shoutout subscription family: subscription creation selected a client with either documented `moderator:read:shoutouts` or `moderator:manage:shoutouts`, but reconciliation independently selected only a read-scope client.
- A valid manage-only token could therefore be chosen for creation while the reconciliation client was `None`, causing the subscription family to be reported unavailable or not reconciled correctly. Aligned the reconciliation selector with the same accepted scope set used for subscription creation.
- Production commit: `111e7051438bdd21ed68c7ce7792f876e5f0603d`.
- Status: IMPLEMENTED — full-suite verification pending.


### Subscription lifecycle regression fixture correction — December 31, 2026

- Dell1 full-suite run `5fb15d0fc072304eb09e4d3f64eda16a` (revision `934f5663c97f82b97cf70c419ff098258d40a87f`) reached **1,868 passed, 1 failed**. The failing lifecycle test omitted the required Twitch `is_gift` boolean from `channel.subscribe` and `channel.subscription.end` payloads; production validation correctly rejected the malformed fixtures.
- Added `is_gift: false` to those valid non-gift fixture cases. No production validation was weakened.
- Production test commit: `67c218300b2b9d96ce2870add6d35fb0f6228297`.
- Status: fixture corrected; rerun against latest develop pending.


### Complete native moderator OAuth grant coverage — December 31, 2026

- Twitch's official Channel Moderation EventSub reference confirms moderator-scoped subscriptions accept the documented read/manage alternatives for warnings and unban requests; Twitch's scopes reference confirms the separate native read and manage grants for suspicious users, shield mode and shoutouts.
- Audit found the dedicated moderator OAuth request set omitted multiple scopes already supported by the EventSub selector and expected by the native-grant contract tests: read scopes for shoutouts, shield mode, suspicious users, unban requests, warnings and AutoMod settings, plus manage alternatives for suspicious users, unban requests and warnings.
- Added these optional scopes to the dedicated moderator authorization request set. They do not become required for connecting; subscription availability remains dependent on the actual granted scope and matching token identity.
- Production commit: `e0ed980790a9bb947fb07af7729b7a06d753f353`.
- Status: IMPLEMENTED — regression suite pending.


### Generic subscription end-event fixture correction — December 31, 2026

- Dell1 run `1d4f8896e510179d2e58694e3afd9fe2` at revision `02e907e73d2088581de6c57c501a1fde3017f8ae` reached **1,870 passed, 1 failed**. A second lifecycle fixture represented `channel.subscription.end` without Twitch's required `is_gift` boolean. Production validation correctly rejected it.
- Updated the generic subscription test-event builder to default the required flag to `false` for end events; production validation remains unchanged.
- Test commit: `7b8cee4a86b70de9cc94816efd23ead11c545a75`.
- Status: fixture corrected; latest full-suite verification pending.


### Anonymous community subscription gift identity fixture — December 31, 2026

- Dell1 CI run `868d68312aecde921792bd81588a1cd6` at revision `15771707aab9f5f105af143078fb6b9ca70b9996` reached **1,871 passed, 1 failed** in `TwitchGenericSubscriptionEnvelopeTests.test_generic_envelope_projects_community_gift_and_anonymous_identity`.
- Root cause was an invalid synthetic EventSub envelope: the test marked a community gift anonymous but retained a non-null `user_id`, login, display name and normalized actor. Twitch's anonymous community-gift payload explicitly nulls those user identity fields. Updated the shared test builder to model that protocol contract; production validation remains strict.
- Also aligned the OAuth scope contract assertions with the three manage scopes already requested for the documented warning, unban-request and suspicious-user permission alternatives.
- Status: fixture and scope assertions corrected; fresh full-suite verification pending.


### Chat command identity regression test isolation — December 31, 2026

- Dell1 full-suite run `2212beb93561d130fda859bba4f39752` at revision `bd3a787214b6d5a96195f9507efb0d48aae19ecc` reached **1,874 passed, 1 failed** in `NativeTwitchChatCommandPayloadTests.test_command_trigger_matches_twitch_viewer_identity_filters`.
- Root cause was test isolation, not a production identity-matching defect: the test reused one router and one EventSub delivery ID across multiple independent filter configurations. The router correctly enforces exactly-once delivery admission, so later route calls were suppressed as duplicates.
- Updated the test to use a fresh router for each independent match/mismatch assertion. This preserves and explicitly documents the production exactly-once behaviour; no production code was relaxed.
- Test commit: `89c052d21c320bc4435c25cde56bbd8af24ba126`.
- Status: fixture corrected; rerun against latest develop pending.


### Native chat command token-count assertion — December 31, 2026

- Dell1 full-suite run `346f72cd158c7bf16ed04b7cb8c0323a` at revision `22dbfafca68494f3b847b69d2e8fa68fda24bd12` reached **1,875 passed, 1 failed** in `NativeTwitchChatCommandPayloadTests.test_command_trigger_reads_canonical_eventsub_message_field`.
- The production tokenizer correctly returned three whitespace-delimited tokens for `play Daft Punk` (`play`, `Daft`, `Punk`); the test incorrectly expected two. The assertion now reflects the documented shell-style tokenization. The configured minimum of two remains unchanged, and the original full argument string remains intact.
- Test commit: `7e4878207300902bfd89e2811d8650a454bc310f`.
- Status: assertion corrected; fresh full-suite verification pending.


### Native chat message-fragment projection regression test — December 31, 2026

- Dell1 full-suite run `f1e1c5b0c6779690016e7c39b6357551` at revision `42cc1cb264989834727b77dc5646d10acd487417` reached **1,879 passed, 1 failed** in `NativeTwitchEventSubToNativeActionPipelineTests.test_eventsub_chat_fragments_reach_native_action_trigger_context`.
- The new end-to-end projection assertion correctly decoded the JSON-serialized fragment context, but its test module lacked the standard-library `json` import. Added the missing test import; no production behaviour or validation changed.
- Test commit: pending.
- Status: test harness corrected; full-suite rerun pending.


### Native chat action role projection regression fixture — December 31, 2026

- Dell1 full-suite run `74c7d24314eddbba6b125627c94e0a13` at revision `7763d3c02fbf7f0deb8b3f7ffa85695fb19a1745` reached **1,879 passed, 1 failed** in `NativeTwitchEventSubToNativeActionPipelineTests.test_eventsub_chat_fragments_reach_native_action_trigger_context`.
- The action router correctly withheld role projection because the test reconstructed a partial normalized event without its required `broadcaster_user_id` scope. The real runtime contract includes that field. Updated the test event to preserve the broadcaster identity from the normalized runtime payload; production role validation remains strict.
- Test commit: pending. Full-suite rerun pending.


### Native chat fragment projection size-bound regression — December 31, 2026

- Dell1 full-suite run `10160df596850680ac502513a67c1162` at revision `e8ac46aaaba5df141b57d8b56c07e28c18480879` reached **1,882 passed, 1 failed**. The failing oversized-fragment regression attempted to construct a normalized event larger than the shared event contract permits, so it failed before reaching the projection code it was intended to exercise.
- Root cause in the testable boundary: the fragment projection cap was 16 KiB while the complete normalized-event envelope itself is capped at 16 KiB, making the projection-rejection branch unreachable for valid events. Tightened the action-context fragment projection cap to 8 KiB and changed the test payload to 9 KiB. This makes the defensive projection limit meaningful without relaxing the global normalized-event size limit.
- Production commit: `653fd9bff4c03feb578531095d56966d7af3b003`.
- Regression test commit: `65406abbcbf5f1b68d203bc570a60182570da675`.
- Status: fix committed to develop; focused and full-suite rerun pending.


### Native chat broadcaster-scope regression fixture — December 31, 2026

- Dell1 full-suite run `13e771ee01adea78a5e0bd73087748dd` at revision `232b05214292998d3bcd23ee4722edacef9c2e48` reached **1,890 passed, 1 failed**. The failing broadcaster-scope test constructed a Twitch normalized event without its authenticated provider `account_id`, so the router correctly refused the provider-scoped delivery and role context.
- Added the authenticated broadcaster account identity to the synthetic event. Production exactly-once and identity validation remain unchanged.
- Test commit: `7b1e2c3be1d700a96b8f0151b3653dede5e34727`.
- Status: fixture corrected; fresh full-suite rerun pending.


### Twitch chat broadcaster identity filters — December 31, 2026

- Dell1 full-suite run `6173844929c7a7ed49f8afc363a777d3` on revision `67de62fb2e03195aa10ae87d0b82e7896c8b6a34` reached **1,890 passed, 1 failed** at `NativeTwitchCheerPayloadTests.test_runtime_chat_channel_scope_supplies_broadcaster_identity`.
- The existing chat trigger allow-list rejected the documented `broadcaster_user_id` filter as an unsupported config key, so a valid broadcaster-scoped chat trigger with a role filter never reached the matcher. Added the filter to chat-message and chat-command contracts and bind it to the event's broadcaster payload, channel and authenticated account IDs.
- Tightened role-badge authority so role-filtered chat events also require the normalized authenticated `account_id` to equal the broadcaster. This prevents a channel/payload identity from being accepted under a different authenticated account.
- Production commit: `7130aa22610330299c6030cf414228b4a57a1fb7`.
- Status: IMPLEMENTED — focused and full-suite verification pending.


- Follow-up CI job `c52aaeaab22714f911e56e151360e9bb` reached **1,180 passed, 1 failed**. The stricter authenticated-account binding exposed an older synthetic role fixture that omitted `account_id`; updated that fixture to model the valid Twitch broadcaster-scoped envelope. Production fail-closed validation remains unchanged.
- Regression fixture commit: `0953e4a08747c8e84509975f5ebfd8048065b6cf`.


- Added a focused positive/negative regression for the new native chat `broadcaster_user_id` filter, using independent routers so exactly-once delivery deduplication does not mask the filter assertion.
- Test commits: `dea2511c8f59caebdecc1996001e74a801deb142` (initial test), `76e2a2d8369916d28ccfc5d24d17faa96b746bf6` (isolate assertions).
- Full-suite job `24407d53df504a26d5db436ecb7cfc7b` is running against the preceding fixture correction; it does not yet include these latest regression-test commits.


### Authenticated broadcaster role fixture correction — December 31, 2026

- Dell1 CI job `24407d53df504a26d5db436ecb7cfc7b` at revision `d4437aecbbd29a9f48afc340dbff31080f78baa2` stopped after **1,217 passed, 1 failed** in `NativeActionTriggerRouterTests.test_chat_message_required_roles_match_authoritative_twitch_roles`.
- The synthetic role event omitted the authenticated Twitch broadcaster `account_id`, while the production role projection intentionally requires the envelope account to match the channel/broadcaster identity. Added `account_id="100"` to the valid role fixture; production authorization checks remain strict.
- Test fixture correction committed to `develop`; a fresh full-suite run is required.


### Founder badge role-filter fixture correction — December 31, 2026

- Dell1 CI job `9b618f7985d81c28fc3649e060f1c76a` at revision `db8dfcdc243fe4badf3d14856d62b2e19741098c` stopped after **1,280 passed, 1 failed** in `NativeActionTriggerRouterTests.test_twitch_founder_badge_satisfies_subscriber_role_filters`.
- The synthetic Twitch role event omitted the authenticated broadcaster `account_id`; role-based matching intentionally fails closed unless the normalized account identity matches the channel identity. Added `account_id="100"` to the fixture without relaxing production checks.
- Regression fixture commit: `4ffc578020786910e580eb830890e4b525167177`. A new full-suite CI run is required.


### Unbadged viewer-role fixture authenticated broadcaster binding — December 31, 2026

- Dell1 full-suite job `f2a05b0e6aada21c7baa6caec6d40ecf` at revision `2b504c5606a1f18da6f82c2682033d2fe7ac16a5` stopped after **1,287 passed, 1 failed** in `NativeActionTriggerRouterTests.test_valid_unbadged_chatter_matches_viewer_role_filter`.
- The synthetic unbadged chatter event omitted normalized `account_id`. Viewer-role inference is intentionally permitted only when Twitch's authenticated broadcaster account, channel ID and payload broadcaster ID agree; an empty badge list alone must not grant viewer authority. Added `account_id="100"` to the valid fixture. Production fail-closed role validation is unchanged.
- Test fixture commit: `d1e06c26ff3dd6da4e7f3d2cf0c244c2e7be098e`.
- Status: fixture corrected; focused and full-suite verification pending.


### Moderator/VIP membership actor fixture aligned with EventSub identity — December 31, 2026

- Dell1 full-suite job `40eadc546c5ddad69709463a5dbdc101` at revision `c49ff4363c27cef6d42f3b1e2af1ee76535da839` stopped after **1,899 passed, 1 failed** in `TwitchModeratorVipEnvelopeIdentityTests.test_moderator_and_vip_membership_events_reject_unexpected_actor`.
- Root cause was a contradictory test fixture: the Twitch moderator/VIP normalizer correctly sets `NormalizedEvent.actor_id` to the membership subject's `user_id`, while the test supplied no actor for its purported valid case and then mislabeled that same subject ID as unexpected. Aligned the valid fixture with `actor_id="200"` and changed the negative assertion to a genuinely mismatched actor ID. Production identity validation remains unchanged.
- Fixture commits: `af6ba5cf610b43dda334d3de2cb5abe0ed1673dc`, `f4335033bbde678c8b8e3771e8d27208616f3e39`.
- Status: focused and full-suite verification pending.


### Twitch Native Actions — moderator/VIP trigger contract regression

- Corrected the moderator/VIP membership identity regression fixture to use the documented native trigger families (`channel.moderator` and `channel.vip`) while retaining event-specific add/remove payloads.
- The previous fixture incorrectly used wire event names (`channel.moderator.add`, etc.) as trigger types. Those are EventSub event names, not the action trigger identifiers in `EVENT_TRIGGER_TYPES`.
- Kept production event routing and identity validation unchanged; regression still verifies broadcaster account binding and rejects mismatched affected-user identities.
- Focused and full-suite CI rerun required after this correction.
