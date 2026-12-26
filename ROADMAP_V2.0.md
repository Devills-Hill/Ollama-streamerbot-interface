## 2026-12-26 — Make history restoration atomic
- [x] Restore Commands & Redeems history health automatically after a later successful append, rather than leaving transient storage failures permanently marked degraded.
- [x] Keep history retention changes atomic in memory: publish the new live limit only after the durable write succeeds; add regression coverage for write failure.
- Delayed applying a persisted retention setting until every history record has passed schema validation. A malformed record can no longer leave the live store partially reconfigured after a failed read.
- Added a regression proving invalid persisted records preserve the configured retention limit. Test added; not executed.

## 2026-12-26 — Align dispatch history durability with fail-closed persistence
- History writes now propagate POSIX directory-fsync failures instead of claiming durability after an uncertain rename, and temporary descriptors are closed on pre-stream setup errors. Persisted history rejects duplicate JSON keys and revisions above a signed 64-bit bound; append, retention and deletion mutations stop before revision overflow.
- Added focused regressions for duplicate keys, revision bounds and uncertain post-rename directory sync. Tests added; not executed.

## 2026-12-26 — Fail closed on unsuccessful durable claim release during admission
- Queue-admission rollback now requires `dedupe_store.release()` to explicitly confirm success. A false return is treated like a persistence failure, reports `durable_dedupe_release_failed`, and marks dedupe health degraded instead of silently reporting the original queue rejection while a stale claim may remain.
- Added a focused queue-admission rollback regression. Test added; not executed.

## 2026-12-26 — Bound durable dispatch revision counters
- Durable command/redeem dedupe now rejects persisted revisions above a signed 64-bit bound and refuses claim/release mutations at exhaustion before changing or publishing state. This prevents unbounded counter growth and avoids writing a revision the loader would later reject.
- Added focused regressions for oversized persisted revisions and mutation attempts at the maximum revision. Test added; not executed.

## 2026-12-26 — Reject ambiguous durable dedupe JSON
- Durable dedupe loading now rejects duplicate JSON object keys instead of silently accepting the parser's last value. Persisted state with conflicting schema/revision/fingerprint fields therefore fails closed.
- Added a focused duplicate-schema-key regression. Test added; not executed.

## 2026-12-26 — Close temporary dedupe descriptors on setup failures
- Atomic durable-store writes now retain ownership of the temporary file descriptor until fdopen succeeds, and close it on pre-stream failures such as permission setup errors. This prevents descriptor leaks while preserving temporary-file cleanup and fail-closed writes.
- Added a regression that forces fchmod failure and verifies the descriptor is closed and no store is published. Test added; not executed.

## 2026-12-26 — Cover uncertain durable dedupe rename outcomes
- Added a POSIX regression for directory-fsync failure after atomic replacement. Although the first claim correctly raises because durability is uncertain, a subsequent claim observes the already-published fingerprint and refuses duplicate admission.
- Focused test added; not executed.

## 2026-12-26 — Reject boolean durable dedupe schema versions
- Durable dispatch store loading now validates the schema version as an actual integer, not merely an equal value; Python's True == 1 can no longer make a malformed persisted document appear current.
- Added a fail-closed regression for boolean schema versions. Tests added, not executed.

## 2026-12-26 — Enforce canonical identities in durable dispatch dedupe
- Durable dedupe now rejects padded, control-bearing, DEL, surrogate, oversized and non-string delivery identities rather than silently trimming and hashing them. Its identity contract now matches the native queue/service boundary.
- Added claim/release validation regression coverage. Tests not run.

## 2026-12-26 — Keep durable dispatch claims retryable after snapshot rejection
- Added service-level regression proving an envelope snapshot failure releases the durable delivery claim and a corrected redelivery can enter the queue.
- Queue and service regression coverage added; tests not run.

## 2026-12-26 — Fail closed on dispatch envelope snapshot errors
- Bounded dispatch queue now rejects payloads whose defensive deep-copy snapshot fails, without recording the delivery ID or leaving a durable dedupe claim stranded. Corrected retries can be admitted normally.
- Added a focused regression for snapshot failure, clean queue/dedupe state and successful retry. Tests not run.

## 2026-12-26 — Make EventSub retirement results reflect completed cleanup
- Socket retirement now returns the bounded close operation's actual completion result. Concurrent duplicate retirement attempts correctly report that they did not perform/complete the close.
- Added a focused concurrent-retirement regression proving one close and truthful caller results. Tests not run.

## 2026-12-26 — Preserve stopping state until EventSub socket cleanup completes
- Worker exit no longer publishes a misleading `stopped` state while owned sockets or close workers remain pending; shutdown diagnostics stay consistent until cleanup is complete.
- Added a focused regression for worker exit with an in-flight close worker. Tests not run.

## 2026-12-26 — Close sockets that connect during shutdown
- EventSub now retains ownership when a connection completes after shutdown has begun, allowing the worker's cleanup path to close the late socket rather than silently abandoning it.
- Added a focused late-publication retirement regression. Tests not run.

## 2026-12-26 — Recover EventSub worker construction failures
- EventSub startup now restores a stopped, restart-safe state if the worker thread cannot be constructed, not only when Thread.start() fails; records a bounded ThreadCreateError diagnostic and leaves no phantom worker reference.
- Added a focused startup-construction regression. Tests not run.

## 2026-12-26 — Fence socket-close construction failure against shutdown races
- Fixed a race where shutdown could successfully close and release a socket while a concurrent retirement's close-worker constructor was failing; the failure handler no longer re-registers an already-released socket.
- Added a threaded regression covering concurrent stop and constructor failure. Tests not run.

## 2026-12-26 — Recover from EventSub socket-close worker construction failure
- Socket-close worker construction failures are now handled like thread-start failures: socket ownership is retained, a safe retryable diagnostic is recorded, and shutdown can retry cleanup instead of allowing an exception to escape the retirement path.
- Added a focused regression for constructor failure and successful later shutdown retry. Tests not run.

## 2026-12-26 — Recover cleanly from EventSub worker thread-start failure
- EventSub now rolls back its worker reference and restores stopped transport state if the OS/runtime refuses to start its worker thread. This keeps the transport restartable and avoids a phantom worker.
- Added a focused thread-start failure regression. Tests not run.

## 2026-12-26 — Make native Twitch provider startup transactional
- If redemption reconciliation cannot start after EventSub starts, connect now stops EventSub before propagating the startup error. A failed provider connection no longer leaves the EventSub worker running in the background; rollback failure is surfaced explicitly.
- Added a lifecycle regression covering EventSub cleanup on reconciliation startup failure. Tests not run.

## 2026-12-26 — Roll back failed Twitch reconciliation worker startup
- If the reconciliation thread cannot start, the adapter now clears the phantom worker reference, restores the stopped health state, and leaves the stop signal set rather than appearing to have a scheduled worker.
- Added a focused regression for thread-start failure. Tests not run.

## 2026-12-26 — Strict Twitch EventSub history schema validation
- Durable history loading now rejects boolean schema versions and non-ASCII/control-bearing recovery family, event-type and reason identifiers before state restoration.
- Added regression coverage for malformed schema versions and unsafe persisted identifiers. Tests not run.

## 2026-12-26 — Serialized Twitch EventSub history writes
- Added a dedicated persistence lock around each complete bounded snapshot, temporary-file write, atomic replacement and durability-status update. Concurrent lifecycle, notification and recovery persistence calls can no longer overlap their file replacement cycles.
- Added a concurrent-writer regression test that verifies replacement operations remain single-flight and the resulting durable document remains valid. Tests not run.

## 2026-12-26 — Atomic Twitch EventSub history restoration
- Durable EventSub history now validates connection transitions, notification counters, deduplication fingerprints and optional recovery archive completely before applying any restored state. Corruption in a later section can no longer leave a partially restored runtime.
- Added regression coverage proving a corrupt recovery archive leaves all runtime history/counters at their clean defaults and marks storage degraded. Tests not run.

## 2026-12-26 — Restore Twitch recent recovery history after restart
- Rehydrates both the durable recovery archive and the dashboard's recent 32-entry recovery window from validated persisted records. Operators now see recent recovery outcomes immediately after a restart instead of an empty session-only history.
- Extended the persistence regression to verify both diagnostic views.
- Tests not run.

## 2026-12-26 — Durable Twitch optional-recovery history
- Extended the existing atomic EventSub diagnostics document to schema v4, preserving backward compatibility with v1–v3. The bounded 128-entry optional-subscription recovery archive is now validated on load and persisted after recovery batches, so operational history survives process restarts.
- Added a focused archive-restore regression test.
- Tests not run.

## 2026-12-26 — Accurate optional Twitch retry diagnostics
- Retry diagnostics now use a lock-protected copy of scheduler state rather than reading the live mutable retry map after releasing the lock. Exhausted per-event retries are included in diagnostics without being counted as queued or assigned a retry deadline, allowing the dashboard's exhausted state and manual recovery guidance to work correctly.
- Added a focused regression for exhausted retry visibility.
- Tests not run.

## 2026-12-26 — Prevent duplicate per-event Twitch retry clicks
- Event-level retry controls now disable while that subscription is already running or has a manual retry queued, with explicit button labels for both states. Exhausted retries remain manually actionable. Extended the dashboard contract regression.
- Tests not run.

## 2026-12-26 — Twitch per-event retry lifecycle visibility
- Improved optional EventSub event rows to distinguish scheduled, manually queued, running and exhausted recovery states. Scheduled/manual retries now show an explicit next-retry countdown, and in-progress/exhausted states include operator guidance. Added a focused dashboard contract regression.
- Tests not run.

## 2026-12-26 — Optional Twitch retry diagnostics projection
- Exposed bounded per-event optional subscription retry state and recent/lifetime recovery outcomes through the adapter diagnostics and provider health API. The registry validates event/family identifiers, retry states, attempt counts, delays, safe failure categories, timestamps and durations before publishing; the dashboard's existing history renderer now receives the live data.
- Tests not run.

## 2026-12-26 — Twitch recovery session-generation fencing
- Required-chat recovery now captures its EventSub session ID and generation before reconciliation and rechecks ownership before applying either success or failure state. Results from a retired session are discarded, preventing stale provider responses from changing the replacement session's subscription health or retry history. Added a focused stale-session concurrency regression test. Tests not run.

## 2026-12-26 — Required-chat recovery single-flight
- Required Twitch chat recovery now claims a `running` state under the status lock before provider reconciliation. A concurrent manual retry is rejected as already in progress instead of replacing the active attempt and corrupting its retry accounting. Added a focused concurrency regression test. Tests not run.

## 2026-12-26 — Required-chat retry regression coverage
- Added focused provider-registry tests for valid retry projection, invalid lifecycle states, attempt bounds, and out-of-range retry delays. Added a dashboard contract test for retry status, countdown, and recovery metadata. Tests were not executable through the connected GitHub interface and were not run.

## 2026-12-26 — Twitch required-chat retry visibility
- Extended the native adapter's bounded EventSub diagnostics with required-chat retry status, attempt count and remaining delay. The provider registry projects only the valid `idle`/`scheduled`/`exhausted` states, and the dashboard now shows retry timing plus the latest recovery reason and timestamp. Tests not run.

## 2026-12-26 — Twitch EventSub dashboard transport health
- Native provider health cards now surface the bounded EventSub transport state, socket shutdown/cleanup counts, worker liveness, close-error summary, and latest required-chat recovery outcome. Uses only the closed diagnostic projection already emitted by the registry. Tests not run.

## 2026-12-26 — OBS retry-delay lifecycle accuracy
- Clear the scheduled retry delay as soon as a socket reconnects, while retaining the attempt count until a sustained healthy session resets the backoff history. Prevents the dashboard from displaying a stale countdown during a live connection. Tests not run.

## 2026-12-26 — OBS reconnect backoff visibility
- OBS transport diagnostics now retain the current reconnect attempt and scheduled backoff delay, reset after a sustained healthy session, and expose both values in the live dashboard status. Added a focused manager snapshot regression; tests not run.

## 2026-12-26 — Redemption state key validation
- Tightened persisted composite-key validation to require both a canonical ASCII broadcaster ID and a non-empty redemption identity. Corrupt empty or Unicode account-key components now fail closed before reconciliation. Added focused regression coverage; tests not run.

## 2026-12-26 — Twitch redemption state-file validation
- Added strict nested-schema validation for persisted redemption records and delivery history before any read/modify/write operation. Rejects malformed identities, statuses, timestamps, duplicate delivery IDs and unexpected record fields. Added corruption regression coverage; tests not run.

## 2026-12-26 — Twitch redemption status identity hardening
- Enforced ASCII-decimal broadcaster/reward IDs consistently across creation, EventSub updates, Helix reconciliation and confirmed admin writes. Unified timestamp validation now rejects unpaired Unicode surrogates on every status-write path. Added focused regression coverage; tests not run.

## 2026-12-26 — Required chat recovery in provider health
- Projected the bounded required-chat recovery history through `ProviderRegistry.health_snapshot()` using a closed schema: only known EventSub type, bounded attempt/session counters, safe error-type tokens and finite timestamps are exposed. Malformed history is omitted without suppressing otherwise-valid transport diagnostics.
- Added focused provider-health schema regressions. Tests not run.

## 2026-12-26 — Required Twitch chat recovery history
- Required chat subscription repair now records bounded, secret-safe success/failure history (latest 32) in EventSub diagnostics, including session generation, attempt, outcome, error type and timestamp. This closes the observability gap between required chat recovery and optional subscription recovery.
- Added focused success/failure diagnostics regressions. Tests not run.

## 2026-12-26 — EventSub delivery identity regression coverage
- Extended malformed delivery-ID regression coverage across all eight native notification normalizers: ad breaks, follows, subscriptions, reward redemptions, raids, stream lifecycle, shared-chat notices and chat messages.
- Tests not run; the regression fixtures exercise the early envelope boundary before payload interpretation.

## 2026-12-26 — Twitch EventSub delivery identity validation
- All native EventSub notification normalizers now reject delivery IDs containing control characters, invalid Unicode surrogates, empty values or oversized text using the shared bounded text validator. Valid opaque Twitch delivery IDs remain unchanged.
- Added focused regression coverage for malformed and valid follow delivery identities. Tests not run.

## 2026-12-26 — Dashboard redemption synchronization visibility
- Native provider lifecycle diagnostics now render Twitch redemption reconciliation state, last attempt, last successful sync, bounded result counts and authorization-required failures. The provider retains the last successful timestamp across failed attempts. Added registry regression coverage; tests not run.

## 2026-12-26 — Twitch redemption reconciliation fairness
- Background reconciliation now polls only unresolved `unfulfilled` redemptions and rotates bounded batches within each reward as well as across reward IDs. This prevents a single reward with more than 50 pending redemptions from starving the remainder of its history. Tests not run.

## 2026-12-26 — Twitch redemption reconciliation dashboard health
- Provider health snapshots now expose a closed, secret-safe reconciliation summary with state, last attempted synchronization timestamp, bounded counters, and an authorization-required indicator when broadcaster permissions are missing or revoked. Invalid diagnostic payloads are omitted. Added focused registry coverage; tests not run.


## 2026-12-26 — Durable blocked-output history support
- Fixed the history store's outcome allowlist to accept `output_blocked`, matching the dispatch service and dashboard. Previously the newly exposed outcome could be rejected by persistence validation, preventing the history record from being retained. Added a reopen-and-filter regression test for the durable outcome. Tests not run.

## 2026-12-26 — Commands & Redeems blocked-output history visibility
- Added `output_blocked` to the dashboard dispatch-history outcome filter and render it as a clear human-readable outcome. Creators can now find and distinguish events whose handler intentionally declined or could not deliver output, rather than seeing an opaque raw outcome token. Focused UI contract tests not run.
## 2026-12-26 — Native dispatch partial worker-start rollback fence
- Partial consumer startup failure now publishes the same admission fence as graceful shutdown before stopping already-started workers. This closes the rollback window where new events could be admitted while the partial worker set was exiting. The fence is released only after all started workers have stopped; a still-live worker keeps admission closed. Added a focused partial-start rollback regression; tests not run.

## 2026-12-26 — Native dispatch worker shutdown admission fence
- Serialized event admission against graceful worker shutdown. Once draining starts, new submissions are rejected with `workers_stopping`, preventing events from being accepted after the workers have observed an empty queue and exited. Admission reopens after a successful stop/restart cycle. Added a concurrency regression covering the drain window and restart. Tests not run.

## 2026-12-26 — Random context integer overflow handling\n- Hardened native command random-value validation so arbitrarily large Python integers are rejected by the configured bound before float-finiteness checks. This avoids overflow exceptions leaking from the adapter for oversized integer values. Added a regression case. Tests not run.\n\n## 2026-12-26 — Native command context RNG boundary\n- Command context construction now accepts only bounded named finite numeric random values, rejects malformed/oversized maps, and copies normalized values. This prevents accidental unbounded or non-JSON values entering queued command contexts. Added focused regressions. Tests not run.\n\n## 2026-12-26 — Native command counter validation\n- Command.Triggered counter fields now reject negative and out-of-range values at the event boundary. This keeps malformed provider counters out of templates, dispatch context and downstream execution. Added boundary regressions. Tests not run.\n\n## 2026-12-26 — Case-insensitive command profile resolution\n- Aligned discovery lookup with ProfileStore identity semantics: canonical provider profile IDs are case-insensitive. Profiles with valid case-only identity differences now resolve consistently rather than being silently missed. Added regression coverage. Tests not run.\n\n## 2026-12-26 — Streamer.bot command provider-ID validation\n- Discovery now rejects provider IDs outside the canonical ASCII profile-identity alphabet before constructing profile IDs, preventing malformed whitespace/Unicode/slash IDs from entering catalog matching and later failing profile validation. Added focused catalog regressions. Tests not run.\n\n## 2026-12-26 — First-message native chat filters
- Chat message triggers can now target Twitch's authoritative first-message flag. Missing or malformed event metadata cannot satisfy the filter; unfiltered chat actions remain unchanged. Added focused routing regression coverage. Tests not run.

## 2026-12-26 — Native Twitch Cheer-aware chat triggers
- Chat message actions now support inclusive minimum/maximum Cheer bit filters using the normalized EventSub `bits` value. Ordinary chat without bit metadata cannot match a bit-filtered trigger; invalid or reversed ranges are rejected. Added focused routing regression coverage. Tests not run.

## 2026-12-26 — Native Twitch reward editor response ownership\n- Reward create/update now capture the initiating broadcaster and reward identity. A response or error cannot overwrite a newer reward selection or an operator's new-reward draft; authoritative discovery still refreshes after a successful mutation. Added a focused UI contract regression; tests not run.\n\n## 2026-12-26 — Commands & Redeems migration operation ownership\n- Apply now snapshots and verifies the exact reviewed mapping/revision before confirmation, and apply/rollback lock migration controls during provider-independent profile mutations. Both refresh authoritative profile and migration inventory before reporting completion. Added a focused UI contract regression; tests not run.\n\n## 2026-12-26 — Commands & Redeems migration preview ownership
- Migration previews now belong to the exact destination mapping and profile revision that initiated them. Editing a destination, refreshing inventory, or starting a newer preview invalidates older in-flight results and disables import until a fresh preview succeeds.
- Added a focused UI contract regression test. Tests not run in this change.

## 2026-12-26 — Commands & Redeems mutation response ownership
- Profile save/delete now always reconcile the authoritative backend revision and list, while editor visibility, selection state and status feedback are updated only if the initiating profile remains selected. Stale mutation errors no longer overwrite the newly selected profile's status.
- Added a focused UI contract regression test. Tests not run in this change.

**2026-12-26 P1 Commands & Redeems preview selection ownership — implemented, untested:** a preview response or error could arrive after the operator selected another profile and overwrite that profile's preview panel. Preview requests now carry a generation tied to the current profile selection; selection changes invalidate older requests, and stale successes/errors are ignored. Added a focused UI contract regression and bumped the asset cache version. Tests not run.\n\n**2026-12-26 P1 Commands & Redeems stale history selection race — implemented, untested:** selecting a different profile could yield while its detail request was pending, allowing the previous profile's in-flight history response to repaint the shared history panel. Profile selection now invalidates outstanding history loads immediately and marks the panel as loading before any await. Added a focused UI contract regression. Tests not run.\n\n**2026-12-26 P1 Twitch command permission identity canonicalization — implemented, untested:** extended the ASCII-only Twitch ID boundary through the final chat-role authorization resolver. Broadcaster account and actor IDs now reject Unicode decimal lookalikes before badge roles can authorize a protected command. Added a focused runtime regression for valid ASCII IDs and Unicode broadcaster/actor rejection; tests not run.

**2026-12-26 P1 Twitch command permission identity canonicalization — implemented, untested:** extended the ASCII-only Twitch ID boundary through the final chat-role authorization resolver. Broadcaster account and actor IDs now reject Unicode decimal lookalikes before badge roles can authorize a protected command. Added a focused runtime regression for valid ASCII IDs and Unicode broadcaster/actor rejection; tests not run.

**2026-12-26 P1 Twitch command/redeem numeric identity canonicalization — implemented, untested:** native Twitch channel, actor, reward-definition and redeemer IDs now require ASCII decimal digits rather than Python's broader Unicode-aware `isdigit()` semantics. This prevents visually confusable Unicode numerals from entering canonical provider identities and cooldown/profile matching. Added focused command, reward and actor regressions; tests not run.

**2026-12-26 P1 Twitch command/redeem numeric identity canonicalization — implemented, untested:** native Twitch channel, actor, reward-definition and redeemer IDs now require ASCII decimal digits rather than Python's broader Unicode-aware `isdigit()` semantics. This prevents visually confusable Unicode numerals from entering canonical provider identities and cooldown/profile matching. Added focused command, reward and actor regressions; tests not run.

**2026-12-26 P1 queued unregister versus replacement registration — implemented, untested:** a registration-generation race was found in `unregister()`: it captured a lifecycle lock, waited, then looked up whichever adapter currently occupied the identity. If another unregister removed the original adapter and a replacement registered before the queued call acquired the old lock, the queued call could disconnect and remove the replacement under the wrong lifecycle lock. Unregister now captures adapter and lifecycle lock together and revalidates both object identities after acquiring the lock; stale queued requests return without touching a successor registration. Added a deterministic regression that pauses the queued unregister after lock acquisition, registers a replacement, then verifies the replacement survives. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 unregister queued behind registry-wide shutdown — implemented, untested:** lifecycle audit found that `unregister()` always invoked adapter disconnect after acquiring the per-account lock, even if a preceding `disconnect_all()` had already completed teardown while unregister waited. This caused duplicate provider shutdown calls and could turn an already-clean teardown into a failure. Unregister now skips the redundant hook only when registry health records a completed disconnect and the adapter independently confirms `is_connected is False`; initial registration and uncertain/asynchronous states still take the normal fail-closed path. Added a concurrency regression that queues unregister behind a blocked bulk shutdown and verifies the adapter is disconnected exactly once before removal. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 overlapping registry-wide shutdown requests — implemented, untested:** concurrency review found each `disconnect_all()` invocation published its shutdown fence only after acquiring the shutdown serializer, leaving queued shutdown requests invisible to reconnect admission. The first invocation could also clear `_shutdown_active` while a second invocation was already waiting, opening a reconnect window between passes. Shutdown callers now publish generation/fence intent before waiting and maintain a pending-request count; the fence remains active until every serialized shutdown request completes. Added a deterministic regression in which the first provider disconnect fails and a queued second shutdown retries successfully, while reconnect remains blocked across the handoff. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 bulk startup invalidation by registry shutdown — implemented, untested:** concurrency audit found `connect_all()` only snapshotted identities, then invoked ordinary `connect()` one account at a time. If shutdown began and completed after the bulk-start snapshot but before a later connect call, that call could observe the new, inactive shutdown generation and reconnect after shutdown. Bulk startup now captures the shutdown generation and provider identities atomically at entry, and each account operation must still match that original generation both before and after acquiring its lifecycle lock. An active shutdown rejects the bulk start immediately; a shutdown that begins and finishes mid-pass invalidates all not-yet-started accounts. Added a regression that pauses a bulk-start operation after its generation capture, completes registry shutdown, then confirms the delayed reconnect is rejected and the provider remains registered/stopped. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 registration during registry-wide shutdown — implemented, untested:** follow-up concurrency audit found `register()` could add an adapter after `disconnect_all()` had taken its registry snapshot. That adapter would not be part of the shutdown pass and could remain active when the registry-wide operation returned. Registration now checks the shutdown fence while holding the same registry lock used to publish shutdown intent and take the snapshot, rejecting additions throughout the shutdown window. Registrations made before shutdown publication are included in its snapshot; registrations after the fence is released are accepted normally. Added an integration regression that holds an existing adapter's disconnect, attempts a second registration during shutdown, verifies rejection, then verifies registration succeeds after shutdown. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 registry-wide shutdown/reconnect race — implemented, untested:** concurrency audit found per-account lifecycle locks alone did not express registry-wide shutdown intent. A `connect()` request could capture its intent before `disconnect_all()`, wait behind an occupied account lock, then acquire it after the shutdown pass and reconnect a provider that had just been stopped. ProviderRegistry now publishes a shutdown generation and active fence before the bulk-shutdown snapshot. Connect calls arriving during shutdown fail closed, and calls queued before shutdown compare their captured generation after acquiring the account lock and are rejected if shutdown superseded them. The fence is released after the best-effort shutdown pass, so a later explicit reconnect remains possible. Added a deterministic lock-held regression covering a connect queued before shutdown. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 cross-provider stale lifecycle callback retry coverage — implemented, untested:** audited the native Twitch EventSub and Streamer.bot adapters alongside ProviderRegistry. Both adapters capture the registry's operation-bound reporter inside the worker callback created during connect; a later disconnect retry installs a new reporter for the shutdown operation, while the existing worker callback correctly retains its original generation. Added integration regressions for both providers: force the first shutdown to fail, deliver old-worker progress/terminal callbacks during and after retry, and assert those stale reports cannot overwrite the failed state or the successful `REGISTERED` state. The successful retry's own reporter remains authoritative. No runtime changes were required by this audit. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot adapter/registry cleanup retry integration — implemented, untested:** audited the existing lifecycle flow: the adapter only reports `REGISTERED` after its transport Stop returns successfully; ProviderRegistry converts a failed disconnect into an authoritative `error`, retains the adapter/identity/lifecycle lock, rejects reconnect while teardown is incomplete, and installs a fresh operation-bound reporter for a shutdown retry. The missing coverage was an integration regression exercising those exact components together. Added a test where adapter transport cleanup fails on the first unregister attempt, the registry retains the same adapter and exposes the failure, and a successful second cleanup allows unregister to remove the registration. Source audit found no additional runtime defect in this path. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot close-failure retention and shutdown diagnostics — implemented, untested:** follow-up review found that the previous best-effort close helper contained `BaseException` but discarded it. If `close()` failed while the receive worker nevertheless exited, `stop()` could return successfully and leave no retained socket handle or actionable cleanup diagnostic. Streamer.bot connection now retains failed socket handles by identity, records bounded exception class names, retries retained handles during subsequent Stop calls, and raises a cleanup-specific error while failures remain even when the worker is no longer alive. Added bounded connection diagnostics and adapter-level normalization for worker liveness, close-failure count/types and shutdown detail. Added regressions for persistent close failure after worker exit, successful retry clearing the retained failure, and adapter diagnostic normalization. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot teardown close-interruption containment — implemented, untested:** lifecycle review found that explicit Stop and receive-worker finalization caught ordinary exceptions from WebSocket close only. A socket wrapper raising KeyboardInterrupt, SystemExit or another BaseException could bypass the bounded worker join and interrupt shutdown reporting before worker liveness was checked. Added one best-effort close boundary shared by both paths; it contains close failures while preserving the worker join and the existing rule that a still-live worker makes Stop fail. Added regression coverage for KeyboardInterrupt during explicit Stop, asserting the worker join still occurs and shutdown state is published. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub close-failure diagnostic normalization and registry consistency — implemented, untested:** the adapter's diagnostics-exception fallback omitted the newly required `socket_close_error_types` field, causing the Registry's closed-schema validator to discard the entire transport detail during diagnostic failure. The normalizer also accepted a positive failure count with an empty/invalid type summary, which could conceal retained cleanup failures. All adapter fallback shapes now include the field; normalization falls back to the sanitized legacy exception class (or a bounded `UnknownError` marker) when a positive count has no valid type list, and clears stale error fields when the count is zero. Registry validation now requires sorted unique sanitized types, a compatible legacy scalar, and internally consistent zero/nonzero count relationships before publishing the diagnostic snapshot. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub independent socket-close failure diagnostics — implemented, untested:** the close-failure registry already retained failures by socket identity, but the diagnostic endpoint exposed only the first exception class. With multiple sockets failing independently, that scalar concealed other failure classes and made recovery less actionable. Added a bounded, sorted `socket_close_error_types` list (maximum 16 sanitized class names) through the EventSub client, Twitch adapter and ProviderRegistry's closed diagnostic schema; retained the legacy scalar field for compatibility. Added a regression with independent `OSError` and `RuntimeError` failures, verifying both remain visible, one successful retry removes only its own failure, and the final retry clears diagnostics. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub late close-worker publication audit — reviewed, no additional runtime change required:** audited the interval between Stop's initial socket snapshot, the EventSub worker join, close-worker publication and the final shutdown decision. A new socket cannot be published after `_request_stop()` because `_publish_socket()` checks the stop flag under `_socket_lock`. Every already-published socket remains in `_sockets` until its close worker completes; `_closing_sockets` prevents duplicate close attempts; close-worker registration plus `Thread.start()` is atomic under the same lock; and worker completion removes pending registration and socket ownership together. Stop joins its main worker before draining the pending-worker set, then evaluates pending workers and retained sockets under `_socket_lock`. Thus a late worker publication cannot be missed while also appearing as a clean shutdown. Corrected stale comments/docstrings that still described the retired remove-before-close ownership model. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub shared close-worker shutdown deadline — implemented, untested:** `stop(timeout=...)` previously started/observed socket close workers but did not join workers already in flight from `_retire_socket()` or an earlier close attempt. Shutdown could return immediately while those workers continued, and it did not actively spend the remaining caller budget waiting for them. Stop now repeatedly snapshots all published close workers and joins them against one absolute monotonic deadline, including workers that were already closing before Stop; workers published by the main EventSub worker are picked up by the subsequent snapshot. The final result still requires zero live close workers and zero owned sockets, and timeout leaves ownership/diagnostics available for retry. Added a two-blocked-worker regression that verifies one shared wait budget, pending ownership on timeout, and successful retry after release. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub retirement/Stop ownership handoff — implemented, untested:** `_retire_socket()` previously removed a socket from the owned registry before publishing its close worker. A concurrent `stop()` could snapshot an empty registry during that gap, join the provider worker and report stopped before the retirement path started its close operation. Socket handles now remain registered until their close worker confirms success; an identity-based in-flight set prevents duplicate close attempts. Stop snapshots without clearing ownership, so it either starts the close or observes the already-published close worker, and only successful close removes the socket. Added a deterministic regression pausing retirement between ownership check and close-worker publication while Stop races; Stop must close the socket exactly once and cannot report completion while missing it. No tests/builds/compilation/browser/live-provider checks were run.

**Follow-up correction:** the Twitch provider adapter now preserves the new close-failure count, sanitized exception class and `socket_close_failed` state when normalizing websocket diagnostics; without this propagation the registry's closed-schema validator would correctly reject the extended fields. This is included in the implementation commit and remains untested.

**2026-12-26 P1 Twitch EventSub close-worker exception ownership and diagnostics — implemented, untested:** socket `close()` exceptions were swallowed and the close worker removed itself from pending accounting, leaving shutdown to report success even though the socket might remain open. Failed close attempts now restore the exact socket handle to the owned registry, retain only a bounded exception class for diagnostics, report `socket_close_failed`, and allow a later `stop()` retry. A successful retry clears the failure record; a new worker start is blocked while any prior socket still needs cleanup. Provider registry health validation now carries the bounded failure fields. Added a regression for first-close failure, retained ownership, sanitized diagnostics and successful second-close retry. No tests/builds/compilation/browser/live-provider checks were run.
**2026-12-26 P1 Twitch EventSub close-worker creation failure retention — implemented, untested:** if the OS/thread runtime rejected `Thread.start()` for a bounded socket-close worker, the socket had already been removed from the ownership registry. Shutdown could consequently report success while the socket remained unclosed, with no handle available for retry. Failed close-worker startup now restores the socket to the owned-socket registry; shutdown completion requires both zero live close workers and zero retained sockets, and diagnostics report retained sockets as pending cleanup after stop. Added a regression that injects thread-start failure, verifies the socket remains owned, and confirms a later shutdown retry closes it exactly once. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub close-worker start publication race — implemented, untested:** socket-close workers were added to the pending set under `_socket_lock`, but `Thread.start()` happened after releasing the lock. A concurrent `stop()` could observe the registered worker before it was alive, omit it from the pending-close check and report shutdown complete before the close operation even began. Pending registration and `Thread.start()` now occur in one socket-lock critical section; stop therefore sees either a started worker or its completed removal. Added a deterministic regression that pauses close-worker startup while shutdown races. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 re-entrant event-consumer Stop deferral — implemented, untested:** the event-execution fence introduced for shutdown was re-entrant, which avoided deadlock but allowed a handler running on the consumer thread to call Stop and continue executing after Stop committed. The fence is now non-reentrant; a Stop request originating on the event-consumer thread is recorded and committed by that consumer immediately after the current dispatch releases the fence. Other threads still wait for active dispatch to complete before shutdown publication. Added a regression proving an in-handler Stop request does not publish `stop_event` until the handler returns, then completes shutdown on the consumer thread. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 event-handler shutdown commit fence — implemented, untested:** runtime Stop previously published `stop_event` and advanced the session generation while the event consumer could already be inside `_handle_event`. The consumer now holds a dedicated execution lock across the complete compatibility/native dispatch, and Stop acquires that same lock before publishing shutdown or invalidating the session. An in-flight handler therefore completes before shutdown is committed; queued/stale handlers cannot begin afterward. Added a regression that blocks an active handler and verifies Stop does not publish its terminal signal until that handler exits. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot queued-event subscription transition — implemented, untested:** the runtime consumer now serializes Streamer.bot compatibility-event handling against the connection's subscription-update lock. A queued event either completes before a subscription update acquires the lock, or waits until the provider acknowledgement and local configuration commit finish, then rechecks its source/type against the committed subscription set. Events removed by an acknowledged update are dropped before routing/trigger execution and counted in bounded drop diagnostics. Native-provider event paths remain unchanged. Added regressions for rejecting an event absent from the committed set and for a queued event waiting behind an in-flight update before evaluating the new set. No tests/builds/compilation/browser/live-provider checks were run.



**2026-12-26 P1 Streamer.bot subscription-transition event admission — implemented, untested:** production event callbacks now carry the socket generation that received them and are admitted only when that exact generation remains active, connected and has an acknowledged subscription snapshot. Events received during Hello/authentication/Subscribe are discarded. A re-entrant event-admission lock serializes callback start/completion with stop, socket replacement, subscription-session invalidation and retirement, so a superseded generation cannot begin a new runtime callback after the transition wins. Added regressions for rejecting an event from a connected-but-unsynchronized session and accepting an event from the current acknowledged session. No tests/builds/compilation/browser/live-provider checks were run.
**2026-12-26 P1 Streamer.bot subscription update failure recovery — implemented, untested:** a failed or timed-out `Subscribe` acknowledgement leaves the provider's applied subscription set uncertain even though local configuration must remain the last acknowledged configuration. The transport now invalidates and closes the same session on any failed request, invalid acknowledgement, or lost-session publication race; it does not commit the proposed local set. Reconnect then reapplies the retained committed snapshot. A synchronization flag is cleared on all socket retirement and set only after successful handshake/update acknowledgement. Added regressions for ambiguous timeout and explicit provider rejection. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot reconnect subscription snapshot serialization — implemented, untested:** reconnect recovery previously read mutable `self.subscriptions` without coordinating with `update_subscriptions()`. A reconnect could therefore send an older subscription snapshot while a live update was awaiting acknowledgement, then publish the replacement session as ready with stale subscriptions. New `_subscribe_session()` serializes recovery under `_subscription_lock`, validates socket/generation ownership before and after the provider acknowledgement, snapshots a detached subscription payload, and publishes readiness only while the same session still owns the socket. Added regressions for a reconnect waiting behind an in-flight update and for stale reconnect workers being unable to mark a replacement session ready. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot handshake readiness and subscription publication fencing — implemented, untested:** carrying the installation-time generation into `_send()` inadvertently reused the application-request readiness requirement, which rejects a handshake before `connected` is published. `_send()` now separates generation/socket ownership from the optional connected-readiness requirement; handshakes validate their exact socket and generation while correctly sending during the pre-connected phase. Subscription updates now publish local subscription state only while holding `_send_lock` and confirming the acknowledged session still owns the active socket, is connected, and is not stopping. Added regressions for pre-ready handshake writes and a generation change before subscription publication. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot handshake socket/generation ownership — implemented, untested:** the initial Hello read used the mutable shared socket, and authentication/subscription handshakes could capture a replacement socket's current generation after an older worker had already been superseded. The Hello read now uses the socket installed by that worker. `_authenticate()` and `_handshake_request()` carry the installation-time socket identity and generation through both send and receive; `_send()` rejects a mismatched socket identity as well as a mismatched generation. The handshake response loop reads only from the captured socket and revalidates ownership after each receive, preventing an old handshake from sending through or consuming packets from a replacement connection. Added regressions prove a stale worker token cannot send through a replacement socket, a valid handshake sends/receives on its captured socket, and authentication propagates the worker token. Tests/builds/compilation/browser/live-provider checks were not run.

**2026-12-26 P1 Streamer.bot reconnect worker socket-retirement ownership — implemented, untested:** the worker's exception and `finally` paths cleared the shared `connected` flag before proving that the worker still owned the active socket generation. A stale worker could therefore mark a replacement session disconnected even when it could not detach that replacement socket. Retirement is now one send-lock-protected ownership operation checking both socket identity and generation; only the owning worker clears readiness, detaches the socket and advances the generation. The worker captures its socket at installation, and stale worker exceptions no longer clear shared readiness. Added regressions proving stale retirement preserves replacement socket/readiness and current-owner retirement clears/detaches atomically. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot generation-scoped pending cleanup — implemented, untested:** the receive worker's `finally` path previously cleared every pending waiter without checking which socket generation owned it. Cleanup now accepts an expected generation, uses the established send-lock → request-lock order, and removes/completes only matching waiters. The worker captures its generation immediately after socket installation and retires that socket only if it still owns the active generation. This prevents a retiring worker's cleanup from deleting newer-session requests and avoids retiring a replacement socket. Added regressions for preserving newer-generation waiters and retaining unscoped terminal cleanup behavior. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot request timeout/response boundary — implemented, untested:** `Event.wait()` could return false just before response dispatch marked the waiter complete, causing the caller to raise `TimeoutError` despite an already-admitted response. Timeout resolution now takes `_request_lock`, the same lock used for correlation: a response that completed first is consumed; otherwise timeout marks the waiter terminal before releasing the lock, so a late response cannot revive it. Added deterministic regressions for both orderings. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot pending-request admission/teardown atomicity — implemented, untested:** `request()` previously checked connected state and captured socket generation before registering its waiter. A concurrent disconnect/reconnect could retire the old session and finish pending-request cleanup in the gap, after which the request could register a waiter too late for that cleanup. Admission now takes the socket/send lock, validates stop/readiness/socket and any caller-supplied generation, then registers under the pending-request lock. This matches the established send-lock → request-lock ordering used by response dispatch; teardown cannot pass socket retirement while a waiter is being admitted. Added regressions for shutdown-before-admission and send-failure waiter cleanup. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot pending-request generation ownership — implemented, untested:** inbound response dispatch previously validated the active socket generation, released the socket lock, and only then acquired the pending-request lock. Shutdown or socket retirement could win between those steps, yet the already-admitted packet could still complete a waiter. Response admission now holds the socket ownership lock through correlation, and each waiter records the generation that created it; a response can complete only a waiter from that same generation. Event callbacks remain outside the socket lock to preserve reentrant shutdown safety. Added regressions for mismatched-generation waiter rejection and same-generation completion. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot inbound socket-generation fence — implemented, untested:** the receive loop and handshake path could process a packet after the socket session had been replaced or shutdown had begun. Main-loop dispatch now carries the generation of the socket that produced the packet; packet admission revalidates that generation and active socket before completing a correlated request or delivering an event. Handshake responses likewise verify that the socket and generation remain unchanged after each receive. Added regressions for stale events, stale correlated responses and handshake generation changes. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot handshake shutdown admission race — implemented, untested:** follow-up review of reconnect/handshake paths found `_handshake_request()` checked `stop_event` before sending, but the check and `_send()` were not atomic with `stop()`. A stop could publish shutdown between those operations, allowing an Authenticate/Subscribe handshake frame to be written after shutdown began. `_send()` now checks the stop flag under `_send_lock` for every send, including pre-connected handshake writes; generation-bound application requests retain their additional generation/readiness checks. Added a regression proving handshake writes are rejected after shutdown publication. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot outbound shutdown admission race — implemented, untested:** `request()` could observe `connected`, then race with `stop()`: shutdown set the stop flag without serializing it against `_send_lock`, so a request could pass its generation check and write after shutdown had begun. `stop()` now acquires the send lock before publishing the stop flag/clearing readiness, and generation-bound request sends recheck both stop state and connected readiness while holding that same lock. Thus an already-running write completes before shutdown is published, while later writes fail closed. Added a regression proving a stopping connection does not call the socket send method. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot stop callback scope defect — fixed, untested:** `StreamerBotConnection.stop()` passed an undefined local `on_status` name into `_status()`. This raised `NameError` before the configured status observer could be notified, preventing normal stop completion and potentially leaving provider registry shutdown in its error/retained-ownership path. Stop now uses the connection's configured observer through `_status("Disconnected")`; added a regression asserting the observer receives exactly one disconnected status. No tests/builds/runtime checks were run.

**2026-12-26 P1 provider unregister ownership fence — implemented, untested:** `ProviderRegistry.unregister(disconnect=False)` previously removed an adapter without proving that its transport was stopped, potentially orphaning a live worker and losing the only cleanup handle. The no-disconnect path now requires both registry lifecycle state `registered` and an exact `is_connected is False` confirmation, then revalidates ownership/state before removal. Live, unknown, malformed or failing status retains registration. Added regression coverage for confirmed-stopped removal and live/uncertain retention. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 compatibility-provider event ownership fence — implemented, untested:** the Streamer.bot adapter normalized each event with its registered instance account ID, but the runtime callback discarded that identity while converting to the legacy event envelope. The callback now delegates to a shared compatibility intake boundary that verifies exact provider/platform/account scope, rejects unexpected channel identity, confirms the same adapter is still the runtime-owned instance and that its connection generation is current, then admits the event atomically with provider replacement. Added regression coverage for wrong provider/platform, missing/cross-instance account, replaced adapter and valid current-instance delivery. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 shared native event intake account fence — implemented, untested:** `queue_normalized_provider_event()` previously relied solely on the Twitch adapter callback fence. The runtime intake method is independently callable and could admit a correctly typed normalized event whose account/channel did not belong to the currently active native adapter. When a native adapter is active, intake now requires provider, platform, account ID and channel ID to match its immutable registered identity; missing or cross-account dimensions are rejected and counted before queue admission. Added regressions for missing/mismatched account/channel and valid active-account delivery. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 provider-account-scoped event deduplication — implemented, untested:** native provider delivery IDs were deduplicated using only source, event type and delivery ID. Delivery IDs are account-scoped, so two authenticated provider accounts could suppress one another if IDs collided. Stable native event keys now include `meta.account_id` only when `meta.provider` matches the event source; channel/resource IDs are never used as account substitutes. Added same-account stability, cross-account isolation and no-account-inference regressions. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 event-intake emergency-stop admission fencing — implemented, untested:** a producer waiting on the bounded event queue could capture the current session generation, sleep while the queue was full, then wake after emergency stop had advanced the session and drained both queues. Because the wait loop revalidated only transport connection generation, that old producer could append stale work after the drain. Event admission now binds the session generation before waiting and revalidates it after every wake; an emergency-stop generation change rejects the waiting producer. Added a deterministic regression using a signalled condition wait. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 completed-operation lifecycle callback fencing — implemented, untested:** the registry rejected contradictory terminal callbacks only while a lifecycle operation was still transitional or failed. Once `connect()` returned with `CONNECTED` or `disconnect()` returned with `REGISTERED`, a delayed callback from the same operation generation could reverse that completed state (`REGISTERED` after connect or `CONNECTED` after disconnect). The operation intent is now enforced for the entire reporter generation: connect-generation callbacks cannot publish REGISTERED, and disconnect/unregister-generation callbacks cannot publish CONNECTED, regardless of the current lifecycle state. A subsequent operation advances the generation and supplies its own reporter. Added a regression covering both completed connect and completed disconnect reversals. No tests/builds/compilation/browser/live-provider checks were run.\n\n**2026-12-26 P1 failed provider lifecycle callback quarantine — implemented, untested:** a provider adapter can partially start an asynchronous worker and then raise from `connect()` or `disconnect()`. The registry correctly published `error`, but a delayed non-terminal callback (`CONNECTING` or `RECONNECTING`) from that same operation generation could still overwrite the failure and make health appear active/healthy. Lifecycle callback admission now rejects every non-ERROR state while the current generation is in `error`; a new lifecycle attempt advances the generation and may publish its own state normally. Added regression coverage for delayed CONNECTING/RECONNECTING callbacks after failed connect and recovery through a fresh successful generation. No tests/builds/compilation/browser/live-provider checks were run.\n\n**2026-12-26 P1 provider lifecycle callback ordering after failure — implemented, untested:** the registry already tracked callback revisions during successful lifecycle operations, but failure paths did not advance that revision and a late callback could still contradict the current operation intent. A delayed `CONNECTED` report could erase a failed disconnect, while a delayed `REGISTERED` report could erase a failed connect. Lifecycle failure paths now advance the authoritative state revision. Callback admission rejects those contradictory terminal states while the corresponding connect/disconnect/unregister intent remains authoritative; valid completion callbacks remain accepted, allowing a later successful retry to clear the error. Added regressions for both failed-connect and failed-disconnect stale callbacks, including retained ownership after failed disconnect. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 provider health snapshot ownership/race audit — implemented, untested:** `ProviderRegistry.health_snapshot()` previously captured lifecycle health and adapter references together, then called provider-owned diagnostics outside the registry lock. A concurrent disconnect/unregister could make the returned row stale: it could publish diagnostics from an adapter that no longer owned the account, or combine a pre-transition lifecycle state with post-transition transport state. Snapshot collection now calls optional diagnostics outside the lock, revalidates the exact adapter and registration identity, discards rows whose registration was removed/replaced during collection, and only then reads the latest lifecycle health. Retained rows explicitly report `ownership_retained`; dashboard native-provider diagnostics preserve that boolean so operators can distinguish a failed unregister that still owns the provider from a removed adapter. Adapter diagnostic accessor failures remain contained and arbitrary diagnostic fields remain excluded. Added regressions for concurrent unregister during a blocked diagnostics read, retained ownership after failed disconnect, and dashboard visibility. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub diagnostics surfaced through native provider health — implemented, untested:** the WebSocket client diagnostic snapshot was not previously reachable from the shared dashboard health response. The native Twitch adapter now exposes a closed, bounded EventSub diagnostics shape; `ProviderRegistry.health_snapshot()` optionally collects adapter diagnostics outside its registry lock and accepts only the fixed EventSub field allowlist and validated counters/states. The existing headless runtime snapshot already publishes registry health, so no additional runtime plumbing is needed. The dashboard diagnostics aggregator now forwards the validated transport state under each native provider without account IDs, raw exception text or arbitrary adapter fields. Added adapter, registry and dashboard regression coverage, including rejection of out-of-range counters and private fields. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub shutdown diagnostics — implemented, untested:** operators previously received only a generic `stopping` lifecycle state plus a detail string when shutdown exceeded its budget, which did not reliably distinguish a blocked socket close from an EventSub worker that had not exited. The WebSocket client now exposes a bounded `diagnostics()` snapshot with lifecycle state, worker liveness, registered socket count, pending close-worker count and a closed `shutdown_detail` classification (`socket_close_pending`, `worker_stopping`, `stopped` or `none`). The snapshot contains no socket objects, account identifiers, URLs or exception text. Added a regression proving blocked close and completed shutdown produce distinct diagnostics. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub bounded socket close during shutdown — implemented, untested:** the previous single-owner retirement fix still called external `sock.close()` synchronously. A socket wrapper whose close operation blocks could therefore hold `stop()` before the worker join timeout was even applied; a worker-owned retirement could likewise stall its worker before the shutdown registry was consulted. Socket close now runs in tracked daemon close workers, with each lifecycle caller waiting only within its remaining bounded shutdown budget. Shutdown reports `stopping` and returns `False` while either the EventSub worker or any close worker remains alive; restart is rejected while a prior close worker is still running. Added a blocking-close regression that checks bounded return, visible stopping state, restart refusal and recovery after the close completes. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub socket retirement ownership — implemented, untested:** a shutdown race remained during nested reconnect handoff: `stop()` snapshotted and closed both registered sockets, while the worker's nested and outer `finally` blocks independently closed and removed those same sockets. A concurrent stop could therefore issue duplicate close calls against a candidate or replacement socket. Socket retirement now uses one identity-based ownership claim under `_socket_lock`: worker cleanup removes/claims one socket before closing it, while `stop()` atomically claims and clears the complete registry before closing its snapshot. The losing path observes that ownership has already transferred and does not close again. Added regressions for both stop-first and worker-first ownership. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub nested reconnect during replacement welcome — implemented, untested:** a replacement WebSocket may itself send `session_reconnect` before `session_welcome`. `_welcome()` previously classified every non-welcome frame as a generic protocol error, causing the handoff handler to discard the newest reconnect URL and fall back to a fresh session. It now routes that specific frame through the existing reconnect-signal validator, preserving the exact URL for the nested handoff path. Added regression coverage for a reconnect signal received before welcome. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub retiring-socket fatal-error isolation — implemented, untested:** during reconnect welcome, the replacement worker opportunistically drains frames from the retiring socket. That best-effort read/dispatch boundary caught only `Exception`; a socket wrapper or old-session callback raising `SystemExit`/`KeyboardInterrupt` could escape and make the outer worker discard a replacement that was otherwise completing its welcome. The retiring-socket boundary now contains `BaseException` just like other retired-resource cleanup, while leaving replacement-socket failures fatal to that handoff. Added a regression proving a fatal old-socket read does not abort replacement welcome. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub callback/external-stop lock inversion — implemented, untested:** follow-up concurrency review found that changing notification admission to an `RLock` fixed same-thread reentrancy but left a cross-thread lock inversion: external `stop()` acquired the lifecycle lock before waiting for notification admission, while an in-flight callback could call `stop()` and wait for that lifecycle lock. Shutdown now establishes the consistent notification-then-lifecycle lock order, releases notification admission before joining, and retains lifecycle serialization through worker termination so a new start cannot be clobbered by an older stop. Added concurrent callback/external-stop regression coverage. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Twitch EventSub reentrant callback shutdown — implemented, untested:** `_handle_frame()` invokes the runtime event callback while holding the notification-admission lock, while `stop()` acquires that lock before publishing shutdown. A callback that synchronously stops its own provider/runtime therefore deadlocked the EventSub worker. Changed the admission lock to an `RLock`, preserving exclusion against external shutdown while allowing same-worker reentrant stop; the worker reports shutdown unconfirmed from inside its own callback and completes its terminal transition after the callback returns. Added regression coverage. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P0 comma-character-class regression fixture correction — implemented, untested:** source review caught double-escaped newline sequences in the newly added `[a,b]elper.py` shell-glob regression fixture. Corrected the Python literals to write actual Dockerfile/Python line breaks. Test fixture correction `8a4ff4a3c94fc793960ee6bfc9297bb945d0730d`. No tests were run.\n\n**2026-12-26 P0 Docker import inventory comma character-class glob correction — implemented, untested:** follow-up source review found the unquoted-JSON heuristic treated any comma before a closing bracket as an attempted JSON array. That misclassified valid shell-form character-class globs such as `[a,b]elper.py`, even though the closing bracket is followed immediately by the filename suffix. The heuristic now requires the comma-containing bracket expression to end at an operand boundary (whitespace or end-of-arguments), preserving fail-closed handling for malformed unquoted arrays such as `[webapp.py, helper.py, /app/]`. Added a regression for the comma-containing shell glob. Validator `94e1d74af74563dee5bca6914375b6b8e2cf6d2e`; regression `af3dc3e0d52176467cb52e787408c396dcf132b4`. Source review only; tests, compilation and Docker build remain deferred.\n\n**2026-12-26 P0 Docker import inventory unquoted JSON-form operands — implemented, untested:** source review found that an attempted malformed JSON-form `COPY`/`ADD` operand list with unquoted comma-separated entries (for example `[webapp.py, helper.py, /app/]`) did not match the existing JSON-intent heuristic. It could therefore fall back to shell tokenization and incorrectly credit a local helper source. The heuristic now treats a comma before the first closing bracket as an attempted JSON array and fails closed, while preserving ordinary bracket-glob forms such as `[h]elper.py`. Added a regression for the malformed unquoted array; its fixture newline escaping was reviewed and corrected. Validator `950d97505abd2f0ade491bcf8a68412c9e4fa098`; regression `66ada09c2e95fc86ca1e023f0e168f8c47ec2f75`; fixture correction `c4b9cd20a696dd5455fd56c72a3ac4c7aea266d2`. No tests, compilation or Docker build were run. This remains a static parser approximation; clean-image acceptance is still required.

**2026-12-26 P0 Docker import inventory malformed JSON-form COPY/ADD — implemented, untested:** source review found that malformed JSON-array instructions could fall back to shell tokenization and potentially be counted as valid local copy sources. The inventory now distinguishes likely JSON-form arrays from bracket-glob shell sources, rejects malformed JSON arrays and invalid operand-array structures with explicit inventory errors, and preserves bracket-glob handling. Added regressions for trailing text after a JSON array and a non-string source operand. Validator `f5007a7606c59be5beafab8682b243263a3c1e5e`; tests `739ab4ea3040ee637f8c2ca400abbfa8999c8688`; regex correction `1910e2c4d3082fda4b3ba89ed523bdedb8c1b88a`. No tests or builds were run. The parser remains a bounded static approximation of Dockerfile grammar; final-stage semantics, build context and `.dockerignore` still require image acceptance.

**2026-12-26 P0 Docker import inventory Dockerfile-read/parse failures — implemented, untested:** follow-up review found the fail-closed handling covered Python startup/import files but not the Dockerfile itself: an unreadable Dockerfile or malformed shell quoting in a `COPY`/`ADD` instruction could still escape as an uncaught error or be silently skipped. Dockerfile read failures and malformed shell-form `COPY`/`ADD` tokenization now raise `DockerImportInventoryError`, which the CLI reports as a nonzero inventory error. Added regressions for an unreadable Dockerfile and an unterminated quoted `COPY` instruction. Validator `6e05237713f934a0b707c036dc8fe143c4155208`; tests `3fa8d668cd78bd1dd92de07fc3c38de359946e5b`; fixture newline correction `bb4fe6f7796e03f5978f7f9366f3f0cccaf21996`. No tests or builds were run. JSON-form malformed-instruction ambiguity and Docker's full grammar/context semantics remain outside this static parser's guarantees.

**2026-12-26 P0 Docker ADD source inventory — implemented, untested:** the Docker startup import checker previously counted only `COPY` instructions, even though Docker `ADD` can also bring local build-context files into the image. It now inventories local `ADD` sources as well, while excluding URL and Git-style remote sources from local-context coverage. Added regressions for a local `ADD` supplying a startup helper and a remote URL that must not satisfy a same-named local dependency. This remains a source-level approximation: archive extraction, remote content and final-stage/image semantics are not proven. Validator `aaeaaf32eb52e4d5ddc203e4fc16bc6b4e6c01e2`; regression `1589fd00979b83870de712d7f34ca625d9c46a5c`. Tests/builds were not run.

**2026-12-26 P0 Docker COPY option-prefix classification and continued-fixture repair — implemented, untested:** a parser audit found the static inventory searched the entire shell-form operand list for `--from`, so a legitimate source operand named `--from` after the first source could incorrectly cause the whole COPY instruction to be excluded as cross-stage. Cross-stage detection now applies only to the leading option prefix (including the separated `--from builder` form); JSON-form stage flags are checked only in their prefix. Added a regression where `--from` is a later source operand and a helper module is copied by the same instruction. The same review confirmed the older continued-COPY regression fixture had accidentally embedded literal backslash-n text; repaired it to emit an actual Dockerfile continuation and newline. Validator `c3a53b056a4917468bfa081e8e39f5095cc50f43`; fixture/regression updates `a2a9e0424181cbc59629d9156d5ebc2bd46e5f2b` and `50037d75fd01aca1c844d34e6ccbc9761d6906b1`. No tests or builds were run. This remains a static parser and does not prove Docker's full option/glob/context semantics or final image contents.

**2026-12-26 P0 Docker COPY bracket-glob parsing — implemented, untested:** source review found the Docker import inventory treated any '[' anywhere in a COPY argument as the start of JSON-array syntax. A valid shell-form glob such as `[h]elper.py` was therefore discarded when JSON parsing failed, potentially producing a false missing-module result. The parser now falls back to shell-form tokenization when the candidate JSON suffix is not valid JSON, while still rejecting successfully parsed but structurally invalid JSON operands. Added a bracket-glob regression and corrected its fixture to write actual Dockerfile/Python newlines. Validator `dfbda10be595d9b03faa01f8493880dfb511dc6a`; regression `6fbe3115779ae14587e67ad1cd3e688d487eebd1`; fixture correction `dcbd306a48a749fd28963944ab60391db598334f`. Tests were not run. This remains a static glob approximation and does not prove Docker context expansion or final image contents.

**2026-12-26 P0 Docker import inventory flagged JSON-form COPY — implemented, untested:** a follow-up parser review found that valid JSON-array `COPY` instructions with leading flags (for example `--chown`) were not recognized: the parser expected `[` at the start of the argument string. It now separates leading instruction flags, excludes cross-stage `--from` sources, and parses the JSON source array. Added a regression for a flagged JSON-array copy containing the startup module and transitive helper; corrected the fixture to emit actual newlines. Validator `0007029315d2c64ce975c47fd2c62368db9e563b`; regression `ea2f9f5db7d98c1dafc24187e0ef62ae41dbea61`; fixture correction `c45c5ff6c1d1b3749ae799b72158ad6dc7abbe7d`. Tests were not run. This remains static Dockerfile parsing and does not establish final-stage contents, `.dockerignore` behavior or clean-container startup.

**2026-12-26 P0 Docker import inventory JSON-form COPY coverage — implemented, untested:** source review found the static Docker import checker parsed shell-form `COPY` instructions only, so valid JSON-array instructions could silently contribute no local source coverage. The parser now handles JSON-form source arrays while retaining the existing cross-stage exclusion for shell-form `COPY`; a regression covers a JSON-form copy of both startup module and transitive helper. Validator `cc2a44db926e273797e7125ca5a413cc00fa7720`; regression `ece5524f47ba38e84ec392ceabbdc30eb5355f93`; fixture newline correction `76ae1783786406735ce6f8f63de7e3f846f30564`. Tests were not run. This remains static source parsing and does not prove Docker ignore behavior, final-stage contents or clean image startup.

**2026-12-26 P0 Docker import inventory cross-stage regression fixture correction — implemented, untested:** source review of the newly added `COPY --from` regression found its Python string literals contained double-escaped newline sequences, causing the temporary Dockerfile fixture to contain literal `\\n` text instead of separate Dockerfile instructions. Corrected the fixture strings to write real line breaks for both `--from=builder` and `--from builder` cases. Test commit `ba719c94c461b78c0dd2155e71eac8a2e90fa2b6`. This is a fixture-only correction; no tests were run.

**2026-12-26 P0 Docker import inventory cross-stage COPY correction — implemented, untested:** reviewing Docker source classification found that `COPY --from=...` operands were being treated as local build-context sources. A same-named local file could therefore incorrectly satisfy the startup import check even though the image obtains that file from another stage. The inventory now excludes cross-stage `COPY` instructions from local context coverage and has regressions for both `--from=builder` and separated `--from builder` spellings. Validator `6238f910bae3f0398bcbe7f50fce004b843fb7b3`; regression `08c224d51fe6255a0187de16be0e6ffc8b96cc2f`. This guard still does not resolve source paths inside external stages or prove the final stage contains those modules; it only avoids false local-context credit. No tests, compilation or Docker build were run.

**2026-12-26 P0 Docker import inventory relative-package closure — implemented, untested:** a second audit of the static startup import checker found it did not follow Python package-relative imports (including `from . import sibling`), leaving transitive package modules outside its closure. The checker now resolves relative imports from package `__init__.py` and module files and traverses the resulting local files against Docker `COPY` sources. Added regressions for a missing relative sibling and a complete package-directory copy. During this addition, review also found the earlier package fixtures had double-escaped newline literals; corrected those fixtures so the generated Dockerfile and Python source contain actual line breaks, including the backslash-continued `COPY` case. Validator commit `fcd74deb6b90042e304926b8a911596b4b4b835f`; regression commit `0a0791593594094f3ffdb46f4f25e8d170483aa7`; fixture correction `d5d59a38cff485fa56c251e0c9a00bb55c113a93`. This remains static AST coverage: dynamic imports, namespace-package edge cases, Docker ignore/context semantics and actual image startup remain unproven. No tests, compilation or Docker build were run.

**2026-12-26 P0 Docker import inventory package-coverage follow-up — implemented, untested:** review of the newly added static Docker import guard found it only resolved root-level `module.py` files and reduced Docker `COPY` sources to basenames. That could miss a startup dependency supplied as a local package directory (including `from package.submodule import ...`) and could misread directory-based or whole-context `COPY` instructions. The validator now resolves local package `__init__.py` and submodule paths through the static import graph, retains normalized relative `COPY` source paths, and recognizes a copied package directory or whole build context. Added regressions for an omitted local package, a copied package directory, and `COPY .`. Validator update `b7a2a78e6741d927bd1664bd902a40f8d0b4df50`; regression update `2a2d2b4593346e103aabcf3d312d2e7235e6b1d1`. The guard remains intentionally static: dynamic imports, Docker ignore rules, external build contexts, installed package availability and actual image startup are not proven. No tests, compilation or Docker build were run.

**2026-12-26 P0 Docker startup import-closure guard — implemented, untested:** the earlier Docker review compared only direct imports in `webapp.py` and `headless_runtime.py` with the production image's explicit `COPY` list. Added `tools/validate_docker_python_modules.py` to walk the statically discoverable root-level local Python import closure from both startup modules and report any dependency omitted from Docker `COPY` sources. Added unit fixtures for a transitive missing module and a complete multi-line `COPY` instruction, then integrated the validator into `run-tests.sh` static checks so an omission makes the run fail rather than allowing a false PASS. This is a static AST inventory only: dynamic imports, package/runtime behavior, clean image build and startup still require acceptance. Tool `de7f6a749f09a0b1c757af6c26d92ef2b9ee42c3`; regression `ff3a2f6dd8e09ddec75502e75904155c7efd7a11`; runner integration `9c3a746e14f0f9bba45f7e62d0ef82fb48908a7f`. No tests, compilation, Docker build or startup checks were run.

**2026-12-26 P1 OBS connect/stop race cleanup — implemented, untested:** a transport audit found that when shutdown was requested after `_connect()` returned but before the worker published socket ownership, the worker used a direct `connection.close()` call inside its stop branch. A close wrapper raising `BaseException` could bypass the final stopped-state publication. The branch now uses the shared best-effort `_close_quietly()` boundary, and a regression simulates a stop requested during connection acquisition with `close()` raising `KeyboardInterrupt`. Runtime `701273a7c368cfaf737e87a240cecb41bf79d167`; regression `178a35765854c01c302f714e3580ed100ae77fe4`. No tests/builds/compilation/browser/live OBS checks were run.


**2026-12-26 P1 OBS shutdown-timeout finiteness — implemented, untested:** a transport lifecycle audit found `OBSWebSocketEventClient.stop()` accepted NaN and infinities because the range comparison does not reject NaN. Those values could reach `Thread.join()` after shutdown had begun and raise an unrelated runtime error. Shutdown timeout validation now rejects non-finite floats before mutating stop state, with regression coverage for NaN and both infinities. Runtime `26f0ad486bfa00253a425ef122bdf12476509f8e`; regression `ea18c750f29b2415df11deed885b630e7af27623`. No tests/builds/compilation/browser/live OBS checks were run.

**2026-12-26 P1 OBS callback isolation against process-control exceptions — implemented, untested:** the owned OBS transport callback boundary caught ordinary exceptions only. A callback raising SystemExit or another BaseException could escape and terminate the transport thread, bypassing normal reconnect/state handling. The callback boundary now contains BaseException so application callbacks cannot terminate the owned transport worker. Added a SystemExit regression. Source de74280079b832e0c30c64354062c6b2af53f95b; regression b0ede996b008c3a777d6db9938833617292bd659. No tests/builds/compilation/browser checks were run.

**2026-12-26 P1 OBS partial connection setup cleanup — implemented, untested:** a fresh transport lifecycle audit found `_connect()` created the WebSocket and then called `settimeout()` before returning it. If timeout setup raised, `_run()` still held `connection=None`, so its `finally` block could not close the newly created socket. `_connect()` now best-effort closes that socket while preserving the original setup exception. Added regression coverage asserting close on `settimeout()` failure. Source 6e189a12aab7f76701aa89af74ce351fa858307f; regression 75568b75ab75cf26175adfebbbceaa555f08a576. No tests/builds/compilation/browser checks were run.

**2026-12-26 P1 OBS timeout configuration validation — implemented, untested:** OBS client connection/read timeout and reconnect backoff values now reject NaN and infinities as well as booleans, non-numeric values and out-of-range values. Previously NaN passed the chained range comparisons and could reach the websocket client or backoff wait. Added regression coverage across all four settings and all non-finite float forms. Source `9f0c24c780b6c899d1c5bc18a41517eca96a4e94`; regression `1dae9eeb905fe71cb736a38d38469c4d41031cc3`. No tests/builds/compilation/browser checks were run.

**2026-12-26 P1 generic runtime chat provider ownership revalidation — implemented, untested:** a provider-boundary audit found that ordinary chat replies and the shared event/proactive output path re-read final chat authorization after adapter capability discovery, but did not revalidate that the captured adapter still owned the active provider slot. The final settings callback could replace the adapter, leaving a stale sender callable. Both paths now recheck active adapter identity after final authorization and immediately before transport; a changed provider suppresses delivery and records a retryable diagnostic. Added regression coverage for replacement during the shared runtime-message final interlock. Source: `c5ffed3aa47ec525f8d85802743664613f2177b8`; regression: `6eec088b788016af55451379ba07798f232d12ea`. No tests/builds/compilation/browser checks were run.



**2026-12-26 P1 broadcaster lookup adapter revalidation — implemented, untested:** subscriber-count, follower-count and latest-follower lookups now revalidate that the selected native Twitch adapter is still the active provider immediately before invoking its broadcaster-authorized query. This aligns these direct lookup paths with follow-age's stale-provider protection and fails closed if provider ownership has changed. This does not claim atomicity against a concurrent adapter swap after the identity check. Source commit: `6e8af6b891b3ffdc334a3169785225cd673b72ae`. No tests/builds/compilation/browser checks were run.
**2026-12-26 P1 ban/unban final provider-ownership ordering correction — implemented, untested:** a fresh source audit found the ban/unban path still checked adapter identity before the final authorization helper. That helper calls the settings provider, so a provider replacement during that callback could invalidate the earlier ownership check. Reordered the checks so final authorization/emergency-stop validation completes first and adapter identity is rechecked immediately before ban/unban transport. The existing regression already exercises chat, timeout, ban and unban replacement during the final settings callback; it remains unexecuted. Source: `42bc864efbd12913c6865419734dfee3501601b6`. No tests/builds/compilation/browser checks were run.

**2026-12-26 P1 broadcaster-bound Twitch follow-age lookup revalidation — implemented, untested:** `get_twitch_follow_age()` selected the authenticated native Twitch adapter, then called profile resolution (which crosses settings/client integration boundaries), then used the originally selected adapter without checking whether provider ownership changed. It now revalidates the active adapter immediately before the broadcaster follow-info request and fails with a retryable connection-level error if ownership changed. Added a regression that swaps the active adapter during profile resolution and asserts neither adapter receives the follow-info request. This is a read/query boundary, not a provider mutation; no cooldown or permission semantics were changed. Source: `c75c98088785bc6f74ceb5653c0f339798b9be51`; regression: `6f4f6741f47bd6a7a11d37e78c7b8c62095a4aa0`. No tests/builds/compilation/browser checks were run.

**2026-12-26 P1 final provider-ownership revalidation regression completion — implemented, untested:** extended the settings-callback provider-replacement regression to cover unban as well as chat, timeout and ban. The test verifies that replacing the active adapter during the final settings read blocks the old adapter's transport and returns the retryable provider-changed outcome for all four operations. Production moderation uses the shared ban/unban method; this closes the explicit unban coverage gap without changing runtime behavior. Test commit: `9cea12dce1d59d65dfc2104bc98cd5e612c39ed2`. No tests/builds/compilation/browser checks were run.

2026-12-26 P1 offline-safe action-tree validation — implemented, untested: the stream-offline admission filter now fails closed when action options are not a mapping, a sub-action entry is not a mapping, or an `enabled` flag is not an exact boolean. Previously malformed entries could be skipped as though disabled, and malformed options could raise while filtering the event. Explicitly disabled valid steps remain ignored; every enabled step and its supported nested branches must still pass the allowlist. Added unexecuted regressions for malformed options, entries and enabled flags. Source commit: `082d566f051b50963bc1e5e4f750d87985e21052`; regression commit: `a5d1cde33e14affceb45259194e0897ea6940a7b`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 generated backup manifest size bound — implemented, untested: backup creation now checks the encoded manifest against `_MAX_MANIFEST_BYTES` before adding it to the tar archive. Previously, a valid inventory near the file/path limits could produce a manifest larger than the restore validator's 16 MiB inspection cap, publishing an archive that could not pass the application's own restore validation. Oversized manifests now abort before archive publication. Code commit: `91456f9d04ea78b5fbae05e0a8e6d9de73836918`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source/restore path-contract alignment — implemented, untested: `_source_files()` now applies the same bounded canonical relative-path validator used by archive validation to every regular file selected for backup. If the live application-data tree contains a path that restore would reject (invalid UTF-8, excessive depth/length, oversized component, non-canonical spelling or unsafe relative syntax), backup creation fails before publishing an archive rather than creating a backup that cannot be restored by this application. Code commit: `b32c787541b2d31d0e205a586806ca62896f4419`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 scheduled-backup exact read-length enforcement — implemented, untested: after the bounded descriptor-relative read, `_read_schedule()` now requires the number of bytes returned to equal the pinned file's original `st_size`, in addition to the existing post-read descriptor/name metadata checks. This explicitly rejects short reads rather than relying solely on metadata-change detection. Code commit: `f91f99a6206d599b95e04b2f1de635fc61f4ade7`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 scheduled-backup schedule read pinning — implemented, untested: `_read_schedule()` now opens the application-data directory once with no-follow directory flags and reads `backup-schedule.json` relative to that pinned descriptor. It verifies the configured parent still identifies the pinned directory, binds the opened file to a no-follow name stat, rejects non-regular or multiply-linked files, enforces the 64 KiB bound while reading, and checks descriptor/name identity and metadata again after the read. Missing schedule files still produce defaults. Both schedule reads and writes now fail closed when descriptor-relative filesystem support is unavailable. Metadata checks detect observed mutation but do not provide an immutable snapshot. Code commit: `3976c70a5d741377f6672f4bf4317d12c312acef`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 scheduled-backup schedule publication hardening — implemented, untested: `backup_scheduler._write()` now pins the application-data directory with no-follow directory flags, checks its identity against the configured path, creates the private temporary file with exclusive descriptor-relative open, handles partial writes, verifies the temporary inode, fsyncs it, and replaces the schedule relative to the same pinned directory descriptor. It rechecks the configured directory identity before and after publication and fsyncs the pinned directory; post-replacement failures remain explicitly ambiguous. Unsupported descriptor-relative platforms fail closed. Schedule reads remain a separate follow-up and still use a pathname-based open. Code commit: `0be8a1879b015680780990df47431805458df704`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 restore archive path bounds — implemented, untested: archive member names and manifest paths now share a canonical relative-path validator. It rejects paths deeper than 128 components, paths longer than 4096 UTF-8 bytes, components longer than 255 UTF-8 bytes, backslashes, traversal, absolute paths, non-canonical spellings and invalid UTF-8 encodings. Matching the source traversal and cleanup depth bounds prevents pathological archive paths from creating unbounded staging traversal or cleanup work. Code commit: `c75f499fb10c77ef02c3a3641fa46514c423ede6`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source traversal bounds — implemented, untested: `_source_files` now caps traversed directory depth at 128 and counts every encountered directory entry (including non-regular files and symlinks) against a 100,000-entry budget. This prevents a data tree containing huge numbers of ignored entries or excessive nesting from consuming unbounded enumeration work. The unused backup-root argument was removed from the inventory helper. Code commit: `44d6034841df738d24da128cb719ba19a40bb2c9`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup enumeration-to-open identity binding — implemented, untested: source inventory now records each regular file's device and inode from the no-follow stat performed relative to its enumerated directory descriptor. Backup creation compares those values with the descriptor actually opened for archiving and aborts if the pathname resolves to a different file. This detects file replacement between inventory and open, including substitutions reached through changed parent paths, while preserving the existing descriptor-based read-stability checks. It does not make the entire tree an atomic snapshot. Code commit: `51adbaa0ffdff755c84c0fc1acee3549f2205197`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source enumeration hardening — implemented, untested: `_source_files` now uses `os.fwalk(..., follow_symlinks=False)` and no-follow `os.stat` calls relative to each yielded directory descriptor. It excludes the backup tree by canonical relative component, inventories only regular files, and fails closed if an entry disappears or safe enumeration raises an OS error. This avoids `resolve()`-based traversal and symlink-following during inventory; the later file open remains pathname-based and is separately guarded by no-follow open plus descriptor stability checks. Code commit: `bf006d34ff5f0053ba40c78a654b930f5afd639c`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source-read stability verification — implemented, untested: backup creation now captures each opened source file's descriptor identity/type/size/mtime/ctime before archiving, counts the exact bytes consumed by the tar writer, and rechecks the same descriptor metadata after the read. It rejects short reads or observed in-place changes instead of silently publishing a mixed-time file snapshot. This is change detection, not a filesystem-wide atomic snapshot; concurrent writers may still race in ways the filesystem metadata cannot expose. Code commit: `8b55fe8ba469a0a08709295537dd8c3dda289a57`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup manifest path-conflict validation — implemented, untested: after canonical path and duplicate checks, validation now rejects any manifest where one regular-file path is an ancestor of another member (for example `prefs` and `prefs/theme.json`). Such a set cannot be extracted as a consistent filesystem tree; rejecting it during validation prevents partial staging work and avoids relying on later exclusive-create or parent-directory failures. Code commit: `40a2cb2c49eb06a8fd2281a2ac2b7765ed03e683`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup archive root-entry rejection — implemented, untested: archive members and manifest records must contain at least one POSIX path component. The canonical spelling `.` is now rejected explicitly, preventing a regular-file archive entry from naming the staging root itself. Existing canonical-path, traversal and file-type checks remain. Code commit: `4f2c89e71c85a79150f4c32ca498032776edcc01`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup archive path canonicalization — implemented, untested: archive member names and manifest paths must now already be in canonical POSIX form (`PurePosixPath(name).as_posix() == name`) in addition to existing absolute-path, backslash and parent-traversal rejection. This rejects aliases such as repeated separators or explicit `.` components before staging, rather than allowing distinct archive names to normalize onto the same staging path and relying on exclusive file creation to fail later. Archives produced by the application already use canonical relative paths. Code commit: `dcdf7cad201e0bfcf2bc4f1439d56c1ed9fd5b0e`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 restore finalization commit-state reporting — implemented, untested: if the final `finally` block encounters a staging-cleanup or descriptor-close failure, its recovery error now explicitly distinguishes a committed restore from a restore that did not complete. This prevents a post-commit descriptor-close failure from being reported without the committed-state context. Staging data remains preserved when cleanup cannot be confirmed. Code commit: `2fdb169e9961899528a6a133ff96d6c9c6c877f3`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 restore staging-cleanup failure reporting — implemented, untested: the restore `finally` path now catches both filesystem and bounded/identity cleanup failures, preserves the staging directory for inspection, closes each transaction descriptor independently, and reports cleanup/descriptor-close uncertainty explicitly instead of allowing a `RuntimeError` to escape without recovery context. The original restore exception remains in the exception context when cleanup itself fails. No tests/builds/compilation/browser checks were run. Code commit: `b5883ae3b12fddbc53fb52f19b75d245bc543950`.

**2026-12-26 P3 restore committed-cleanup failure reporting — implemented, untested:** after restore has crossed its commit point, transaction cleanup can fail through filesystem `OSError` or through safety/identity/bounded-cleanup `RuntimeError`. The committed cleanup handler now catches both classes and consistently raises the explicit “restore committed, cleanup/durability unconfirmed” recovery message, rather than allowing identity-check failures to escape without the post-commit status. The original exception remains chained. No tests/builds/compilation/browser checks were run. Code commit: `ee4ae02c9151c0668d9a087ed24a5c72e7deb31e`.

**2026-12-26 P3 restore archive-entry identity binding — implemented, untested:** while the pinned backup-directory descriptor is still open, restore now no-follow stats the selected archive name after opening it and compares its regular-file type, device and inode with the opened archive descriptor. If the directory entry was substituted during the open window, restore closes the archive descriptor and aborts before validation or transaction setup. The archive descriptor remains the source of truth after the directory descriptor closes. This detects a name-to-descriptor mismatch at acquisition; it does not prevent later replacement of the directory entry, nor does that later replacement change the already-open descriptor. No tests/builds/compilation/browser checks were run. Code commit: `a6e84ee932d557483f6f59292326f232f8bcc776`.

**2026-12-26 P3 restore backup-directory descriptor pinning — implemented, untested:** restore now opens the backup directory with directory/no-follow/close-on-exec flags, confirms the opened directory matches a no-follow stat of its configured path, and opens the selected archive by filename relative to that pinned directory descriptor. This prevents a final backup-directory symlink or archive-name symlink from being followed during source open and removes the prior path-based archive open. The directory descriptor is closed immediately after the archive descriptor is acquired; archive bytes remain pinned independently. No tests/builds/compilation/browser checks were run. Code commit: `5614ed01219c9ef3577df3221f7b26c18d28ccf7`.

**2026-12-26 P3 restore archive mutation detection — implemented, untested:** restore snapshots the pinned backup descriptor's device, inode, size, modification time and change time before validation, then rechecks that identity/metadata after full archive validation and again after extraction, before moving existing application data. This rejects an observed concurrent rewrite of the archive across either pass, complementing per-member SHA-256 verification of staged bytes. It is detection, not an immutable snapshot: a writer may still race between checks, and filesystem timestamp guarantees vary. No tests/builds/compilation/browser checks were run. Code commit: `61b6a4723e9d88a53d7ac0b3840a21c367a6d60b`.

**2026-12-26 P3 restore extraction digest revalidation — implemented, untested:** while copying each archive member into its pinned staging file, restore now computes SHA-256 over the exact bytes written and compares it with that member's validated manifest digest, in addition to enforcing the exact manifest size. This detects archive-content changes between the initial full-archive validation pass and the later extraction pass, even though both passes use the same pinned archive descriptor. A mismatch aborts and invokes identity-guarded staging cleanup. It does not eliminate concurrent mutation of archive metadata or the final staging-name-to-move race. No tests/builds/compilation/browser checks were run. Code commit: `06a903434438693e3b5bc114b32b0968df96ea1c`.

**2026-12-26 P3 restore extracted-file size and identity verification — implemented, untested:** each archive member is now copied with an explicit byte counter bounded by its validated manifest size; short and oversized extraction fail. Before accepting the staged file, restore checks the still-open descriptor's regular-file type, device/inode and exact size, then no-follow stats the staging name and confirms it still identifies that same file and size. Any failure enters identity-guarded cleanup. This binds the installed staging entry to the bytes written and catches replacement during extraction; a narrow stat-to-later-move race remains. No tests/builds/compilation/browser checks were run. Code commit: `7beb3fd450f97ccfb7ce9cdb0cf0bea589a4fe7f`.

**2026-12-26 P3 restore staging-parent identity binding — implemented, untested:** archive extraction now performs a no-follow `stat` of each staging parent component, opens it with the existing directory/no-follow flags, and compares the opened descriptor's device/inode with the observed entry before using it. A swapped or non-directory component aborts extraction; subsequent operations remain relative to the pinned descriptor. This closes the missing stat/open identity check for nested staging parents, while the filesystem can still be mutated after a descriptor is pinned. No tests/builds/compilation/browser checks were run. Code commit: `ca07db124b388b8f727e303bd60ff7b40cd25afd`.

**2026-12-26 P3 staged restore-file cleanup identity — implemented, untested:** archive extraction now captures each newly created staged file's device/inode from its open descriptor. If extraction, writing or durability handling fails, cleanup re-stats the staged name relative to its pinned parent and removes it only if it is still the same regular file; a replacement is preserved and reported. The same guarded cleanup applies when an archive member cannot be opened for reading. A narrow stat-to-unlink race remains inherent to name-based unlink. No tests/builds/compilation/browser checks were run. Code commit: `e748a3e1be732ced567ed2341f6c1729fa50a503`.

**2026-12-26 P3 restore cleanup entry identity checks — implemented, untested:** recursive transaction cleanup and failed-install cleanup now re-stat non-directory entries relative to their pinned parent immediately before `unlink`, comparing device, inode and file type with the original no-follow stat. An observed name substitution aborts cleanup and preserves the replacement instead of deleting it. This narrows the replacement window but cannot make pathname unlink atomic against a concurrent writer; no tests/builds/compilation/browser checks were run. Code commit: `b12d29e61466b639795ec752d61469a7edd38804`.

**2026-12-26 P3 restore configured-path identity checks — implemented, untested:** `restore_backup()` now revalidates that the pinned application-data directory descriptor still matches the configured `data_dir` pathname after the pre-restore checkpoint is created, immediately before the first destructive transaction move, and again before commit durability is declared. This detects a path replacement during checkpoint generation or installation and aborts rather than silently reporting success against a detached directory. All actual transaction moves remain descriptor-relative. A narrow race after each pathname check remains inherent to the pathname-based external checkpoint API; no tests/builds/compilation/browser checks were run. Code commit: `2fd1fc39927a50e0022769e66131dd335fae9b7d`.

**2026-12-26 P3 restore cleanup identity revalidation — implemented, untested:** recursive restore-transaction cleanup now re-stats each directory entry relative to its pinned parent after recursively emptying the opened child and immediately before `rmdir`. The current entry must still be a directory with the same device/inode as the opened descriptor; replacement aborts cleanup rather than removing a different directory. The same check applies when cleaning installed data during rollback. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 restore setup directory pinning — implemented, untested:** `restore_backup()` now pins the application-data directory before transaction setup, creates stage/rollback directories relative to that descriptor, and immediately opens each new directory with no-follow flags. Setup-failure cleanup closes pinned descriptors and removes only directory names whose current device/inode still matches the originally opened object. The previous `shutil.rmtree()` pathname cleanup has been removed. If a newly created directory cannot be opened/pinned, it is deliberately left in place rather than risking deletion of a substituted entry. Main transaction cleanup remains descriptor-relative. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher scan work-bound correction — implemented, untested:** recursive watcher scans now count every directory entry examined against `MAX_ENTRIES`, including non-matching files, directories and symlinks. Previously only matching regular files increased the result count, allowing a directory containing a very large number of filtered-out entries to bypass the intended scan-work bound. The scan now fails closed when the total examined-entry limit is exceeded. Matching, symlink rejection, depth and snapshot behavior are unchanged. Code commit: `3c6d8499d29924c1e4ea607531700828561ba444`. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 file-watcher timeout integer-boundary correction — implemented, untested:** `NativeActionFileWatcherScheduler.stop()` now applies `math.isfinite()` only to float inputs. Python integers are arbitrary precision and are always finite; previously a sufficiently large non-negative integer could raise `OverflowError` during float conversion instead of being accepted and clamped to the existing five-second maximum. Boolean, non-numeric, non-finite float and negative values remain rejected. No lifecycle behavior changed. Code commit: 5f7d7480ebd863fea2cb6bdd9697f151473d1b5b. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 file-watcher shutdown argument validation — implemented, untested:** `NativeActionFileWatcherScheduler.stop()` now rejects booleans, non-numeric values, NaN/infinity and negative timeout values before calling `thread.join`; finite non-negative timeouts retain the existing 0–5 second clamp. This aligns shutdown input handling with the native timer scheduler and prevents invalid timeout values from reaching thread-join behavior. No watcher cadence or lifecycle semantics changed. Code commit: fea36e731df0087f7c78774db7943f498f2d10dd. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher scan descriptor inheritance hardening — implemented, untested:** sandbox path traversal and recursive directory scanning now request close-on-exec for each opened child directory and target-file descriptor. This prevents watcher-owned scan descriptors from being unintentionally inherited by subprocesses spawned while scanning or reading changed-file content. It does not change symlink handling, path scope, polling cadence or delivery guarantees. Code commit: 0151d36e79324c282d8883293d6eaa93f8db0909. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher registry durability reporting — implemented, untested:** registry writes no longer swallow directory-open or directory-`fsync` errors after atomic replacement. If replacement succeeded but directory durability cannot be confirmed, the write now raises an explicit ambiguous-outcome error instructing callers to reload before retrying; it does not pretend the mutation failed to become visible or silently claim durable success. Temporary-file cleanup remains best-effort only on the pre-replacement failure path. No tests/builds/compilation/browser checks were run. Code commit: 2f447464305c1d185a51b848e8f59ab02f848616.

**2026-12-26 P3 watcher registry revision-boundary completion — implemented, untested:** applied the signed 64-bit expected-revision validation and overflow-safe increment helper consistently to save, legacy import and delete paths. This completes the registry mutation coverage for the integrity hardening above. Code commit: 4526dd36d28132a3ffd23aed1e33737a11482e2d.

**2026-12-26 P3 watcher registry integrity hardening — implemented, untested:** registry JSON loading now rejects duplicate object keys and non-standard numeric constants, and validates the schema version as an exact integer rather than accepting booleans. Persisted and expected revisions are bounded to signed 64-bit values, with explicit overflow rejection before increment. Legacy imports now avoid deterministic-ID collisions with existing registry entries. This closes malformed-state and revision-overflow paths; it does not change registry ownership, watcher matching or filesystem observation semantics. No tests/builds/compilation/browser checks were run. Code commit: 78240987620b9f161707390e021ae7f091402fdc.

**2026-12-26 P3 watcher special-file open hardening — implemented, untested:** bounded checkpoint/outbox reads and cross-process lock acquisition now request nonblocking descriptor opens before validating the opened inode as a regular file. A substituted FIFO/device therefore cannot stall watcher startup or state loading before the regular-file check. `O_NONBLOCK` has no effect on ordinary regular-file reads/locks. The pinned-directory, no-follow, owner/mode/link and identity checks remain unchanged. No tests/builds/compilation/browser checks were run. Code commit: ab3b71f0ef4b41c91c33f49bcffb4d06e44ad12c.

**2026-12-26 P3 watcher filesystem capability gate — implemented, untested:** `_open_state_directory()` now explicitly requires `os.unlink` descriptor-relative support in addition to the already-required open/stat/rename operations. Watcher temporary-file cleanup and outbox/checkpoint replacement cleanup use `dir_fd`; a platform missing unlink dirfd support now fails closed before state operations rather than failing later during cleanup. No fallback to path-based deletion was introduced. No tests/builds/compilation/browser checks were run. Code commit: dfc8fb7030131f481431fecd42c238a6b68c0967.

**2026-12-26 P3 watcher state reads and process lock descriptor pinning — implemented, untested:** checkpoint/outbox loads now open and stat their basenames relative to one pinned, validated state-directory descriptor, and perform bounded reads with exact-length, stable descriptor metadata, path identity, single-link, owner and private-mode checks. The cross-process lock is also opened and verified relative to that same pinned directory, eliminating its path-based parent substitution window. State writes already use descriptor-relative temporary creation and replacement. No tests/builds/compilation/browser checks were run. Code commits: 5affeb9066164d9cbf8a25fc657f633cf1a8c7fa, 382973bfe8f77416faf56a866a14d97f0406bfba, e40bd6aca161d2aecbc072c4758bc2c97e886ef.

**2026-12-26 P3 watcher state-temp descriptor pinning — implemented, untested:** checkpoint and outbox writes now create their unique temporary files with `O_CREAT|O_EXCL|O_NOFOLLOW` relative to the already pinned state-directory descriptor. The bounded write loop, mode/owner/link validation, file `fsync`, descriptor-relative `stat`, atomic `os.replace` and cleanup all use that same directory descriptor. This removes the remaining pathname-based temporary-file creation and cleanup window; revision advancement still occurs immediately after replacement and before directory `fsync`, preserving the existing ambiguous-durability semantics. Requires the existing descriptor-relative platform capabilities and fails closed if unavailable. No tests/builds/compilation/browser checks were run. Code commit: 0c91fa2bdd021ffeae817a2cf3db578639d656ef.

**2026-12-26 P3 watcher changed-file pathname revalidation — implemented, untested:** after the bounded descriptor read passes its identity/size/mtime stability checks, the scheduler now reopens the sandbox-relative path and confirms that the path still resolves to the same regular-file device/inode/size/mtime tuple before publishing content-derived variables. This prevents a file renamed or replaced during the read from supplying bytes under a pathname that now identifies a different file. It narrows, but cannot eliminate, the race between final validation and later action execution. No tests/builds/compilation/browser checks were run. Code commit: 61f01b30ee30fdcb32a27e3a850ad937b77abd88.

**2026-12-26 P3 watcher changed-file snapshot binding — implemented, untested:** changed-file action variables are now read only when the opened regular-file descriptor still matches the device/inode/size/mtime tuple observed by the directory scan. The read is bounded to the configured 1 MB limit, requires the exact observed byte count, and rechecks descriptor metadata after reading before decoding UTF-8 or projecting line variables. A concurrent replacement, truncation, append or metadata change now suppresses content-derived variables rather than exposing a mixed or stale snapshot; oversized files retain metadata-only behavior. No tests/builds/compilation/browser checks were run. Code commit: a4bdee712f6451f83d5cdec2110cf50936bb4e8e.

**2026-12-26 P3 watcher checkpoint filter parity correction — implemented, untested:** corrected persisted checkpoint validation to match both the watcher registry and action-trigger validator: filters are bounded to 1–128 characters and reject ASCII controls, but path-separator characters are not rejected because those characters are accepted by the authoritative configuration contract. This supersedes earlier checkpoint notes that incorrectly claimed separator rejection was registry parity. No event semantics changed; matching remains against individual file names. Invalid evidence still fails closed. No tests/builds/compilation/browser checks were run. Code commit: 2b10e92eb80953e993e3f8d34ed9589a081961e2.

**2026-12-26 P3 watcher checkpoint selector canonicalization — implemented, untested:** persisted watcher selectors now reject leading/trailing whitespace and case-insensitive variants of the reserved `Any` name (except the exact reserved selector). This matches registry normalization and reservation rules, preventing malformed checkpoint keys from creating selector identities that cannot exist in the authoritative registry. Invalid evidence still fails startup closed; no repair, replay or pruning. No tests/builds/compilation/browser checks were run. Code commit: 0d805ac009c5ac98d17de7227b1849d7c23e9b1f.

**2026-12-26 P3 OBS contract-audit reconciliation — documentation corrected:** updated the OBS trigger audit's stale top-level matrix and historical wording. Current source has all nine trigger families wired through catalogue/router/schema, all 11 OBS v5 intent categories subscribed, required generic event-name selection, flattened obsEvent.<path> arguments and exact-string optional property filtering. This is not acceptance verification: OBS connection host/name/version variables and some legacy aliases remain incomplete; all OBS paths remain untested. Next ordered Core trigger priority remains file/folder watcher semantics, but only within the sandbox or a separately authorized host-agent boundary; arbitrary host filesystem observation is not being enabled in the container runtime.

**2026-12-26 P3 OBS trigger save-path correction — implemented, untested:** all nine existing OBS trigger types are now admitted by `action_definitions.py::_ALLOWED_TRIGGER_TYPES`. They already had router event mappings, catalogue entries and dedicated config validation, but the missing allowlist entries blocked action-definition saves. This restores the path from editor definition to validation and runtime matching without changing transport behavior. No tests, builds, compilation, browser or live OBS checks were run. Next: continue the ordered Core trigger audit, with file/folder watcher semantics kept within an explicitly authorized host boundary.

**2026-12-26 P3 OBS Event selector and variable parity — implemented, untested:** the OBS Event trigger now requires its documented exact event selector. The owned OBS WebSocket client subscribes to all 11 v5 event-intent categories (2047 bitmask), and generic flattened fields are exposed as individual `obsEvent.<path>` action arguments in addition to `obsEventData`. The bounded parser/normalizer and exact string filter remain. Broader subscriptions increase event volume; no typed comparison or unsupplied metadata is inferred. No tests, builds, compilation, browser or live OBS checks were run. Next P3 work: continue the Core trigger matrix from its highest-priority safely implementable gaps; keep host-agent and security boundaries explicit.

**2026-12-26 P3 OBS generic event property filtering — implemented, untested:** the native `obs.event` trigger now supports paired exact-match filters `event_property` + `event_value` against the flattened `obs_event` payload. Dotted property paths are limited to eight safe segments and 256 characters; values are bounded to 512 characters. Missing properties and mismatches fail closed. The trigger catalogue exposes both fields. No typed coercion or numeric/boolean comparison is claimed, and generic OBS intake remains limited to Scenes, Outputs and Vendors intents. No tests, compilation, build, browser or live OBS checks were run. Next P3 work: continue the Core/OBS trigger matrix in priority order, retaining the host-agent boundary for filesystem/process/input/MIDI/audio/voice sources.

**2026-12-26 P3 Twitch subscription text-field hardening — implemented, untested:** the shared normalizer for subscribe, gift, resubscription-message and subscription-end events now rejects control characters and invalid surrogate code points in provider-supplied identity/text fields, including optional gifter identity, and applies the same bounded safe-text rule to subscription message text. Empty message text remains allowed; required identity fields remain non-empty. This closes a direct-dictionary normalization gap even though parsed WebSocket frames already receive UTF-8 validation. Regression cases cover unsafe required identity, optional gifter identity and message text. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `b10e8a65e479417c0d7e4e9f2cc313901314b464`; regression commit: `4af9ac1c83e2bbebee4204aaf70249cadf887569`.

**2026-12-26 P3 Twitch chat participant identity contract — implemented, untested:** `channel.chat.message` normalization now requires all four EventSub participant profile fields (`broadcaster_user_login`, `broadcaster_user_name`, `chatter_user_login`, `chatter_user_name`) and rejects empty, overlong, control-character or surrogate-containing values. Chatter IDs receive equivalent safe-string validation. Previously the normalizer tolerated missing profile fields, allowing incomplete provider payloads to dispatch without the broadcaster/chatter common identity values expected by the native action router. Regression cases cover missing and malformed identity values; fixtures now include the required broadcaster profile. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `bc061460c687f2ee5ce718363d57a06b4bcd55fc`; regression commit: `65786f5eda829d99ab0f6610a940020acbfc7dd0`.

**2026-12-26 P3 Twitch reward-redemption broadcaster identity completion — implemented, untested:** the shared normalizer for redemption add and update now validates and preserves Twitch's required broadcaster login/display name alongside the broadcaster ID. This makes the actual normalized payload supply the broadcaster identity variables already mapped by the action router; prior synthetic router coverage had populated fields the provider normalizer dropped. Added regression coverage for both event types and malformed broadcaster identity. No tests, compilation, build, browser or live Twitch checks were run.

**2026-12-26 P3 Twitch reward-redemption action variables — implemented, untested:** native routing now maps the EventSub-backed reward/redemption fields into the documented `rewardId`, `rewardName`, `rewardPrompt`, `rewardCost`, `redemptionId`, `rewardStatus` and `rawInput` action arguments, and supplies the available Twitch broadcaster/redeemer common identity arguments for both new and updated redemption events. Historical counters, reward configuration values and transformed input variants are deliberately not fabricated because the EventSub payload does not provide them. Added regression coverage for available and unavailable fields. No tests, compilation, build, browser or live Twitch checks were run.\n\n**2026-12-26 P3 Twitch subscription, reward-redemption and Shared Chat raid timestamp validation — implemented, untested:** introduced one bounded EventSub timestamp validator and applied it to subscription notifications (`metadata.message_timestamp`), reward redemption timestamps (`event.redeemed_at`) and optional Shared Chat raid delivery timestamps. Supplied values must be parseable timezone-aware ISO-8601/RFC3339 timestamps and must not contain control characters or unpaired surrogates. Shared Chat continues to tolerate an omitted envelope timestamp; subscription and reward timestamps remain required. Added regression cases for empty, malformed, timezone-naive, impossible-date, overlong and control-character values. Source commit: `b737b2ecb20e746a4d8ddc9f46cffd8a3069fa50`; regression commit: `f2410940cc08bda57f1f88bdd401810160c65d9a`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Next mandatory work: continue supported Twitch trigger-family reconciliation in source order, then Core and OBS matrix rows.

**2026-12-26 P3 Twitch ad-break start timestamp validation — implemented, untested:** `channel.ad_break.begin` normalization now requires `started_at` to be a parseable timezone-aware ISO-8601 timestamp and rejects control characters and unpaired surrogates before publishing it as `occurred_at`. This closes the remaining timestamp-validation inconsistency across the currently supported Twitch lifecycle/ad-break normalizers. Regression cases cover malformed, timezone-naive, impossible-date and control-character values. Source commit: `cff7753a74e0f145cf63d726c6783beb214943b1`; regression commit: `a6267633aabef3ea2089d465ada7dedc1f88c3bb`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Next mandatory work: continue supported Twitch trigger-family reconciliation in source order, then Core and OBS matrix rows.

**2026-12-26 P3 Twitch chat delivery timestamp validation — implemented, untested:** the native `channel.chat.message` normalizer now rejects a supplied EventSub envelope timestamp unless it is a bounded, control-free, parseable timezone-aware ISO-8601 value. This closes the previous path where arbitrary strings (including timezone-naive or impossible dates) could be exposed as `occurred_at`. Timestamp omission remains tolerated for compatibility with existing normalized fixtures; the provider contract's required-field status remains an acceptance item. Added regression cases for empty, malformed, timezone-naive, impossible-date and control-character values. Commits: source `bebfbb071325d514aae89a051191f5d49b59282b`; regression coverage `b0374eda7f3f9f404c72843eccf16a4c114a9d57`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Next mandatory work: continue supported Twitch trigger-family reconciliation in source order, then Core and OBS matrix rows.

**2026-12-26 P3 Twitch stream lifecycle timestamp validation — implemented, untested:** `stream.online` and `stream.offline` normalization now parses the required original `started_at` value as ISO-8601 and rejects malformed dates, impossible calendar dates and timezone-naive timestamps before publishing the normalized event. Stream metadata validation also rejects unpaired surrogate code points. Regression cases were added for empty, malformed, timezone-naive, impossible-date and control-character timestamps. Commits: source `8ca9622fd7ed12a2ec73f05fa482b8a9e9dfaa5c`; regression coverage `01f6374ad00e0fc9861f6a6cc043c308ccdd4b9d`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Exact-HEAD acceptance remains open. Next mandatory work: continue supported Twitch trigger-family reconciliation in source order, then Core and OBS matrix rows.

**2026-12-26 P3 Twitch subscription trigger page-local variables — implemented, untested:** native action routing now exposes source-backed local variables for the four supported subscription EventSub families. All four receive the documented tier label (tier 1/tier 2/tier 3) translated from Twitch's validated tier code. Gift events additionally expose anonymous, totalGifts and totalSubsGifted when supplied. Resubscription-message events additionally expose monthStreak, cumulative, multiMonthDuration, isMultiMonth, message and rawInput when the validated payload contains those fields. No recipient arrays, Prime status, multi-month tenure, gift-bomb bonus, system message or hidden streak-sharing state is inferred. Implementation commit: f6ec22285e2d68f4c292c4d2ca2651f89a13d118. No tests, compilation, build, browser or live Twitch checks were run; exact-HEAD action-variable visibility and provider-field acceptance remain open. Next mandatory work: continue Twitch trigger-family reconciliation in source order, then Core and OBS matrix rows. Subscriber-state common variables are also populated only for events whose actor is the subscriber: subscribe/message events set isSubscribed=true, subscription-end sets it false, and subscriptionTier/monthsSubscribed are included when the validated tier and cumulative-month fields exist. Gift events deliberately do not assign subscriber state to the gifter. Follow-up commit: db5b644769d965a462f060c7327c5aa3bbcf7dd8.

**2026-12-26 P3 Twitch stream lifecycle trigger variables — implemented, untested:** actions matched by `stream.online` and `stream.offline` now receive the validated broadcaster common identity (`broadcastUser`, `broadcastUserName`, `broadcastUserId`) plus the stream's validated `streamId`, `streamType` and original `startedAt` fields. No viewer identity or absent metadata is fabricated; fields are forwarded only when normalized data contains non-empty strings. Source commit: `8f587a671bf30fb1f55e597048c62b2a9affba4b`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD action-variable visibility and online/offline payload acceptance remain open. Next mandatory work: continue Twitch trigger-family reconciliation in source order across EventSub owner/scope, normalized fields, router, schema and editor, then proceed through remaining Core/OBS matrix rows.

**2026-12-26 P3 Twitch ad-break trigger action variables — implemented, untested:** actions matched by `channel.ad_break.begin` now receive the validated broadcaster common identity (`broadcastUser`, `broadcastUserName`, `broadcastUserId`) and, only when Twitch supplies it, requester identity (`user`, `userName`, `userId`, `userType=twitch`). The router also forwards the normalized ad-break duration, start timestamp and automatic/manual flag as `duration`, `startedAt` and `isAutomatic`, with strict runtime type/range gates. Anonymous/absent requester identity is not fabricated. Commit: `c5c6f1b0503c1b44c7f10bdd38eee95d09de608d`. No tests, compilation, build, browser or live Twitch checks were run. Exact-HEAD variable visibility and requester-present/absent payload acceptance remain open. Next mandatory work: continue Twitch trigger-family reconciliation in source order across EventSub owner/scope, normalized fields, router, schema and editor.

**2026-12-26 P3 Twitch subscription common identity routing — implemented, untested:** native action dispatch now maps the validated subscription broadcaster identity into `broadcastUser`, `broadcastUserName` and `broadcastUserId`, and maps subscriber/gifter identity into `user`, `userName`, `userId` and `userType=twitch` for subscribe, gift, resubscription-message and subscription-end events. Anonymous gift notifications intentionally omit user identity rather than inventing it. Normalizer commit: `de2b8508463e17edce7bfc56747438e824037d10`; router commit: `47694cfbbf9e9d1495ef46c478e8762df04ca8ef`. No tests, compilation, build, browser or live Twitch checks were run; exact-HEAD action-variable visibility and anonymous/non-anonymous gift acceptance remain open. Next mandatory work: continue supported Twitch trigger family reconciliation across normalized fields, router, schema and editor, then proceed through remaining Twitch/Core/OBS matrix rows.

**2026-12-26 P3 Twitch subscription broadcaster identity contract — implemented, untested:** native EventSub normalization for `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end` now requires Twitch's documented broadcaster login and display name, validates both as bounded safe strings, and preserves them in normalized event data alongside the immutable broadcaster ID. Previously the normalizer retained only the ID, leaving the normalized event contract incomplete for downstream common broadcaster identity mapping. This change does not claim new router variables or authorization-scope changes. Source commit: `de2b8508463e17edce7bfc56747438e824037d10`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; valid/malformed payload and exact-HEAD downstream visibility acceptance remain open. Next mandatory work: reconcile subscription event actor/common variables through the native trigger router and editor/schema, then continue remaining Twitch trigger families and Core/OBS matrix rows.

2026-12-26 P3 Twitch incoming-raid trigger variables — implemented, untested: incoming `channel.raid` actions now receive the source-documented Twitch broadcaster/user common identity arguments (`broadcastUser`, `broadcastUserName`, `broadcastUserId`, `user`, `userName`, `userId`, `userType=twitch`) mapped from the validated destination/source channel identities. The page-local `viewers` variable is also exposed from the validated non-negative EventSub viewer count. No affiliation, subscription or moderation state is fabricated. Implementation commit: `637b6f59705d112d080d1452023b24fdd9cd553e`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD action-variable visibility remains open. Next mandatory work: continue supported Twitch trigger family reconciliation, then proceed through remaining P3 matrix rows in priority order.

2026-12-26 P3 Twitch follow trigger common identity variables — implemented, untested: the `channel.follow` EventSub normalizer now requires and preserves broadcaster login/display name in addition to the already validated broadcaster ID, follower identity and timezone-aware `followed_at`. The native trigger router now exposes the documented Twitch common identity variables `broadcastUser`, `broadcastUserName`, `broadcastUserId`, `user`, `userName`, `userId` and `userType` (`twitch`) to follow-triggered actions. It deliberately does not fabricate affiliation, subscription, VIP or moderator state that the follow payload does not provide. Commits: normalizer `bdf42d3b2843427f13c4a2cd2dd3b1dd6cce322d`; router `a705e2ee711721281dd000169c5c9d00a1e7c223`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Exact-HEAD EventSub field acceptance and action-variable visibility remain open. Next mandatory work: continue the supported Twitch trigger family contract reconciliation across event fields, scopes/owner, router, schema and editor, then continue remaining P3 matrix rows in priority order.

**2026-12-26 P3 Twitch follow EventSub timestamp contract — implemented, untested:** `channel.follow` v2 normalization now requires `followed_at` to parse as a timezone-aware ISO-8601/RFC3339 timestamp, and rejects control characters/unpaired surrogates in the follower identity and timestamp fields. Previously any non-empty timestamp string passed the provider boundary and could be exposed as an invalid trigger event time. The change is isolated to normalized follow notifications; the bot-owned EventSub subscription continues to require `moderator:read:followers` and uses the authorized bot identity as `moderator_user_id`. Implementation commit: f77eae1d60f30772ae18227ccb7bea1a4993621c. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; valid timezone-aware timestamps, missing offsets, malformed dates and invalid Unicode acceptance remain open. Next mandatory work: continue the supported Twitch trigger family reconciliation across subscription owner/scope, normalized fields, router, schema and editor, then proceed through remaining P3 Twitch/Core/OBS matrix rows.

**2026-12-26 P3 Twitch EventSub subscription response contract — implemented, untested:** subscription creation now validates the complete provider response against the requested contract: enabled state, exact event type and version, exact condition object, WebSocket transport method and the active session ID. Previously the response validator checked only the subscription ID/status/type/session, allowing a mismatched version, condition or transport method to be treated as successfully subscribed. This closes a provider-boundary integrity gap for all native EventSub subscription families using the shared creator. Implementation commit: e9cb6fc09ac05c661c1908309d474f805b8e94bd. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD matching/mismatch response acceptance remains open. Next mandatory work: continue Twitch trigger reconciliation across authorization owner/scope and editor/schema parity, then reconcile remaining Twitch/Core/OBS matrix rows in priority order.

**2026-12-26 P3 Twitch stream lifecycle normalized-field contract — implemented, untested:** `stream.online` and `stream.offline` normalization now requires the documented stream ID, stream type, broadcaster login/display name and original `started_at` timestamp, rejects empty/control-character metadata, and preserves `stream_type` plus `started_at` in normalized event data. Previously a malformed/missing stream ID was silently converted to `None`, offline events used the EventSub envelope timestamp instead of the stream's original start timestamp, and incomplete broadcaster metadata could enter the router. Both lifecycle event families now share one strict field contract before entering normalized routing. Implementation commit: `7e4456b31ba954769f9f4941fe5af64786561a3e`. No tests, compilation, build, browser or live-provider checks were run per functionality-first direction; exact-HEAD valid online/offline payload and malformed-field rejection acceptance remain open. Next mandatory work: continue Twitch trigger reconciliation across EventSub subscription owner/scope and editor/schema parity, then reconcile the remaining Twitch/Core/OBS matrix rows in priority order.

**2026-12-26 P3 Twitch subscription EventSub tier payload hardening — implemented, untested:** the shared normalizer for `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end` now validates that the provider-supplied tier is a string before checking the documented `1000`/`2000`/`3000` values. Previously JSON arrays/objects could raise an incidental `TypeError` during set membership instead of the contained `TwitchEventSubError` contract failure, while arbitrary scalar values were rejected less explicitly. This keeps malformed payloads outside the normalized event bus and trigger router. Implementation commit: `a020c7de373e1507299e8f7be90002bacbc325df`. No tests, compilation, build, browser or live-provider checks were run; acceptance remains open. Next mandatory work: continue the supported Twitch trigger contract reconciliation across EventSub version, authorization owner/scope, normalized fields, router and editor; then proceed to Core and OBS trigger gaps.

**2026-12-26 P3 Twitch EventSub redemption payload validation — implemented, untested:** the native EventSub normalizer now rejects redemption and redemption-update notifications whose status is not one of Twitch's documented `unfulfilled`, `fulfilled` or `canceled` states. This applies to both notification families through their shared normalization path, preventing malformed provider payloads from entering the normalized event bus and trigger router. Implementation commit: `65a6ff984eddaaeada3f707476a6a38a9a880346`. No tests, compilation, build, browser or live-provider checks were run; acceptance remains open.

**2026-12-26 P3 Twitch trigger filter contract hardening — implemented, untested:** tightened provider-neutral native trigger matching so imported/API-created `channel.subscription` configurations reject tier values outside Twitch's documented `1000`/`2000`/`3000` tiers, and reward redemption/new-status-update triggers reject statuses outside `unfulfilled`/`fulfilled`/`canceled`. Previously these invalid values silently became never-matching filters even though the trigger catalogue exposed constrained choices. This aligns runtime validation with the editor contract and prevents malformed saved filters from being accepted as valid matching rules. Implementation commit: `b61de4219b63df4d22dd842a315d7aed7d97a291`. No tests, compilation, build, browser or live-provider checks were run; acceptance remains open. Next mandatory work: continue the end-to-end Twitch trigger reconciliation, then proceed to Core and OBS trigger gaps in the canonical matrix.

**2026-12-26 P3 trigger matrix committed:** canonical source inventory now covers 177 active reference pages (Core 37, Twitch 131, OBS Studio 9), with page IDs/paths, titles, version/removal metadata, parameter names/types, local variable names/types, common-variable references and explicit pending native dispositions. Artifact: `reference-material/ACTIVE_TRIGGER_PARITY_MATRIX.json.gz` (gzip JSON, schema v1); see `ACTIVE_TRIGGER_PARITY_MATRIX_README.md` for decoding and scope. This completes the inventory prerequisite only; page-level contract reconciliation remains outstanding. Next mandatory work: reconcile supported Twitch trigger contracts against EventSub subscription type/version, authorization owner/scope, normalized event model, router, trigger schema and editor, then continue remaining Core/OBS gap dispositions in priority order. No tests/builds/browser/live checks were run.

**2026-12-26 P3 source archive review advanced — active trigger census complete:** the supplied archive has been reviewed for the active Core + Twitch + OBS scope: Core 37 pages, Twitch 131 pages and OBS Studio 9 pages (177 total). The Core sub-action source crosswalk has 82/82 rows; 22 still have no verified native executor mapping. Twitch findings are in `TWITCH_TRIGGER_CONTRACT_GAPS.md`. All 9 OBS triggers are currently unsupported: only endpoint/secret configuration and a one-shot `GetStreamStatus` query exist, with no persistent event listener or OBS trigger/router types. **Next mandatory work:** consolidate the 177 active trigger pages into one canonical machine-readable per-page matrix, then reconcile trigger/sub-action contracts against current schemas, executors, editor and argument/variable scoping. P3 remains the highest active phase. See `STREAMERBOT_REFERENCE_AUDIT.md`, `TWITCH_TRIGGER_CONTRACT_GAPS.md` and `OBS_TRIGGER_CONTRACT_GAPS.md`. No tests/builds/browser/live checks were run.



**2026-12-26 Native Actions multi-select group-move undo/redo — implemented, untested:** fixed a draft-history gap where moving multiple selected actions between groups changed every selected action but the undo stack retained only the currently selected action snapshot. Multi-action group moves now record a bounded whole-actions snapshot; undo and redo restore the complete action list and reconcile selections, while ordinary single-action editing retains its smaller per-action snapshots. Refreshed the dashboard JavaScript cache key. No tests, compilation, build or browser checks were run per functionality-first direction; multi-select move/undo/redo and selection restoration acceptance remain open.

**2026-12-26 Native Actions Spend Points failure continuation — implemented, untested:** added a typed insufficient-balance exception at the transactional points-store boundary, so an ordinary lack of funds is distinguishable from invalid configuration, storage/capacity errors or safety denial. The `points.spend` definition now accepts `break_on_failure` (default true); insufficient funds preserve the balance output, set `success=false`, and either stop or continue the action according to the option. The editor exposes the checkbox and the canonical Core parity row was reconciled. No tests, compilation, build, browser or runtime checks were run per functionality-first direction; exact-HEAD and concurrent-spend acceptance remain open. Commits: `7a2a4b0`, `ed263ac`, `30c1476`, `1f55632`.

**2026-12-26 Core file-random replay parity documentation reconciliation — implemented, untested:** reconciled the Core sub-action parity matrix and file/global contract-gap review with the seeded replay implementation recorded above. `file.read_random_line` is admitted to offline replay and consumes the invocation-scoped seeded RNG; production continues to use a cryptographic source. This corrects stale documentation only and does not claim exact upstream selection parity. No tests, compilation, build, browser or runtime checks were run.

**2026-12-26 Native Actions seeded random-selector replay — implemented, untested:** removed the obsolete replay guard that rejected random file-line and random quote lookup even though both already use the invocation-scoped seeded RNG. Added `file.read_random_line` to the local read-only offline-safe allowlist. Fixed fixture, definition order and seed now drive those selectors reproducibly by construction; exact-HEAD repeatability remains unverified. No tests, compilation, build, browser or runtime checks were run per owner direction.

**2026-12-26 Native Twitch follower lookup timestamp validation and follow-age repair — implemented, untested:** fixed the shared follow-relationship path's missing `datetime` import, which could raise `NameError` on a valid positive follow record before follow-age calculation. Latest-follower records now receive strict ISO-8601 timestamp parsing with a required timezone and display-name control/surrogate rejection. The work preserves the read-only, no-follower-persistence boundary. Source commit: `6cfb7acc207363d56630e26274956a2b9483853a`; feature-status documentation commit: `064cbfdb61e79c97463fe3a9ced14c256c41cc78`. No tests, compilation, build, browser or live Twitch checks were run per owner direction; exact-HEAD follow/non-follow and malformed-timestamp acceptance remain open.

**2026-12-26 Native Twitch follow-age lookup — implemented, untested:** added `twitch.channel.follow_age` end-to-end through broadcaster-authorized Helix Get Channel Followers using the `user_id` filter and `moderator:read:followers`, target resolution for invoking user/input token/named variable, strict response validation, calendar and elapsed-duration calculations, Native Actions schema/executor/runtime wiring and editor configuration/help. Publishes following state, target identity, followed-at timestamp, long/short age, total elapsed days/minutes/seconds and calendar components. Non-followers are distinct from authorization/API failures; no follower records are persisted. Tests, compilation, browser and live Twitch acceptance remain deferred per owner direction. Latest implementation commit: `082314afc17c4075304f9d674a723fd4654b245c`.

**2026-12-26 Native Twitch follower-count editor palette — implemented, untested:** exposed the already implemented `twitch.channel.follower_count` native sub-action in the Actions editor's Add Sub-Action selector. The runtime, schema, broadcaster OAuth scope, adapter and help text were already present; the missing palette option prevented creators from adding the operation through the normal editor workflow. Refreshed the dashboard JavaScript asset cache key. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction.

**2026-12-26 Native Twitch aggregate follower-count lookup — implemented, untested:** added `twitch.channel.follower_count` through Twitch Helix Get Channel Followers using the broadcaster's own user OAuth grant and the documented `moderator:read:followers` scope. The broadcaster grant now requests/requires that scope; the adapter verifies the authenticated user matches the configured broadcaster, requests a single record solely to obtain the aggregate `total`, discards returned follower data, and validates bounded response shape/count. Added action-definition validation, executor registration, runtime wiring and editor help. Existing broadcaster grants without the new scope must be reauthorized before this operation is available. Latest-follower and follow-age lookups have since been implemented; see the 2026-12-26 entries at the top of this roadmap and `docs/V2.0_FEATURE_STATUS.md`. No tests, compilation, build, browser or live Twitch checks were run per owner direction. Official contract: Twitch Helix Get Channel Followers, `GET /helix/channels/followers`, user access token with `moderator:read:followers`, broadcaster or moderator identity.

**2026-12-26 Native Actions quote lookup empty-result isolation — implemented, untested:** `quote.get` now clears all documented quote output variables before returning `hasResult=false` for an empty collection or missing specific ID. This prevents stale quote text, author, platform, game, ID or timestamp from a prior lookup in the same invocation from being mistaken for the current result. Source commit: `b4e6c9c82f07216282ddf23c3404d7794a57a602`; parity and contract-gap references updated. No tests, compilation, build, browser or runtime checks were run per owner direction. Next P3 slice: continue the Core parity matrix against executable schemas and editor contracts; do not promote unsupported host-level audio/system operations without a separate permission/capability boundary.

**2026-12-26 sub-counter rollover boundary — implemented, untested:** rollover-enabled increments now allow an intermediate arithmetic total above the persisted count ceiling when the post-rollover remainder and rollover count remain within bounds. Non-rollover overflow remains rejected. Regression cases added; not executed per functionality-first direction. Implementation `d15cf42`, regression `23b5bfe`, status `9ea70eb`. The sub-counter workflow remains unaccepted pending tests and end-to-end UI/API checks.

**2026-12-25 Native Twitch live-stream metadata outputs — implemented, untested:** extended the existing `twitch.channel.viewer_count` action without changing its configuration or legacy outputs. The Helix stream parser now validates and preserves current stream ID, start time, broadcaster login/display name, category/game, title, language, stream type, tags and mature-content flag. The runtime exposes those fields in the structured `twitchViewer` result and dedicated execution variables; offline channels return explicit empty metadata with `isLive=false` and `viewerCount=0`. The action remains a read-only app-token lookup and does not infer metadata from chat or raid events. No tests, compilation, build, browser or live Twitch checks were run by owner direction; exact-HEAD parser and action-output acceptance remain open.

**2026-12-25 Commands & Redeems built-in configuration completeness — implemented, untested:** profile validation now rejects the `random_roll` built-in unless at least one named random-value source is configured. Previously an enabled profile could pass validation, be admitted and consume a delivery claim, then produce no response because the handler had no values to render. RNG sources are normalized once and reused in the validated profile. This is a configuration-time invariant only; dispatch behavior is unchanged. No tests, compilation, build, browser or runtime checks were run per functionality-first direction. Exact-HEAD profile editor/API acceptance remains open.

**2026-12-25 Twitch chat-notification malformed-type containment — implemented, untested:** Shared Chat/raid notification normalization previously performed set membership on the untrusted `notice_type` before validating its type. JSON arrays/objects (and other non-string values) could raise an incidental `TypeError` instead of the documented EventSub contract error, escaping the normal invalid-notification path. The normalizer now rejects non-string notice types with `TwitchEventSubError` before classification. Added regression cases for null, boolean, integer, array and object values. Commits: source `c68e1f82e11dc873354c61b9016e2233a00e7f9d`; regression `4b2212f1cdb2aad141962c714acb85308aa3e6c3`. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD malformed-notification and Shared Chat live acceptance remain open.

**2026-12-25 Native Actions quote trigger editor completion — implemented, untested:** completed the remaining editor-side workflow for the already-supported `quote.added` and `quote.shown` trigger families. The trigger editor now exposes the account identity filter for both quote event types, the synthetic trigger-match preview maps each trigger to its matching normalized event family, includes a bounded sample quote payload and passes the configured account ID through the preview envelope. This remains a match-only preview and never executes the action. The existing router and schema already enforce the supported event families and quote metadata mapping. Commit: app.js `9c6b69c1d838b7e4015a052e3c1e12af601525c2`. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD trigger preview acceptance remains open.

**2026-12-25 Application-owned sub-counter backup/recovery workflow — implemented, untested:** completed the previously outstanding operator-facing portability/reset slice. The Actions subscription-counter workspace now exports the selected channel's versioned JSON envelope, validates a selected import file (size, exact envelope/record shape, schema version, channel match and bounded integer values), previews the imported state, and requires explicit confirmation before replacing that channel's count and rollover history. A separate reset control requires confirmation and clears only the selected channel's record/history. The UI requires the selected channel to have been loaded before export/import/reset and preserves the existing authenticated API and server-side exact confirmation checks. This remains an application-owned local counter; no automatic EventSub increments are introduced. Commits: HTML 4eaf75d82ad319a3e4e5b03b139b6bd83764f19a; JavaScript a57b846248348a3fa1623874079b94d4fb64576d; API/store portability/reset 812a5f76c824a73766c28d4609a649c255a3d2ca and 124ec2af59342105971c64f30913629d54441a43. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD UI/API acceptance remains open. Remaining V2.0 implementation gaps continue in P1–P6, including command/redeem parity, provider capability matrix, migration and release documentation.

**2026-12-25 Application-owned subscription counter dashboard workflow — implemented, untested:** added a dedicated Actions workspace with explicit broadcaster/channel ID selection, persisted browser-local channel selection, live counter read, baseline setting, manual increment and configurable rollover threshold. The UI distinguishes the application-owned counter from Twitch subscriber totals and states that EventSub does not automatically alter it. Baseline/increment operations require explicit confirmation and use the existing authenticated API and durable SubCounterStore. Updated the dashboard script cache key. Commits: HTML/workspace `42ccc5ee93427d619fa3c276e75afe002834d098`; JavaScript controls `38194e2b289b2b15792aea438af9757f58565c55`; cache key `1f3d90d49010c336257658debf74517987c0a71c`. No tests, syntax checks, builds, browser or runtime checks were run by owner direction. Remaining counter work: explicit portable baseline import/export and reset policy, carefully classified/idempotent event integration if enabled, and acceptance.

**2026-12-25 Application-owned sub-counter editor integration — implemented, untested:** added both Get application sub-counter and Set application sub-counter to the Actions editor palette, with channel-ID, output-variable and count-expression controls plus help text that explicitly distinguishes the local counter from Twitch subscriber totals. Tightened action-definition validation so Get cannot carry a count mutation field. Commits: palette `c93b995`; editor configuration `8bfef6e`; schema validation `51f96ca`. Editor integration completes this UI slice only; API management, migration, event classification/idempotency and runtime acceptance remain open. No tests, compilation, build, browser or live checks were run.

**2026-12-25 Application-owned sub-counter foundation — implemented, untested, partial P5:** added `sub_counter.py`, a durable per-channel application-owned counter store with private atomic persistence, cross-process locking, validated integer bounds, explicit rollover-threshold increments, rollover count tracking and restart-safe reads/writes. Native Actions now recognize `sub_counter.get` and `sub_counter.set`; the runtime registers both executors, resolves channel identity only from an explicit configured channel ID or broadcaster/channel execution argument, publishes `subCounter.count`, `subCounter.rollover` and `subCounter.rolloverCount`, and applies the final safety/deadline interlock before writes. This is deliberately **not** a Twitch subscriber-count query and does not infer counter increments from EventSub deliveries. Remaining P5 work: editor palette/configuration, authenticated management/query API, explicit baseline import/reset policy, event-classification/idempotency integration, migration and acceptance. Commits: store `addbc8c`; action schema `eadbbeb`; runtime `745fcd3`. Per owner direction no tests, compilation, build, browser or live checks were run; functionality is recorded as implemented but unverified.

**2026-12-25 Native per-user points multiplier setter — implemented, untested:** `points.user_multiplier.set` is now a validated Native Actions sub-action. It defaults to the current verified event actor or accepts an explicit immutable user ID, scopes the override by points definition and platform, accepts a finite multiplier from 0 to 1000 or a bounded variable expression, and persists through the existing transactional PointsStore. The executor checks cancellation and the shared runtime safety/deadline interlock before resolving values and again immediately before mutation. The editor exposes the new operation. This is a native capability extension, not a claim of upstream Core serialized-contract parity. Commits: schema `22b594c7e0ba8a1cc816c8133828b0ac6b937f34`; runtime `ba753e330fecf7eb25b2dc6e0c70bf66b0d947b6`; editor palette `faac3368534e8275745e70f322fa3efc9dcdc6dc`; editor configuration `ec0c87222d01cf58a8eaf4feec2020fdc319b1c2`; status `60d2bcf237fa6bf644bb1b31e64b051ec831002c`. No tests, compilation, build, browser or runtime checks were run by owner direction.

**2026-12-25 Native Actions reward-redemption-update filter validation — implemented, untested:** the trigger router previously applied strict present-string validation to `channel.reward_redemption` filters but not the parallel `channel.reward_redemption_update` trigger. Both reward trigger families now share fail-closed validation for reward ID/title, status and user-input substring filters. Added focused regression coverage for explicit null values. Source commit: `2d15a1bce8fe57d5d8aa179426e131eae7d1ca7f`; regression commit: `284c05e9bae4b4c22f2da6d898cc6fa1c64cd4f9`. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD trigger acceptance remains open.

**2026-12-25 Twitch reward-redemption actor identity propagation — implemented, untested:** native reward-redemption mapping now preserves the canonical account-scoped actor identity in the runtime user envelope, matching chat/follow behavior. Propagation requires explicit account and actor IDs and exact actor/payload user agreement; missing or mismatched identity remains omitted. Added focused regression coverage for success and fail-closed cases. Source commit: `1cdbc81fd6015fe807dcda0981263f17fc25fb8c`; regression commits: `700bd9b6aec86f55243d0b36fcb52edd64fa3f08`, `2027a7adda6f3412a255760192a3af6867b6fb8d`. Tests/build/browser/live checks were not run by owner direction; exact-HEAD downstream acceptance remains open.


**2026-12-25 Twitch Shared Chat raid intake — implemented, untested:** native Twitch chat intake subscribed only to channel.chat.message and missed structured system notices from channel.chat.notification. Added a bot/broadcaster-scoped notification subscription, strict normalization of shared_chat_raid using Twitch structured raider identity and viewer count, and dispatch into the existing channel.raid runtime mapping. Ordinary raid notices remain owned by channel.raid to avoid duplicate triggers; unrelated notices are ignored rather than passed to the AI responder. Added unexecuted regressions for subscription identity, structured raid mapping, malformed raid rejection and non-raid filtering. Official contract: Twitch channel.chat.notification v1 with notice_type=shared_chat_raid and nested shared_chat_raid object. No tests, builds, compilation, browser or live Twitch checks were run by owner direction; exact-HEAD bot scope, subscription creation/revocation, Shared Chat routing and duplicate-delivery acceptance remain open.


**2026-12-25 offline replay nondeterminism guard — implemented, untested:** the recursive replay guard was a no-op despite its documented promise to reject random primitives. It recursed into nested branches but never inspected step types or configuration, allowing random-number, random-delay, random-line, randomized-group and random quote selection to enter a replay advertised as deterministic. The guard now rejects those operations at every nested level with one fixed safe error before execution. Added unexecuted regressions for nested randomized groups/delays and random file/quote selection. The seeded RNG remains available for explicitly supported deterministic execution paths, but is not treated as proof that every random executor is replay-safe. No tests, builds, compilation, browser or runtime checks were run by owner direction; broader replay parity and exact-HEAD acceptance remain open.

**2026-12-25 authoritative provider delivery identity — implemented, untested:** normalized-event deduplication previously fell back from a missing provider account ID to channel_id. A channel/broadcaster resource identifier is not an authoritative authenticated-account identity, and treating it as one weakens the account-scoped delivery contract. Delivery IDs are now deduplicated only when the adapter supplies explicit account_id; events without it retain their delivery ID but receive no account-scoped deduplication key. Added an unexecuted regression for the channel-only case; explicit-account scoping coverage remains intact. No tests, builds, compilation, browser or runtime checks were run by owner direction; provider adapter coverage and multi-account replay acceptance remain open.

**2026-12-25 event-consumer failure classification — implemented, untested:** P1 runtime diagnostics exposed only an aggregate handler-failure count, so operators could see that event execution failed but could not distinguish recurring validation, timeout or integration exception classes. The consumer now maintains a bounded 12-bucket exception-class counter (with overflow folded into OtherError) alongside the existing total. Diagnostics validates class identifiers and counts, publishes a structured event_execution summary, and includes the safe class breakdown in the actionable Event execution issue. Raw exception messages, tracebacks and arbitrary class labels are not included. Added an unexecuted privacy/bounds regression. Source and diagnostics implementation are untested; no tests, builds, compilation, browser or runtime checks were run by owner direction. Exact-HEAD dashboard presentation and live failure diagnosis remain open.

**2026-12-25 Native Action delivery-claim retention under load — implemented, untested:** the trigger router's bounded LRU could evict a delivery/action deduplication claim while its queue admission was still in progress. A burst of unrelated provider events could therefore make an in-flight delivery eligible for duplicate admission before its first dispatch committed. Claims are now reserved atomically, pinned while admission is pending, and made evictable only after a job ID is returned; failed admissions release their claims. If all retention slots are pinned, the router rejects the new event before partially claiming it instead of evicting active work. Added an unexecuted capacity-one regression for pinning, fail-closed saturation and retry after release. Source implementation untested; no tests, builds, compilation, browser or runtime checks were run by owner direction. Exact-HEAD concurrency, replay and provider retry acceptance remain open.

**2026-12-25 recovery audit cross-process serialization — implemented, untested:** the independent Native Actions recovery audit chain used only an in-process lock. Two runtime processes (or independent store instances) could therefore read the same head and append records with the same sequence/previous hash, corrupting the chain; readers could also observe a partial append. RecoveryAuditStore now uses a dedicated no-follow, private, single-link lock file and OS-level exclusive locking around append, snapshot, checkpoint verification and archive/checkpoint export. This serializes readers and writers across processes and prevents transient partial-record observations. Added an unexecuted concurrent-writer regression using independent store instances and validating the resulting full chain. Source commit: `4cae947`; regression commit: `b1851c4`. No tests, builds, compilation, browser or runtime checks were run by owner direction; multi-process crash/recovery and platform-specific lock acceptance remain open.

**2026-12-25 deterministic runtime replay retained-job accounting — implemented, untested:** the full-runtime offline replay previously reported whatever job records remained in the scheduler's bounded snapshot. If a fixture admitted more actions than the retention window, earlier completed jobs could be evicted and silently omitted while the replay still returned success. The harness now records every job ID returned by NativeActionService dispatch, waits for and reports those exact IDs in admission order, and fails explicitly if any admitted result is no longer retained. Added an unexecuted regression that simulates a dispatched job missing from the scheduler snapshot. Source commit: `50e7992`; regression commit: `bfb1c81`. No tests, builds, compilation, browser or runtime checks were run by owner direction; high-volume replay acceptance remains open.

**2026-12-25 Native Points and remaining local mutation final-boundary checks — implemented, untested:** `points.award`, `spend`, `update`, `set`, `reset` and `delete` previously relied on the initial action admission safety check while resolving identities and amount templates before persistent ledger mutation. Mutating branches now recheck the shared cancellation, root-deadline and fail-closed runtime authorization immediately before each ledger write; read-only `points.check` remains read-only and does not require the second mutation check. The same final-boundary review added post-resolution checks for points group-multiplier set/remove, membership-group clear and quote deletion. Added an unexecuted regression that withdraws authorization between points-award admission and the ledger call and asserts no mutation. Source commits: `8570b13` and `7f796af`; regression commit: `256313b`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD points and remaining side-effect-family acceptance remain open.

**2026-12-25 Native Action mutation safety coverage — implemented, untested:** the final-boundary review found several local side-effect families that checked cancellation only, despite changing durable action definitions, queue state, global state, quote storage or dispatching local signals. Added fail-closed runtime authorization plus root execution-deadline/cancellation checks at admission and again immediately before mutation for timer, file-tail, trigger, sub-action, action and action-group state changes; queue blocking/pause/resume/clear; global clear and persisted global writes; local signal dispatch; and quote creation. Existing read-only operations and invocation-local variable/argument assignments remain available without requiring an external side-effect authorization. Added an unexecuted regression asserting a withdrawn safety callback prevents both action-definition and queue mutations. Source commits: `9a759ea` and `1ea5966`; regression commit: `43fb17f`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD final-boundary coverage and remaining mutating executor review remain open.

**2026-12-25 Native Points transfer final safety boundary — implemented, untested:** `points.transfer` already checked runtime authorization on entry, but then resolved provider/user/amount templates before calling the persistent ledger mutation without a second check. If emergency-stop or the execution deadline changed during that work, the transfer could still commit. The executor now rechecks the shared fail-closed safety/deadline callback immediately before `PointsStore.transfer`; a withdrawn authorization returns a failed outcome and does not invoke the ledger transaction. Added an unexecuted regression that withdraws authorization between admission and mutation and asserts no transfer occurs. Source commit: `b55faed`; regression commit: `150e403`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD points ledger acceptance remains open.

**2026-12-25 Native Action file-write final safety boundary — implemented, untested:** `file.write` previously checked cancellation but did not consult the runtime safety callback or root execution deadline. A file write could therefore publish local filesystem changes while the emergency stop was active or after the action deadline had expired, even though provider chat/moderation paths rechecked those interlocks. File writes now require the same fail-closed safety callback and execution-budget check before directory creation, again under the file I/O lock, before staging, and immediately before atomic replacement. If authorization is withdrawn after staging, the temporary file is cleaned up and the existing target is left unchanged. Added unexecuted regressions for initial denial and withdrawal immediately before publication. Source commit: `4840aae`; regression commit: `5178bee`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD filesystem/emergency-stop acceptance remains open.

**2026-12-25 Native Action canonical viewer-identity bridge — implemented, untested:** provider-scoped user globals had been updated to require provider/platform/account/actor dimensions, but the action trigger context still exposed those as independent compatibility fields. In particular, Twitch's legacy `channel_id` fallback could populate `account_id` even when the normalized event had no authoritative account identity. The trigger router now carries the shared `NormalizedEvent.actor_identity`/`ViewerIdentity` contract as a structured `actor_identity` argument only when both explicit account and actor IDs exist. Native Action user-global access now consumes that canonical object and fails closed when it is absent or malformed; it no longer rebuilds identity from compatibility fields. The legacy `account_id` argument remains available for existing membership and trigger-filter compatibility, but is not accepted as a user-global identity source. Added unexecuted router regressions for explicit identity and missing-account fallback, plus user-global executor integration coverage. Source commits: `63e4964` (`action_trigger_router.py`) and `b24d950` (`action_service.py`); regression commits: `b40676e` and `c89f436`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD downstream identity/migration acceptance remains open.

**2026-12-25 Native Action user-global provider identity integration — implemented, untested:** normalized-event trigger contexts already carried distinct `provider`, `platform`, `account_id` and `actor_id` fields, but Native Action user-global consumers dropped `provider`, allowing otherwise identical user IDs in different provider namespaces to share a global-variable scope. User-global keys now include all four authoritative dimensions; the action executor forwards the provider from the normalized event without inferring it from platform. Existing three-part persisted scopes remain readable and are upgraded on write only when provider and platform match (the legacy Twitch identity case); ambiguous legacy ownership is not reassigned. Added unexecuted storage-isolation, legacy-upgrade and action-executor integration regressions. Source commits: `17c306b` (`action_global_variables.py`) and `077fe25` (`action_service.py`); regression commits: `ecbb52d` and `21f27ff`. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD provider identity and migration acceptance remain open.

**2026-12-25 Twitch actor identity coverage expansion — implemented, untested:** the initial runtime identity bridge covered chat, follow and reward-redemption user records, but actor-bearing subscription and ad-break events still lost their account-scoped identity during normalization. Subscription payloads now carry an additive `actor_identity` record, and the ad-break requester user record carries the same stable identity shape. Both use the shared helper that requires an authoritative account-scoped event identity and exact actor/payload ID agreement; absent or conflicting identity is omitted. Added unexecuted assertions for subscription account/user scope and ad-break requester identity. No tests, compilation, build, browser or runtime checks were run by owner direction; downstream trigger/action consumer adoption and exact-HEAD Twitch event acceptance remain open.

**2026-12-25 Twitch actor identity runtime integration — implemented, untested:** the normalized-event contract exposed an account-scoped `actor_identity`, but the native Twitch event mapper discarded it when translating chat, follow and reward-redemption events into the established runtime user envelope. The mapper now carries a stable identity object (`provider`, `platform`, `accountId`, `userId`, canonical `key`) on the runtime user when the authoritative event actor matches the payload user. Missing account identity and actor/payload mismatches fail closed by omitting the identity rather than inferring an account from the channel or trusting a conflicting payload. Added unexecuted regressions for successful chat identity propagation and mismatch omission. No tests, compilation, build, browser or runtime checks were run by owner direction; downstream consumer adoption and exact-HEAD Twitch event acceptance remain open.

**2026-12-25 provider-switch delivery reason coverage — implemented, untested:** the native runtime already emits the closed reasons `provider_changed_before_delivery` and `provider_changed_before_moderation` when adapter selection changes during the final authorization window. The diagnostics aggregator's reason allowlist omitted both, silently dropping precisely the provider-race signals needed to distinguish a safe pre-send rejection from ordinary disconnection. Added both fixed codes to the summary and actionable issue breakdown, with regression fixtures covering chat and moderation. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD diagnostic consumer acceptance remains open.

**2026-12-25 actionable output-delivery issue details — implemented, untested:** the previous diagnostics improvement exposed closed reason and output-kind aggregates in the API component summary, but the dashboard's actionable issue card still showed only a generic failure count and remediation. The `Output delivery` issue now includes bounded deterministic breakdowns of recognized failure reasons and affected output kinds, using only the same closed enums already validated for the summary. Malformed or unknown labels remain omitted, and arbitrary reason text/private values are never echoed. Added an unexecuted regression for the issue detail and privacy boundary. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD dashboard/API consumer acceptance remains open.

**2026-12-25 actionable outbound-delivery diagnostics — implemented, untested:** the diagnostics API previously summarized the last 50 output outcomes only by terminal status, leaving operators unable to distinguish provider disconnects, capability failures and authorization blocks or identify which output family was affected. It now aggregates validated closed reason codes and per-kind status counts (`chat`, `event`, `proactive`, `action_chat`, `command_redeem`, `moderation`) alongside the existing totals. Unknown/malformed reason and kind values are omitted; raw row fields, messages, IDs and arbitrary strings are never copied. Added an unexecuted regression covering status totals, reason/kind breakdown and privacy rejection. No tests, compilation, build, browser or runtime checks were run by owner direction; dashboard presentation and exact-HEAD output-diagnosis acceptance remain open.

**2026-12-25 Provider capability inventory trust boundary — implemented, untested:** `ProviderRegistry.capability_snapshot()` now requires an exact built-in list and exact `Capability` instances. Previously list/contract subclasses passed `isinstance` checks and could override iteration or capability field access while provider inventory data was normalized. Such values now fail closed into the existing sanitized failed-inventory result without exposing partially normalized capability data. Added unexecuted regressions for a list subclass and a capability subclass with hostile attribute access. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD provider discovery acceptance remains open.

**2026-12-25 Provider registry identity trust boundary — implemented, untested:** `ProviderRegistry._key()` now requires the exact immutable `ProviderIdentity` contract rather than accepting subclasses. A subclass could override attribute access while the registry derives provider/account keys, making registration, lookup or lifecycle operations execute caller-controlled behavior at a shared trust boundary. Invalid identity objects are rejected before registry state is mutated. Added an unexecuted regression using an identity subclass with hostile `provider` access and asserting the registry remains empty. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD contract acceptance remains open.

**2026-12-25 Native Points membership-store corruption boundary — implemented, untested:** `PointsStore._validate()` previously called `set(members)` before validating persisted membership entries as text. A corrupt but valid-JSON membership list containing an object or array could therefore leak `TypeError` instead of the store's controlled validation failure. Membership entries are now validated and canonicalized before duplicate detection, and the collection itself must be a plain list. Added `tests/test_action_points.py` regression coverage for an unhashable persisted member. This is storage-integrity hardening only; no test, compilation, build, browser or runtime checks were run, and the new regression remains unexecuted.

**2026-12-25 Native Twitch command/chat response isolation — implemented, untested:** the general Twitch chat path previously recognized `!command` names containing letters, digits and underscores as command invocations, while the native Commands & Redeems matcher also accepts hyphens. An unmatched or compatibility-routed hyphenated invocation such as `!my-command` could therefore fall through and trigger an LLM reply when it was a reply to the bot. The chat suppression expression now uses the same documented ASCII command-name character set as native matching (`[a-z0-9_-]`), preventing the generic chat responder from treating these invocations as conversational prompts. Added a regression for a hyphenated command message with bot-reply metadata. Regression added but not executed; no tests, compilation, build, browser or runtime checks were run by owner direction. Exact-HEAD command/response isolation acceptance remains open.

**2026-12-25 Commands & Redeems diagnostic identity fail-closed boundary — implemented, untested:** `NativeDispatchService._record_diagnostic()` now treats observability as a non-authoritative boundary and ignores malformed profile records before hashing or string operations. It requires an exact built-in dictionary, exact built-in command/redeem kind and profile ID strings, a canonical bounded ID without controls/DEL/unpaired surrogates, and a bounded exact string outcome. This prevents unhashable kinds, hostile dict/string subclasses and malformed IDs from raising inside dispatch accounting or terminating a managed worker after an otherwise handled event. Added an unexecuted regression for unhashable kind, surrogate/overlong IDs and a dictionary subclass. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD dispatch-diagnostic acceptance remains open.

**2026-12-25 Twitch reward lifecycle EventSub validation — implemented, untested:** `record_twitch_reward_redemption_event()` now requires exact built-in event/dictionary/string types, validates bounded ASCII numeric reward IDs and bounded control/surrogate-free redemption IDs, and accepts only Twitch's documented redemption statuses (`unfulfilled`, `fulfilled`, `canceled`). Invalid or unknown statuses can no longer increment the reconciliation revision or appear as authoritative lifecycle activity in the Commands & Redeems workspace. Malformed timestamps are discarded from the privacy-minimized marker. Helix remains the source of truth for redemption state. No tests, compilation, build, browser or live-provider checks were run by owner direction; EventSub payload compatibility and lifecycle reconciliation acceptance remain open.

**2026-12-25 Commands & Redeems cooldown profile-key boundary — implemented, untested:** DispatchGate._key() now validates the profile container, requires exact built-in string types for kind and ID before set membership/string operations, rejects non-canonical surrounding whitespace and unpaired Unicode surrogates, and returns a fail-closed invalid key for malformed values. Previously an unhashable kind (for example a list) could raise TypeError at the permission/cooldown boundary instead of producing a controlled rejection; string subclasses could also execute overridden methods during key construction. Existing canonical command/redeem IDs retain their case-insensitive key behavior. No tests, compilation, build, browser or runtime checks were run by owner direction; malformed direct-call inputs and cooldown admission acceptance remain open.

**2026-12-25 Commands & Redeems migration checkpoint read hardening — implemented, untested:** migration now reads both the pre-migration profile snapshot and rollback checkpoint through one bounded no-follow reader that requires a regular single-link file and, on POSIX, current-user ownership with no group/other permissions. Previously these two migration-only read paths checked file type/size but did not enforce hard-link, ownership or private-mode constraints, despite the normal profile store and newly written checkpoints requiring private storage. Invalid checkpoint files fail closed before rollback mutates profile state. No tests, compilation, build, browser or runtime checks were run by owner direction; migration/rollback acceptance remains open.

**2026-12-25 Commands & Redeems cooldown identity integrity — implemented, untested:** `DispatchGate` now rejects malformed profile identities and overlong/control-character actor IDs instead of coercing or truncating them into cooldown keys. Previously, truncating actor IDs to 256 characters could collapse distinct provider identities into the same per-user cooldown bucket, while stringifying malformed profile IDs could create ambiguous gate keys. The same canonical identity rules are applied to reservation and read-only inspection. No tests, compilation, build, browser or runtime checks were run by owner direction; command/redeem cooldown and permission acceptance remain open.

**2026-12-25 Commands & Redeems profile-store concurrency and filesystem hardening — implemented, untested:** `ProfileStore` now serializes snapshots and all read/modify/write operations across processes with a persistent no-follow lock file, preserving optimistic revision checks across multiple application workers/processes. Profile reads reject symlink/non-regular/hard-linked, oversized and incorrectly permissioned files; writes use owner-only temporary-file permissions, atomic replacement and parent-directory synchronization. Existing schema, profile identities, CRUD/state semantics and legacy-profile fail-closed behavior are unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; multi-process conflict handling, existing-install permissions and crash-recovery acceptance remain open.

**2026-12-25 Commands & Redeems retry-stable RNG persistence hardening — implemented, untested:** `EventRollStore` now serializes read/modify/write operations across threads and processes with a no-follow lock file, rejects symlink/non-regular/oversized or incorrectly permissioned cache files, validates the complete bounded cache structure and numeric values, and publishes mode-restricted atomic replacements with file and directory synchronization. This protects retry-stable random values from concurrent-process lost updates and unsafe/corrupt cache documents. Existing event/profile key semantics and preview behavior are unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; concurrent-process retry and filesystem-hardening acceptance remain open.

**2026-12-25 native provider capability health diagnostics — implemented, untested:** the privacy-safe diagnostics aggregator now consumes the provider registry's capability inventories and publishes bounded per-provider/account status, capability-name/state records and aggregate supported/unsupported/unknown counts. Failed or malformed inventories are represented as degraded/failed discovery, with an actionable warning that affected capabilities must be treated as unknown. Free-form provider capability reasons are deliberately omitted from this diagnostics surface. Existing compatibility-provider capability reporting is unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; dashboard/API consumer integration and provider discovery acceptance remain open.

**2026-12-25 dashboard event-queue pressure diagnostics — implemented, untested:** the privacy-safe diagnostics aggregator now consumes the runtime's coherent aggregate utilization and pressure state, exposes `normal`, `primary_full`, `overflowing` or `saturated` in the chatbot event-queue summary, and emits pressure-specific operator warnings. It retains a validated fallback for older runtime snapshots and derives saturation from the explicit state rather than treating an 80% warning threshold as actual saturation. No tests, compilation, build, browser or runtime checks were run by owner direction; dashboard rendering and compatibility acceptance remain open.

**2026-12-25 provider-neutral numeric and nested-contract exact type enforcement — implemented, untested:** the provider contract boundary now requires an exact built-in `int` for the normalized-event contract version, exact built-in `int`/`float` values for provider health monotonic timestamps, the exact lifecycle enum type for health state, and an exact `ProviderError` instance for nested health error details. Numeric subclasses and nested contract subclasses are rejected before numeric operations or field access can invoke overridden behavior. Timestamp finiteness and non-negative constraints remain enforced. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD contract acceptance remains open.

**2026-12-25 provider-neutral contract string type enforcement — implemented, untested:** the shared provider contract text validator now accepts only exact built-in strings, rejecting string subclasses before calling their overridden trimming, length, hashing or comparison behavior. The exact-type rule is applied consistently to provider/account/resource/delivery identities, capability state/reason, provider error classification and diagnostics, lifecycle operation labels, delivery status/details and outbound message text. This extends the normalized-event exact JSON type boundary across the rest of the provider-neutral contract surface. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD contract compatibility/acceptance remains open.

**2026-12-25 normalized-event exact JSON type enforcement — implemented, untested:** the provider-neutral `NormalizedEvent` boundary now accepts only plain built-in JSON containers and scalar types (`dict`, `list`, `str`, `bool`, `int`, `float`, and `None`), including plain string object keys. It rejects subclasses of those types as well as custom container/scalar objects, preventing overridden iteration/access behavior or custom Python objects from executing during shared-contract validation and serialization. This complements the existing iterative depth/node preflight, finite-number checks, surrogate rejection and encoded-size bound. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD contract acceptance remains open.

**2026-12-25 provider-neutral normalized-event structure bounds — implemented, untested:** `NormalizedEvent` now performs an iterative structural preflight before JSON serialization, rejecting payload trees deeper than 32 levels or larger than 20,000 nodes, non-JSON values, non-string object keys, non-finite numbers, unpaired Unicode surrogates and excessively large integers. This closes the direct-construction gap where callers bypassing the headless runtime intake could hand the shared provider contract deeply nested or structurally unbounded data. The existing compact UTF-8 serialized-size ceiling remains in force. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD provider-contract acceptance remains open.

**2026-12-25 provider lifecycle readiness fail-closed correction — implemented, untested:** provider adapters are not required by the shared lifecycle protocol to expose an `is_connected` property. The registry previously treated a missing property (`None`) or any malformed truthy value as proof that a just-started adapter was connected. It now publishes `connected` only when the adapter explicitly reports the boolean value `True`; absent, false or malformed status remains `connecting` until an authoritative lifecycle callback confirms readiness. Synchronous disconnect behavior is unchanged, and an explicit still-connected result continues to retain `disconnecting`. This prevents dashboards and readiness consumers from advertising an adapter as connected without positive evidence. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD adapter lifecycle acceptance remains open.

**2026-12-25 offline runtime replay pressure/loss reporting — implemented, untested:** `execute_runtime_event_fixture()` now returns a bounded `diagnostics` object captured at the completed replay boundary. It includes the coherent primary/overflow queue depths, capacities, aggregate utilization and pressure state, plus per-replay deltas for dropped events, overflow drops, stale-generation events and event-consumer errors. The result deliberately avoids returning the full runtime snapshot, which contains unrelated operator/account state. Existing replay result fields and fake-output behavior remain unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD replay diagnostic acceptance remains open.

**2026-12-25 provider registry capacity bound — implemented, untested:** provider registrations are now capped at 128 active provider/account adapters. Registration beyond the cap fails before mutating adapter, identity, lifecycle-lock or health maps. This bounds registry-owned lifecycle state and the size of provider health/capability snapshots under account churn or misbehaving integration code. Duplicate-registration behavior and normal unregister/re-register lifecycle remain unchanged. The limit is a conservative process-wide account-registration ceiling, not a provider-specific quota. No tests, compilation, build, browser or runtime checks were run by owner direction; capacity-boundary and account-churn acceptance remain open.

# V2.0 Master Roadmap — Replace Streamer.bot

> **Canonical plan:** this is the only active roadmap for `Devills-Hill/Ollama-streamerbot-interface`. Work only in this repository and on `develop` unless the owner explicitly requests another branch. Never use GitHub Actions.
>
> **Product goal:** LocalCast AI becomes the streaming automation platform. It owns provider connections, event intake, commands, redeems, Actions, triggers, execution, queues, variables, moderation, responses and output. Streamer.bot is an optional compatibility adapter, never a core dependency.
>
> **Current release status:** NOT RELEASE-READY. Significant implementation exists, but exact-HEAD test execution, end-to-end acceptance, parity decisions, migration and clean-install proof remain outstanding. Historical checkboxes are not release evidence.

## How to use this roadmap — mandatory execution rules

This is a **strict, ordered execution queue**, not a suggestion list. The active phases below are ranked from highest to lowest priority. Work must proceed from the top down, and the next task is always the first incomplete, unblocked item in the highest-priority phase.

### Non-negotiable order

1. **P0 — Critical blockers and source baseline.** Fix any known security, data-loss, corruption, duplicate-output, broken-startup or shared-runtime defect that prevents safe progress. The P0 verification-only baseline is deferred until the owner ends the functionality-first implementation cycle; do not run tests/build/browser/live checks during that cycle.
2. **P1 — Shared native runtime and provider foundation.** Complete the shared contracts, identity, lifecycle, queues, safety, persistence and diagnostics needed by every product capability.
3. **P2 — Native Twitch end-to-end support.** Complete the native Twitch workflows and capability coverage without requiring Streamer.bot.
4. **P3 — Native Actions parity.** Complete the agreed Streamer.bot Core sub-action, trigger, editor, execution and serialization parity.
5. **P4 — Native Commands & Redeems.** Complete command/reward discovery, configuration, policy, dispatch, lifecycle and shared-engine integration.
6. **P5 — Additional providers and selected integrations.** Only begin after P0–P4 exit gates are met.
7. **P6 — Migration, security hardening and release.** Complete migration, operational proof and release acceptance after the replacement capabilities are complete.

### Mandatory task-selection algorithm

At the start of every work session:
- Read this section, the current phase, its exit gate, the immediate-next-work-package section and `docs/V2.0_FEATURE_STATUS.md`.
- Inspect the current `develop` branch and actual source before deciding whether an item is still open.
- Start at P0 and scan downward. Select **only the first incomplete task** in the highest-priority phase that is not blocked by a documented dependency.
- If that task is blocked, record the precise blocker and next action, then select only the earliest independent task that unblocks it. Do not jump to a lower-priority feature for convenience.
- Finish that one bounded vertical slice before selecting another task. No parallel implementation tracks, no opportunistic side quests and no cosmetic work while higher-priority functionality remains.
- After implementation, update the task's status and evidence, then recalculate the first incomplete task from the top. Never assume the previous session's next task is still next.

### Functionality-first implementation mode

The owner's current instruction is to finish outstanding functionality before testing. During this mode:
- Implement the highest-priority open functionality only.
- Do not run tests, compilation, builds, browser checks or live-provider checks unless the owner explicitly changes this instruction.
- Mark every change **Implemented — untested**. Adding tests is not evidence that they passed.
- Advance to the next phase only after every functional requirement and functional exit gate in the current phase is genuinely implemented; verification may remain deferred until the owner authorizes it. Never call that phase tested or accepted while verification is open.
- Keep a concise verification backlog for the later dedicated test/acceptance phase. Security or data-integrity defects that make further implementation unsafe remain P0 and must be fixed first.

### Completion and anti-drift rules

- A capability is complete only when its required UI/configuration, validation, execution, persistence, safe side effects, diagnostics and documentation are all present.
- Inspect existing code and parity references before adding anything; extend existing shared services rather than creating duplicate engines.
- Distinguish exact Streamer.bot parity, native analogue, unsupported and not-yet-implemented. Never label an analogue as exact parity.
- Keep one active status row per capability. Detailed historical notes belong in the read-only archive, not in the active execution queue.
- Record the changed files, behavior, commit, untested status, known limitations and the single next task.
- Never use GitHub Actions. Work only in `Devills-Hill/Ollama-streamerbot-interface`.

## Development method

Deliver one end-to-end vertical slice at a time: configuration/editor, validation, shared execution, persistence where required, safe output boundary, diagnostics and documentation. Prefer finishing a supported workflow over adding many disconnected primitives. Reuse shared identity, variables, permissions, cooldowns, rate limits, RNG, safety, audit and output services.

The order is intentionally serial. Do not parallelize implementation. Within the selected task, make only the changes necessary to satisfy its acceptance criteria and avoid unrelated refactors.

## Dependency map and demonstrable milestones

1. Reproducible local validation.
2. Offline event → identity/policy → queue → action → safe fake-output path.
3. One complete native Twitch chat workflow.
4. One complete Native Actions editor-to-runtime workflow.
5. One complete Commands & Redeems workflow using the same engine.
6. Expand parity in prioritized batches after the representative workflows are accepted.
7. Migration, additional providers and release hardening.

These are target milestones, not claims about current implementation. Each requires exact-commit evidence.

## 1. Product outcomes and scope

V2.0 must deliver:

- [ ] Clean installation and normal operation without Streamer.bot installed, running or configured.
- [ ] Native provider connections and normalized event intake with reliable lifecycle, identity, deduplication and diagnostics.
- [ ] One shared automation engine used by Native Actions and Commands & Redeems.
- [ ] Native Actions editor and runtime for agreed core workflows, with a published parity/capability matrix.
- [ ] Native Commands & Redeems, including safe command/reward dispatch, profiles, prompts, templates, RNG, permissions and diagnostics.
- [ ] Safe native chat output and supported platform operations, with authorization and emergency-stop checks at the final side-effect boundary.
- [ ] Bounded queues, scheduling, retries, cancellation, history, persistence and recovery.
- [ ] Optional Streamer.bot compatibility without duplicate event handling or hidden dependencies.
- [ ] Safe migration of supported legacy configuration, disabled by default, with preview, backup and rollback.
- [ ] Reproducible tests, clean container/install verification, documented limitations and evidence-based release sign-off.

Non-goals: undocumented API behavior, arbitrary prompt-supplied code/commands, claiming universal third-party extension parity, or removing compatibility before native replacement acceptance.

## 2. Architecture and non-negotiable contracts

```text
Twitch / future providers / Streamer.bot (optional)
                    |
             Provider adapters
       auth / events / discovery / output
                    |
          Provider registry + lifecycle
                    |
       Normalized, versioned event bus
                    |
        Shared identity / policy / safety
                    |
       +------------+-------------+
       |                          |
 Native Actions             Commands & Redeems
       |                          |
       +------ shared execution --+
                    |
       bounded queues / scheduler / audit
                    |
       authorized output dispatcher
                    |
          native provider transports
```

- Domain services consume provider-neutral, versioned contracts; adapters own provider-specific payloads and SDKs.
- Keep provider, platform, account, resource, event and delivery identities distinct.
- Use only documented provider delivery identities. Never invent invocation IDs or promise exactly-once delivery without proof.
- Event intake must remain responsive; inference and automation run through bounded asynchronous queues.
- Actions and Commands & Redeems share identity, variables, permissions, cooldowns, rate limits, RNG, safety, audit and output services. Do not create parallel engines.
- Unknown, malformed, duplicate, disabled, unauthorized and unsupported events fail closed.
- Enforce authorization, emergency stop and output policy at the final side-effect boundary.
- Offline preview/replay must be deterministic and side-effect free.
- Secrets never enter browser state, logs, exports or ordinary profile data. Treat chat and provider content as untrusted data, never instructions.
- Persistence must be versioned, bounded, atomic, permission-safe and recoverable.

## 3. Current implementation baseline — not release acceptance

**2026-12-25 native Twitch dual-account OAuth alignment — implemented, untested:** source inspection confirmed that the dashboard already had independent bot and broadcaster OAuth flows, isolated PKCE transaction namespaces, separate token files, status/connect/disconnect endpoints and separate UI controls. The remaining integration gaps were inconsistent broadcaster scope policy and insufficient visibility when the authorized broadcaster differed from the configured native channel. Added one canonical required broadcaster-scope set shared by dashboard and runtime, while keeping `channel:read:ads` requested and reported as optional so an account without the ad-break grant can continue existing broadcaster subscriptions. The broadcaster status API now reports whether its authenticated user ID matches the configured channel ID; the dashboard calls out a mismatch and distinguishes missing required permissions from optional capabilities. The bot and broadcaster grants remain independently stored/revoked and may intentionally belong to the same or different Twitch users. No tests, builds, compilation, browser or live Twitch authorization checks were run by owner direction; exact-HEAD OAuth, callback, identity-mismatch and EventSub acceptance remain open.


The previous roadmap records substantial foundations in these areas:

- Streamer.bot event catalogue and compatibility connection/discovery/subscription handling.
- Commands & Redeems profile, editor, RNG, template and observation-only command-event foundations.
- Provider-neutral contracts/registry and native Twitch OAuth, EventSub, chat, viewer lookup and moderation foundations.

**2026-12-24 provider-neutral error contract — implemented, untested:** `provider_contracts.py` now defines `ProviderError`, a bounded immutable failure contract carrying provider/platform identity, a closed error category, stable code, safe message, explicit retryability and optional provider request ID. It deliberately contains no exception object, traceback or arbitrary provider payload, keeping adapter failures portable and preventing raw exception/secret propagation across domain boundaries. Added contract regressions for valid classification and invalid category, missing/oversized/control-character text and non-boolean retryability. Tests remain unexecuted by owner direction; provider integration and acceptance remain open.

- Native Actions editor, triggers, sub-actions, variables, nested execution, history, queues, timers, import/export and recovery.
- Deterministic offline event replay and several final-boundary safety interlocks.
- Extensive persistence, lifecycle, concurrency, parsing and recovery regression tests.

**Important limits:** an inventory is not implementation coverage; a committed test is not a passing test; source review is not runtime verification; a provider adapter is not live-provider acceptance; editor parity is not execution parity. See the historical archive and `docs/V2.0_FEATURE_STATUS.md` for detailed recorded history. Reconcile those records against current source before relying on them.



**2026-12-24 Twitch resource identity adoption — implemented, untested:** native Twitch reward discovery/create/update and redemption list/status results now expose canonical `ProviderResourceIdentity` keys scoped by provider, platform, broadcaster account, resource type and provider-issued resource ID. Reward and redemption namespaces remain distinct, and the legacy `profile_id` field is preserved for existing workspace compatibility. Regression assertions cover reward and redemption identity mapping. Cross-provider adoption and runtime acceptance remain open.



**2026-12-24 explicit normalized event account identity — implemented, untested:** NormalizedEvent now has a separately validated optional account_id dimension. Provider delivery deduplication prefers this account identity and retains channel_id only as a backwards-compatible fallback. Offline fixture parsing accepts the explicit field, the native action execution context exposes it, and Twitch event mapping rejects an explicit account/broadcaster mismatch while preserving the field across reward-redemption normalization. Regression assertions cover account-vs-channel separation, missing identity fail-closed behavior, fixture round-trip and action-context exposure. Existing adapters/fixtures remain compatible; full adapter population and runtime acceptance remain open.


**2026-12-24 Twitch normalized-event account propagation — implemented, untested:** verified broadcaster account identity is now populated on native EventSub follow, raid, subscription, reward-redemption, stream-lifecycle and chat-message NormalizedEvent producers. Reward-redemption update normalization preserves the explicit account dimension. The headless native dispatch bridge also carries the verified broadcaster identity into follow, raid, subscription, redemption, stream online/offline and chat action events. Compatibility events are not re-labelled as provider-authenticated. This closes the previously recorded adapter-population gap for current Twitch EventSub producers; additional provider adapters and exact-HEAD/runtime acceptance remain open. Commits: `90cc8d5077c9eb5fc442fd43d17234a17c15198a`, `1c0f60c56c2ba2b2e7c6869e2d1956ec2b813cb7`, `237a54c7eb1f1008f0e82c134cd71ed5d36cf6d5`.



**2026-12-24 provider capability inventory — source implemented, untested:** `ProviderRegistry.capability_snapshot()` now gathers each registered adapter's provider-neutral `Capability` contracts outside the registry lock, validates bounded list size, contract type and unique names, and publishes normalized provider/platform/account-scoped capability records. Adapter failures (including fatal exceptions) are isolated per provider and expose only the exception class; later providers are still inspected. `HeadlessChatbotRuntime.snapshot()` now includes `provider_capabilities` alongside lifecycle health so dashboard/API consumers can distinguish supported, unsupported and unknown capabilities without reaching into adapters. Added unexecuted registry regressions for valid inventory, per-provider failure isolation/redaction and malformed/duplicate capability rejection. No tests/compile/build/runtime checks were run by owner direction. Commit details recorded below after commit.



**2026-12-24 provider diagnostic Unicode hardening — implemented, untested:** `Capability.reason` and `DeliveryResult.detail` now reject unpaired Unicode surrogate code points, matching the shared provider-contract UTF-8 scalar policy already applied to identity, error and normalized-event fields. This prevents malformed adapter diagnostics from crossing the provider-neutral boundary and surfacing as invalid text in dashboard/API serialization. Added regression cases in `tests/test_provider_contracts.py`. Tests/compile/build/runtime checks were not run per owner direction; exact-HEAD acceptance remains open.



**2026-12-24 Native Actions per-queue health diagnostics — implemented, untested:** the authenticated Actions health snapshot now includes a bounded operational record for each configured queue: idle/busy/pending/full/paused state, pending capacity utilization, pending/running counts, worker allocation and oldest pending/running age. The dashboard renders these queue-specific values instead of exposing only aggregate scheduler pressure, making a saturated or paused queue distinguishable from a healthy idle queue. Added a regression to the existing queue-health test. No tests, compilation, build or browser checks were run per owner direction; queue acceptance remains open.

**2026-12-24 Core Break control-flow slice — implemented, untested:** added `logic.break` as an explicit Core-facing action type. It uses the engine's successful action-stop signal, preserves completed status, and records remaining siblings/nested descendants as skipped. Added schema allowlisting, offline-safe classification and an editor palette entry, plus an unexecuted execution regression. This is a native semantic mapping only; upstream serialized contract parity and runtime acceptance remain open. No tests/builds/browser checks were run by owner direction.



**2026-12-24 Native Actions history and timer diagnostics — implemented, untested:** the diagnostics API now distinguishes execution-history write health from its storage preflight, exposes only bounded storage reason codes, and flags history persistence degradation. Timer diagnostics now expose bounded tracked-trigger/overlap counters and a boolean error indicator without forwarding raw timer exception text; a running runtime with configured timer triggers but no active timer worker is reported as degraded. Actionable warnings/issues identify history-storage and timer-lifecycle remediation. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD acceptance remains open.



**2026-12-25 Commands & Redeems dispatch-history transaction locking — implemented, untested:** `CommandRedeemHistoryStore` now serializes append, snapshot, retention changes and deletion across processes using a persistent no-follow lock file, POSIX `flock` / Windows byte-range locking, and regular-file, single-link, owner and private-mode checks. This closes the multi-worker lost-update gap where atomic file replacement alone could still overwrite another process's newer history revision. The history reader also now imports the `stat` module required by its existing regular-file validation. Added unexecuted regressions for lock-file creation/mode and symlink-lock rejection. No tests, compilation, build, browser or runtime checks were run by owner direction; cross-process contention, Windows locking and existing-install permission acceptance remain open.



**2026-12-25 Commands & Redeems history record validation — implemented, untested:** persisted history documents and records now require exact built-in JSON container/scalar types and validate canonical bounded profile identities, known outcomes, 24-character lowercase hexadecimal fingerprints and bounded control/surrogate-free timestamps before records are exposed. Append now rejects malformed profile containers, non-canonical/overlong identities, malformed delivery IDs and invalid outcome types before hashing or persistence. This closes corrupt-store paths that could previously raise incidental `TypeError` during set membership or admit ambiguous history identities. Added unexecuted regressions for unhashable kind/outcome fields, invalid fingerprints and surrogate delivery IDs. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD corruption and compatibility acceptance remain open.

## 4. Prioritized delivery plan

Execute this section as a strict priority queue: P0, then P1, P2, P3, P4, P5 and P6. Within the active phase, complete the first incomplete task before touching later tasks. Do not parallelize or skip ahead. A blocked task may be bypassed only to complete the earliest independent prerequisite that unblocks it; document that dependency and return immediately to the blocked task. The current functionality-first instruction defers all verification execution until the owner authorizes the verification phase.

### P0 — Establish a trustworthy baseline

**2026-12-26 P0 Docker import inventory fail-closed parsing — implemented, untested:** source review found that missing, unreadable, invalid-UTF-8 or syntactically invalid startup/transitive Python files were silently skipped by the static import walker. That allowed the guard to report PASS without establishing the complete statically discoverable import closure. The validator now raises a bounded inventory error for an unavailable startup/import source and the command exits nonzero with an explicit error; regressions cover missing startup sources and invalid transitive syntax. Validator commit `be3d5d3952a37e49f6042c0af176284e618a17eb`; regression commit `de41facf4ed62411cc613652c5b0b48976041c98`. Fixture newline correction: `eaeb66d8371f7abd6cdeebff199f01dd001f8d6f`. No tests, compilation or Docker build were run. This remains a static AST check and does not resolve dynamic imports, Docker context/ignore semantics, final-stage image contents or runtime startup.\n\n**2026-12-26 P0 Docker startup import-surface reconciliation — static pass completed, acceptance pending:** re-read the current `webapp.py` and `headless_runtime.py` top-level imports against the production Dockerfile's explicit Python-module copy list. The direct application/runtime imports are represented in the image definition, including the recently added OBS and Native Actions modules. The repository also contains `chat_event_payload.py` and `chat_rhythm.py`, but the current startup modules do not import either; they were therefore not added as speculative image contents. The existing `headless_chat_payload.py` runtime dependency is already copied. This is a source-level reconciliation only: transitive imports beyond the inspected startup path, image assembly, clean-container startup, healthcheck and baseline suite remain unverified. No tests, compilation or builds were run. P0 stays open until owner-authorized verification is possible.\n\n

**2026-12-26 P0 container import blocker — fixed, untested:** the active `Dockerfile` copied `headless_runtime.py` and `obs_stream_status.py` into the backend image but omitted the newly imported `obs_event_client.py` and `obs_event_normalizer.py`. Because `headless_runtime.py` imports both modules at application startup, a fresh container image could fail before the dashboard/runtime starts with `ModuleNotFoundError`. Added both modules to the production image's explicit `COPY` list. This closes the source-visible image assembly gap; the owner has deferred builds/tests, so image construction and clean startup remain unverified. Commit: `e60034e760356cd969693a6058356fd7098b2100`. P0 remains open: inspect the remaining deployment copy/import surface and later run the documented baseline checks only when the functionality-first restriction is lifted.

**2026-12-24 Streamer.bot reply-worker output routing — implemented, verification pending:** live reply delivery called the removed/nonexistent `HeadlessChatbotRuntime._provider_adapter_for_output()` method, while the current runtime's canonical provider selection method is `_active_provider_adapter()`. This raised `AttributeError` inside the reply worker after successful connection and subscription setup, preventing replies from reaching Streamer.bot. Updated the outbound send boundary to use the existing active-adapter selector, preserving native Twitch and compatibility adapter selection and the existing final safety checks. Commits: `7a7025bd3fe770893214ed550d3033b2e7e76750`, `7553b827d01953f922bfd7d0f29cc4b4fef4a8e7` (the same stale call also existed in the queued-reply worker's direct delivery path). Both outbound paths now use the canonical selector. Run focused runtime tests and verify a real Streamer.bot chat reply after rebuilding; no test or live delivery is claimed yet.


### 2026-12-24 native Twitch ad-break event coverage — implemented, tests pending

Native Twitch EventSub did not subscribe to or normalize `channel.ad_break.begin`, even though the shared event-reaction settings and guidance already supported Twitch `AdBreakStarting`. Added the documented version-1 broadcaster-scoped subscription, strict notification validation (broadcaster identity, delivery ID, duration, automatic flag and timestamp), normalized provider event, runtime mapping to the existing `Twitch.AdBreakStarting` reaction contract, and native Actions dispatch as `channel.ad_break.begin`. The broadcaster capability inventory now reports ad-break subscription availability and revocation. The webapp broadcaster OAuth grant now requests and reports `channel:read:ads`. The runtime keeps its pre-existing broadcaster scope requirements so accounts that have not reauthorized can continue receiving their existing subscription/reward events; the ad-break subscription is isolated as unavailable until the broadcaster grant includes the new scope. Reconnect the broadcaster grant to approve it. Added EventSub normalization/notification and provider mapping regressions. Commits: EventSub `b0f092fd587031db33fd256fc267ac0142045d03`, adapter `244e6139d1852f72824fcdc0b321393d35e54e31`, runtime OAuth `bd89c0ae01f987edac50c656ea1a76ec5821ce08`, broadcaster status `47f71f87731a97768b81368fc5ff6202f743ea49`, EventSub tests `209d97d68276aab751d9c297f2e02412257fd4b9`, adapter tests `1b779cf949fbd5dd10b41adb236d11ceca62942d`, runtime event dispatch `04ee151073c0f827044d2cc62b0e171f710f027c`, ad-break reaction context `6b97bc5bf2a13a150c2425dd4b4ef054f9c8ed1e`, diagnostics `2eb7af3f3d9d9f59bc45a0e66ed946f89c0a1450`, capability documentation `393888d294236dc2b6c24d16719f352b834b5db1`, subscription reconciliation tests `7e7eac59f83db5e466d6d5e464175ca0f9ce7175`, WebSocket delivery test `552ea6d10c3332197892655999fe702cba9d03f0`, OAuth UI scope `75f1976d265738eb32d8ecf23d57a52a7187e76f`. Follow-up hardening and evidence wiring: broadcaster aggregate/revocation diagnostics `bf3ec7fcef02b5b18ddcbb069fb59a2eb4c9550e`, `2eb7af3f3d9d9f59bc45a0e66ed946f89c0a1450`; EventSub tests `7e7eac59f83db5e466d6d5e464175ca0f9ce7175`, `552ea6d10c3332197892655999fe702cba9d03f0`, `187b1ff3fbb0183fce4e9819d8441f680a0a862e`; runtime Action/reaction pipeline test `93881a8e42e0c7b6bc94bb6a4cd2c732ff071c22`; OAuth status scope list `6f9e90bd8279301523e35d2048c27422a632cdbd`; scope-compatibility correction `ba9d42f48fc62deeb27a691f33861af000aefaee`; final EventSub docstring `7a5bf133f1e58b6764aef200a4573be36e46819e`. Tests, compile, build and live Twitch delivery remain pending; do not treat this as accepted until the broadcaster grant is reauthorized and an actual ad break is observed.


**2026-12-24 native Twitch @mention regression — fix implemented, tests pending:** native chat routing previously relied exclusively on the optional dashboard `bot_login` setting. In native Twitch mode, the authoritative bot login is already stored in the OAuth-validated bot account record, but the chat handler did not use it. A blank or stale configured login therefore made every `@bot` message fail the addressed-chat trigger check even while EventSub chat intake was connected. The handler now prefers the authenticated native Twitch OAuth login and falls back to the configured login only when no authenticated login is available; compatibility-mode behavior remains unchanged. Added pure identity-resolution regressions. Commits: `f9d09bbcb5950834c248159e029f914615dcec38`, `70f3312ffdf34e6e08afdf0900a64732edb38a3f`, `98f88fbeeaf3c76265244f68455e3863748d1a79`. Verification pending: compile `headless_runtime.py`, run `bash run-tests.sh --focus test_headless_chat_identity.py`, then the focused runtime/chat trigger suites. If the OAuth store cannot be read, the code safely falls back to the configured login; it never guesses a bot identity.


**2026-12-24 test-runner regression triage — fixes implemented, verification pending:** owner report `20261224T122453Z.qCYME4` ran `--focus test_run_tests_runner.py` on a dirty local checkout after pulling `develop`. 8/15 runner tests passed and 7 failed. Root causes: the streaming token filter and final-log scrubber only matched a token line when it began at column zero, but verbose unittest prefixes test names on that same line; two allocation-failure tests omitted the focus fixture and were rejected by selection preflight before reaching the mocked allocation path; zero-test/smoke assertions assumed unittest diagnostics were on stderr although the runner intentionally tees combined output to stdout; the interrupt test waited for the now-redacted secret rather than the redaction marker. Fixed the stream and final-log patterns to redact the token substring anywhere in a line, added the missing test fixtures, made stream assertions inspect combined stdout/stderr, and changed interrupt synchronization to wait for the redaction marker. Commits: `a5916491f19d5b7e35ea1996de942d8b487fa3f6`, `cd342f4ef6e66a85f7021f81e0a631c889b09ba6`, `87d980ef3a39a8bad1fbd1e8f90059cd38f29a6a`, `cae3bab616f42680543f1f38cc65d8bb3c4fc8a5`, `06fc80f592c59ffae52d29f55719311cea90c405`. No test has yet been run against these corrections; rerun `bash -n run-tests.sh` and `bash run-tests.sh --focus test_run_tests_runner.py` before proceeding. P0 remains open and release status unchanged.


**Outcome:** developers can reproduce the state of the exact commit and identify real blockers before adding features.

**2026-12-24 smoke rerun review — one test-fixture defect isolated:** report `20261224T111106Z.2yknxF` ran `--smoke` on source commit `4f010f333033be835f884adfabea3c5bf89fedf1` with local worktree changes. All smoke groups passed except `test_provider_error_rejects_unsafe_or_ambiguous_contract_values` (14/15 provider-contract tests passed); its supposed newline input was written as the two literal characters `\
`, so it did not exercise the control-character rejection implemented by `_bounded_text`. All other curated groups passed: offline replay 27, Action Execution 35, Commands & Redeems 12, safety 4, dashboard UI contracts 49. Bash (3), JavaScript (8), Python compile, Docker Compose and token-redaction checks passed; coverage skipped as expected for `--smoke`. Corrected the fixture to contain an actual newline in commit `f8652431ae52ebd69b3b4c8ff1d3c559b892eae2`. This is a test correction only; no production behavior changed. Not yet verified. Next: pull latest `develop`, rerun `bash run-tests.sh --smoke`, then proceed to `--all` only after smoke passes. Full regression and exact-clean-HEAD acceptance remain open.

- [ ] Inspect the current `develop` HEAD, worktree state, project structure, test runner and deployment configuration.
- [ ] Run clean Python compilation and the documented focused test suites; capture exact commands, environment and results.
- [ ] Run the complete local regression suite; triage every failure and distinguish pre-existing failures from regressions.

**2026-12-24 cross-subsystem smoke report review — Python smoke PASS, JavaScript static check blocked:** reviewed `test-results` report `20261224T110744Z.WCz7nO`, generated on `develop` at source commit `a610165e125220551aa18df0277d9bd22ba21255` with local worktree changes. All curated Python smoke groups passed: provider contracts (13), offline event replay (27), Action execution (35), Commands & Redeems runtime (12), safety controls (4), and dashboard UI contracts (49), totaling 140 passing tests. Bash syntax (3 scripts), Python compilation, Docker Compose config and dashboard-token redaction passed. Overall runner result was FAIL solely because Node syntax validation found a literal backslash-`n` between `renderProviderRegistryHealth()` and `renderRuntime()` in `web/assets/js/app.js` around line 909; `failures.txt` contains only that syntax failure. Corrected the separator to an actual source newline in commit `eb5104131350c068f54b9d8662cceb61bd265374`. Fix is not yet verified by a new Node run. Next: pull latest `develop`, rerun `node --check web/assets/js/app.js`, then rerun `bash run-tests.sh --smoke`; do not treat the smoke gate as passed until the runner reports PASS on the corrected checkout. Full `--all`, exact-clean-HEAD, browser and live integration acceptance remain open.
- [ ] Build and start the application/container from a clean checkout with isolated test data.
- [ ] Verify the existing offline replay harness and ensure fake transports capture forbidden side effects.
- [ ] Reconcile `docs/V2.0_FEATURE_STATUS.md` and the parity/gap documents with actual source and executed tests.
- [ ] Produce a ranked blocker list: security/data-loss/runtime blockers first, then core feature gaps, then usability gaps.

**2026-12-24 dashboard UI verification — focused UI suite PASS:** reviewed the operator report `20261224T110453Z.BT1J6N` (`--ui`), generated on `develop` at source commit `25f4d9920d9f3115b3d98705c7928df553ec033e` with local worktree changes. All 49 dashboard UI contract tests passed (0 failures); Bash syntax (3 scripts), JavaScript syntax (8 assets), Python production/test/tools compilation, Docker Compose config and dashboard-token redaction also passed. `failures.txt` is empty. Coverage was correctly skipped because this was not `--all`. This verifies the static UI contract after the navigation/markup/cache-busting fixes, but does not prove a real browser session or current clean-HEAD behavior. Next: run `bash run-tests.sh --smoke` on the updated `develop` checkout; then run `bash run-tests.sh --all` after smoke triage. Exact-clean-HEAD, browser, full regression, build/startup and live integration acceptance remain open.

**2026-12-24 focused Action Execution report review:** two uploaded runs, `20261224T105016Z.7G8HZf` and `20261224T105039Z.avYAgG`, both target source commit `b66d4e4e90bb45549a7c14042a5e43f50c82ccd9` on `develop` with local worktree changes. Both report Bash, JavaScript, Python compilation and Docker Compose checks PASS; each runs 35 Action Execution tests and fails on the same single test error. The test itself reaches its oversized-integer case, but the diagnostic label `repr(value)` raises Python 3.12's integer-string conversion limit before the expected `ValueError` assertion. This is a test-harness defect, not evidence that the execution budget validation failed. Updated `tests/test_action_execution.py` to use explicit stable case labels rather than converting arbitrary values to text (commit `7c108bdfdeeb1dbc58f6d1847bf91ee0124c1b48`). The focused suite has **not yet been rerun**; keep this gate open until the operator reports a passing run against the fix. The two reports are duplicate evidence of one failure, not two distinct failures. Full-suite, smoke and UI acceptance remain open.



**2026-12-24 startup blocker — duplicate `global` declaration:** local Docker logs at `develop` HEAD `0371c683` showed the backend could not start because `webapp.py` declared `global RECOVERY_COORDINATED_TRANSACTION` again after assigning it earlier in `do_POST`. Removed the two redundant declarations, retaining the first declaration in that method. Fix committed to `develop` as `3093eec58e018af155b2aca376bf1aecacdba16b`. Implementation committed; syntax compilation, focused recovery tests, container rebuild and startup verification remain pending on the user's updated checkout. Do not mark P0 startup accepted until those checks pass.



**2026-12-24 third startup blocker — recovery evidence scanner structure:** after the loop indentation correction, the next local import exposed a second structural defect in the same scanner: its directory descriptor cleanup `finally` was attached to the inner scan handler, leaving the outer `try` without its required handler and the following function accidentally indented inside it. Moved descriptor cleanup to the outer `try/finally` and restored `inspect_interrupted_restore_temps` to module scope. Commit: `2da5675d00a8401c109de18aa7ed876bfa4b07cc`. Source structure re-fetched for review; Python compilation, focused tests, Docker rebuild and startup are still pending. P0 remains blocked; do not treat this as verified until the exact commit imports and the backend health check passes.

**2026-12-24 second startup blocker — recovery evidence scan indentation:** after the first `webapp.py` syntax fix, the user's backend log exposed an `IndentationError` in `recovery_checkpoint_outbox.py` at the `for entry in entries` loop. Corrected the loop indentation (nested under `with entries`) in commit `f7a6346e0300e0f104e0af472c46035e14dd1ab5`. This is an implementation fix only; no compile/test/build/startup verification has yet been run on the resulting exact HEAD. Next action: update local `develop`, rebuild backend, inspect logs and health, then run focused recovery-outbox tests and the P0 baseline commands.

**Exit gate:** exact-HEAD compile, regression, build and startup results are recorded; all failures have owners/next actions; no unverified item is described as passed.

**2026-12-24 follow-up after operator pull:** the operator's \`node --check web/assets/js/commands-redeems.js\` completed without an error, but \`node --check web/assets/js/app.js\` still failed at line 5401. Inspection of the current \`develop\` source found a second malformed block: four Actions bulk-handler registrations had literal backslash-n characters embedded between statements. The previous repair had corrected a different occurrence and did not cover this block. Replaced those four literal separators with actual source line breaks in commit \`0b16b055712cfe12d494f90d680aa2d0e51a5c03\`. This is not yet verified by a post-fix Node run. Next: pull latest \`develop\`, rerun both Node syntax checks, then run Python compilation (the operator did not run the py_compile command in the previous message). Do not start the full suite until static checks pass.


**2026-12-24 smoke-test triage fixes and interrupted-report secret handling:** source review of the completed smoke failures found the Action progress regression was a malformed test executor returning a tuple instead of the documented \`StepExecutionOutcome | None\`; changed the test executor to wait and return \`None\`. Offline replay's timer test used unsupported trigger type \`channel.chat.message\` instead of the supported action trigger \`chat.message\`; corrected the fixture. The emergency-stop test expected a failed queued job, but the production safety gate correctly rejects dispatch before queue admission; corrected the test to assert no jobs and no fake output. The duplicate-delivery replay failure exposed a real gap: the runtime stable-event key ignored the normalized provider's verified \`meta.delivery_id\`, so repeated EventSub deliveries with no timestamp/message ID were not deduplicated. Stable-key generation now accepts that delivery ID only when the embedded provider identity matches the event source; added regression coverage. Commits: \`0e5e9a369e2a3e3eedc315693e268398dcde1957\` (provider delivery-ID dedupe), \`4352108cae6ca202e4eaa3231baccc6919e57885\` (dedupe tests), \`338e84a5aab7f316d32fd8be11ba62f1fff7ea08\` (Action progress test), \`fd6776378f8a444d4a0fd39cbb5a5d61ff31de96\` (offline replay assertions).

The interrupted \`--all\` report retained the generated first-run dashboard token because Ctrl+C bypassed the runner's post-test redaction step and its only EXIT trap cleaned temporary test data. Hardened \`run-tests.sh\` with an EXIT finalizer that redacts partial logs or withholds them on redaction failure, marks interrupted reports explicitly incomplete, updates \`latest-report.txt\`, and still removes disposable test data; added a POSIX regression that interrupts a sleeping test after it emits a sentinel token and checks the partial report is redacted and never marked PASS. Commits: \`828d2b956a17a6dfbf57c4cf13a954f4a187f760\` and \`6c53c48b61cdc4e8e6118bf84cc876db87ec1d61\`; whitespace-only follow-up: \`4ca2ca700ffe5339700ba0aa124a5cb74c430770\`. No local tests or syntax checks have been executed for these fixes. Next: pull latest \`develop\`; compile the five previously malformed test modules and run Node syntax checks, then run focused suites for the runner, offline replay, Action execution, event policy and Twitch EventSub. The many incomplete full-suite failures from report \`20261224T102615Z.9hMZEI\` still require a fresh uninterrupted run after static checks pass. P0 remains open.


**2026-12-24 committed test-report review — baseline is failing and the full run was interrupted:** reviewed the committed operator reports under \`test-results/\`. The reports were generated at branch \`develop\`, source commit \`c9170226da2295c26da2e084f1262e99524c61f0\`, with local worktree changes; they do not validate a clean exact HEAD. Completed smoke run \`20261224T102604Z.ymOFzt\` reports Bash syntax PASS and Docker Compose config PASS, but JavaScript syntax FAIL, Python compilation FAIL and curated smoke FAIL. Its captured failures include three offline runtime replay failures (one unsupported timer trigger, duplicate suppression counted as two handled events, and emergency-stop replay producing zero jobs instead of one) plus one Action execution progress failure (final state \`failed\` rather than \`completed\`). The focused Action Execution run \`20261224T102611Z.Kg3MIr\` reproduces the progress failure. The UI run \`20261224T102613Z.ccAQ6I\` reports the sidebar group-count assertion stale (expected 8, actual markup 9). The \`--all\` run \`20261224T102615Z.9hMZEI\` was interrupted by \`KeyboardInterrupt\` during Twitch EventSub reconciliation; it has no completed test summary and cannot be counted as a full-suite result. Its partial log contains numerous failures/errors across Actions, recovery, Commands & Redeems, event policy, runtime and Twitch EventSub; use it as triage evidence only, not a valid aggregate result. The interrupted report also retained a first-run dashboard bearer token because report finalisation/redaction did not complete; the completed smoke report's redaction check passed and its Python log is redacted. Treat the interrupted artifact as sensitive and rotate the token if it was active.

The report's Python compile diagnostics identified malformed test source in five files: doubled line-continuation backslashes in \`tests/test_action_invocation_backup_inventory_cleanup.py\`, \`tests/test_action_invocation_journal.py\` and \`tests/test_webapp.py\`; a malformed embedded subprocess script in \`tests/test_command_redeem_dedupe.py\`; and a literal \`\
\
\` line in \`tests/test_headless_event_policy.py\`. Repaired these syntax defects in commits \`6027f6cf110b16c338bbd139dfc7e82385627364\`, \`2fdb6d9cc52aa667d4c6057601a69124397c73b3\`, \`51537e02713a9895dfd52e9c99c6fb310275c3ea\`, \`aebdad7e227b93b695293718dc2c24808f3bc749\` and \`16928c0f37191c82cdf1eb12c01bf7c59ec0ce33\`. Separately, dashboard JavaScript parse defects and the stale UI group assertion were corrected in \`f4b8140c54cf63b258c9d3751fe12966116e4cfd\`, \`2e8966b1236ec3d9aae2573a6b68f505de46044d\` and \`7183b4a5a1dc5e740ba8bdd2c688caca4900379f\`. These are source fixes only: no post-fix compilation, JavaScript syntax check or focused test has been executed. Next gate: pull current \`develop\`, run Python compile and both Node syntax checks, then rerun the five affected test modules plus the offline replay, Action execution and Twitch EventSub focused suites. Only after these pass should a fresh uninterrupted \`bash run-tests.sh --all\` be attempted. P0 remains open.


**2026-12-24 dashboard syntax and UI-contract failures from operator report `20261224T102613Z.ccAQ6I`:** the uploaded Node.js diagnostics identified two actual parse errors: `web/assets/js/commands-redeems.js:312` had an unmatched closing parenthesis in the rollback status assignment, and `web/assets/js/app.js:5390` contained a literal backslash-n between two `if` statements. Removed the extra parenthesis and replaced that literal escape with a real source newline. The same UI report showed `test_sidebar_shows_every_category_and_workspace_link_at_once` expected eight `role="group"` elements but the current navigation intentionally contains nine (the primary workspace group plus eight labelled navigation groups); updated the contract assertion to nine after inspecting the markup. Commits: `f4b8140c54cf63b258c9d3751fe12966116e4cfd` (Commands & Redeems JS), `2e8966b1236ec3d9aae2573a6b68f505de46044d` (dashboard JS), `7183b4a5a1dc5e740ba8bdd2c688caca4900379f` (UI contract). These are source/test corrections only: no post-fix Node syntax checks, Python compilation, focused tests or full suite have yet been run. The report's Python compile failure remains undiagnosed because its `shell-checks.txt` was not included. Next: pull latest `develop`, rerun both `node --check` commands and the focused UI contract test; capture `shell-checks.txt` to identify the Python compile error, then continue the full suite. P0 remains open.

**2026-12-24 fourth startup blocker — Twitch reward discovery syntax:** after pulling through `aeb26d2d`, the backend container rebuilt and stayed healthy and `/healthz` returned HTTP 200, but automatic chatbot startup still failed while importing `twitch_provider_adapter.py`. The traceback identified a literal backslash-n embedded between the `profile_id` and `title` dictionary fields in reward discovery (SyntaxError at line 498). Replaced that literal escape with a real source newline in commit `53c8e8da474edf9c3077e306872d52be2ed78573`. This is source-implemented, not yet compiled or runtime-verified. The external recovery checkpoint outbox validation/audit-chain mismatch remains a separate unresolved blocker. Next: pull latest `develop`, compile the Twitch adapter and runtime modules, rebuild, and inspect startup logs before proceeding to focused recovery tests. P0 remains open.





**2026-12-24 sixth startup blocker — unmatched brace in command event context builder:** at local `develop` HEAD `319149d0`, the backend image included the native Commands & Redeems modules, but chatbot startup failed importing `command_redeem_dispatch.py` with `SyntaxError: unmatched '}'` at line 126. Source inspection confirmed `build_command_context()` already closed its returned dictionary and function; an additional module-level `}` followed it. Removed only that unmatched brace in the source fix. Implemented, not yet locally compiled or runtime-verified. Next: pull latest `develop`, compile the Commands & Redeems dependency modules and runtime, rebuild backend, inspect logs for the next startup error. The external recovery checkpoint outbox validation/audit-chain mismatch remains unresolved; P0 remains open.

**2026-12-24 seventh startup blocker — command dispatch dependencies omitted from backend image:** after pulling `369861f0`, the owner's compile command completed without errors and the rebuilt backend remained healthy, but automatic chatbot startup failed importing `command_redeem_queue` from `command_redeem_service.py`. Source inspection confirmed `command_redeem_queue.py` exists and `command_redeem_service.py` also imports `DispatchGate` from `command_redeem_runtime.py`; both root-level modules were absent from the Dockerfile's explicit `COPY` list. Added both modules to the image in commit `4fa63cfd92b5570d62d691e65b96d2a2b37163a9`. This packaging fix is not yet locally rebuilt or runtime-verified. Next: pull latest `develop`, compile the two modules and their Commands & Redeems dependants, rebuild backend and inspect chatbot startup logs. The external recovery checkpoint outbox validation/audit-chain mismatch remains unresolved and must stay fail-closed. P0 remains open.

**2026-12-24 runtime startup verified; recovery outbox diagnosis corrected:** the owner pulled through `5593d5a6`; Python compilation completed without errors, the backend image rebuilt, and logs confirmed Streamer.bot 1.0.7 connected, event subscriptions acknowledged, capability discovery completed (6/6), and native command subscriptions matched. A follow-up read-only diagnostic checked `/data/recovery-checkpoint-outbox.json` and found that the file does **not** exist in the currently running container. The diagnostic then passed `None` to the schema validator, so its `ValueError` is expected and is not evidence of malformed persisted data. `APP_DATA_DIR` is configured as `/data`; `_load()` intentionally treats a missing outbox as an empty in-memory document. The earlier constructor-validation log may therefore be historical output retained across container restarts, or the effective runtime state/path needs confirmation. Do not create, delete, reset, or restore recovery files yet. Next: inspect the live container's `APP_DATA_DIR`, directory contents, current timestamped logs, and live outbox/anchor diagnostics to distinguish stale log lines from a current failure. OBS initial stream-state reconciliation also failed; lifecycle events remain authoritative. Full regression, offline replay side-effect verification, clean isolated install and parity reconciliation remain outstanding.

**2026-12-24 fifth startup blocker — missing native Commands & Redeems modules in container image:** at local `develop` HEAD `53d14124`, the backend container built and remained healthy, but automatic chatbot startup failed importing `command_redeem_service` from `headless_runtime.py`. Inspection confirmed both `command_redeem_service.py` and `command_redeem_history.py` exist in the repository and are imported by the runtime, but neither was included in the Dockerfile's explicit application-module `COPY` list. Added both modules to that list in the Dockerfile packaging fix. This is implemented but not yet rebuilt or runtime-verified. Next: pull latest `develop`, compile the runtime/Commands & Redeems modules, rebuild the backend, inspect logs for the next startup error and confirm chatbot startup; the external recovery checkpoint outbox validation/audit-chain mismatch remains unresolved. P0 remains open.

**2026-12-24 partial startup verification and follow-up fixes:** the owner's local checkout pulled through `4b204d05`, `python -m py_compile recovery_checkpoint_outbox.py webapp.py` exited successfully but emitted a `SyntaxWarning` for a return inside `inspect_interrupted_restore_temps`'s `finally`. Docker rebuilt successfully; backend remained `healthy` and `/healthz` returned HTTP 200. Runtime logs then exposed a separate `IndentationError` in `headless_runtime.py` at the capability-discovery exception timestamp, so automatic chatbot startup still fails while the dashboard remains available. Corrected the timestamp indentation in commit `520edfbfa7243c5808033ea2f35a7283093b10f3`; removed the return from the recovery scanner's `finally` block and moved cleanup-failure reporting after cleanup in `be9fbc9a5b18dc925ebeacc53a0caf514aa57134`. These are source fixes, not yet locally compiled or runtime-verified. Next: pull latest `develop`, compile both modules, rebuild backend, confirm chatbot startup logs and health, then run focused recovery tests. P0 remains open; dashboard health alone is not full application acceptance.

### P0.2 — Fast local test feedback and actionable reports

**2026-12-24 live test-output secret exposure correction — implemented; helper smoke-checked only:** the progress-streaming change sent unittest output directly through tee, which meant a test printing the one-time dashboard bearer token could expose it in the operator terminal even though the saved report was redacted after the run. Added tools/redact_test_output.py as a line-buffered streaming filter and routed all four runner modes (--all, --smoke, --ui, --focus) through it before output reaches either terminal or report log. Extended the runner regression to assert the sentinel token is absent from captured terminal output and the redaction marker is visible. Commits: helper a7894efc4586dc900d5a72a5a56a788176d7d22f, runner f2be2f21ff6b3fbcca6689cfee55198cd471f4ad, regression beb1ba0c03aa090f700bf955d9e2b700d8ba1c63. Local isolated helper compile/stream check passed; the repository runner regression and full suites have not yet been executed. Next: pull latest develop, run bash -n run-tests.sh, then bash run-tests.sh --focus test_run_tests_runner.py; if green, run provider contracts and smoke, then full --all. P0 remains open.

**2026-12-24 provider-contract control-character regression correction — implemented, untested:** source review found the DEL/NUL/newline rejection tests used doubled Python escape sequences, so several cases supplied printable backslash text instead of actual control characters despite their names/comments. Corrected the fixtures for identity, request/delivery IDs, capability reasons and delivery details to exercise real DEL, NUL and newline characters. Commit: `c794d56105c407a7465d968a153341425e5c3c3c`. This changes test coverage only; provider validation implementation is unchanged. Not yet executed. Next: run `python -m unittest discover -s tests -p 'test_provider_contracts.py' -v`, then continue the full regression triage. P0 remains open.

**2026-12-24 live test progress visibility fix:** the owner repeatedly interrupted `--all` because the runner redirected the complete unittest stream to `python-tests.txt`, leaving the terminal apparently idle throughout discovery and execution. Updated `run-tests.sh` so `--all`, `--smoke`, `--ui` and `--focus` stream verbose unittest output to the terminal while simultaneously preserving the full log via `tee`; `pipefail` remains enabled so a failing test command still produces a non-zero test status. Added visible phase messages for report location, static checks and Python test start, plus an explicit full-suite/branch-coverage start message. Commit: `f3bb0ead286e5f6634511d59fd1f5f2d5585506f`. Source change only; shell syntax, runner regressions and all test modes have **not** yet been executed. Next: pull this commit, run `bash -n run-tests.sh`, then `bash run-tests.sh --focus test_run_tests_runner.py`; only after that succeeds, retry `bash run-tests.sh --all` and use the live per-test output to identify any genuinely slow test. P0/P0.2 remain open.

**2026-12-24 dashboard-token redaction fail-closed fix:** review found the test runner invoked its token-redaction helper without checking whether it succeeded. A helper failure could therefore leave an unredacted first-run dashboard bearer token in the Python log and ZIP report while the run still passed. Redaction now writes to a temporary file and atomically replaces the log only after success. If redaction fails, the original log is withheld, a diagnostic is recorded, and the overall run fails. Added an isolated regression that injects redaction-helper failure while the selected test prints a sentinel token; it asserts the token is absent from report artifacts and the run fails. Implemented and source-reviewed; regression execution remains pending on an exact `develop` checkout.

**2026-12-24 report-packaging false-green fix:** review found that a failed ZIP archive creation only emitted a warning while leaving the overall result as PASS and the exit code successful. Because each mode promises a shareable report bundle, this was a false-green acceptance result. The runner now records packaging failure in `failures.txt`, changes the already-written summary result to FAIL, and exits non-zero. Added an isolated runner regression that injects a Python wrapper to fail only the ZIP creation step while allowing the focused test itself to pass. Source and regression are committed; test execution remains pending on an exact `develop` checkout.


**2026-12-24 dashboard recovery — navigation contract and stale Commands & Redeems asset URL:** the uploaded smoke report `20261224T105851Z.utZpeE` targets source commit `cd207fed4d834dd50030fc3d01e71244c4ceb012` and reports one failure: `test_sidebar_shows_every_category_and_workspace_link_at_once`, because the Actions workspace navigation container alone had a static `hidden` attribute. Removed that attribute so all top-level workspace navigation groups are exposed consistently with the existing UI contract. Also corrected a literal escaped newline between the Commands & Redeems template editor and built-in-handler controls in the HTML. The navigation/cache fix is commit `7dfe976b782c084615ce92c517acbe729dc63b89`; the markup correction is commit `b2d2d80e35d9e77dd557dfcaf2f6701c647e48a0`. The operator's dashboard banner also named `commands-redeems.js:312`; current source line 312 is valid migration-preview display code, while the HTML still referenced the old asset URL `?v=20261223-01` despite later source changes. Updated that script URL to a HEAD-specific cache key (`?v=20261224-190fa047`) to force browsers to request the current file instead of reusing a stale cached script. Commit: `7dfe976b782c084615ce92c517acbe729dc63b89`. Source checks after commit: Commands & Redeems JS parses with Node-compatible JavaScript parsing; sidebar markup has nine role groups and no hidden workspace-subnav; the expected script cache key is present. These are source-level checks only, **not** browser/runtime acceptance. Next: operator pulls this commit, hard-refreshes the dashboard, confirms the error banner is gone and Actions navigation is visible, then reruns `bash run-tests.sh --ui` followed by `bash run-tests.sh --smoke`. If the browser still reports a script error, capture the console exception and network response for the versioned Commands & Redeems asset. Keep P0/P0.2 open until those exact-checkout tests and browser acceptance pass.

**Outcome:** contributors can run a representative smoke suite, any single affected test module, or the complete regression/coverage suite through one safe local entry point.

**2026-12-24 documentation correction:** `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md` still directed contributors to the retired/missing `ROADMAP.md`, which contradicted the canonical-roadmap rule. It now points to `ROADMAP_V2.0.md` and documents the actual `--smoke`, `--focus`, `--ui` and `--all` modes, their coverage differences, optional static checks and unique report artifacts. Commit: `1fb96141cf1239574d598381f1474fe675da8e30`. Documentation source updated; no runtime test was required or run.

**2026-12-24 implementation note — empty focused-selection guard:** review found that Python `unittest discover` exits successfully when a `--focus` pattern matches no test modules, creating a false-green result. The runner now rejects unmatched focus patterns before creating a report, and preflights the required UI/smoke modules before running those modes. Expanded `tests/test_run_tests_runner.py` to cover all three early-validation paths (unmatched `--focus`, missing `--ui` module and missing `--smoke` module). Each test copies the runner into an isolated temporary project and asserts rejection occurs before a `test-results` directory is created. Implementation commit: `cbc89ae46b6b1c0721f4d818ccdfb1fbfdd6d7bd`; regression commit: `162001fe51dc689446b9d4285ab5e135427e82ed`. Status: implemented, not executed; P0.2 remains open pending focused runner tests and execution of all modes on the exact checkout.

**2026-12-24 implementation note — concurrent report isolation:** `run-tests.sh` now creates each report directory with an atomic `mktemp` allocation beneath `test-results`, and includes that unique run identifier in the ZIP filename and report metadata. This prevents two invocations started in the same UTC second from truncating or mixing each other's logs and archives. Source change: `d9b51c7e64448be96ae711f15f1289454d5c8b0e`. Status: implemented, not locally executed. Required verification: run two `--focus` invocations concurrently on the exact `develop` checkout; verify distinct report directories, distinct ZIPs, complete logs and independent exit statuses. P0.2 remains open until all three runner modes and report safety are executed.

- [ ] Add and verify `bash run-tests.sh --smoke` for provider contracts, offline replay, Actions execution, Commands & Redeems runtime, safety controls and UI contracts.
- [ ] Add and verify `bash run-tests.sh --focus test_<area>.py` for one affected test module without running the full suite.
- [ ] Run `bash run-tests.sh --focus test_run_tests_runner.py` first to verify the runner's empty-selection and smoke/UI preflight guards; then run the focused module for the code change under review.
- [ ] Preserve `bash run-tests.sh --all` as the complete regression and branch-coverage integration gate.
- [ ] Confirm every mode records exact branch/commit, environment, command, test output, failures and a shareable ZIP report.
- [ ] Verify disposable test data and token redaction remain active in every mode.
- [ ] Document when to use smoke, focus and full modes; never report an unexecuted mode as passing.

**Exit gate:** smoke, focus and full modes are executed locally; expected test selection is confirmed; reports are readable and do not expose secrets; full-suite status remains visible at integration checkpoints.


**2026-12-24 regression expansion — malformed runner arguments:** extended `tests/test_run_tests_runner.py` with isolated subprocess cases for focus-path traversal, extra CLI arguments and a pattern supplied to `--smoke`. Each asserts exit code 2, the expected usage/validation message and rejection before report-directory creation. This supplements the existing empty-selection and smoke/UI preflight tests. Commit: `10e994743303fa3ce9720eb9e669c29af011fb09`. Status: committed, not executed; exact-HEAD validation remains open.


**2026-12-24 validator CLI failure-path coverage:** added three focused cases for wrong argument count, unreadable log paths and unsupported runner modes. These exercise the helper's command-line boundary in addition to the eight existing pure log-validation cases. Test commit: `2ee0e7f0566d45c06e69af19c4accdaab609bbe2`. Tests have **not** been executed against a complete exact-HEAD checkout; this is regression coverage added, not a passing test result. Next gate remains `python -m unittest tests.test_validate_test_run tests.test_run_tests_runner -v`, followed by `bash run-tests.sh --focus test_run_tests_runner.py`, smoke and full regression when a current checkout is available.


**2026-12-24 fixture review correction:** source review caught and corrected an over-escaped newline in the unsupported-mode CLI test's temporary log fixture. Correction commit: `143173e0e5eb4f5991fffd96a57281168aa3673a`. The test remains unexecuted; no pass is inferred from this source correction.


**2026-12-24 smoke-validator edge-case coverage:** added regressions proving a smoke group containing multiple unittest summaries is rejected and an unexpected seventh group is rejected. This tightens coverage of the validator's per-group cardinality and exact-group-set contract. Test commit: `38a6fe0fb277ebc75464fc17dc7186920a3c2067`. Tests remain **not executed** against an exact current checkout; this is test coverage, not a passing gate. Next action remains to run validator and runner focused suites locally, then smoke/full integration modes.



**2026-12-25 file-tail filesystem race hardening — implemented, untested:** the native file-tail scheduler now pins the configured action-files root with a directory descriptor and opens each path component relative to that descriptor using no-follow flags. It verifies the opened target with fstat and reads from that same descriptor, eliminating the prior path check/use window in which a symlink or replacement could redirect a watcher between validation and open. Platforms without the required directory/no-follow primitives fail closed. Scheduler shutdown closes the pinned descriptor only after the watcher thread has stopped. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD filesystem and rotation acceptance remain open.

### P1 — Finish the shared native runtime and provider foundation

**2026-12-25 Twitch reconnect readiness reporting — implemented, untested:** the native Twitch adapter's `is_connected` property treated `reconnecting` and `handoff` as connected because its worker remained alive. That conflated transport-worker liveness with an established provider session and could let registry consumers/readiness diagnostics report connected when EventSub was transitioning between sessions. The property now returns true only for the explicit `connected` state; reconnecting, handoff and connecting remain not-ready while the worker can continue its recovery process. Added an unexecuted adapter regression for all transition states and recovery to connected. No tests, compilation, build, browser or runtime checks were run by owner direction; live reconnect/readiness acceptance remains open.

**2026-12-25 asynchronous provider unregister confirmation — implemented, untested:** `ProviderRegistry.unregister()` previously treated every `is_connected` value other than the literal `True` as proof that disconnect had completed. An adapter with an asynchronous lifecycle and no status property (or a malformed status value) could therefore be removed while its worker was still active, losing the registry's only lifecycle/health reference and allowing late callbacks to become unobservable. Unregister now retains the adapter, identity and lifecycle lock in `disconnecting` unless the adapter explicitly reports `False` or an authoritative `REGISTERED` lifecycle callback confirms shutdown. Added unexecuted regressions for missing and malformed status plus callback-confirmed completion. No tests, compilation, build, browser or runtime checks were run by owner direction; provider shutdown/reconnect acceptance remains open.

**2026-12-25 actionable event-intake and execution issue details — implemented, untested:** the diagnostics issue list previously reported event-queue pressure and event-consumer failures with generic messages, despite the runtime exposing coherent queue-tier metrics and failure counters. Event-intake issues now identify the pressure state and total/primary/overflow occupancy, distinguish primary saturation from active overflow and full saturation, and report the bounded dropped-event count. Event-execution issues include the handler-failure count while continuing to withhold raw exception text. Added unexecuted regressions for saturated queue/tier reporting, dropped-event counts and privacy-safe execution failures. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD dashboard presentation and concurrent pressure acceptance remain open.


**2026-12-25 native provider lifecycle failure diagnostics — implemented, untested:** the privacy-safe diagnostics aggregator now consumes the structured `ProviderError` detail already emitted by the provider registry and exposes only the closed error category, bounded machine-readable error code and explicit retryability alongside provider/platform/lifecycle state. It aggregates retryable, non-retryable and unclassified provider failures, marks the native-provider component degraded when any provider is in an error state, and emits an actionable warning. Free-form provider messages, request IDs, account IDs and credentials are not copied into this dashboard summary. No tests, compilation, build, browser or runtime checks were run by owner direction; dashboard/API consumer integration and provider-failure recovery acceptance remain open.


**2026-12-25 coherent event-queue pressure diagnostics — implemented, untested:** runtime snapshots now capture primary and overflow FIFO depths under the same admission condition lock used by producers, consumers and lifecycle drains. The snapshot reports aggregate utilization and an explicit pressure state (`normal`, `primary_full`, `overflowing` or `saturated`) alongside the existing per-tier capacities/depths. This removes internally inconsistent queue metrics caused by reading the two tiers independently while admission or dequeue was mutating them, and gives operators an actionable signal before total saturation. Existing queue behavior and admission policy are unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; concurrent snapshot consistency and dashboard presentation acceptance remain open.


**2026-12-25 final provider-selection revalidation — implemented, untested:** native Action chat, timeout and ban/unban output paths now re-resolve the active provider adapter after capability discovery and immediately before the final authorization recheck/transport call. If the selected adapter instance changed during the authorization window, the operation is rejected as retryable with an explicit no-send diagnostic; the previously selected stale adapter is never called. This closes a provider-switch race in which an already-disconnected/replaced adapter reference could otherwise survive an earlier connected check. The helper fails closed if provider selection itself raises. This narrows the race window but is not a claim of transport-level atomicity or live-provider acceptance. No tests, compilation, build, browser or runtime checks were run by owner direction.


**2026-12-25 pre-serialization provider event size enforcement — implemented, untested:** provider event validation now computes the exact compact JSON UTF-8 size incrementally while traversing the already-bounded JSON value tree, including JSON escaping, object keys, delimiters and scalar representations. It rejects payloads as soon as the 256 KiB budget is exceeded, before `json.dumps()` allocates the serialized copy. This closes a memory-amplification gap where a single enormous string/key could force a large temporary UTF-8 allocation before the existing post-serialization byte check rejected it. Surrogate code points are rejected during sizing. Existing node/depth caps and final serialized-size check remain as defense in depth. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-size/escaping equivalence and adversarial-memory acceptance remain open.


**2026-12-25 provider event structural validation — implemented, untested:** the 256 KiB intake boundary now also validates the complete event value tree before JSON encoding. It accepts only exact JSON-native value types, requires string object keys, rejects non-finite floats and invalid UTF-8/surrogate text, and enforces a maximum nesting depth of 32 and 20,000 visited values. This prevents JSON key coercion (for example integer keys becoming strings), custom object serialization, pathological nesting and high-node-count payloads from entering the event queue. Existing byte cap, queue ordering, overflow policy and generation checks remain unchanged. No tests/compile/build/runtime checks were run by owner direction; exact-boundary and adversarial payload acceptance remain open.


**2026-12-25 bounded provider event payload intake — implemented, untested:** the headless runtime now validates and snapshots incoming event envelopes through a strict JSON round-trip before queue admission. Events must be JSON-compatible, finite-valued objects and are capped at 256 KiB encoded UTF-8. This rejects arbitrary Python objects, NaN/infinity, malformed/non-UTF-8 values and oversized payloads before they consume bounded queue capacity; accepted events are detached from callback-owned mutable objects. Rejections increment the existing dropped-event counter and emit bounded diagnostics. Existing primary/overflow queue ordering and generation checks are unchanged. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-limit, malformed-payload and burst-memory acceptance remain open.


**2026-12-25 Native Twitch startup transaction boundary — implemented, untested:** `_start_native_twitch_locked()` now treats scheduler startup, Commands & Redeems worker startup, provider registration, event-consumer startup, background-worker initialization and provider connect as one startup transaction. Any failure in those stages initiates bounded cleanup of queued events/replies, dispatch workers, Native Actions workers and the event consumer. Cleanup unregisters only the exact adapter instance created by this attempt, so a duplicate-identity registration failure cannot accidentally disconnect or unregister an already-registered provider. Incomplete cleanup is retained in runtime diagnostics and the original startup exception is re-raised. No tests, compilation, build, browser or runtime checks were run per owner direction; injected failures at each startup stage and retry-after-cleanup acceptance remain open.


**2026-12-25 provider event queue ownership isolation — implemented, untested:** the headless runtime now snapshots each incoming event dictionary before queue admission instead of retaining the provider callback's mutable object. This prevents adapters or callback owners from mutating an already-admitted event while it waits in the primary/overflow queues, which could otherwise change the payload observed by deduplication, routing or action execution. Invalid envelopes and snapshot failures are rejected and counted without entering the queue; logs expose only the failure class. Queue ordering, bounded capacities and generation checks are unchanged. No tests, compilation, build, browser or runtime checks were run per owner direction; mutation-after-admission and callback-failure acceptance remain open.



**2026-12-25 Native Actions timer callback ambiguity containment — implemented, untested:** timer safety callbacks, active-job inspection and queue submission now contain fatal `BaseException` failures at their individual integration boundaries. A failed safety/overlap callback receives a bounded retry delay instead of leaving a due trigger to invoke the failing integration on every poll. Queue submission failures are treated as ambiguous because the job may already have been admitted before the callback raised; the scheduler records only the exception class and advances the normal interval deadline, preventing an immediate duplicate submission. The worker remains alive and later triggers in the same tick can continue. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD callback-failure, duplicate-admission and timer shutdown acceptance remain open.

**2026-12-25 seeded Native Actions randomness in offline replay — implemented, untested:** NativeActionService now accepts an injectable per-invocation random-source factory. Production invocations retain cryptographically strong `SystemRandom`; each action receives its own isolated source, inherited by nested execution contexts. The offline execution and full-runtime replay harnesses now accept a bounded signed 64-bit `random_seed` and inject reproducible per-invocation `random.Random` streams. `random.number`, random `delay`, and `file.read_random_line` therefore execute in offline replay instead of being rejected as nondeterministic. Randomized group branch selection remains explicitly excluded until its separate selection path is injectable. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD deterministic replay acceptance remains open.


**2026-12-25 persisted global-name integrity — implemented, untested:** GlobalVariableStore._read() now rejects persisted application- or user-global names that are not already in canonical trimmed form, and rejects duplicate names after normalization. The previous dictionary comprehensions silently collapsed corrupt entries such as `score` and ` score `, making the surviving value depend on JSON member order. The store writer always emits canonical names, so valid existing documents remain compatible. Invalid ambiguous documents now fail closed rather than silently selecting or overwriting a value. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD corruption/recovery acceptance remains open.


**2026-12-25 ephemeral user-global read isolation — implemented, untested:** GlobalVariableStore.get() no longer creates an empty ephemeral user namespace when a read-only lookup misses. Previously, a stream of distinct viewers probing absent keys could consume the 10,000-scope in-memory limit without storing any values, eventually blocking legitimate user-global writes. The store now looks up an existing namespace without allocation and creates one only when create_if_missing=True; capacity is checked before that creation. Existing values and persisted behavior are unchanged. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD viewer-churn and capacity acceptance remain open.



**2026-12-25 persisted user-global identity validation — implemented, untested:** the global-variable store now validates every persisted user-scope key as the canonical JSON tuple of a bounded platform, account ID and immutable actor ID before exposing any stored values. Malformed, non-canonical or duplicate identities fail closed during load instead of creating unreachable namespaces or consuming the bounded user-scope inventory. Existing keys written by the store's canonical serializer remain unchanged. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD corruption/recovery acceptance remains open.


**2026-12-25 Commands & Redeems per-profile diagnostic bound correction — implemented, untested:** source review found that inserting a new profile diagnostic above the 2,000-entry limit assigned the new entry a null timestamp before eviction. Because null timestamps sort as zero, the just-created entry was always selected as the oldest; the guard then declined to remove it, allowing the diagnostic map to grow without bound as new profile IDs arrived. Eviction now excludes the just-inserted key and always removes the least-recently-seen existing entry, preserving the 2,000-profile cap. No tests, compilation, build, browser or runtime checks were run per owner direction; bounded-churn acceptance remains open.


**2026-12-25 Commands & Redeems worker health state — implemented, untested:** the dispatch diagnostics now expose an explicit `worker_health` value (`healthy` until an unexpected worker-boundary exception occurs, then `degraded`) and the Unix timestamp of the most recent contained worker failure. The cumulative error count and last exception class remain available, allowing operators to distinguish a running-but-degraded consumer pool from a healthy one and correlate the last failure without exposing exception messages or event data. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD diagnostic consumer compatibility and injected-failure acceptance remain open.



**2026-12-25 Commands & Redeems worker failure diagnostics — implemented, untested:** `NativeDispatchService` now counts unexpected exceptions contained by the final worker-loop boundary and retains only the last exception class (bounded to 80 characters), never exception text or event payload. Its diagnostics snapshot reports `worker_status` (`running`, `stopping` or `stopped`), `worker_error_count` and `worker_last_error_type` alongside worker count. This distinguishes a healthy idle service from a consumer pool that has silently encountered repeated internal failures, while preserving sibling-worker isolation. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD injected-failure and shutdown acceptance remain open.


**2026-12-25 unified Commands & Redeems runtime diagnostics — implemented, untested:** `HeadlessChatbotRuntime.snapshot()` now includes the dispatch service's bounded diagnostics (per-profile outcome counters, queue depth, worker count, history health and dedupe health) alongside provider health/capabilities. This makes the same operational state available through `/api/v1/runtime`, dashboard status, diagnostics and runtime event-stream consumers instead of requiring a separate feature-specific polling path. Diagnostic collection is isolated from runtime state locks and failures are represented by a sanitized degraded record; an absent dispatch service is explicitly unavailable. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD diagnostics acceptance remains open.


**2026-12-25 Commands & Redeems partial worker-start rollback — implemented, untested:** NativeDispatchService.start_workers() now contains failures while starting a multi-worker pool. If a later thread cannot start, it publishes the stop signal, joins any consumers that did start without holding the worker lock, retains only workers that fail to exit within the bounded cleanup window, clears handler references after successful cleanup, and re-raises the original startup exception. This prevents a failed runtime startup from silently leaving a partial command/redeem consumer pool behind. No tests, compilation, build, browser or runtime checks were run per owner direction; injected thread-start failure and shutdown acceptance remain open.

**2026-12-24 stale provider lifecycle callback isolation — implemented, untested:** provider lifecycle reports are now bound to the exact registered adapter instance, not merely its provider/platform/account identity. A worker from an unregistered adapter can outlive shutdown; if the same account is subsequently registered again, an identity-only late callback could previously overwrite the replacement adapter's health. `ProviderRegistry.report_lifecycle_state()` now requires the reporting adapter and rejects callbacks unless that exact instance and registration identity are still current. Native Twitch status reporting supplies the captured adapter instance. No tests, compilation, build, browser or runtime checks were run by owner direction; lifecycle acceptance remains open.


**2026-12-24 asynchronous provider lifecycle health — implemented, untested:** ProviderRegistry now accepts validated provider-neutral lifecycle reports from asynchronous adapters and preserves callback-observed transitions when the initiating connect() call returns. If an adapter exposes is_connected=False after starting its worker, the registry remains in connecting rather than reporting a false healthy connection; a callback that races with connect() completion wins through a lifecycle revision guard. Native Twitch status callbacks publish connected/connecting/reconnecting/handoff/disconnecting/registered/error transitions to registry health using closed enum values and fixed sanitized failure details. Commits: registry `e55fca0a9444272fe83491450c4bfaa1228cbe28`, runtime callback boundary `55781d2dd349438f67e4f3a3af191a710e64abb2`, async admission state `98a946196e773bb051b94b8a0c1ff6539c8a9337`. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD lifecycle acceptance remains open.


**2026-12-24 deterministic runtime replay result accounting — implemented, untested:** the native runtime replay fake chat transport now serializes concurrent output capture and fake delivery-ID allocation under a lock, and the result snapshot is copied under that same lock. Replay results now report the handled-event delta for this replay (rather than the runtime's cumulative counter), verified duplicate suppressions, and an explicit fake-output count. This makes the offline event → dedupe → action → fake-output evidence internally consistent when multiple action workers deliver concurrently. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD replay acceptance remains open.


**2026-12-24 Commands & Redeems throttle-state memory bound — implemented, untested:** `DispatchGate.reserve()` previously created a per-profile rate-window deque before checking profile capacity. If all retained profiles had in-flight reservations, each new rejected profile could leave another empty deque behind, bypassing the intended profile-key bound. Admission now checks the union of cooldown/rate-window keys before allocation, evicts only a profile with no in-flight reservation, removes its associated user cooldown entries, and creates the new deque only after all capacity checks pass. Existing cooldown/rate-limit reservation, commit and rollback semantics are unchanged. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD throttle/concurrency acceptance remains open.

**2026-12-24 provider-neutral Unicode scalar validation — implemented, untested:** provider contract text fields now reject unpaired UTF-16 surrogate code points, which cannot be represented as valid UTF-8. Normalized event payload serialization now performs its UTF-8 size calculation inside the validation boundary and converts encoding/serialization failures into the contract's documented `ValueError` rejection instead of leaking `UnicodeEncodeError` to event intake. Added unexecuted regressions for surrogate characters in stable account identity and nested event data. No tests, compilation, build, browser or runtime checks were run per owner direction; provider-neutral contract and runtime acceptance remain open.

**2026-12-24 provider delivery/error diagnostic validation — implemented, untested:** provider-neutral contracts now reject non-string error categories, lifecycle operations and delivery statuses without leaking raw TypeError from unhashable adapter values. Delivery details reject control characters, trim surrounding whitespace and retain the 512-character bound before entering delivery snapshots/logging. Added regressions for malformed enum types, newline/NUL/DEL details, trimming and length bounds. Tests remain unexecuted by owner direction; provider delivery acceptance remains open.

**2026-12-24 provider capability diagnostic validation — implemented, untested:** Capability now rejects non-string/unknown states and control characters in capability reasons, trims surrounding whitespace, and preserves the 512-character bound. Previously a malformed adapter could publish newline/control-character text into dashboard capability diagnostics; an unhashable state could also escape the contract as a raw TypeError. Added regressions for invalid state types, control characters, trimming and length bounds. Tests remain unexecuted by owner direction; provider dashboard/runtime acceptance remains open.

**2026-12-24 native Actions execution deadline validation — implemented, untested:** source review found that `ActionExecutionEngine(max_seconds=NaN)` passed its range check because comparisons with NaN are false, producing a non-expiring execution deadline. The bounded queue's blocking `submit(timeout=NaN)` had the same validation flaw and could create an invalid wait deadline. Both boundaries now convert numeric inputs safely, reject booleans/non-numeric/unrepresentable values, and require finite values within their documented ranges. Added regressions for NaN, positive/negative infinity, out-of-range values, invalid types and huge integers, including a no-admission assertion for rejected queue waits. Commits: engine `b0461d285468d78d6b860a0b1b8977fb61b9d4b8`; queue `8f5e992533ee9f3d507281bc0dfd47730a921877`; engine regressions `a8c5920fbb5c7cd54187576f32846fd5105ae32e`; queue regressions `15b2986c1a5b952d50df007f63812073283071a7`. Tests remain unexecuted per current owner instruction.




**2026-12-24 native event-consumer diagnostic redaction — implemented, untested:** the event consumer previously copied arbitrary handler exception text into `_last_error`, which is exposed in the runtime snapshot and dashboard. That could disclose provider payloads, user content, credentials or other sensitive exception details. The consumer now retains only the exception class and a fixed safe description while preserving the timestamp, error counter, worker isolation and queue task completion behavior. The existing fatal-handler regression asserts the sensitive exception text is absent. Tests remain deferred.

**2026-12-24 addressed-chat reply worker fatal-failure isolation — source implemented, untested:** the long-lived reply consumer previously caught only `Exception`; a `BaseException` raised by inference/provider/extension code could terminate its sole worker and strand later addressed-chat replies in the bounded queue. The worker now contains `BaseException`, emits only the exception class in a fixed diagnostic (no exception text, HTTP response body or user/provider payload), and always completes queue task bookkeeping in `finally`. This favors worker continuity and diagnostic privacy over logging arbitrary remote error bodies; richer safe provider error classification belongs in the shared structured diagnostic path. Source commit: `43b15dd5016a5a34a8e91b597afdc33e408ce5d7` (`headless_runtime.py`). Regression tests and runtime acceptance remain deferred; no tests/build/browser/live checks were run.


**2026-12-24 native provider final-boundary authorization revalidation — source implemented, untested:** the native chat, timeout, ban and unban paths previously checked safety settings before provider selection and capability discovery, then called the provider without repeating those checks. Because adapter selection, connection properties and capability lookup are integration code, owner controls or emergency stop could change while that work was in progress. Added a shared fail-closed final-effect interlock and invoke it again after provider capability resolution immediately before each external transport call. The final check re-evaluates the action safety callback, emergency-stop state, action-execution permission, offline mode and (for chat) chat-output permission. A changed/unavailable control blocks transport and records the existing bounded authorization diagnostic. Source commit: `8abce6175f734d74042f45a66caa322a3e5143a9` (`headless_runtime.py`). Regression tests and runtime acceptance remain open; no tests/build/browser/live checks were run.


**2026-12-24 allowlisted Streamer.bot action fatal-failure reservation cleanup — source implemented, untested:** `execute_allowed_action()` previously released its in-flight reservation and reconciled cooldown state only for ordinary `Exception` failures. A fatal `BaseException` during connection/request handling could leave the action permanently marked in-flight, preventing future owner-triggered runs for the process lifetime. The cleanup boundary now handles every `BaseException`, always releases the in-flight reservation, retains cooldown after a request has begun because remote execution may have succeeded, and restores the prior cooldown only for a proven pre-send failure. The original exception is re-raised unchanged. Source commit: `9f78c40b06b853ef53a6593db5926c19c34e3d9d` (`headless_runtime.py`). Regression tests and runtime acceptance remain open; no tests/build/browser/live checks were run.


**2026-12-24 Native Actions timer fatal-failure lifecycle containment — source implemented, untested:** the runtime-owned timer worker previously caught only ordinary exceptions around each tick. A fatal failure from definition storage, safety callbacks, active-job inspection or queue submission could silently terminate the only timer worker. The tick boundary now contains `BaseException`, records only its exception class and continues polling on the next interval. In addition, restarting a NativeActionService could recreate its execution scheduler before starting the timer worker; a fatal timer-start failure previously bypassed rollback and left the new scheduler running despite failed service startup. Startup rollback now handles all `BaseException` failures, marks the recreated scheduler stopped, attempts bounded shutdown, contains cleanup failure while preserving the original startup exception, and never shuts down an injected scheduler owned by its caller. Commits: `action_timer_scheduler.py` `461ef2455c68eeb3b4e9fad0f88a5191a0715c17`; `action_service.py` `e95064ab529c791bdf859bbd90f8fa339c71f365`. Regression coverage and runtime acceptance remain open; no tests/build/browser/live checks were run.


**2026-12-24 Twitch EventSub reconnect handoff cleanup isolation — implemented, untested:** after a replacement WebSocket has completed its welcome, it owns the active EventSub session. A fatal `BaseException` raised while closing the retired socket previously escaped the local cleanup block and incorrectly discarded the healthy replacement, forcing a fresh session and subscription reconciliation. Retired-socket close failures are now contained independently; the replacement remains active and the retired socket is still removed from the shutdown registry. Added an unexecuted regression asserting the replacement session remains connected and no redundant fresh-session reconnect occurs. Source: `9847c317a6c1bcae1d74cc8a62527bdcde003da1`; regression: `5b04e19bc33ef6ec0992aa48ba8a246fa6a7c9f7`. No tests/build/browser/live checks were run.


**2026-12-24 Native Actions executor and observer fatal-failure containment — implemented, untested:** the shared execution engine now contains `BaseException` failures from registered sub-action executors and optional progress observers, converting executor failures into a sanitized failed-step result while keeping UI/telemetry callbacks non-fatal. Execution-history persistence also contains fatal storage failures, updates its degraded-health counters, and logs only the exception class rather than a traceback or arbitrary exception text; a history failure cannot reverse a completed action or terminate its worker. No tests, compilation, build, browser or runtime checks were run per owner direction; exact-HEAD acceptance remains open.

**Outcome:** a reliable application-owned event-to-action runtime works without Streamer.bot.

**2026-12-24 final-boundary fatal transport containment:** review found that native chat and moderation dispatch converted ordinary provider exceptions to an `unknown` delivery result, but a fatal exception (for example `SystemExit`) could escape after the external side effect had potentially occurred. This could kill the action worker and obscure an ambiguous delivery. Chat and timeout dispatch now contain `BaseException` at the final transport boundary and return a sanitized `unknown` outcome explicitly marked not to retry automatically. Added regressions for fatal chat and moderation transports. Source/test committed; execution remains deferred. This closes worker escape at these transport calls but does not replace the remaining per-operation authorization/capability acceptance work.

**2026-12-24 event-consumer worker isolation:** P1 source review found that the event consumer caught ordinary exceptions only. A fatal BaseException from a handler (for example, SystemExit raised by a faulty callback) could terminate the single event-consumer thread after task_done(), leaving subsequent admitted events queued indefinitely with no consumer. The consumer now records the failure, releases the current queue task exactly once and continues processing later events. Added a two-event SystemExit regression verifying the second event is handled while the consumer remains alive. Implementation and regression are committed as source only; tests deliberately remain unexecuted per owner instruction. Next P1 slice: inspect native EventSub reconnect/session handoff and event callback shutdown ordering for stale-session delivery races.

**2026-12-24 EventSub callback isolation:** review of the native EventSub socket worker found that normalized notifications called the application callback directly. If that callback raised a fatal `BaseException`, it escaped `_run()` (which handles ordinary exceptions), terminating the sole transport worker without entering reconnect/recovery. `_handle_frame()` now contains callback failures and converts them to a sanitized transient delivery error, allowing the existing reconnect path to recover. Added a regression proving `SystemExit` is contained and its sensitive exception text is not exposed. Source and regression committed; execution is deferred. Next: continue auditing EventSub session handoff and native provider lifecycle boundaries.

**2026-12-24 EventSub shutdown admission race — implemented, untested:** a decoded notification could race with public `stop()`: the worker might pass its loop condition, decode a frame, then invoke the application callback after shutdown had begun. Added a notification-admission lock shared by callback dispatch and public shutdown. Shutdown now publishes its stop signal while holding that lock; a decoded frame that reaches admission afterwards is discarded. A callback already in progress completes before shutdown is published, preserving a clear ordering boundary. Added a regression for a pre-decoded notification arriving after the stop signal. Commits: implementation `73c19dcb5bcca3d57217abd85d53fbed28948db9`; regression `e1da88365a80ecdda1735efb491a3b29de6066a7`. No tests, compilation or runtime checks were run. Continue with reconnect/session-handoff stale-socket lifecycle review.


**2026-12-24 provider identity dimension completion — implemented, untested:** added immutable ProviderResourceIdentity and ProviderDeliveryIdentity contracts. Resource keys encode provider, platform, account, resource type and provider resource ID; delivery keys encode provider, platform, account and the provider-issued delivery ID. Both use canonical JSON tuple encoding (avoiding delimiter collisions) and reject missing, blank, control-character or oversized identity dimensions. This makes resource identity and delivery identity explicit and distinct from provider account identity and normalized event identity. Existing NormalizedEvent.deduplication_key remains backward-compatible and is not silently reinterpreted; adapters must supply the correct owning account when constructing the new delivery contract. Regression coverage is present but unexecuted. The broader identity/event/capability/delivery contract item remains in progress.

- [ ] Complete provider-neutral identity, event, capability, delivery, error, lifecycle and health contracts.

**2026-12-24 provider lifecycle/health contract integration — implemented, untested:** added `ProviderLifecycleState` and immutable `ProviderHealth` to the provider-neutral contract module. The health contract validates lifecycle operation/state, finite monotonic timestamps, bounded error-class fields and matching provider/platform identity for structured errors; it serializes to the existing dashboard/API dictionary shape. `ProviderRegistry.health_snapshot()` now constructs this contract for every registered adapter, so registry health output is validated at the contract boundary while preserving API compatibility. Added contract tests for valid serialization and invalid state, timestamp and cross-provider error identity. Tests remain deferred; provider lifecycle acceptance remains open.


**2026-12-24 provider lifecycle structured failure diagnostics — implemented, untested:** `ProviderRegistry` now converts adapter lifecycle exceptions into the shared bounded `ProviderError` contract and exposes a structured `last_error_detail` alongside the backward-compatible exception-class field. OS/connection/timeout failures are categorized as retryable `unavailable`; other failures are non-retryable `internal`. Diagnostics contain only provider/platform, category, exception class code, a fixed safe message and retryability—never exception text, traceback or secrets. Successful lifecycle retries clear the structured failure. Added registry regression assertions for both transient transport and internal failure classification. Tests remain deferred; native provider operation and UI presentation acceptance remain open.

**2026-12-24 Native Actions fatal queue-admission claim recovery — implemented, untested:** `NativeActionService._dispatch_event_snapshot()` now releases the current and remaining event/action delivery claims when queue admission raises any `BaseException`, while preserving claims for actions already admitted. Previously a fatal scheduler/extension failure could bypass the `Exception` cleanup and permanently suppress a safe provider retry for actions that never entered the queue. Added a regression that injects `SystemExit` on the second action, retries the same provider delivery and verifies the first action is not duplicated while the second is admitted. No tests, compilation, build, browser or runtime checks were run per owner direction. Exact-HEAD acceptance remains open.

**2026-12-24 Twitch EventSub fatal integration isolation — implemented, untested:** the EventSub worker now contains `BaseException` failures from socket/session integrations at both fresh-connect and reconnect-handoff boundaries, records only fixed safe status text and follows the existing bounded reconnect backoff. Fatal status-observer callbacks are also contained so optional diagnostics cannot interrupt state publication. Socket cleanup remains in the worker `finally` path. Added regressions for a fatal socket-factory failure followed by successful reconnection and a fatal status observer. No tests, compilation, build, browser or runtime checks were run.

**2026-12-24 EventSub fatal socket-close shutdown isolation — implemented, untested:** public shutdown previously caught ordinary socket-close exceptions only. A fatal `BaseException` from the first socket in a reconnect handoff could abort `stop()` before remaining sockets were closed and before the worker join/deadline result was evaluated. Shutdown now contains fatal close failures per socket and continues closing every tracked socket before joining the worker. Added a regression with a fatal first close and a healthy second socket, asserting both are attempted and shutdown completes. No tests, compilation, build, browser or live checks were run; EventSub lifecycle acceptance remains open.

- [ ] Complete provider registry lifecycle, bounded event intake, backpressure, deduplication, reconnect and shutdown behavior.
- [ ] Complete shared identity, variables, permissions, cooldown, rate-limit, RNG, safety, audit and output services.
- [ ] Extend deterministic offline replay across event parsing, policy, trigger routing, queue admission, execution and fake output.
**2026-12-24 native chat transport fatal-failure containment — implemented, untested:** the final provider-send boundaries for event/proactive output, native headless chat replies and Native Actions chat/reply now contain `BaseException`, not only ordinary exceptions. Because a fatal transport interruption can occur after provider acceptance, the headless workers record a delivery failure, emit only the exception class in a fixed safe diagnostic, stop the current output sequence and suppress automatic resend. Native Actions returns an explicit unknown-outcome/no-automatic-retry result so a worker is not terminated and ambiguous sends are not blindly repeated. This extends the existing ban/unban/timeout containment pattern to all three chat-send paths. Regression tests and exact-HEAD execution remain deferred by owner direction; provider delivery acceptance remains open. Commits: `f3110b82bbe2d5343fc0ca256a94464d42f09503`, `7c9c2e17c5edc55c50200ca3db289b52716f08c0`, `90dfef733b2c6a230f26afe22a8ba99180abb5ce`.



**2026-12-24 native Actions moderation fatal-transport containment — implemented, untested:** the Native Actions executor previously caught ordinary exceptions around timeout, ban and unban callbacks but allowed fatal `BaseException` transport interruptions to escape. Each moderation executor now returns an explicit unknown-outcome/no-automatic-retry result, because the provider may have applied the operation before transport failure. Added a regression covering timeout, ban and unban, including sensitive exception-detail redaction. Tests remain unexecuted by owner direction; provider authorization/capability and live acceptance remain open. Commits: runtime executor `f06c9d08ec9ad3c3320f7799b89fdc8bc9162f16`; regression `c54ba65de89a3e243eed5787b6ff6d66b8723e92`.
**2026-12-24 moderation audit post-effect failure isolation — implemented, untested:** the native moderation audit writer runs after the provider transport and previously caught only ordinary exceptions. A fatal audit-store failure could escape after a confirmed ban/timeout/unban and make the worker report an ambiguous handler failure even though the provider returned success. The audit boundary now contains all `BaseException` failures, logs only the exception class through a bounded warning (no traceback or exception payload), and preserves the original transport result. Added a focused regression for a fatal audit-store failure. No tests, compilation, build, browser or runtime checks were run per owner direction.
**2026-12-24 Native Actions safety-callback fatal-failure isolation — implemented, untested:** caller-supplied safety callbacks are now evaluated through one fail-closed helper at admission, trigger dispatch, worker start and executor boundaries. Non-callable callbacks, false/non-true results and every callback exception deny execution; fatal callback errors cannot escape the worker or reach chat/moderation transports. Added regression coverage for fatal direct-submission, normalized-event admission and post-queue/pre-side-effect failures. No tests, compilation, build, browser or runtime checks were run per owner direction. Full per-family authorization/emergency-stop proof remains open.

**2026-12-24 native Action final-boundary fatal authorization isolation — implemented, untested:** the final chat, timeout, ban and unban boundaries invoked their supplied safety callback and checked emergency-stop state directly. A fatal callback/filesystem failure could escape the boundary before transport classification. Added one shared fail-closed check that contains every `BaseException` while evaluating both authorization and emergency-stop state; all four side-effect families now return a permanent blocked result without touching the provider. Added an unexecuted regression with a fatal callback across chat, timeout, ban and unban. This hardens failure containment but does not constitute end-to-end authorization acceptance. No tests, compilation, build, browser or runtime checks were run per owner direction.
**2026-12-24 offline replay overflow-drain correctness — implemented, untested:** the HeadlessRuntime replay harness waited on `Queue.unfinished_tasks`, which tracks only the primary queue. Native provider events admitted to the bounded overflow deque are not represented in that counter, so replay could declare the primary queue drained and fail early while valid overflow events were still being consumed. The harness now waits for semantic completion across every admitted fixture (handled events plus verified duplicate suppressions), while continuing to fail immediately on consumer errors and enforcing the existing bounded deadline. Added an unexecuted regression replaying 90 distinct events with a deliberately slowed consumer, exercising the primary/overflow boundary. No tests, compilation, build, browser or runtime checks were run per owner direction; broader offline replay acceptance remains open.

- [ ] Prove final-boundary authorization and emergency-stop behavior for every supported side-effect family.
- [ ] Prove native runtime startup, operation and recovery with Streamer.bot absent.

**2026-12-24 native Twitch startup rollback hardening — implemented, untested:** the native provider connect boundary now catches fatal `BaseException` failures as well as ordinary exceptions and performs best-effort cleanup of provider registration, queued events, Commands & Redeems workers and Native Actions workers. Each cleanup step is isolated so one fatal cleanup failure cannot prevent later shutdown steps; only exception class names are retained in the runtime's safe error diagnostic, and the original startup exception is re-raised. A failed unregister leaves the adapter registered for lifecycle inspection/retry instead of dropping the only runtime reference. No tests, compilation, build, browser or runtime checks were run per owner direction. Next P1 work remains the shared-runtime final-boundary authorization/emergency-stop audit and exact offline replay expansion.
- [ ] Expose actionable provider, event, queue, execution and output diagnostics.
  - **Implemented — untested (2026-12-24):** diagnostics now treat a connected native provider as sufficient event-provider connectivity; Streamer.bot is explicitly optional when a native provider is connected. Native provider lifecycle state/errors are surfaced with bounded, sanitized provider/platform identifiers, and the overall health calculation no longer degrades solely because the compatibility socket is disconnected. Remaining: event/queue/execution diagnosis coverage and exact-HEAD/runtime acceptance.

**2026-12-24 native provider lifecycle diagnostic presentation — implemented, untested:** the provider registry already emitted structured, bounded `ProviderError` details (category, stable code, safe summary and retryability), but the dashboard rendered only the exception class. The lifecycle panel now displays the structured failure classification and retry guidance while deliberately omitting provider request IDs and all raw exception/response content. Updated explanatory copy and the app.js cache key; added an unexecuted UI contract regression. This advances actionable diagnostics but does not complete the P1 diagnostics task. No tests, compilation, build, browser or runtime checks were run per owner direction.

**2026-12-24 shared runtime chat final-boundary authorization revalidation — source implemented, untested:** source audit found that ordinary runtime chat replies and event/proactive output checked the emergency stop and chat-output permission before provider selection/capability discovery, but did not re-read those controls after adapter integration code ran. A slow or stateful adapter capability accessor could therefore leave a stale authorization decision at the public send boundary. Added `_runtime_chat_final_interlocks_allow()` and invoked it immediately before both generic public chat transports. It fails closed if settings or emergency-stop state cannot be read, if chat output is disabled, if offline mode is active, or if the selected destination changed during discovery. Native Actions chat already has its separate final-boundary check and is unchanged. Source commit: `5dea876177a14ba904eeb849dc694c891729fa9f` (`headless_runtime.py`). Regression tests and runtime acceptance remain open; no tests/build/browser/live checks were run.


**2026-12-24 Native Actions chat destination final-boundary binding — source implemented, untested:** the native Actions chat path already re-read execution/offline/chat-output permissions and emergency stop after provider capability discovery, but did not bind that final decision to the currently configured destination. A destination change during provider discovery could leave the action sending to the stale platform. The shared final-effect interlock now optionally verifies the current `send_platform` equals the outbound message platform; Native Actions chat supplies its explicit destination. Moderation calls remain destination-independent. Commit: `b70c9bcdfc289603893f8b4e75844c608ac76b4c`. Regression coverage and runtime acceptance remain open; no tests/build/browser/live checks were run.

**2026-12-25 final emergency-stop revalidation after settings resolution — implemented, untested:** the Native Actions final-effect interlock previously checked the durable emergency-stop state before calling `settings_provider()`, then returned an allow decision based only on the returned settings. Because settings resolution is an integration callback, it could activate the emergency stop after the first check and leave the final side-effect decision stale. The interlock now re-reads the durable stop state after settings resolution and fails closed if it became active. Added an unexecuted regression whose settings callback activates the stop during the final check. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD concurrent stop/transport acceptance remains open.

**2026-12-25 Native quote-shown event account identity correction — implemented, untested:** the Native Actions Get Quote executor emitted `quote.shown` with `account_id` falling back to `channel_id` and then the synthetic `localcast` label. This repeated the same identity-contract violation previously corrected for `quote.added`: channel/resource identity and a platform label are not authoritative provider-account identity. The event now carries only an explicitly supplied account ID while preserving channel_id independently. Added an unexecuted regression that retrieves a quote with channel-only context and verifies the emitted normalized event does not fabricate account identity. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD quote-event and downstream account-scoping acceptance remain open.

**2026-12-25 Native Twitch account identity propagation — implemented, untested:** a fresh P1 source audit found the compatibility-event bridge reconstructed every native Twitch `NormalizedEvent.account_id` from `channel_id`, despite the provider adapter already owning the authenticated broadcaster account identity. This silently conflated provider account identity with a channel resource and discarded the explicit contract value at the adapter/runtime boundary. The adapter now carries the normalized account ID in every supported Twitch event's metadata (chat, follow, raid, reward, subscription, ad-break and stream lifecycle); the runtime consumes only that explicit metadata value and no longer infers account identity from channel IDs. Missing account identity remains missing. Added regression assertions for adapter propagation. No tests, builds, compilation, browser or runtime checks were run by owner direction; exact-HEAD account-scoped trigger/deduplication behavior and provider lifecycle acceptance remain open.

**Exit gate:** deterministic end-to-end offline replay passes; no Streamer.bot dependency exists in the native path; safety and failure behavior are tested.

### P2 — Complete native Twitch end-to-end support

**Outcome:** accepted Twitch workflows operate through official APIs without Streamer.bot.

- [ ] Verify broadcaster/bot OAuth roles, least-privilege scopes, token storage, refresh, revocation and reconnect.
- [ ] Verify EventSub subscription families, welcome/reconnect/session recovery and malformed/duplicate event handling.
- [ ] Verify native chat input/output, identity lookup and supported lifecycle/reward events.
- [ ] Verify supported moderation operations with role/capability checks, confirmation, audit and final output interlocks.
- [ ] Complete controlled live tests for reconnect, token expiry/revocation, event bursts, duplicate delivery, provider outage and shutdown.
- [ ] Publish exact supported/unsupported Twitch capabilities and required account scopes.

**Exit gate:** documented Twitch workflows pass automated, browser and controlled live acceptance with Streamer.bot disconnected and absent.

**2026-12-24 Twitch Helix stream-ID validation correction — implemented, untested:** source audit found the stream ID control-character regex was over-escaped, so it treated ordinary opaque ID characters such as `x` and `0` as invalid instead of excluding actual ASCII control characters. Corrected the validator to reject U+0000–U+0020 and DEL while accepting normal bounded opaque IDs; added an unexecuted regression with an ID containing both `0` and `x`. This restores valid stream lookup parsing without weakening control-character rejection. No tests, compilation, build, browser or live checks were run per owner direction. Twitch Helix and P2 acceptance remain open.

**2026-12-24 Core While control-flow slice — implemented, untested:** added `logic.while` with live variable/argument re-evaluation, typed equality/inequality and ordered comparisons, optional ignore-case text comparison, bounded iteration count, and shared execution deadline, step and cancellation budgets. Children execute through the existing engine so nested actions and history remain integrated. Added unexecuted regressions for condition re-evaluation and iteration-limit failure. Upstream auto-type and exact serialized compatibility remain open. No tests/builds/browser checks were run by owner direction.

**2026-12-24 Loop-control integration correction — implemented, untested:** reconciled the implementation against the canonical definition allowlist and editor builder. The two loop-control types are now accepted by the versioned schema, editor-created controls carry the required empty config, and the editor documents their lexical While requirements. Added schema regressions. The prior execution-engine and nested propagation changes remain untested; acceptance is open.

**2026-12-24 Core Loop Break/Continue slice — implemented, untested:** added lexical loop frames to `logic.while`; `logic.loop-break` exits the nearest active While and resumes its parent sequence, while `logic.loop-continue` skips remaining iteration steps and re-evaluates the condition. Both reject use outside a loop and accept no config. Nested While frames isolate control signals. Added unexecuted regressions. Native semantics only; exact upstream serialized contract and acceptance remain open. No tests/builds/browser checks were run by owner direction.

### P3 — Complete Native Actions parity

**2026-12-25 Native quote deletion confirmation and safety gate — implemented, untested:** `quote.delete` definitions now require the exact `DELETE QUOTE` confirmation token, the editor exposes an explicit destructive confirmation checkbox and warning, and execution rechecks the shared final runtime safety interlock immediately before mutating the quote store. Added an unexecuted schema regression for missing, incorrect and extra confirmation fields. No tests, compilation, build, browser or runtime checks were run.


**2026-12-25 Native membership-group clear editor — implemented, untested:** the native Actions editor now exposes `membership.group.clear`, loads the provider-neutral membership-group inventory into a selector, preserves unavailable saved IDs, and requires a separate destructive confirmation checkbox before serializing the exact confirmation token. The editor warns that this clears only application-owned membership groups, not Streamer.bot-managed groups. No tests, builds, compilation, browser or runtime checks were run by owner direction.


**2026-12-25 Native membership-group clear action — implemented, untested (native editor integrated):** added a bounded `membership.group.clear` native action over the provider-neutral membership store. The validated definition requires a stable group ID and exact `CLEAR GROUP MEMBERS` confirmation. Execution rechecks the final runtime safety interlock before clearing and before publishing `membershipGroupCleared` / `membershipGroupRemovedCount`. The parity matrix records it as a native analogue only; imported Streamer.bot group selector and editor parity remain open. No tests, compilation, build, browser or runtime checks were run by owner direction.


**2026-12-25 membership-group clear API — implemented, untested:** added an atomic, revision-checked `MembershipGroupStore.clear_members()` operation and an authenticated `/api/v1/membership-groups/members/clear` endpoint. The endpoint requires explicit `CLEAR GROUP MEMBERS` confirmation, records a privacy-minimized audit event and returns the removed-member count; empty clears do not create a needless revision. Added an unexecuted regression for removal, idempotency and stale revisions. This improves the provider-neutral membership-group service, but does not claim imported Core sub-action/editor parity. No tests, compilation, build, browser or runtime checks were run by owner direction.


**2026-12-25 Native Points ledger-chain integrity — implemented, untested:** `PointsStore._validate()` now verifies append-only per-user balance history instead of checking ledger rows only in isolation. It validates canonical persisted balance identities, checks every subsequent ledger balance against the previous balance plus its delta, bounds the inferred opening balance, requires every materialized balance to have a ledger chain, and requires the current balance to equal that chain's latest balance. Contradictory or orphaned balance/ledger records now fail closed during load rather than being exposed as trusted points state. Definition resets remain compatible because their zeroing entries continue each user's existing chain. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD legacy-store compatibility and corruption-recovery acceptance remain open.


**2026-12-25 Native Log Verbose level — implemented, untested:** `log.write` now accepts the documented Verbose level in addition to Debug, Information, Warning and Error. The runtime registers Verbose as Python logging level 5 (below DEBUG), the definition schema accepts it, and the editor exposes it. Updated the parity matrix and contract-gap review. The destination remains the application logger rather than Streamer.bot log files, so destination/configuration parity is not claimed. No tests, compilation, build, browser or runtime checks were run per owner direction.

**2026-12-24 Native Actions Windows-style file path normalization — implemented, untested:** the sandboxed file read/write executor and definition validator now normalize a single Windows directory separator (`\\`) to `/` before splitting the relative path. Previously the file-operation path used a two-backslash match, so ordinary `folder\\file.txt` input was treated as one filename on Linux rather than a nested path; the presence-check path already handled the single separator correctly. This aligns file read/write behavior with the existing sandbox path contract without permitting absolute paths, drive prefixes or traversal. No tests or runtime checks were run per owner direction; exact-HEAD acceptance remains open.


**2026-12-24 Native Actions queue-control sub-actions — implemented, untested:** added `queue.pause`, `queue.resume` and `queue.clear` to the shared execution registry and editor. Pause/resume accept a named queue or `all`; clear cancels pending work only (never interrupts running jobs), supports a named queue or all queues, and records cancellation in the durable invocation journal. Journal failures preserve in-memory cancellation and mark scheduler persistence degraded. Definitions validate queue identifiers and reject unknown fields. Added scheduler, service and schema regressions. No tests, compilation, build or browser checks were run per owner direction; broader Streamer.bot queue-action parity remains open.


**2026-12-24 Native Actions stop-flow control — implemented, untested:** added a native `flow.stop` step that ends the current action normally, skips all remaining siblings (including nested descendants), and propagates through nested groups to stop the root action. The step accepts no configuration, is exposed in the Actions editor, records skipped work in execution history, and resets its invocation-local stop signal so reusing an execution context cannot leak control state. Added execution and schema regressions for top-level/nested stopping, skipped history, invalid configuration and context reuse. No tests, compilation, build or browser checks were run per owner direction; broader flow-control parity remains open.


**2026-12-24 Native Actions sandboxed file/folder existence — implemented, untested:** added native file.exists and folder.exists steps using a runtime-owned data/action-files root. Both set an execution-local boolean result variable, defaulting to fileExists/folderExists. The definition schema rejects absolute, drive-qualified, dot/parent traversal, control-character and unknown config values; the execution boundary independently validates and resolves paths and rejects targets outside the sandbox. The editor exposes path/result-variable controls and explains the sandbox. Read-only checks are permitted in offline-safe actions. The standalone deterministic replay engine receives an isolated temporary file sandbox. The Core parity matrix now records these two bounded analogues and retains the remaining four File I/O operations as unsupported. This is intentionally not arbitrary host-path compatibility. Source commits: schema 9051dfa, executor cf1e938, runtime sandbox e5c0862, editor 9081943/0eb98dd, replay 41243b8, normalization/offline policy 0e4f293/8e69e25; regressions 8eb5d75, 364263b, e98d01c; parity record a7a81ec. Tests and UI checks were not run per owner direction.

**2026-12-24 Native Actions atomic file-write publication — implemented, untested:** the native `file.write` executor previously wrote directly to its destination, so interruption during a replace could leave a truncated/partial file. Writes now stage bounded UTF-8 bytes in an adjacent temporary file, flush and fsync it, then atomically publish with `os.replace`. Append is serialized by a service-local lock and uses a bounded read/modify/replace so it also avoids partial destination writes; existing symlink/non-regular append targets fail closed, and temporary files are cleaned up on failure. The 1 MB resulting-file limit remains enforced. Source commit: `6996cb91327ee2818cdcb6041586cb132509990c` (`action_service.py`). No regression tests, compile, build, browser or runtime checks were run per owner direction. Residual risk: path-component symlink races and cross-process append coordination are not yet eliminated; those remain explicit file-I/O hardening work, and acceptance is open.


**2026-12-24 Native Actions scoped argument assignment — implemented, untested:** added `argument.set` as a native Core argument-family operation. The validated action schema accepts a bounded argument name and JSON-compatible value; the execution argument stack updates only its current frame, preserving caller/parent frames and nested-action isolation. The NativeActionService registers the executor, permits it in offline-safe definitions, and the Actions editor exposes the operation with configuration guidance. The Core parity matrix now records this as a native analogue, not proven upstream compatibility. Regression coverage added for frame-local mutation, nested frame isolation, invalid values and schema rejection. Implementation commits: argument stack `d03c1d7895b050a13b6a661c9c8d81febadfc1b4`; schema `144df8f7c641efa8f5a6a90b54e0d0ef1b8cfc41`; runtime `9bfbc45dd6e42f35df3b55164c898a7b1ed388f3`; editor `cd56dd60e2be77ed5d0c6c3b334508665f5216fa`, `4bc8dfc7369d16cf9927f4400459af4703741ed6`; parity `c3f0f4e5394a24deb6a1fd3e26f05612f264614c`; regressions `62a61eac84bce9094f107eaf3fb475afee8868d9`, `72924fcc9c9594880b3e06a3752a85d938f9d672` (fixture correction `5c2d8869a16395103d1f820b8a6aeeb9c8fb78b8`). No tests, builds or browser checks were run per owner direction.

**2026-12-24 Native Actions indexed file-read outputs — implemented, untested:** closed the documented Core file-read indexed-output gap without removing the existing native aggregate results. `file.read_lines` now writes each parsed/typed line to `<variable_name>0...` while retaining the array, `fileFound` and `lineCount`. `file.read_random_line` now writes the selected values to zero-based numbered suffixes, and emits matching `<variable_name>Number...` variables with zero-based source indices; its existing aggregate and indices arrays remain. Both parity references now record the native mapping. No tests, compilation, build, browser or runtime checks were run per owner direction. Exact upstream defaults, random selection and coercion edge cases remain open. Implementation commits: `cadd1ebd1370bbe03b4c4d7f7cc8027c65ce2809` (runtime and parity/status documentation), `2e859b432b940e67c809ef6e6b56f8584f52b83e` (preserve multi-line random aggregate output while adding indexed aliases), `6f58c781f3a633683ca57d67066402b85620a87c` (bound indexed variable-name lengths). Files: `action_service.py`, `action_definitions.py`, `reference-material/CORE_SUBACTION_PARITY.md`, `reference-material/CORE_FILE_GLOBAL_CODE_CONTRACT_GAPS.md`, `docs/V2.0_FEATURE_STATUS.md`, `ROADMAP_V2.0.md`.



**2026-12-24 Native Actions Sub-Action State and Weight — implemented, untested:** added Set Sub-Action State (Enabled/Disabled/Toggle) and Set Sub-Action Weight, with recursive stable-ID resolution across nested branches and atomic revisioned persistence. Weight updates the existing random-group weight value (bounded integer 1–1,000,000). Editor selectors, Core parity and contract-gap documentation updated. Exact imported selector mapping, fractional weight precision and in-flight snapshot semantics remain open. No tests/builds/browser/runtime checks were run per owner direction.

**2026-12-24 Native Actions Action State operations — implemented, untested:** added Get/Set Action State and Get/Set Action Group State native analogues. Reads return boolean or documented 0/1/2 group state plus enabled/disabled ID lists. Mutations update the versioned definition store atomically; group Toggle inverts each member's effective current state. Editor controls and parity/gap documentation updated. Exact upstream selector serialization and in-flight invocation semantics remain open. No tests/builds/browser/runtime checks were run per owner direction.

**2026-12-24 Run Action execution modes — implemented, untested:** `action.run` exposes Run Action Immediately (default true). Inline mode returns child-local variables after successful completion; independent mode submits the nested definition snapshot to its configured queue and returns after admission using an isolated context. Exact imported source-selector/queue serialization and upstream variable-collision semantics remain open. No tests/builds/browser checks were run per owner direction.

**2026-12-24 Native Actions Read Specific Line contract completion — implemented, untested:** `file.read_line` now uses the documented `line` output and line 1 defaults, exposes configurable `fileFound`, and sets it false for a missing file versus true for an existing file even when the requested line is out of range. The editor and parity/gap documentation reflect this behavior. Arbitrary host paths remain intentionally unsupported. No tests, builds, compilation, browser or runtime checks were run per owner direction.


**2026-12-25 Native Custom Event workflow — implemented, untested:** added `event.custom` and `custom.event` trigger support. The action validates a bounded event name, optionally resolves `%name%` using execution variables before action arguments, and emits a normalized local event through the same safety-checked router and queue path as provider events. Exact-name trigger matching is bounded by an eight-level custom-event recursion guard. Schema, runtime executor, trigger catalogue, editor, palette/cache, parity matrix and feature status updated. Commits: schemas `d366af1963cc4aca73311cdc4c309a2349f003e5`, router `2bb35fad2d4e9eb0686307df136cd5e9dbd30dd7`, runtime `f8d6c3ac3430c39f0325eb253a6dc0a73a9c40dd`, catalogue `9c395fe736c1f5f646c04954f211dd1bd8cdfbca`, editor `26d9d8275328541d777a667668d4ed60c8f145d5`, palette/cache `fd3f3814ba0912cce632445f5fee0264ead108db`. Native mapping does not implement Streamer.bot C# custom-code integration. No tests, builds, compilation, browser or runtime checks were run per owner direction.



**2026-12-26 Native Actions Twitch public-profile freshness cache — implemented, untested:** closed the remaining bounded-cache gap in the P3 Twitch public-profile action. TwitchHelixClient.get_user_profile() now uses a process-local LRU cache keyed by case-folded login and immutable user ID, with a default 30-second positive TTL, a five-second negative/not-found TTL, and a 256-entry default capacity. Cache capacity and TTL are validated; cache entries expire using a monotonic clock; successful profiles populate both selector aliases; failed, malformed, unauthorized and rate-limited requests are never cached; and an explicit clear method supports refresh workflows. The batch get_user_profiles() API remains uncached so callers requesting batches retain direct freshness semantics. Added focused regression coverage for alias hits, explicit clearing, expiration and invalid configuration. No tests, compilation, build, browser or live Twitch checks were run by owner direction.

**2026-12-26 Native Actions comment annotation color — implemented, untested:** added an opt-in six-digit `#RRGGBB` accent to editor-only Comment sub-actions. The schema validates the color, the editor persists it and renders a left-edge accent without affecting execution or history, and the Core parity/gap documents distinguish this native presentation extension from unverified upstream Color serialization. No tests, compilation, build, browser or runtime checks were run per functionality-first direction.

**Outcome:** users can build and run the agreed core automation workflows natively.

- [ ] Audit the supplied reference archive and current source into one canonical trigger/sub-action/argument parity matrix.
- [ ] For every matrix row, record native status, provider requirement, schema, permission, test evidence and unsupported reason.
- [ ] Complete agreed core trigger, sub-action, argument, variable, condition and flow-control families.
- [ ] Complete nested/reusable actions, editor organization, undo/redo, import/export, backup/restore and revision-conflict handling.
- [ ] Verify queue fairness, worker isolation, retries, cancellation, timeouts, concurrency, timers and shutdown under load.
- [ ] Browser-test create/edit/reorder/duplicate/group/undo/redo/import/export/restore and failure recovery.
- [ ] Run controlled live acceptance for each advertised provider/action family.

**2026-12-24 Native Actions Twitch subscription subtype filters — implemented, untested:** the native EventSub adapter already normalized new subscriptions, gift subscriptions, resubscription messages and subscription endings, but a generic subscription trigger could not select exact subtypes. Added a bounded, unique allow-listed `event_types` filter, exact subtype matching in the router, multi-select editor configuration and subtype-aware synthetic preview. Existing tier/gift filters remain compatible. Added schema and routing regression cases. No tests, compilation, browser or live EventSub checks were run; provider acceptance remains open.

**2026-12-24 Native Actions Twitch redemption-status-update trigger — implemented, untested:** the native EventSub adapter and runtime already normalized and dispatched `channel.reward_redemption_update`, but the Native Actions definition schema, trigger router, catalogue and editor did not expose a matching trigger. Added a distinct trigger family with the same bounded reward/status/cost/user-input filters as new-redemption triggers, exact event-family matching, editor configuration and synthetic preview. This lets actions react to fulfillment/cancellation updates without conflating them with initial redemption events. Added schema/routing regressions. No tests, compilation, browser or live EventSub checks were run; broadcaster authorization and live acceptance remain unverified.

**2026-12-24 Native Actions Twitch ad-break trigger — implemented, untested:** closed a source-level parity gap between the already implemented native Twitch `channel.ad_break.begin` EventSub subscription/normalizer and the Native Actions trigger system. The trigger is now accepted by the versioned action-definition schema, appears in the trigger catalogue and editor, supports optional platform/broadcaster/requester identity filters, routes only the normalized ad-break event family, and is available in the synthetic no-execution trigger preview. The catalogue explicitly documents the required broadcaster `channel:read:ads` grant; the provider remains unavailable until that grant is approved. Added schema and routing regressions; no tests, compile, browser or live-provider checks were run by owner direction. This is one completed trigger family, not completion of the P3 parity matrix or Twitch live acceptance.

**Exit gate:** every agreed core workflow is mapped and accepted; unsupported capabilities are clearly disabled and documented; no 1:1 parity claim exceeds evidence.


**2026-12-24 Get Random Number editor parity — implemented, untested:** the existing `random.number` runtime already supported inclusive integer Between and Next Float modes, including the `randomFloat` / `randomPercent` outputs, but the Actions editor exposed only integer bounds. The editor now exposes both modes, hides bounds for float mode, and documents the built-in outputs and optional destination variable. Canonical parity and contract-gap references now reflect the implemented native behavior; imported source serialization/defaults and exact percentage rounding remain unverified. No tests/builds/browser/runtime checks were run per owner direction.

**2026-12-24 Core Delay random-range support — implemented, untested:** extended the existing cancellation-aware `delay` action with optional inclusive random integer milliseconds between `milliseconds` and `to_milliseconds`. Schema/runtime validation bounds both endpoints to 0–3,600,000 ms and requires the upper bound when random mode is enabled. The editor exposes the toggle and upper bound; existing fixed-delay definitions remain compatible. Updated the canonical parity matrix and detailed contract-gap review. No tests/builds/browser/runtime checks were run per owner direction; fractional timing and exact imported source-field mapping remain open.
**2026-12-25 Native Actions local signal workflow — implemented, untested:** added `signal.send` and `signal.wait` backed by a bounded process-local FIFO broker. Names/payloads are validated, queued signals have global/per-name capacity and 30-second TTL, non-queued sends require a registered waiter, waits are cancellation-aware and limited to 30 seconds, and payload keys become execution variables with configurable overwrite protection. The service clears retained signals during shutdown. Schema validation, editor palette/configuration, canonical parity and detailed contract-gap records were updated. Files: `action_local_signals.py`, `action_definitions.py`, `action_service.py`, `web/index.html`, `web/assets/js/app.js`, `reference-material/CORE_SUBACTION_PARITY.md`, `reference-material/CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md`, `docs/V2.0_FEATURE_STATUS.md`. Commits: broker `abbff1b`, schema `98b9694`, executor `175f214`, rendezvous correction `109cedc`, shutdown cleanup `ddcd59a`, editor `be77d72`, palette `e887837`, cache `9980384`, parity `7d0bfdb`, contract review `d5860a1`, status `e40518e`; Core-contract corrections: schema `fa4306c`, executor `03af019`, editor `4a252d7`, parity `72d67cb`, contract review `9437185`, status `c817f0f`, timeout-abort fix `53b030b`, final contract/status corrections `ab9ef23`, `8fdf277`, `d0bda9b`. No tests, compilation, build, browser or runtime checks were run, per owner direction. Exact upstream explicit argument-list serialization, collision semantics and multi-waiter acceptance remain open.

**2026-12-25 Native Actions durable quote workflows — implemented, untested:** added `QuoteStore` plus `quote.add`, `quote.delete`, `quote.get` (random/specific) and `quote.count`. The store uses monotonic non-reindexed IDs, bounded metadata/text, a cross-process lock file, atomic replacement and file/directory fsync; reads validate schema, size, regular-file type and permissions. Add uses execution caller metadata and writes the documented output variables; delete writes success/error; get returns quote metadata; count is independent of the highest ID. Added schema validation, runtime executors, editor/palette/cache updates, parity and contract-gap documentation. Files: `action_quotes.py`, `action_definitions.py`, `action_service.py`, `web/assets/js/app.js`, `web/index.html`, `reference-material/CORE_SUBACTION_PARITY.md`, `reference-material/CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md`, `docs/V2.0_FEATURE_STATUS.md`. Commits: store `8ed6847`, schema `3cd50f2`, executor `b3956b0`, interpolation correction `40806c1`, editor `e5fdff7`, palette/cache `0da9fad`, process-lock hardening `653d8bf`, directory hardening `28bf1c7`, parity `31c8f0f`, contract review `644fc0e`, status `335cd02`, parity-summary reconciliation `b5966b6`. No tests, compilation, build, browser or runtime checks were run per owner direction. Exact provider metadata mapping, locale date formatting, no-result output parity, deletion authorization/confirmation and the Quote Added trigger remain open.

### P4 — Complete native Commands & Redeems

**2026-12-25 Commands & Redeems global dispatch-health summary — implemented, untested:** the workspace now renders the global dispatch worker lifecycle/health, pending queue depth, contained worker-error count, history persistence state and durable dedupe state next to discovery/profile readiness. Status values are allow-listed and malformed/missing values display as unknown; the UI exposes no exception text, delivery IDs, fingerprints, account IDs or filesystem paths. Per-profile counters/readiness remain unchanged. Implementation commits: HTML `ff6b508e1b908bfd4516727e7d9dfbf97a8e3c47`; JavaScript `604c299304de77798cebbdc21c33be42016dae9e`; implementation note `ccfa138abd20520b79931ad29a04fbdd85e990e4`. No tests, syntax checks, browser, build or runtime checks were run per owner direction; exact-HEAD API payload, accessibility and live-state acceptance remain open.

**2026-12-25 Commands & Redeems history-file read hardening — implemented, untested:** the durable dispatch-history reader now opens the history path with no-follow/non-blocking flags where supported, requires a regular single-link file, enforces the 2 MiB limit from file metadata and during bounded reads, and on POSIX requires current-user ownership with no group/other permission bits. This prevents symlink traversal, hard-link substitution, special-file blocking and oversized reads before JSON parsing. Added unexecuted regressions for symlink, hard-link and oversized history files. Existing history schema, retention and privacy-minimized records are unchanged. No tests, compilation, build, browser or runtime checks were run by owner direction; cross-process writer coordination and exact-HEAD filesystem acceptance remain open.


**2026-12-25 Commands & Redeems documented event boundary hardening — implemented, untested:** the Streamer.bot `Command.Triggered` adapter now accepts only exact built-in event/user dictionaries, exact string property names, exact built-in strings/integers/booleans and exact typed role/subscription values. Text validation rejects DEL and unpaired Unicode surrogates before normalization/redaction. Previously Python subclasses could execute overridden behavior at this provider boundary, and surrogate text could survive normalization into later UTF-8 serialization. The documented field allowlist, privacy redaction and provider command-label matching semantics are unchanged. Added regressions for surrogate/DEL/string subclasses, container subclasses, non-string keys and numeric/boolean impostors. No tests, compilation, build, browser or runtime checks were run by owner direction; exact-HEAD provider event compatibility remains open.



**2026-12-25 Commands & Redeems delivery-identity UTF-8 boundary — implemented, untested:** the native dispatch service now validates provider delivery IDs centrally as exact built-in strings, bounded to 256 characters, canonical (no surrounding whitespace), and free of controls, DEL and unpaired Unicode surrogates before deduplication or queue admission. Context serialization now catches strict UTF-8 encoding failures and returns the stable `invalid_context` result instead of allowing `UnicodeEncodeError` to escape a provider callback/worker boundary. Added regressions for surrogate delivery IDs being rejected before durable dedupe claims and malformed context being rejected without queue admission. No tests, compilation, build, browser or runtime checks were run by owner direction; provider callback and malformed-Unicode acceptance remain open.



**2026-12-25 Commands & Redeems stale workspace response isolation — implemented, untested:** rapid profile selection could allow a slower per-item detail request to finish after a newer selection and overwrite the editor with the wrong profile. Dispatch-history requests had the same race and could replace a newer profile/filter/page view with stale results. The workspace now uses monotonically increasing selection and history-load tokens, ignores superseded responses before mutating editor/history state, and suppresses obsolete error messages. This is presentation/request-order isolation only; it does not change dispatch or persistence semantics. No browser, test, build or runtime checks were run by owner direction; rapid-selection and overlapping-history acceptance remain open.



**2026-12-25 Twitch reward-role authorization identity binding — implemented, untested:** native reward permission lookup now validates the OAuth token subject as a bounded numeric Twitch user ID and, for subscriber/VIP queries, requires it to equal the connected broadcaster account ID before calling Helix. A different connected account with the same scope can no longer be treated as the broadcaster's authorization context. Moderator lookup remains bound to its dedicated moderator grant and scope. No tests, compilation, build, browser or live-provider checks were run per owner direction; exact role-authorization acceptance remains open.

**Outcome:** command and reward workflows are native, safe and use the shared runtime.

- [ ] Complete command/redeem discovery, workspace, editor, search, status and per-item diagnostics.
- [ ] Complete stable platform/account/profile identity and per-item create/read/update/delete.

**2026-12-24 implementation — provider/account-scoped profile identity and item CRUD:** profiles now derive provider, account, resource and identity-scope metadata from stable Twitch broadcaster-scoped or Streamer.bot identities. Persisted metadata is checked against the ID and cannot be client-spoofed. Legacy unscoped profiles remain visible as disabled drafts and cannot be re-enabled until recreated/migrated under a scoped identity. Added a per-item authenticated read endpoint; existing optimistic-revision save/update and delete endpoints complete the CRUD surface. Workspace selection now fetches the individual profile and displays its provider/account scope, and blocks enabling an unscoped legacy draft. Regression coverage added for Twitch/Streamer.bot identity derivation, metadata tampering, legacy disablement, CRUD reads and enabled legacy rejection. Commits: identity 933929368b3e3f3922d36abbfa5bd69dbf2aa4b5, item read API 56f4b1c6697fccd230e15fd4ac5db88094711d40, query routing fix ff0debb7d04acdcbd7db06da59622276bd582e1b, workspace 9aebcc7f3877def26683685259eb10adc722ce94, tests b9c8c039814755f5000ea548e39e1d4fe2e45779, persisted identity validation e76187e072142a81db96bb9563b3f0ab6f3791cc, legacy fail-closed 0ab9ab1cd07d7bf408e5e4e22c2eeff33e3494d3, legacy regression 7b7ae9157c7da5596ed67e5ee1aa4d054cce8477, tamper regression a32fed251fa301853272853bc199d6a02bf42fe3. **Implemented — untested** by owner direction; no tests, browser checks or live provider calls were run. Existing legacy profiles are not automatically rewritten to a new broadcaster identity; they require deliberate recreation/migration. Remaining P4 work includes command discovery/status UX and documented invocation identity, full preview parity, permission/cooldown/retry/output-control acceptance, reward redemption pagination and EventSub lifecycle reconciliation, legacy migration with backup/rollback, and end-to-end acceptance. AI-prompt and allow-listed typed built-in handlers are now implemented in the native dispatch path; their tests remain unexecuted.

- [ ] Complete command matching and invocation identity using documented provider contracts.
- [ ] Complete reward discovery and redemption lifecycle only where official provider contracts support it (redemption add/update EventSub and cursor-paginated list/status mutations are implemented; live lifecycle acceptance remains open).
- [ ] Complete fixed responses, templates, AI prompts, typed handlers, RNG, preview and safe context separation.

**2026-12-24 native Commands & Redeems preview context and eligibility — implemented, untested:** the preview endpoint now accepts bounded operator-supplied viewer name, stable user ID, command input and a constrained Twitch role set. It reports a read-only eligibility snapshot using the shared dispatch gate, including disabled/observe-only state, permission evidence, profile/per-user cooldown, in-flight work and rolling rate limit. Added `DispatchGate.inspect()` which shares admission policy but never reserves, commits, prunes or otherwise mutates dispatch state. The workspace exposes context controls and displays eligibility separately from generated response and simulated RNG. Elevated reward permission remains `permission_unverified` in preview rather than making an authenticated Helix role lookup; actual dispatch still performs the trusted provider check. Commits: gate `a132d760c52698974ffb4b126295bb6a3dfefd5e`; gate tests `c01bc7e46ae2c8ecd89597929f1fe84c101922f1`; runtime `fae15be206efdcd0ef7e40da23894e066c3a8d89`; API `55f7707562124d0084e6958c1f382ce3a32461de`; context UI `bdfdfbdb5fd74da2702e3b2962b5955644bdd78c`; UI behavior `113fd53b73e57015c047e1218f10a42cd9bcaf5d`. Regression for runtime read-only behavior added; tests and browser checks not run. Remaining P4 preview gap is exact provider-side reward-role eligibility and full live-event acceptance.


**2026-12-24 native AI response preview — implemented, untested:** the Commands & Redeems preview previously showed only the configured AI prompt and sample context, not the response that the runtime would generate. Added a no-output runtime preview path that uses the same trusted creator-instruction boundary, JSON-encoded untrusted event context, model selection, generation settings, inference timeout and 400-character response bound as native dispatch. The authenticated preview route now invokes local inference when the runtime is initialized and returns the generated response plus its prospective chat chunks; it never invokes a provider transport. If the runtime is not initialized, it explicitly reports that inference was not performed. Added regression coverage for actual inference, prompt/context separation, simulated RNG and no-send result. Commits: runtime `8ac8e6fd5f0cf86477bbde7a27fd37d098f1b876`; route `6d81228c271c9bcd5a631997d52c56d5db2df5d1`; test `669bcc63c0063ce577c2cd81630c1100760ff4ac`. Tests and browser checks remain unexecuted. Remaining preview parity includes operator-provided context and live role/cooldown eligibility explanation; preview is response-generation parity, not a promise that a real event will pass policy.

- [ ] Complete permissions, roles, cooldowns, per-user cooldowns, rate limits, retries and output controls.
**2026-12-24 durable retry correction — implemented, untested:** native dispatch previously released its in-memory queue fingerprint after a pre-handler RNG failure, but left the durable provider-delivery claim in place. With the production durable ledger configured, a transient `rng_unavailable`/`rng_failed` result therefore could not actually be retried with the same provider delivery ID, contradicting the existing retry contract. Dispatch now releases the durable claim first for these explicitly pre-handler retryable outcomes, then releases the in-memory fingerprint. If durable release fails or cannot be confirmed, both claims remain retained, dispatch returns `durable_dedupe_release_failed`, marks persistence degraded, and records the failure as a first-class history/diagnostic outcome. Added regressions for successful same-ID retry after RNG becomes available and fail-closed behavior when durable release fails. Commits: service `d982df1f46bb179f2c38b0d408c644d01136d0aa`; regressions `b8ba2711097d825628560663ec87619a2b4b0aae`; failure classification `0a3dba13743b20812f164af32f28565d17e69570`; history schema `6ec2373881c472e10259661f29d734da44dce132`. Tests remain unexecuted per owner instruction.

**2026-12-24 Commands & Redeems worker shutdown deadline hardening — implemented, untested:** `NativeDispatchService.stop_workers()` accepted NaN/infinite timeouts and could pass values above the platform thread-join limit to `Thread.join()`. It now rejects booleans, negative values, non-numbers and non-finite floats, and clamps very large finite deadlines to `threading.TIMEOUT_MAX`. Added regression coverage for invalid/non-finite values and oversized finite integers. Commit: implementation `bac3c218e68e3621701a667e20e690c3f3c60c5e`; tests `1b686b383d6a485668691cded99c27d37231bbd3`. Tests remain unexecuted.

- [ ] Verify duplicate/replayed events, redeemer attribution, reconnect, queue saturation and emergency stop.
- [x] Migrate legacy definitions as disabled drafts and compare imported data before enabling. (Source implementation complete; tests and operator acceptance pending.)
- [ ] Retire `streamerbot-command.py` only after native parity, migration and one-response acceptance.

**Exit gate:** accepted command/redeem workflows function natively with no legacy Python passthrough and no mandatory Streamer.bot.

**2026-12-24 native Twitch command/reward execution slice — Implemented, untested:** native Twitch chat-message EventSub events now enter the Commands & Redeems queue using the documented EventSub delivery ID. Commands match exactly one saved command profile by case-insensitive command label; reward redemptions match only the account-scoped canonical profile ID `twitch:<broadcaster-id>:redeem:<reward-id>`; command profiles likewise require `twitch:<broadcaster-id>:command:<command-slug>`. Both build bounded typed context and use the shared eligibility gate, cooldown/rate limit, persistent event RNG and managed consumers. Fixed-template profiles render through the safe placeholder renderer and send through the active native Twitch adapter under the final chat-output, live-session, offline-mode and emergency-stop interlocks. Long responses are chunked; any ambiguous or failed chunk terminates the response without replaying earlier chunks. Matched commands/redeems bypass the generic event/chat reaction path to avoid a second response. Missing/ambiguous identities fail closed; non-fixed-template modes are explicitly rejected until their execution handlers are implemented. Native chat role/badge evidence is now normalized for subscriber, VIP, moderator and broadcaster command permissions; reward elevated-role checks now use authenticated Helix lookups because the redemption payload does not carry equivalent badge evidence; live authorization acceptance remains open. Added service regressions for EventSub delivery identity, exact command matching, canonical reward identity, no display-name fallback and unsupported modes. Commits: service `f0293d196546de8721fee9ed30fb0f9fa4bd5fcc`, runtime wiring `443b35b949d11c0b1263bad9a5ba584f3730b4a9`, test coverage `03d3d29b05dee76158902054e275d016b65d7d3e`, mode guard `d1077147b84c7595226623efe2d1898ab90fe99c`, runtime output `0d0d31c848acafcd1ab5d59730fe72fdb77910b9`, lifecycle/generation corrections `e18cbd0c3e5f396ec357ce0f29febcf8c010c786`, `068e2290519268fd8ed0cd1eccd83fce47ba0cb2`, `e753df33fcb4e3bbf2b813b6c68a413a70601324`, `c1070e24a4e1c7e3010bb475acf7a34dc6d03e56`, duplicate-response correction `72f497ae7414c071fa477fab803229c8f1d32633`; service docs `2ceeb66beae08da8a27774f785d242b5411dc6a4`. Tests not run by owner instruction. Remaining P4 work: AI-prompt and typed built-in handlers, live role/badge acceptance, profile account scoping and CRUD/workspace diagnostics, reward discovery lifecycle, preview, migration and end-to-end acceptance.



**2026-12-24 Commands & Redeems throttle-clock validation — implemented, untested:** `DispatchGate.reserve()` accepted NaN and infinite monotonic timestamps because it validated only the timestamp type. Those values could enter cooldown and rolling-rate-limit state and make subsequent eligibility comparisons unreliable. The gate now rejects non-finite timestamps as `invalid_policy` before acquiring a reservation. Added regressions for explicit NaN/positive-infinity/negative-infinity timestamps and non-finite injected clock outputs; the tests also verify invalid input does not poison later valid admission. Commits: implementation `20b3d95d0d0266f2cc784b54817180d762e4d676`; regressions `6d4f91182944ed79e4e2554b8805d74e5cb8f188`. Tests remain unexecuted per owner instruction. Next P4 implementation gap: provider-side reward-role eligibility and controlled live-event acceptance remain open. The durable dedupe persistence boundary has now been hardened as recorded below.

**2026-12-24 Commands & Redeems per-profile readiness diagnostics — implemented, untested:** the authenticated workspace API now computes a read-only readiness record for each saved command/redeem profile. It reports blocked/disabled/attention/ready status, stable identity scope and account alignment, current resource discovery, enabled/observe-only state, output-provider verification warning, runtime/worker availability, degraded history and the last privacy-minimized dispatch outcome. The workspace shows the readiness state in each list row and the selected profile identity panel, including actionable diagnostic reason codes. This is explanatory only: it does not reserve dispatch capacity, perform provider role checks, mutate profile state or promise a live dispatch will pass admission. Commits: API `f318560062bd1b66df88736afe7b566d16931294`; workspace `1c148495498defc40594ecee6b93548516c2b998`. No tests, compilation or browser checks were run. Remaining P4 work: complete documented invocation identity, full live role/cooldown/retry/output-control acceptance, reward EventSub reconnect/revocation/replay acceptance, legacy migration acceptance and native parity.

**2026-12-24 Commands & Redeems reward lifecycle workspace diagnostics — implemented, untested:** the workspace now polls the existing privacy-minimized redemption sync snapshot every 10 seconds, including when no individual reward is selected. It presents native reward-event connection state and the last observed new-redemption/status-update event timestamp alongside discovery status, while retaining the existing selected-reward redemption reconciliation. Polling is read-only and does not change reward or redemption state. Source commit: `0fa4c51714977f44c567a585456f9f647dfbfe16`. No browser, test, compile or live-provider checks were run. This improves visibility only; it does not prove EventSub delivery or replace Helix redemption listing. Remaining P4 work: complete profile-level readiness diagnostics and acceptance of reward lifecycle reconnect/revocation/replay behavior.

**2026-12-24 native Twitch reward discovery pagination — implemented, untested:** `NativeTwitchProviderAdapter.list_custom_rewards()` previously fetched only the first Helix page, silently omitting additional custom rewards from the Commands & Redeems discovery workspace. Discovery now requests 50 records per page, follows Twitch's opaque continuation cursor, validates page shape and cursor bounds, rejects duplicate reward IDs/cursor loops, and caps traversal at 20 pages/1,000 rewards. The reward cache is populated only after every page has been validated, so a partial response cannot masquerade as a complete catalogue. Existing 60-second cache and normalized reward/resource identities are preserved. Source commit: `0c53be55e91ba865020d9aa766badb0f6ad0598c`. Per owner direction, no tests, compilation or live API checks were run. Source reconciliation on current develop confirms the preview role path is now implemented: `inspect_native_command_redeem()` uses the shared read-only gate and `_resolve_native_command_permission()` calls the native Twitch adapter's authenticated Helix role resolver for reward events; chat commands use normalized role evidence. This is source-level evidence only, not a live authorization acceptance. Next P4 work: finish remaining profile discovery/status diagnostics and reconcile reward EventSub lifecycle handling; live role and reward lifecycle acceptance remain open.

**2026-12-24 durable Commands & Redeems claim fsync — implemented, untested:** `DurableDispatchDedupeStore._write()` previously swallowed errors while syncing the containing directory after atomic replacement. That could report a successful durable delivery claim even when the rename was not confirmed durable across a POSIX crash, allowing the same provider delivery to be replayed after restart. The writer now treats POSIX directory-open/fsync failures as persistence failures and propagates them to the existing fail-closed `durable_dedupe_unavailable` / `durable_dedupe_release_failed` handling. Non-POSIX behavior remains unchanged. Source commit: `0579fab45bb0abb1880b4417bab54c1619acc7ed`. Per owner direction, no tests, compilation or runtime checks were run. Next: continue P4 command/redeem workflow completion, prioritizing provider-side reward-role preview and event lifecycle reconciliation; validate durability and restart replay behavior when testing resumes.

**2026-12-24 Twitch reward invocation identity — implemented, untested:** native reward admission now keeps the Twitch EventSub delivery ID distinct from the reward-redemption resource ID. It validates and carries the provider redemption ID, redeemer's immutable Twitch user ID, login/display labels and redemption timestamp into the queued typed context; missing redemption or redeemer identity fails closed. Native AI-prompt context receives these fields as untrusted JSON data, while fixed-template output remains restricted to its existing safe placeholders. Added service regression coverage for identity propagation and missing-identity rejection. Source commits: service `58d0de610e5d08d322527f8511cd67f42f6224fa`, runtime `063dfbc8469e45394eef7bdc0f28c2fc8e3e2d2a`, regression `51f557c60a51fbdf75ebcfe9d6e33b8b8169aa96`. Tests, compile, browser and live EventSub checks were not run. Remaining P4 work: exact provider invocation contract acceptance, reconnect/replay and redeemer attribution against controlled live events, preview/migration acceptance and the broader command/redeem parity gaps.

**2026-12-24 Twitch redemption attribution template workflow — implemented, untested:** fixed response templates now support the bounded placeholders `{user_id}`, `{redeemer_user_id}`, `{redeemer_login}`, `{redeemer_display_name}`, `{redemption_id}` and `{redeemed_at}`, alongside the existing command/reward/input/channel and random-value placeholders. The Commands & Redeems editor documents the complete placeholder set, and read-only preview supplies simulated redeemer/redemption identity so creators can inspect templates without sending output. Added a profile/template regression for the full attribution rendering path. Commits: allowlist `bdd19891ed897e4c088cf392f71ba0eedec01ae6`, editor help `87dc7c80a03d047c217a0453bd32ee0fd5a9bd49`, preview `258b2a41b8efcd3d59f74f1687cfe1b55d89edd5`, regression `fed046872b5b01550f57c595f29bc3e6df81d2de`. Tests, compile, browser and live provider checks were not run. P4 acceptance remains open for invocation contract, authorization/cooldown/retry/output, reconnect/replay and migration.

### P5 — Additional providers and selected integrations

**Outcome:** new providers/integrations reuse the shared engine rather than introducing special-case runtimes.

- [ ] Rank requested integrations/providers by user value, official API support, security and maintenance cost.
- [ ] Implement Kick and YouTube only against documented, supported official APIs.
- [ ] Define auth, account ownership, scopes, capabilities, event identity, chat, commands/rewards and moderation per provider.
- [ ] Classify each integration as native, optional adapter/plugin or unsupported.
- [ ] Provide secret handling, permissions, health, disconnect, credential rotation and failure recovery.
- [ ] Run automated and controlled live acceptance before advertising support.

**Exit gate:** each advertised provider/integration has a capability matrix and accepted end-to-end workflows.

### P6 — Migration, security hardening and release

**Outcome:** users can safely move from Streamer.bot and install/use V2.0 independently.

- [ ] Provide migration preview, validation, pre-migration backup, disabled-draft import, warnings, rollback and post-migration comparison.

**2026-12-24 migration checkpoint durability hardening — implemented, untested:** the Commands & Redeems migration checkpoint writer already fsynced the checkpoint file before atomic replacement, but did not fsync the containing directory after `os.replace`. A sudden power loss could therefore lose the newly created checkpoint directory entry despite the file-content fsync. The writer now fsyncs the backup directory after replacement, and a regression asserts both file and directory fsync calls. Commits: implementation `44cda9a06d60eeeb256f900f7fa8804cb77c8809`; regression `9a8b65f7d8e339f03e1d89fa3d78bd55b4ccf151`. No tests, compilation or migration execution were run. Migration implementation remains source-only; exact-HEAD rollback/restore acceptance remains open.
- [ ] Prove old and new paths cannot respond twice to the same event unless an explicit safe source policy permits it.
- [ ] Complete security/privacy review of authentication, authorization, origin checks, secrets, file permissions, untrusted input, audit and output.
- [ ] Stress-test event bursts, reconnect storms, queue saturation, worker failure and non-cooperative actions.
- [ ] Failure-test provider outages, revoked credentials, malformed data, disk errors, corrupt backups, interrupted writes and shutdown.
- [ ] Complete clean-install, upgrade, migration, backup/restore and rollback acceptance.
- [ ] Complete full regression, API, storage, browser, container and controlled live-provider suites.
- [ ] Update install, operations, migration, troubleshooting and capability documentation.
- [ ] Remove mandatory Streamer.bot setup and legacy passthrough only after replacement acceptance.
- [ ] Record release sign-off against the criteria in Section 8.

**Exit gate:** clean install and supported workflows work without Streamer.bot; migration and rollback are proven; all release evidence is recorded.

### 2026-12-24 — Run Action independent-queue mode

Implemented both documented Run Action modes. `run_immediately` defaults to true; inline mode retains shared-engine execution and returns child-local variables on successful completion. When false, the nested validated definition snapshot is admitted to its configured queue and the caller continues without waiting; child context is isolated and asynchronous variable writes are not merged back. Schema validation, editor toggle/help, Core parity and contract-gap records updated. Exact imported source selector/queue serialization and upstream collision semantics remain open. No tests, builds, browser or runtime checks were run per owner direction.

### 2026-12-25 Native Twitch subscriber-count query — implemented, untested

Added a read-only Native Actions workflow for the broadcaster's authoritative Twitch subscriber total. It uses the existing broadcaster OAuth grant and `channel:read:subscriptions`, requires the authenticated broadcaster ID to match the selected channel, requests only one record while reading the aggregate total, and discards individual subscriber records. The action is wired through the adapter, runtime, shared Native Actions executor, schema and editor. It is distinct from the application-owned sub-counter and does not infer totals from EventSub. Exact-HEAD, focused tests and live authorization remain unverified. Official contract: Twitch Helix Get Broadcaster Subscriptions; scope is already part of the required broadcaster grant.

## 5. Immediate next work package — recalculate every session

**The next work package is not a permanent manually chosen feature. It is determined mechanically by the mandatory task-selection algorithm above.**

At every continuation:
1. Read the current P0 exit criteria and determine whether any critical implementation blocker remains.
2. If P0 functionality is clear, move to the first incomplete item under P1. Do not run the deferred P0 verification-only baseline during functionality-first mode.
3. Continue in phase order. Never work on P2 while P1 has an unblocked incomplete item; never work on P3 while P2 has an unblocked incomplete item; apply the same rule through P6.
4. Within the active phase, work on the first unchecked or otherwise explicitly open requirement. Historical implementation notes do not outrank active requirements.
5. If a requirement appears implemented, inspect the current source and update its status accurately; do not silently skip it or assume historical notes prove completion.
6. Complete one vertical slice, update this roadmap and `docs/V2.0_FEATURE_STATUS.md`, then repeat the selection algorithm from P0.

**Current operating mode:** functionality first; verification is deferred. All new source work must remain labelled **Implemented — untested** until the owner authorizes tests/builds/browser/live acceptance. A phase cannot be called accepted while its required verification gate is open.

**Session handoff must contain exactly one next task:** name its phase, requirement, intended user outcome, dependencies and likely files/modules. Do not provide a choice of unrelated next tasks.

## 6. Work-package definition of done

A work package is complete only when all applicable items are satisfied:

- [ ] User outcome and scope are explicit; duplicate/overlapping work was checked.
- [ ] Current source and existing contracts were inspected before editing.
- [ ] Implementation is complete, bounded and consistent with shared architecture.
- [ ] Focused regression tests cover success, invalid input, failure, concurrency and prohibited side effects as applicable.
- [ ] Focused tests were executed locally and results recorded.
- [ ] Relevant broader regression suite was executed; failures were triaged.
- [ ] Build/startup/browser/live checks were performed when relevant.
- [ ] Security, privacy, migration and backward compatibility were considered.
- [ ] Documentation and feature-status records were updated.
- [ ] Commit SHA, files changed, commands, results, limitations and next task are recorded.

Status vocabulary: **Not started**, **In progress**, **Implemented — untested**, **Tested — failed**, **Tested — passed**, **Live accepted**, **Blocked**, **Deferred**. Never collapse these into a single "done" checkbox.

## 7. Single-source status and progress reporting

Maintain one current status row per capability in `docs/V2.0_FEATURE_STATUS.md`, using these columns:

| Capability | Implementation | Focused tests | Full regression | Browser/build | Live acceptance | Blocker / next action |
|---|---|---|---|---|---|---|
| Shared runtime | Unverified until P0 audit | Unverified | Unverified | Unverified | N/A until P1 | P0.1 exact-HEAD audit |
| Native Twitch | OAuth/EventSub and read-only Helix foundations recorded; profile freshness cache implemented, untested | Unverified | Unverified | Unverified | Open | P0.1 then P2 controlled OAuth/EventSub/live acceptance |
| Native Actions | Partial — durable quote CRUD/retrieval/count and Quote Added/Shown triggers; local signals; points definition, balance, group-award, user/group multiplier read/write, leaderboard and membership-group workflows; Twitch public-profile lookup with bounded process-local freshness cache. Native Actions parity matrix and unsupported Core items remain open | Unverified — deferred by owner | Unverified — deferred by owner | Unverified | Open | Continue P3 from the next documented, safely implementable Core parity gap |
| Commands & Redeems | Foundations recorded; dispatch remains gated | Unverified | Unverified | Unverified | Open | P0.1 then P4 |
| Migration/release | Open | Unverified | Unverified | Unverified | Open | P6 |

Update the row rather than adding a second competing status entry. Detailed historical implementation notes belong in the archive, not in the active task list.

Each development response should end with a short factual report:

- **Completed:** concrete behavior/source change.
- **Evidence:** exact tests/build/browser/live checks actually run and their results.
- **Not verified:** what remains untested or blocked.
- **Next:** one highest-priority work package.

## 8. V2.0 release acceptance

V2.0 cannot be called complete until all are true:

1. Clean install and normal operation require no Streamer.bot process, connection, script or action.
2. Agreed Native Actions workflows are implemented, parity-mapped and accepted.
3. Agreed Commands & Redeems workflows operate through the shared engine.
4. Advertised Twitch workflows pass controlled live acceptance.
5. Streamer.bot compatibility is optional and cannot double-process events.
6. Supported legacy configuration migrates safely with backup and rollback.
7. Queue, reconnect, dedupe, cancellation, shutdown and recovery tests pass.
8. Authentication, authorization, secrets, untrusted input and final output safety are reviewed and tested.
9. Exact-commit compile, regression, API, storage, browser and container results are recorded.
10. Documentation states supported versions, capability limits, installation, migration and troubleshooting.
11. No unresolved release-blocking defect or unexplained test failure remains.
12. The owner-facing release summary links to evidence and names all accepted limitations.

## 9. Project constraints

- Work only in `Devills-Hill/Ollama-streamerbot-interface`.
- Never use GitHub Actions.
- Do not claim unsupported provider/API behavior.
- Do not execute arbitrary code, shell commands or prompt-supplied action payloads.
- Do not split Actions and Commands & Redeems into competing engines.
- Do not remove the compatibility adapter before native replacement and migration acceptance.
- Do not treat archive checkboxes or previous assistant reports as proof of current status.

---

## Historical archive — read-only

The complete previous V2.0 roadmap, its progress logs and the consolidated V1.x/source-roadmap appendices are preserved verbatim below. This archive exists for traceability only. It is not a second active plan; do not execute archived checklists without first reconciling them into Sections 4–7.

<!-- BEGIN VERBATIM ROADMAP ARCHIVE: previous ROADMAP_V2.0.md, retained in full for traceability. The new sections above are the sole active plan. -->

# V2.0 Master Roadmap — Replace Streamer.bot

> **Canonical roadmap.** This document supersedes V1.3, V1.4 and V1.5 as the authoritative forward plan. All former V1.x roadmap content is consolidated in this file's historical appendices; no standalone V1.x roadmap is maintained.
>
> **End goal:** this project becomes the streaming automation platform. It owns event intake, platform connections, commands, redeems, Actions, triggers, execution, queues, variables, moderation, responses and output. Streamer.bot is optional compatibility only; no core feature may require a Streamer.bot process, connection, script or action.
>
> **Branch:** `develop` · **Repository:** `Devills-Hill/Ollama-streamerbot-interface` only  
> **Status:** substantial foundations exist; parity, end-to-end verification, migration and release acceptance remain open. No V2.0 release is implied.

## 1. Product vision

A user must be able to install this application, connect supported streaming accounts, build automations in its own Actions editor, configure commands and redeems, receive events, execute safe actions, moderate chat and deliver output without installing or running Streamer.bot.

Streamer.bot remains available as an optional adapter for users who want compatibility or capabilities not yet implemented natively. Disconnecting or omitting it must not disable native features.

### V2.0 user outcomes

- [ ] Clean installation and normal operation with no Streamer.bot dependency.
- [ ] Native Actions editor: create, edit, organize, test, enable, disable, import, export, backup and restore.
- [ ] Application-owned Commands & Redeems workspace with native profiles, prompts, templates, RNG and diagnostics.
- [ ] Direct platform event intake through provider adapters and one normalized event engine.
- [ ] Typed variables, conditions, random values, nested actions and reusable sub-actions.
- [ ] Native chat output and supported platform operations.
- [ ] Application-owned queues, scheduling, concurrency, retries, cancellation, history and diagnostics.
- [ ] Shared global safety, permissions, privacy, emergency stop and offline preview.
- [ ] Safe migration from Streamer.bot without data loss or duplicate response paths.
- [ ] Published capability/parity matrix; unsupported features are explicit, never simulated.

## 2. Target architecture

```text
 Twitch / Kick / YouTube / Streamer.bot (optional)
                    |
              Provider adapters
       auth / events / discovery / output
                    |
           Provider registry + lifecycle
                    |
        Normalized event bus + identity
                    |
        +-----------+------------------+
        |                              |
 Commands & Redeems               Native Actions
 profiles / prompts               triggers / sub-actions
 templates / RNG                  variables / conditions
 permissions / cooldowns          nested / reusable sets
        |                              |
        +--------- Shared services ---+
                    |
       safety / permissions / rate limits
       dedupe / queues / scheduler / audit
                    |
         response and execution runtime
                    |
              Output dispatcher
                    |
          Native platform transports
```

### Architectural rules

- Domain services never depend on provider-specific payloads or SDKs; adapters translate documented contracts into versioned normalized events.
- Keep provider, platform, account, resource and event identities distinct from display labels.
- Use provider-supplied delivery IDs where available; never fabricate exactly-once semantics or invocation IDs.
- When the same event can arrive through multiple sources, use verified identity-based suppression or explicit single-source selection and fail safe.
- Keep event intake responsive; inference and automation use bounded asynchronous queues.
- Actions and Commands & Redeems share safety, identity, permissions, cooldowns, rate limits, variables and output services. Do not build parallel engines.
- Native features work with Streamer.bot absent. The compatibility adapter is never a hidden dependency.
- No subprocess/Python passthrough, competing listener, arbitrary prompt-driven action execution or GitHub Actions.
- Work only in this repository.

## 3. Existing functionality carried forward

Checkboxes below reflect implementation recorded in V1.x. They do **not** prove tests were executed, live acceptance passed or V2.0 is complete.

### 3.1 Event catalogue and Streamer.bot foundation

- [x] Inventory records 539 unique documented events across 47 source groups.
- [x] All 539 inventoried keys have dispositions; zero unchecked dispositions remain.
- [x] Exact-source event policy and safe opaque handling for unsupported/unknown schemas are recorded.
- [x] WaveLinkFilterAdded, WaveLinkDisconnected and WaveLinkConnected are explicitly schema-unknown; payloads are ignored and remain silent/non-reactive.
- [x] Regression coverage was added for selected exact-source policy and dispatcher behavior.
- [x] Persistent Streamer.bot connection, correlated request/discovery and subscription reconciliation foundations exist.
- [x] User-reported container startup evidence: Waitress port 8000, Streamer.bot 1.0.7 connected, subscriptions acknowledged, OBS state reconciled and capability discovery 6/6.
- [ ] Re-run full event catalogue/drift audit against supported installed versions.
- [ ] Execute complete event-policy regression suite and validate handlers on a running deployment.
- [ ] Resolve or explicitly document remaining opaque, unsupported and version-dependent event categories.

**Important:** 539 means documented inventory/disposition coverage, not 539 implemented or live-tested events.

### 3.2 Commands & Redeems foundation from V1.4

- [x] Versioned per-item profile persistence and validation foundation.
- [x] Authenticated profile read/save/delete and offline-preview API foundations.
- [x] Dashboard entry/editor foundation.
- [x] Typed command event adapter and observation-only command correlation.
- [x] Command subscription planning and runtime reconciliation.
- [x] Bounded asynchronous handoff, dispatch eligibility/throttling and validated orchestration foundations.
- [x] RNG profile/editor work: multiple named sources, bounds/precision validation and retry-cache safeguards.
- [x] Template substitution validation and authoritative RNG orchestration boundary.
- [x] Conservative command catalog correlation and provider identity review.
- [x] Profile mutation refresh, local profile deletion and subscription deactivation coverage.
- [ ] Complete safe live command dispatch. The V1.4 contract review did not establish a verified per-invocation delivery ID; a command resource ID is not an invocation ID.
- [ ] Establish documented reward discovery and redemption event contracts for each supported Streamer.bot version.
- [ ] Complete native redeem intake, correct redeemer attribution and safe dispatch.
- [ ] Complete workspace parity, per-item diagnostics, migration and live acceptance.
- [ ] Retire `streamerbot-command.py` only after migration, parity and duplicate-delivery acceptance.

Observation-only command correlation is not live dispatch. Keep the safe no-output boundary until event identity, deduplication and delivery semantics are verified.

### 3.3 Provider independence and native Twitch foundation from V1.5

- [x] Provider-neutral identity, normalized event envelope, capability-state and delivery-result contracts.
- [x] Provider lifecycle contract, Streamer.bot compatibility adapter foundation, provider registry and runtime ownership.
- [x] Provider-specific discovery/subscription boundary and provider-neutral outbound chat/viewer lookup boundaries.
- [x] Twitch application credential storage/token lifecycle and Helix viewer lookup/source selection foundations.
- [x] Browser OAuth transaction/callback and bot-account dashboard lifecycle foundations.
- [x] Twitch EventSub WebSocket lifecycle, reconnect/shutdown hardening, native chat sender and adapter composition foundations.
- [x] Normalized Twitch chat event mapping.
- [x] Twitch lifecycle, follow, incoming raid, subscription notification and Channel Points redemption implementation work recorded.
- [x] Native Twitch provider selection, startup stream-state reconciliation and runtime diagnostics UI foundations.
- [ ] Complete integrated OAuth, EventSub, chat input/output, command and reward live acceptance using real accounts.
- [ ] Validate least-privilege scopes, revocation, refresh, reconnect, session recovery and account-role behavior in deployment.
- [ ] Prove native features work with Streamer.bot fully absent.
- [ ] Complete capability matrix and actionable unsupported-feature states for every provider.

### 3.4 Native Actions workspace and runtime from V1.5

The V1.5 roadmap records a substantial Native Actions implementation stream targeting Streamer.bot automation-editor parity. Carry these foundations forward, but verify execution and acceptance independently.

**Editor, definitions and organization**

- [x] Native Actions workspace shell and parity target.
- [x] Action definition model, persistent store, authenticated APIs and editor integration.
- [x] Trigger/sub-action configuration foundations.
- [x] Supplied Streamer.bot Actions reference archive reviewed and saved as reference material; archive expansion recorded.
- [x] In-app reference browser and regression coverage.
- [x] Trigger organization, recursive sub-action duplication and drag/drop ordering.
- [x] Reusable sub-action sets: storage/API, editor, selection-based creation, editing, portability and library organization.
- [x] Favorites/recently-used sub-actions and contextual help.
- [x] Undo/redo, clipboard, multi-selection and bulk organization.
- [x] Bulk enable/disable/duplicate; action-group organization, ordering, duplication and safe deletion.
- [x] Action-group import/export, preview/validation, package integrity and recovery.
- [x] Full backup restore preview with checksum/schema validation, stale-revision protection and explicit confirmation.

**Execution, data and composition**

- [x] Native execution service/runtime bridge and typed arguments/variables.
- [x] Durable execution history.
- [x] Native queue scheduler and Pending workspace.
- [x] Safe primitive executors, weighted random groups and executor composition.
- [x] Variable validation, nested action execution and depth safeguards.
- [x] Scheduler lifecycle, concurrency, shutdown and guarded manual execution.
- [x] Normalized-event trigger routing and execution outcome/history consistency foundations.
- [x] Live execution/sub-action inspection foundations.

**Triggers and provider operations**

- [x] Twitch lifecycle, follow, raid, subscription and Channel Points trigger foundations.
- [x] Typed chat message/command, subscription, follow, raid and stream lifecycle filters.
- [x] Reward-specific trigger filters.
- [x] Provider-backed chat.send and verified chat.reply sub-actions.
- [x] Typed local sub-action configuration.
- [x] Restricted offline lifecycle execution policy.
- [x] Twitch timeout, permanent ban and unban operation foundations with opt-in safeguards, runtime context enforcement and moderation audit work.
- [x] Searchable categorized trigger catalogue and synthetic trigger match tester.
- [x] Guarded manual trigger invocation.
- [x] Bounded timer scheduler, timer health/next-fire visibility and overlap prevention.
- [x] Positive bounded timer jitter, explicit restart/missed-tick policy and lifecycle race hardening.

**Queues and diagnostics**

- [x] Runtime health and persistent history-store preflight diagnostics.
- [x] Queue degradation/stalled-work and nested execution diagnostics.
- [x] Non-cooperative worker and bounded shutdown-timeout diagnostics.
- [x] Fair queue scheduling and per-action scheduling rotation.
- [x] Failure, cancellation and noisy-action isolation.
- [x] Configurable per-action queue admission and worker shares.
- [x] Dashboard queue policy controls and persistent queue policies.
- [x] Queue policy recovery diagnostics.

**Actions parity and validation still open**

- [ ] Execute focused Python, API, storage and browser tests recorded as pending in V1.5.
- [ ] Verify every enabled trigger against its real provider contract; configuration-only types must not appear executable.
- [ ] Complete the Streamer.bot trigger/sub-action catalogue parity matrix, including unsupported states.
- [ ] Complete agreed core sub-action families, argument types, conditions, flow control, variables, macros, event triggers and provider operations.
  - Implemented native conditional branches over execution variables or event arguments with typed equality, containment, ordered comparisons and truthy/falsy operators. Missing values and incompatible comparisons fail closed; equality and list containment preserve JSON scalar types, and false branches record all nested descendants as skipped. The editor supports condition configuration and nested child steps, and offline-safe validation recursively checks their children. String prefix/suffix operators (`starts_with`, `ends_with`) now complement equality, containment and ordered comparisons; they accept text only and fail closed for non-text values. Added `is_empty`/`is_not_empty` for null, empty strings, lists and objects; zero and false remain non-empty values, and these operators accept no comparison operand. Focused store and execution regression tests cover both operators and type rejection; tests remain pending execution, and broader condition semantics and parity acceptance remain open.
- [x] Implement revision-checked native action duplication; copies preserve triggers and ordered steps but are saved disabled by default.
  - Added store-level regression coverage for disabled copies, preserved content, stale revisions, missing source IDs and duplicate IDs; API/UI contract tests cover the route, audit event and editor control. Tests are committed but remain pending execution.
- [ ] Browser-test create/edit/reorder/duplicate/group/undo/redo/import/export/backup/restore and failure recovery.
- [ ] Stress-test nested execution, variable scoping, error propagation, cancellation, timeouts, concurrency, fairness and shutdown.
- [ ] Validate timer behavior across process restart and deployment lifecycle.
  - Hardened timer-definition edits: changing an existing trigger's interval now discards the old cadence and starts a fresh full interval; diagnostics expose the currently scheduled interval. Added regression coverage for increasing and decreasing an interval. Restart/deployment acceptance and execution of this test remain pending.
- [ ] Run controlled live Twitch acceptance for chat, lifecycle, rewards, moderation and output.
- [ ] Do not claim 1:1 parity until the agreed matrix is implemented or explicitly marked unsupported with an accepted alternative.

### 3.5 Existing validation gaps and source repairs

- [x] Targeted source repairs recorded for Misc.ProcessStarted dispatcher restoration, Shopify policy return indentation, SpeechToText.Log closing parenthesis and System Cron return annotation.
- [ ] Run clean Python compilation across the complete application after all recorded repairs.
- [ ] Run full regression suite, including newly added focused tests.
- [ ] Run API, storage, queue, timer, OAuth and browser/UI tests.
- [ ] Build and start the current container from a clean checkout.
- [ ] Run migration, backup/restore and rollback tests.
- [ ] Perform controlled live acceptance with Twitch and Streamer.bot compatibility enabled.
- [ ] Perform clean acceptance with Streamer.bot not installed/configured.
- [ ] Record exact commands, environment, test counts, failures and evidence.

A committed test is not a passing test. A source implementation is not live-provider acceptance.


- [x] Audit all 17 historical Twitch Channel Points reward sub-action contracts against current native source. Redemption EventSub intake exists, but reward discovery/info, mutations, counters and redemption status executors are not established; see `reference-material/TWITCH_REWARD_SUBACTION_CONTRACT_GAPS.md`. No runtime parity or live acceptance is claimed.


- [x] Audit the five historical Twitch user sub-action contracts against current native source. Basic Helix identity lookup exists, but full user enrichment, broadcaster information action, present-viewer roster, random-user action and team lookup are not verified native executors; see `reference-material/TWITCH_USER_SUBACTION_CONTRACT_GAPS.md`. No presence or team capability is claimed.

## 4. V2.0 delivery phases

### Phase 0 — Consolidate and verify the baseline
- [x] Strengthen corrupt-journal startup integration coverage: verify fail-closed scheduler wiring, preservation of a checksum-verifiable evidence copy, and byte-for-byte retention of the original invalid journal. Test committed; execution remains pending.
- [x] Add a real-journal restart-reconciliation regression for batch shutdown persistence failures. It leaves three queued invocations and one running invocation unresolved on disk, then verifies a fresh journal instance classifies all four as interrupted without replay. Test committed; execution remains pending.
- [x] Add batch shutdown-cancellation failure coverage: when durable cancellation writes fail for multiple queued invocations, shutdown still attempts every queued transition, keeps every invocation cancelled in scheduler memory, and exposes degraded/restart-required journal health. Test committed; execution remains pending.
- [x] Add a shutdown regression for failure to persist cancellation of a queued invocation. The scheduler retains the in-memory cancelled state, reports journal degradation/restart-required recovery, and never starts the cancelled runner. Test committed; execution remains pending.
- [x] Add a terminal-journal-write failure regression proving that an invocation may retain its in-memory terminal result while the scheduler marks durable state degraded, requires restart for recovery and blocks subsequent action admission. Test committed; execution remains pending.
- [x] Add a scheduler-shutdown cancellation regression: shutdown signals a running invocation, its runner later returns a successful result, and both in-memory state and durable journal must remain `cancelled`. Test committed; execution remains pending.
- [x] Add durable scheduler regression proving an accepted running-job cancellation remains `cancelled` even when the runner later returns a successful result; assert the invocation journal records the cancelled terminal state. Test committed; execution remains pending.
- [x] Contain forensic backup inventory descriptor-close errors after checksum calculation so diagnostic cleanup cannot downgrade a verified backup or escape startup recovery. Focused file-descriptor and recovery-directory cleanup regressions committed; execution remains pending.
- [x] Contain restore-candidate descriptor cleanup when closing the pinned recovery-directory descriptor raises after the candidate has opened. The candidate descriptor is now closed best-effort before propagating the cleanup error; a regression verifies no descriptor leak and byte-for-byte preservation of active journal and candidate. Test committed; execution remains pending.
- [x] Preserve explicit restore-durability uncertainty when closing the pinned active-journal parent descriptor fails after replacement. The installed journal and forensic backup may already be visible; this late cleanup error now raises `JournalRestoreDurabilityUncertain` with the candidate digest and backup metadata rather than a misleading plain `OSError`. Regression verifies the replacement and backup; test committed, execution pending.
- [x] Report pre-restore forensic-backup descriptor-close failures explicitly when the complete backup bytes have been written. `JournalRestoreBackupDurabilityUncertain` carries the preserved filename, byte count and SHA-256; restore aborts before replacing the active journal. Regression verifies the backup bytes and active journal remain unchanged. Test committed, execution pending.

- [x] Make V2.0 the sole roadmap; consolidate the complete V1.3, V1.4 and V1.5 contents into its historical appendices and remove standalone V1.x roadmap files from the active branch.
- [x] Reconcile V1.x implementation notes, open work and limitations into the active V2.0 sections; historical appendices remain traceability-only.
- [x] Build a feature inventory with separate implementation, automated-test, browser-test, live-provider and acceptance statuses. See [`docs/V2.0_FEATURE_STATUS.md`](docs/V2.0_FEATURE_STATUS.md); all unverified states remain explicitly open.
- [ ] Run clean compile, focused tests and full regression; repair failures before dependent work.
- [ ] Verify clean container build/startup and document reproducible local validation.
- [ ] Audit the supplied Streamer.bot reference archive into an Actions/trigger/sub-action parity matrix.
- [ ] Audit legacy scripts, runtime-reply usage, settings, credentials, listeners and output routes.
- [ ] Reconfirm command invocation identity and reward API/event contract findings against documented contracts and controlled packets.
- [ ] Keep existing supported paths operational until replacements pass acceptance.

- [x] Make EventSub welcome polling and reconnect backoff waits interruptible by shutdown; retain injectable sleepers for deterministic fixtures. Added focused regression coverage; execution remains pending.

- [x] Prevent an EventSub reconnect signal racing with shutdown from opening a replacement socket after the stop request is visible; add a focused lifecycle regression. Test execution remains pending.

- [x] Honour a second reconnect request received on a replacement EventSub session; carry its reconnect URL into the worker loop instead of downgrading it to a fresh-session retry. Added chained-reconnect regression coverage; execution remains pending.

- [x] Stop EventSub subscription setup between provider operations when shutdown is requested, and prevent the worker from publishing a connected state or entering the receive loop after subscription setup returns during shutdown. Added focused regression coverage; execution remains pending.
- [x] Verify the worker-level shutdown boundary: if subscription setup returns after a stop request, the receive loop is not entered and no connected state is published. Added a focused worker regression; execution remains pending.
- [x] Bound native EventSub HTTP acknowledgement and inventory response bodies using streamed reads, strict UTF-8/JSON parsing, and explicit byte ceilings; retain per-request connect/read timeouts and close responses on all paths. Oversize-response regressions added; execution remains pending.
- [x] Apply the bounded OAuth timeout contract to EventSub inventory pagination as well as subscription creation; inventory token refresh now receives the same remaining-budget treatment. Added a focused provider-spy regression; execution remains pending.
- [x] Pass the remaining EventSub reconciliation connect/read timeout into native OAuth refresh and subsequent token validation when the provider supports the bounded-timeout contract; preserve the zero-argument token-provider fallback for injected/legacy adapters. Added OAuth and EventSub regression coverage; tests remain pending execution. Each HTTP operation receives the remaining budget observed before token acquisition, but the pair of refresh-plus-validation requests is not a hard aggregate-cancellable operation.
- [x] Distinguish retryable Twitch user-token refresh/validation transport failures from permanent OAuth rejection, and translate retryable failures into EventSub transient errors so the worker reconnect policy can retry rather than treating a temporary identity-service outage as a terminal subscription failure. Focused OAuth and EventSub regressions added; execution remains pending.

**Exit gate:** reproducible baseline, full gap inventory, known provider contracts and evidence-based test plan.


- [x] Add an explicit native-runtime replay regression for duplicate delivery suppression: two admitted fixtures with the same verified delivery identity must produce one handled event, without being mistaken for a silently ignored event. Test committed; execution remains pending.


- [x] Add a HeadlessRuntime replay regression proving the emergency-stop interlock blocks native chat delivery: the event is admitted and handled, the action job fails closed, and the fake transport captures no output. Test committed; execution remains pending.


- [x] Add a HeadlessRuntime replay regression proving `action_execution_enabled=false` prevents native action admission and produces no fake chat output. Test committed; execution remains pending.

### Phase 1 — Shared application-owned automation platform

- [ ] Finalize provider-neutral identity, capability, event, delivery, error, lifecycle and health contracts.
- [ ] Complete provider registry lifecycle and adapter ownership.
- [ ] Complete normalized event bus, bounded queues, deduplication, backpressure, reconnect and shutdown.
- [ ] Finalize shared identity, variables, permissions, cooldown, rate-limit, RNG, safety, audit and output services.
- [ ] Ensure Actions and Commands & Redeems use the same validated event model and safety/output boundaries.
- [x] Provide deterministic offline fixtures/replay with no provider side effects. The harness covers validated fixtures, native trigger routing, `NativeActionService` queue/execution/history and `HeadlessRuntime` normalized chat intake, bounded queue/consumer, native trigger dispatch and final fake chat transport; it constructs no provider transport, inference client or moderation callback. Runtime replay is deliberately restricted to chat-message fixtures and rejects nondeterministic random sub-actions.
- [x] Apply the shared outbound-effect lock to native chat and moderation final transport calls and to durable emergency-stop updates. Fake-transport regressions now prove chat and moderation calls serialize with each other, emergency-stop activation waits behind an already-started transport call, and subsequent moderation is blocked after activation. The in-flight external request cannot be retracted; activation takes effect after the current locked call returns.
- [ ] Extend the same final-boundary interlock and concurrency proof to every future provider side-effect family; execute focused tests and full regression.
- [ ] Expose provider, event, queue, execution and output diagnostics.
- [x] Route required bot chat subscription setup for each newly welcomed WebSocket session through the bounded inventory/reconciliation client. The worker constructs the desired chat specification with the exact current session ID, accepts only a confirmed matched/created record, and fails closed if reconciliation still reports it missing. Optional bot event families and broadcaster-authorized families retain their existing isolated subscription paths pending a family-aware reconciliation design.
- [x] Add a deterministic, side-effect-free Twitch EventSub reconciliation planner.
- [x] Add bounded current-session EventSub reconciliation execution: refresh inventory, create only missing subscriptions, recover provider conflicts only when a fresh inventory confirms the exact subscription is enabled, and never delete stale or previous-session subscriptions. It matches exact enabled subscriptions for the current WebSocket session, reports missing desired subscriptions, classifies same-type/condition stale records, and leaves other sessions/unrelated types untouched. It rejects malformed/duplicate input and emits stable ordering. Creation/deletion automation remains deliberately separate.
- [x] Preserve locally acknowledged EventSub creations across conflict-triggered inventory refreshes. A lagging provider snapshot can no longer erase an earlier successful create from the in-flight reconciliation result; regression coverage includes a successful create followed by a conflict on another desired subscription.
- [ ] Prove core runtime works with no Streamer.bot configured.

**Exit gate:** stable native event/execution core without Streamer.bot dependency.

### Phase 2 — Native Actions parity

- [ ] Complete feature-by-feature parity matrix using supplied reference material and current Streamer.bot behavior.
- [ ] Complete action/trigger/sub-action schemas, typed arguments, variables, scoping and validation.
- [ ] Complete flow-control and condition primitives required for real workflows.
- [ ] Complete provider-neutral trigger routing and supported native Twitch triggers.
- [ ] Complete agreed sub-action catalogue for chat, user data, rewards, stream state, moderation, OBS/integrations and local operations where supported.
- [ ] Add explicit capability checks and safe failure behavior for provider-specific operations.
- [ ] Complete reusable sub-actions, nested actions, groups, clipboard, bulk editing, undo/redo, import/export and backup/restore.
- [ ] Complete queues, worker isolation, retries, cancellation, concurrency and operator diagnostics.
- [ ] Complete timer/scheduling semantics with restart, missed-run and overlap policies.
- [ ] Add safe trigger/sub-action test-run preview; preview cannot perform live side effects.
- [ ] Require permissions, confirmation and audit for destructive moderation/account operations.
- [ ] Run automated, browser and controlled live acceptance for each supported action family.

**Exit gate:** agreed core Streamer.bot workflows can be recreated and executed natively; unsupported features are explicit.

### Phase 3 — Native Commands & Redeems

- [ ] Finish separate Commands and Redeems views, discovery, search, editor, status and diagnostics.
- [ ] Support application-native command definitions independent of Streamer.bot.
- [ ] Complete stable platform-aware profile identity and per-item CRUD.
- [ ] Complete AI prompt, fixed response/template, typed handler and observe-only modes.
- [ ] Complete safe prompt context, untrusted-input separation and persona isolation.
- [ ] Complete RNG variables, retry reuse, preview rerolls and template/AI context integration.
- [ ] Complete permissions, role policy, cooldowns, per-user cooldowns, rate limits and output controls.
- [ ] Complete native command matching from supported platform chat events.
- [ ] Complete official-API-supported reward discovery/creation and redemption lifecycle.
- [ ] Complete event identity, dedupe and retry without fabricated exactly-once semantics.
- [ ] Complete offline preview, per-item history, suppression reasons and delivery diagnostics.
- [ ] Migrate legacy definitions as disabled drafts, preserving prompts, templates, RNG and policy.
- [ ] Validate one-response behavior, redeemer attribution, reconnect/duplicate behavior and emergency stop live.
- [ ] Retire `streamerbot-command.py` and obsolete setup only after acceptance; retain generic runtime reply API if another supported caller needs it.

**Exit gate:** Commands & Redeems operate natively without Streamer.bot or the legacy Python passthrough.

### Phase 4 — Native Twitch complete; Streamer.bot optional

- [ ] Complete official Twitch OAuth for broadcaster/bot roles with least-privilege scopes.
- [ ] Complete token storage, refresh, revocation, reconnect and authorization diagnostics.
- [ ] Complete supported EventSub subscriptions, session recovery and event validation.
- [ ] Complete native Twitch chat input/output, commands and Channel Points workflows.
- [ ] Complete viewer identity/lookup and accepted moderation operations.
- [ ] Provide capability UI for missing scopes, unsupported operations and account requirements.
- [ ] Refactor Streamer.bot integration into a clean optional provider adapter.
- [ ] Preserve compatibility for supported Streamer.bot discovery, events and output.
- [ ] Add provider/source selection and double-processing protection.
- [ ] Prove all accepted native Twitch features work when Streamer.bot is absent, stopped or disconnected.
- [ ] Migrate legacy configurations as reviewable disabled drafts.

**Exit gate:** clean install supports the accepted Twitch automation feature set without Streamer.bot; compatibility is opt-in.

### Phase 5 — Additional native providers

- [ ] Implement Kick only against documented/supported official APIs.
- [ ] Implement YouTube only against documented/supported official APIs.
- [ ] Define auth, ownership, scopes, capabilities, events, identity, commands/rewards, chat and moderation for each.
- [ ] Normalize provider events with explicit schema versions.
- [ ] Reuse the same Actions and Commands & Redeems engines.
- [ ] Add capability UI, diagnostics, reconnect and failure handling.
- [ ] Require explicit opt-in for cross-platform profile sharing and preserve platform overrides.
- [ ] Perform controlled live acceptance before advertising provider support.

**Exit gate:** each provider has a published capability matrix and accepted end-to-end workflows.

### Phase 6 — Integrations and operational completeness

- [ ] Inventory integrations and external operations used by existing workflows and the reference Actions catalogue.
- [ ] Implement first-party adapters for the integrations selected for V2.0.
- [ ] Provide consistent integration settings/health, secret handling, permissions and diagnostics.
- [ ] Classify integrations as native, optional adapter/plugin or unsupported; do not imply the entire Streamer.bot ecosystem is automatically available.
- [ ] Invoke integrations only through typed, authorized action operations, never arbitrary prompt-supplied payloads.
- [ ] Add disconnect, credential rotation and failure recovery workflows.

**Exit gate:** agreed V2.0 integrations work without a mandatory Streamer.bot bridge.

### Phase 7 — Migration, hardening and V2.0 release

- [ ] Publish migration guides for Actions, commands, redeems, triggers, variables, queues, integrations and credentials.
- [ ] Import as disabled drafts by default; report unsupported items and migration warnings.
- [ ] Provide pre-migration backup, import preview, validation, rollback and post-migration comparison.
- [ ] Prevent old and new paths from responding to the same event unless explicit safe source selection is configured.
- [ ] Complete security review: auth, origin checks, authorization, secrets, file permissions, untrusted input, audit privacy and output safety.
- [ ] Stress-test event intake, queue fairness, worker saturation, reconnect storms and non-cooperative actions.
- [ ] Failure-test provider outages, revoked credentials, malformed events, disk errors, corrupt backups, interrupted saves and shutdown.
- [ ] Complete clean-install, upgrade, migration, backup/restore and rollback acceptance.
- [ ] Complete full regression, API, storage, browser, container and live-provider suites.
- [ ] Document supported versions, capability limits, operations and known gaps.
- [ ] Remove mandatory Streamer.bot setup and legacy passthrough dependencies only after all replacement gates pass.
- [ ] Publish V2.0 only after evidence-based release sign-off.

**Exit gate:** this application replaces the required Streamer.bot instance for the explicitly supported V2.0 workflows; Streamer.bot remains optional.

## 5. Cross-cutting safety and reliability

- [ ] AuthN/AuthZ on every state-changing API and action invocation.
- [ ] Secure secret storage; never expose tokens in browser state, logs, exports or profile records.
- [ ] Chat, command arguments, reward titles, user input and provider metadata are untrusted data, never instructions.
- [ ] Validate documented provider schemas and bounded field sizes before event dispatch.
- [ ] Unknown, malformed, duplicate, disabled, unauthorized and unsupported events fail closed and remain silent.
- [ ] Emergency stop and output authorization are enforced at the final side-effect boundary.
- [ ] Destructive moderation/account operations require capability checks, permissions and appropriate confirmation.
- [ ] Offline mode and preview are side-effect free, proven by tests.
- [ ] Queues are bounded, observable and resistant to starvation/noisy-action monopolization.
- [ ] Retries are bounded and idempotent where possible; no unbounded duplicate output.
- [ ] Cancellation/shutdown semantics are explicit; non-cooperative workers are never falsely reported stopped.
- [ ] Logs/history are bounded and redact secrets and sensitive viewer data.
- [ ] Persistence uses versioned schemas, atomic writes, safe permissions, integrity checks and recoverable migrations.
- [ ] Import/restore requires validation, preview and confirmation; stale revisions cannot overwrite newer state.
- [ ] No feature bypasses global safety through generic chat endpoints or arbitrary provider calls.

## 6. V2.0 definition of done

V2.0 is complete only when:

1. **No mandatory Streamer.bot:** clean install and normal operation require no Streamer.bot process, connection, script or action.
2. **Native Actions:** agreed core workflows are implemented, parity-mapped and accepted through automated and live tests.
3. **Native Commands & Redeems:** profiles, commands, rewards, RNG, permissions, cooldowns, preview and output work through the shared engine.
4. **Native Twitch:** supported auth, events, chat, commands, rewards and accepted moderation work end to end.
5. **Optional compatibility:** Streamer.bot works as an optional adapter without double-processing.
6. **Migration:** supported legacy configurations migrate safely, disabled by default, with backup and rollback.
7. **Reliability:** queue, reconnect, dedupe, cancellation, shutdown and recovery tests pass.
8. **Security:** authorization, secrets, untrusted input and final output safety are reviewed and tested.
9. **Evidence:** compile, regression, API, browser, container and controlled live acceptance results are recorded.
10. **Documentation:** install, configure, migrate, troubleshoot and capability-limit docs are complete.

Implemented-but-untested is not accepted. An adapter in code is not proof of live support. An editor is not proof of execution parity.

## 7. Constraints and non-goals

- Do not recreate undocumented Streamer.bot internals or promise unsupported API behavior.
- Do not execute arbitrary code, shell commands or prompt-supplied action payloads.
- Do not claim parity for every third-party extension; publish a capability matrix.
- Do not remove the compatibility adapter just to meet a date.
- Do not split Actions and Commands & Redeems into competing engines.
- Never use GitHub Actions.
- Never work outside `Devills-Hill/Ollama-streamerbot-interface`.

## 8. Historical roadmap relationship

- **Former V1.3:** its full event inventory, exact-source policy work, early Commands & Redeems architecture, anomalous-response investigation and source-repair history are preserved in Appendix A. Its unfinished event validation, catalogue-drift, opaque WaveLink contract and weird-response investigation are carried into active sections 3.1, 3.5 and Phase 0.
- **Former V1.4:** its full Commands & Redeems history is preserved in Appendix A; outstanding invocation identity, reward contracts, native dispatch, migration and acceptance are tracked in sections 3.2 and Phase 3.
- **Former V1.5:** its provider-independence, Twitch and Native Actions history is preserved in Appendix A; outstanding parity, provider acceptance and validation are tracked in sections 3.3–3.5 and Phases 1–7.
- **V2.0:** the only active roadmap and the unified plan to replace the required Streamer.bot instance.

There are no separate V1.x roadmaps to maintain. Historical appendices are retained inside this file for traceability only; their old checkboxes do not define current status. Verify implementation and test evidence in source; historical checkbox state is not release acceptance.

## 9. Progress update — 2026-12-23

- [x] Read all three V1.x roadmaps on `develop`.
- [x] Created this canonical V2.0 roadmap and added superseded-roadmap notices to V1.3, V1.4 and V1.5 while preserving their historical contents.
- [x] Carried forward the 539-event inventory and clarified that disposition coverage is not live implementation coverage.
- [x] Carried forward V1.4 profile, RNG, subscription and dispatch foundations plus invocation-identity/reward-contract blockers.
- [x] Carried forward V1.5 provider contracts, registry, Streamer.bot adapter and native Twitch OAuth/EventSub/chat/reward work.
- [x] Consolidated Native Actions editor, reference archive, execution, triggers, sub-actions, variables, history, queues, timers, moderation, import/export, backup/restore and diagnostics.
- [x] Separated implementation records from unexecuted tests and live acceptance.
- [x] Promoted V1.3's remaining event-catalogue drift, event-policy execution, live-handler validation, opaque WaveLink contract review and anomalous-response investigation into active V2.0 work.
- [x] Consolidated all former V1.x roadmap content into this single file; no separate V1.x roadmap is maintained.
- [ ] Complete Phase 0 verification; maintain this file as the sole roadmap.
- [ ] Update this document whenever implementation, test, browser or live-acceptance evidence changes.

**Roadmap policy:** this is the only roadmap. Update it as project work progresses. No milestone is complete without recorded evidence. Do not recreate standalone V1.x roadmaps; use the historical appendices for traceability and the active sections/phases for all current work.


### Native Actions — queue policy persistence/live scheduler consistency — December 23, 2026

- [x] If durable queue-policy persistence fails after a live scheduler update, attempt to restore the previous capacity, worker count and per-action shares before returning failure.
- [x] If live rollback also fails because queue activity prevents safe reconfiguration, expose the `live_persistence_mismatch` recovery category and explicit operator-attention response.
- [x] Apply restrictive permissions to the temporary policy file before atomic publication; remove fallible permission changes after the atomic replace.
- [x] Add regression coverage for failed atomic replace preserving the previous policy document and for API rollback/recovery handling.
- [ ] Execute focused queue-policy store and webapp tests; exercise concurrent queue activity during persistence failure and verify recovery status in a running deployment. No GitHub Actions.

## V1.3 consolidation — 2026-12-24

This section brings the latest standalone V1.3 execution checkpoint into the active V2.0 plan. V1.3 is not a separate release track: its remaining work is subordinate to the V2.0 phases and acceptance gates below.

### Carried-forward implementation state (not independently verified at this checkpoint)

- Bounded asynchronous native command-dispatch handoff and queue/deduplication test module exist.
- Opt-in command-subscription planning and its focused tests exist.
- Native command-event observation validates and correlates events to configured profiles, but remains deliberately no-output: it does not infer, enqueue, roll RNG, invoke an action or publish a response.
- Provider delivery identity is still explicitly unverified for the observed command-event path. Do not enable live command dispatch or claim exactly-once behavior on the strength of a command/resource ID.
- Twitch moderation target/actor identity hardening and regression coverage exist.
- A native Twitch Get Users lookup contract has been documented. The V1.3 contract change itself did not deliver an OAuth client, credential lifecycle or API request; reconcile this scoped status with the broader V1.5 Helix foundations recorded in section 3.3 before implementing duplicate infrastructure.

### Active V2.0 work and acceptance gates

- [ ] **Phase 0 / section 3.1:** re-audit the documented Streamer.bot event catalogue and schema drift; execute event-policy regressions and validate handlers against a live supported instance. Inventory/disposition coverage must not be described as implemented/live-tested event coverage.
- [ ] **Phase 0 / section 3.2:** run the focused command-dispatch queue, subscription-planner and observation-only observer tests against the exact current develop HEAD.
- [ ] **Phase 1 / section 3.2:** establish documented provider invocation/delivery identity and replay/deduplication semantics. Keep the no-output observer boundary until duplicate and replay tests prove that one provider event cannot cause duplicate side effects.
- [ ] **Phase 3:** complete native command/redeem dispatch only after identity, profile mapping, permissions, bounded queue admission, cancellation, output authorization and acknowledgement semantics are verified.
- [ ] **Phase 3 / section 3.3:** reconcile and complete the native Twitch viewer lookup adapter without duplicating existing Helix/token infrastructure; enforce bounded requests, expiry/revocation handling, classified 401/403/429/transient failures, redaction and no email collection.
- [ ] **Phase 0 and Phase 7:** run `bash run-tests.sh --all` locally and retain evidence tied to exact commit SHA, Python version, test count, coverage, and clean/dirty worktree state. Do not use GitHub Actions.
- [ ] **Phase 1 / Phase 3 / Phase 7:** run deterministic end-to-end replay through event parsing, identity, policy, context, inference/fake sink and outbound acknowledgement; assert both expected results and forbidden side effects.
- [ ] **Phase 7:** perform live operator acceptance for reconnects, event bursts, duplicate delivery, cancellation, queue saturation, model failure and Streamer.bot acknowledgement failure.

### Response quality and unexpected-output reliability workstream

Treat the ongoing “weird responses” investigation as a V2.0 reliability workstream, not a series of untracked prompt tweaks.

- [ ] Collect sanitized reproducible examples with model identifier/revision, generation settings, prompt/context boundaries and relevant runtime state; exclude secrets and unnecessary viewer data.
- [ ] Classify each failure across prompt/personality, context assembly, event-to-user attribution, model behaviour, generation parameters, queue/concurrency, response parsing and outbound delivery.
- [ ] Create deterministic offline replay fixtures for confirmed failures and assert response contracts plus prohibited side effects.
- [ ] Add regression tests before production changes; distinguish a model-quality limitation from an application defect.
- [ ] Verify fixes across representative models and normal/edge-case messages, then complete live Twitch acceptance.

### Verification status

No new test run or live acceptance is claimed by this consolidation. Source/test existence is recorded separately from execution evidence. Update the relevant V2.0 section and this checkpoint when new evidence is supplied; this document remains the sole active roadmap.

# Appendix A — Consolidated V1.x roadmap archive

The following appendices preserve the complete contents of the former V1.x roadmaps in this single document. They are retained for traceability and historical decisions only; do not maintain their checkboxes independently. If historical status conflicts with the current V2.0 status, the V2.0 status takes precedence.


---

# Historical archive: V1.3

> Preserved verbatim from the former standalone roadmap. This section is historical context, not an active task list. The V2.0 sections above are authoritative for all current status and forward planning.

> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

## V1.3 architecture direction — native Commands & Redeems workspace — 2026-12-23

### Product decision
- Add a dedicated **Commands & Redeems** entry under **Stream → STREAM & INTEGRATIONS**. It is the single user-facing home for configuring, testing, enabling, disabling and troubleshooting command/redeem reactions.
- Retire the current external passthrough workflow in which Streamer.bot invokes a separately maintained Python script (including `streamerbot-command.py`) to forward command text to Localcast's generic runtime-reply endpoint.
- Commands and channel-point redeems become first-class, backend-managed Streamer.bot integrations. The dashboard owns discovery, selection, configuration and lifecycle; the existing persistent Streamer.bot WebSocket connection owns event intake; the existing internal inference/output pipeline owns response generation and delivery.
- This is a new subsystem, not a rename of the broad Events & reactions editor. Keep generic event subscriptions and event reactions in their existing workspace; Commands & Redeems is the focused authoring and operations surface for user-defined commands and reward redemptions.

### User experience and information architecture
1. Add **Commands & Redeems** as a normal Stream navigation item, not hidden behind Advanced mode. Remove/retire the old ambiguous **Commands & triggers** discovery-only navigation entry after its useful discovery capabilities are incorporated here.
2. Landing view has two clear areas/tabs: **Commands** and **Redeems**, with connection/discovery status, last refreshed time, enabled count, and actionable empty/error states.
3. Provide **Refresh from Streamer.bot**. Discover command definitions using the existing `GetCommands` capability; use documented Streamer.bot event/reward discovery only where the connected version supports it. Do not infer reward names or metadata from undocumented payload fields. If rewards cannot be enumerated through a documented API, learn them from valid observed redemption events and label them as observed, not pre-discovered.
4. Present selectable searchable lists. Each item has a stable provider identity where available, display name/trigger, source/platform, enabled state and a clear configuration status. Distinguish discovery from enabling: finding an item must never activate it or cause a public response.
5. Selecting an item opens its own configuration editor and a safe test/preview path. Support per-item enable/disable, duplicate/clone configuration where identity permits, and explicit delete/reset of Localcast configuration without deleting the user's Streamer.bot command or reward.
6. Show event history/diagnostics for each configured item: last received, last processed, last response status, suppression reason, cooldown/rate-limit result and delivery failure. Keep logs bounded and redact secrets and sensitive user input.

### Per-command / per-redeem reaction configuration
- Each selected command or redeem gets an independent reaction profile, persisted by stable provider identity (with a cautious migration/fallback key for older instances).
- Reaction mode should be explicit and extensible:
  - **AI prompt**: user writes instructions describing the character's response; the model receives a structured, trusted event envelope plus the prompt.
  - **Fixed response/template**: send a configured response, optionally with a small allowlisted set of documented placeholders.
  - **Built-in handler**: route to a named, typed application capability when a purpose-built deterministic operation is required (for example a structured random-result command). Do not implement command-specific parsing hacks in a generic passthrough script.
  - **No response / observe only**: record the event for diagnostics without generating public output.
- AI prompt editor includes a useful default starter prompt, clear distinction between instructions and untrusted viewer/redeem text, prompt length validation, preview, and reset-to-default. Prompt is scoped to the selected item; it must not silently modify the global character guide or other event prompts.
- Event context is typed and role-aware: command name/trigger, invoking user, channel context, documented arguments/input, platform and timestamp only when supplied by the documented event contract. For redemptions, distinguish redeemer, broadcaster/channel, reward resource, reward title/cost, redemption status/ID and optional user input. Never substitute broadcaster for redeemer.
- All viewer-supplied command arguments, redeem user input, reward titles/prompts and other external metadata are untrusted data, never prompt instructions. Escape/structure them as data and do not let them override system/persona/safety rules. Do not repeat sensitive input by default.
- Per-item controls: enabled state, reaction mode, prompt/template/handler configuration, output destination, cooldown, per-user cooldown, rate/burst limit, permission/role policy, and optional acknowledgement behavior. Reuse existing global safety limits and outbound permissions; per-item settings may tighten but never bypass global restrictions.
- Defaults are safe: newly discovered items are disabled and silent until the user configures and explicitly enables them. No automatic AI response simply because a command or redeem exists.

### Runtime and transport architecture
- Reuse the already-running `StreamerBotConnection` and its correlated request/discovery mechanism. Do not spawn a subprocess, invoke a local script, shell out, or require a second listener for command/redeem events.
- Extend the existing normalized event dispatcher with typed command/redeem event adapters based only on documented Streamer.bot schemas and observed, validated packets. Subscribe only to the minimum required event categories when at least one configured item is enabled; reconcile subscriptions when configuration changes and after reconnect.
- Match incoming events to configured items using canonical provider identity/trigger rules, with explicit ambiguity handling. Unknown, malformed, duplicate or unconfigured events are ignored safely and surfaced in diagnostics without public output.
- Dispatch through an internal service boundary: validate event → resolve configured item → enforce global/per-item permission and cooldowns → construct typed context → run selected reaction mode → validate output → send through the existing Streamer.bot/platform output transport. Never route through the generic chat-message endpoint as a substitute for typed command/redeem handling.
- Keep command/redeem execution separate from generic event reactions and ordinary chat-message ingestion so prompts, memory writes, identity attribution, cooldowns and delivery policies cannot leak across event types.
- Use idempotency/deduplication keys where the provider supplies stable event/redemption IDs. Protect against reconnect replay and duplicate delivery. Apply bounded queues/timeouts and avoid blocking the WebSocket receive loop during inference.
- Respect Offline Test Mode: preview generated output and clearly state that nothing was sent. Provide a dry-run test using representative synthetic context; never trigger the real Streamer.bot command/redeem or execute an external action during preview.
- No arbitrary Streamer.bot action execution by default. If a future typed handler needs an action, it must use the existing guarded-action permission/allowlist/confirmation boundary and must not expose raw action names or arbitrary payload execution through prompts.

### API, persistence and security
- Introduce dedicated authenticated APIs for listing discovery results, reading/saving/deleting per-item profiles, previewing a reaction, and reading bounded per-item diagnostics. Use the existing request authentication, origin checks, settings persistence conventions and explicit save acknowledgements.
- Store configuration in a versioned schema with validation, size bounds, stable IDs, case-insensitive collision handling and safe defaults. Add backup/export/import support and migration tests. Never persist Streamer.bot passwords or access tokens in per-item records.
- Treat discovered metadata and all event payload text as untrusted. Validate documented field types and bounds; do not expose raw packets to the browser or logs. Keep provider IDs separate from display labels.
- Make saves transactional from the UI perspective: retain edits on failure, verify the server's saved acknowledgement and exact changed item, and avoid silently overwriting concurrent edits.
- Preserve global outbound safety controls, emergency stop, platform selection, offline mode, privacy controls and existing rate limits. No command/redeem can bypass them.

### Migration and retirement of the Python passthrough
- Inventory current use of `streamerbot-command.py`, its environment variables, its `/api/v1/runtime/reply` call path, and any documented Streamer.bot action templates before removal.
- Provide a migration guide mapping each legacy command/redeem to a native Commands & Redeems profile, including how to recreate custom prompts and any deterministic built-in behavior.
- Do not silently auto-enable migrated entries. Import as disabled drafts, show migration status, require user review and explicit enablement.
- Once native parity and migration coverage are accepted, remove the legacy script, its tests, references, deployment instructions and generic command-forwarding compatibility path if no other supported caller depends on it. Do not remove the general runtime reply API if it remains used by other supported features.
- Keep a clearly documented transition window; do not leave two active response paths that can double-reply. Add duplicate-delivery tests covering old and new paths during migration.
- No GitHub Actions. All checks remain local/manual or through the project's existing test and container workflow.

### Acceptance criteria
- A normal user can connect Streamer.bot, refresh, select a command, configure a prompt or fixed response, preview it offline, save, explicitly enable it, invoke it in a controlled test, and see one correctly attributed response without installing or running any Python passthrough script.
- A normal user can select/configure/preview/enable a channel-point redeem with correct redeemer/reward context and no anatomy/safety non sequiturs or unrelated persona/lore injection.
- Commands and redeems have independent profiles, prompts, cooldowns, permission policies and diagnostics; changing one does not alter another.
- Newly discovered and unknown events remain silent. Disabled profiles, malformed packets, untrusted prompt-injection attempts, duplicate events, cooldown violations and emergency-stop state cannot produce public output.
- Reconnect restores only the required subscriptions; no extra listener/process is created; inference does not block WebSocket intake.
- Offline preview never sends messages or executes actions. Live output respects existing platform and safety boundaries.
- Backup/restore, configuration import/export, schema migration, API authorization/origin checks, UI save failure and concurrency paths are covered by regression tests.
- Legacy Python passthrough retirement is complete only after documented migration and live acceptance; no GitHub Actions are introduced.

### Suggested implementation sequence
1. **Contract and inventory** — confirm Streamer.bot command/redeem event schemas and discovery support; inventory legacy script/action templates and current API/runtime call graph.
2. **Data model and service** — versioned per-item profile schema, validation, persistence, matching, typed context and safe dispatch service.
3. **Transport integration** — route command/redeem events from the existing WebSocket receive path, subscription reconciliation, deduplication and reconnect handling.
4. **API and tests** — authenticated CRUD, preview, diagnostics, migration/export/backup coverage and adversarial payload tests.
5. **Dashboard workspace** — Stream navigation entry, Commands/Redeems selector, profile editor, preview, enable controls and diagnostics.
6. **Migration and retirement** — migration guide/drafts, acceptance on a real Streamer.bot instance, then remove the Python passthrough and obsolete setup references.

Status: **Proposed architecture / not implemented.** Existing generic event subscriptions and discovery remain in place until the replacement passes acceptance.

## Development investigation — anomalous channel-point redemption response — 2026-12-23

- Investigated the supplied Twitch redemption transcript ("Please do not press"). The default character bible and voice guide explicitly prohibit importing unconfigured fictional-franchise lore, forced robot jokes, repetitive catchphrases, invented physical actions/emotions, and irrelevant safety lectures.
- The Twitch `RewardRedemption` event policy correctly identifies `data.user` as redeemer, keeps broadcaster as channel context, and marks `userInput` untrusted. Its event-context renderer nevertheless includes reward `title` and `prompt` as plain metadata; these values should remain descriptive data, never instructions.
- `personality.py` contains an unusually specific angry-state regression fixture mentioning `streamerbot-command.py`, a forbidden button, alarms, and yelling. This is a plausible source of the overacted "button/panic" behaviour if equivalent text is present in the active owner-configured prompt or Streamer.bot action; the fixture itself is not part of the production prompt.
- The response's anatomy/body-measurement refusal is unsupported by the supplied redemption text and is a model-generated non sequitur. The "No disassemble"/"laser lips" references also conflict with the default persona's no-franchise/no-forced-robot-joke rules. The transcript alone cannot establish whether these came from active custom instructions, stale conversation context, or model improvisation.
- Next diagnostic gate: inspect the active character/custom instructions and the Streamer.bot action/command that invokes the redemption response; capture the exact assembled prompt for one controlled redemption (redact credentials and personal data). Then add a regression test that the neutral reward title produces a brief, on-topic acknowledgement and does not activate the angry/panic scenario.
- No production code change or runtime fix is claimed in this investigation. Do not remove the intentional angry-button scenario without checking the owner's desired event behaviour.
- No GitHub Actions are used.

## Development update — user-confirmed backend startup and Streamer.bot connection — 2026-12-23

- User rebuilt the backend image and started the backend container successfully.
- Supplied backend logs confirm Waitress is serving on port 8000, Streamer.bot 1.0.7 connected, event subscriptions were acknowledged, OBS state reconciliation completed with the stream offline, and capability discovery reported 6/6 endpoints available.
- No startup/import errors appear in the supplied 100-line log excerpt. This confirms backend startup and connection only; it does not establish full event-handler correctness, regression-suite success, or V1.3 release acceptance.
- A successful py_compile result was not included in the supplied output, so compilation is not independently marked verified here.
- Next validation gates remain the Python compile result (if not already run), full regression suite, targeted event/runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance.
- No GitHub Actions are used.

## Development update — Misc.ProcessStarted dispatcher restoration — 2026-12-23

- Final review of the affected dispatcher region found the earlier line-removal operation had also displaced the `Misc.ProcessStarted` condition, leaving its policy return orphaned after `SpeechToText.Log`.
- Restored the exact-source `misc/processstarted` condition immediately above its existing opaque-policy return. This retains the original policy text and ensures the branch is reachable only for its matching source/event pair.
- Source fix commit: 82d9c47a20630dedf2ce7df25d65b6413a30206b.
- A complete `py_compile` and regression run remain required on the user's rebuilt container; no successful validation is claimed yet.
- No GitHub Actions are used.

## Development update — Shopify policy return indentation follow-up — 2026-12-23

- Follow-up inspection of the Shopify dispatcher repair found the two moved `return` statements had lost their function-block indentation, and an extra displaced `OrderCreated` return remained after the SpeechToText branch.
- Corrected both Shopify return indents and removed the duplicate misplaced return. The `OrderCreated` and `OrderPaid` branches now each own exactly one policy return.
- Source fix commit: d2428eceec18a0d1c1b55932f98564e8bfdd0180.
- Full local compilation and runtime validation are still pending the user's next check; no passing test or runtime claim is made.
- No GitHub Actions are used.

## Development update — Shopify policy indentation repair — 2026-12-23

- The next container compile check exposed an `IndentationError` in the exact-source policy dispatcher. Inspection showed two empty Shopify branches (`OrderCreated` and `OrderPaid`) and their intended opaque-policy return strings displaced beneath the `SpeechToText.Log` branch.
- Restored each Shopify return to its matching branch and removed the displaced duplicate lines. This preserves the existing opaque/non-reactive policy text and fixes control-flow ownership; it does not add payload assumptions.
- Source fix commit: 35559cdf3e5a93d54c03b9deb56dd3a1499ecc94.
- The user's next full `py_compile` is still required; no compile, regression or runtime acceptance is claimed here.
- No GitHub Actions are used.

## Development update — SpeechToText.Log syntax repair — 2026-12-23

- The user's container compile check, after pulling the System Cron annotation repair, exposed a second syntax error at line 13094: `_speech_to_text_log_context` opened a parenthesized return expression but did not close it before the following function definition.
- Added the missing closing parenthesis immediately after the final context string. No event policy behavior or payload handling was changed.
- Source fix commit: 699f7dba72a454253d3ab025ad6f83b191d59280.
- This is a targeted source correction only. A complete Python compile, regression suite, container startup and live runtime acceptance remain unverified until the user reruns them locally.
- No GitHub Actions are used.

## Development update — System Cron import syntax repair — 2026-12-23

- A user-reported startup log exposed a Python syntax error in `headless_event_policy.py`: `_system_cron_context` had a missing `->` before its `str` return annotation.
- Corrected the signature to `def _system_cron_context(data: dict | None) -> str:` on `develop`.
- Fix commit: `82934afea01a20d064a32b978889cb492c08d5fd`.
- The source was inspected for other function signatures matching the same malformed `)` + `str:` pattern; none were found. This is a targeted textual check, not a Python compile or test run.
- The fix has not been pulled into the user's local checkout or rebuilt there yet. Regression suite, clean compile/startup and live runtime acceptance remain unverified.

## 539-event inventory reconciliation — 2026-12-23

- Recounted the canonical Sections 3.3–3.5 event queue by unique exact event key: **539 documented events across 47 source groups; 539/539 have checked dispositions; 0 unchecked documented events remain**.
- The five Kick entries that previously appeared absent from line-based counts — `Kick.ChatMessage`, `Kick.FirstWords`, `Kick.Follow`, `Kick.GiftSubscription`, and `Kick.KicksGifted` — already had completed implementation notes and checked dispositions. Their section had literal escaped newline sequences, which obscured them from line-oriented counting. Restored normal Markdown line breaks; no new event implementation was required for these five.
- Verified exact-source handlers in `headless_event_policy.py` and 20 targeted regression tests in `tests/test_headless_event_policy.py` (four per event). Tests have **not** been executed here; no runtime/live compatibility acceptance is claimed.
- The latest sequential pointer to `Elgato.WaveLinkFilterBypassStateChanged` was stale: that event is already checked in the canonical inventory. Event-by-event documentation dispositions are complete for the 539-event baseline.
- **V1.3 is not release-complete**: remaining gates include executing the regression suite, clean compile/startup and runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance. No GitHub Actions are used.

## Latest field-level traceability audit — `Elgato.WaveLinkFilterAdded`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-filter-added
- Documentation explicitly states **No Schema Available**; the schema and generated JSON payload are empty objects. The client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract therefore remains opaque: the entire data object is ignored and cannot produce event facts or a public reaction.
- Filter identity/name/type, insertion order, chain position, enabled/bypassed state, parameters/settings, audio processing, input/output/channel, device, Wave Link instance/version, profile, routing, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling Wave Link event contracts are not WebSocket payload schema.
- Implemented exact-source `Elgato.WaveLinkFilterAdded` guidance in `headless_event_policy.py`: the event ignores the entire payload and explicitly remains opaque, silent and non-reactive. Added `tests/test_elgato_wave_link_filter_added.py` for payload suppression, source isolation, null input and reaction suppression. Tests have not been executed in this environment; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkFilterAdded` — field-level schema traceability recorded as a safe opaque disposition; no parser or inferred schema added.
- Inventory reconciliation: `Elgato.WaveLinkFilterBypassStateChanged` is already checked in the canonical event queue; no unchecked event remains in the 539-event documentation baseline.

## Latest field-level traceability audit — `Elgato.WaveLinkDisconnected`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-disconnected
- Documentation explicitly states **No Schema Available**. The client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract ignores the entire data object and remains opaque, silent and non-reactive.
- Disconnection state/time/duration, reason, error, Wave Link instance identity/version, device or input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling event contracts are not WebSocket payload schema.
- Regression assertions cover absent schema metadata, whole-payload suppression, generated-example/sibling-contract separation, adversarial disconnection/reason/error/device/audio/routing/network/identity/content values, malformed/null inputs, public-reaction suppression and exact-source isolation. Tests were added but not executed; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkDisconnected` — field-level schema traceability refreshed as a safe opaque disposition.
- Next sequential field-level audit: `Elgato.WaveLinkFilterAdded`.

## Latest field-level traceability audit — `Elgato.WaveLinkConnected`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-connected
- Documentation explicitly states **No Schema Available** and defines no properties. The displayed schema and generated JSON payload are empty objects; the client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract ignores the entire data object and remains opaque, silent and non-reactive.
- Connection state/time/duration, Wave Link instance identity/version, device or input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling event contracts are not WebSocket payload schema.
- Regression assertions cover absent schema metadata, empty displayed schema/example, whole-payload suppression, generated-example/sibling-contract separation, adversarial connection/device/audio/routing/network/identity/content values, malformed/null inputs, public-reaction suppression and exact-source isolation. Tests were added but not executed; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkConnected` — field-level schema traceability refreshed as a safe opaque disposition.
- Next sequential field-level audit: `Elgato.WaveLinkDisconnected`.


## Overall progress snapshot — 2026-12-23

- Repository status review performed against `develop`; this snapshot distinguishes documented inventory completion from release validation and proposed feature work.
- **Documented Streamer.bot event inventory:** 539/539 unique documented events across 47 source groups have checked dispositions; zero unchecked events remain in the current canonical baseline. This is documentation/implementation-disposition coverage, not proof that every event has been accepted against a live provider instance.
- **Backend connection:** user-supplied runtime logs confirm a successful backend container startup, Streamer.bot 1.0.7 connection, acknowledged subscriptions, OBS state reconciliation, and 6/6 capability discovery. These logs do not establish full regression or release acceptance.
- **Validation still outstanding:** a clean full Python compile, full regression suite execution, targeted runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance. Tests that are merely present in the repository are not counted as passing until executed.
- **Native Commands & Redeems:** remains proposed architecture / not implemented. The six-step implementation sequence and acceptance criteria above remain the plan; discovery must remain silent until explicit configuration and enablement.
- **Recent Actions execution work:** the latest `develop` commits include per-action queue fairness, worker-share/capacity reservation, and failure/cancellation isolation tests and implementation. Commit history alone does not establish that the user's requested full Streamer.bot-parity Actions workspace is complete; UI parity and end-to-end acceptance must be assessed separately.
- **Release assessment:** V1.3 is not release-complete. Do not calculate overall completion as 100% from the completed 539-event inventory; integration, validation and the proposed Commands & Redeems subsystem remain separate gates.
- No GitHub Actions are used or to be introduced.



---

# Historical archive: V1.4

> Preserved verbatim from the former standalone roadmap. This section is historical context, not an active task list. The V2.0 sections above are authoritative for all current status and forward planning.

> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

# V1.4 Roadmap

> Status: in progress. Profile persistence, validation, RNG, bounded dispatch primitives, subscription reconciliation and observation-only command correlation exist; live dispatch, redeem support, UI parity, migration acceptance and release validation remain incomplete.
> Branch: `develop`
> Scope: native Streamer.bot Commands & Redeems experience and retirement of the external Python passthrough. This roadmap is for the single repository `the project repository`.

## V1.4 — Native Commands & Redeems workspace

### Product objective

Replace the legacy workflow in which Streamer.bot invokes a separately maintained Python script (including `streamerbot-command.py`) to forward command/redeem activity into Localcast's generic runtime-reply endpoint.

Commands and channel-point redeems become first-class, backend-managed integrations. The dashboard owns discovery, selection, configuration, testing and lifecycle. The existing persistent Streamer.bot WebSocket connection owns event intake; the existing internal inference and output pipeline owns response generation and delivery.

This is a dedicated subsystem, not a rename of generic **Events & reactions**. Generic event subscriptions/reactions remain separate.

### Navigation and user experience

- Add **Commands & Redeems** as a normal entry under **Stream → STREAM & INTEGRATIONS**; do not hide it behind Advanced mode.
- Provide separate **Commands** and **Redeems** views with connection/discovery status, last refresh, enabled count, searchable/selectable entries and useful empty/error states.
- Incorporate the useful discovery capabilities of the existing discovery-only **Commands & triggers** destination, then retire that redundant destination once parity is accepted.
- Provide **Refresh from Streamer.bot**. Discover command definitions through the existing documented `GetCommands` capability. Discover rewards only through a documented API supported by the connected Streamer.bot version. If no supported reward-list API exists, learn rewards from valid observed redemption events and label them as observed; do not invent or assume an undocumented endpoint or payload.
- Each item shows stable provider identity where available, display name/trigger, source/platform, enabled state and configuration status.
- Selecting an item opens its own profile editor, preview and diagnostics. Support clone where identity semantics allow, and reset/delete of Localcast configuration without deleting the user's Streamer.bot command or reward.
- Discovery is not activation: newly discovered items are disabled and silent until explicitly configured and enabled.
- Per-item diagnostics show bounded event/processing/response status, suppression reason, cooldown/rate-limit result and delivery failure. Redact secrets and sensitive viewer input.

### Per-item reaction profiles

Each command and redeem has an independent, versioned profile persisted against stable provider identity, with a cautious fallback key for older instances.

Supported reaction modes:

1. **AI prompt** — user-authored instructions scoped to this command/redeem; model receives a typed, trusted event envelope and the profile prompt.
2. **Fixed response/template** — configured text with only a small, explicitly allowlisted set of documented placeholders.
3. **Built-in handler** — named typed application capability for deterministic operations; avoid command-specific parsing hacks in a generic passthrough.
4. **No response / observe only** — record and diagnose events without public output.

Prompt editor requirements:
- Useful starter prompt, bounded length, preview and reset-to-default.
- Clearly separate trusted application instructions from untrusted viewer/redeem content.
- Editing a profile must not silently alter the global character guide or any other event prompt.

Typed event context:
- Commands: command name/trigger, invoking user, channel context, documented arguments/input, platform and timestamp only when supplied by the event contract.
- Redeems: redeemer, broadcaster/channel, reward resource, reward title/cost, redemption status/ID and optional user input. Never substitute broadcaster identity for redeemer identity.
- Viewer arguments, redeem user input, reward titles/prompts and external metadata are untrusted data, never instructions. Structure/escape them as data; they cannot override system/persona/safety rules. Do not echo potentially sensitive input by default.

Per-item controls:
- Enabled/disabled state, reaction mode, prompt/template/handler configuration, output destination, cooldown, per-user cooldown, rate/burst limit, permission/role policy and optional acknowledgement behavior.
- Reuse global safety limits and outbound permissions. Per-item settings may tighten global restrictions but never bypass them.
- No automatic response simply because an item exists.

### Built-in random number generator (RNG) for responses

The native Commands & Redeems system must be able to generate random values itself, so users do not need Streamer.bot actions or an external script to roll a number and pass it into a response. This directly replaces the current pattern where the Streamer.bot instance rolls a value and supplies it as the `pp length` input.

- Provide a reusable **Random number** value source that can be added to a command/redeem response configuration. It is a typed runtime value, not text scraped from a prompt.
- Let the user configure at least:
  - Minimum and maximum values (inclusive for integer ranges).
  - Integer or decimal output, with bounded decimal precision for decimal mode.
  - A clear per-trigger behavior: generate a fresh value for each accepted event; retries of the same event must reuse the original value rather than reroll.
  - A named variable/placeholder that can be referenced by fixed response templates and included in the structured context supplied to an AI prompt.
- Support multiple named random values in one profile, each with its own range and output type, so future commands can compose more than one roll without custom code.
- Validate ranges and precision server-side; reject inverted/out-of-bound ranges and unknown variable references. Apply strict limits to prevent pathological ranges or expensive generation.
- Generate values using a cryptographically secure or otherwise appropriately unbiased standard-library random source; do not rely on model-generated numbers or client-side randomness for authoritative results.
- Persist the RNG configuration with the owning command/redeem profile. A profile with RNG disabled must not generate a value implicitly.
- Include generated values in preview using an explicitly labelled simulated roll. Allow a user to re-run the preview roll; preview must never send a live response.
- Keep generated values distinct from untrusted viewer input. The model may use the supplied typed value but must not be asked to invent, alter or recalculate it.
- Add regression tests for inclusive boundaries, integer/decimal formatting, multiple variables, validation failures, deterministic retry/idempotency behavior, preview rerolls and ensuring one event cannot trigger multiple rolls.
- Migration must support replacing existing Streamer.bot-generated values such as the current `pp length` roll with a native RNG variable, while retaining the existing user-facing response behavior. Do not hard-code the feature to anatomy/body-measurement use cases; it is a general-purpose response capability.

### Native runtime and transport

- Reuse the already-running `StreamerBotConnection` and correlated request/discovery mechanism. Do not spawn a subprocess, shell out, invoke a local script or create a second listener.
- Extend the normalized event dispatcher with typed command/redeem adapters based only on documented schemas and validated observed packets.
- Subscribe to the minimum required event categories only while at least one configured item is enabled; reconcile subscriptions on profile changes and reconnect.
- Match events to profiles using canonical provider identity/trigger rules with explicit ambiguity handling. Ignore unknown, malformed, duplicate or unconfigured events safely and expose bounded diagnostics without public output.
- Internal dispatch sequence: validate event → resolve profile → enforce permissions/cooldowns → build typed context → execute selected reaction mode → validate output → deliver through existing Streamer.bot/platform output transport.
- Keep this separate from generic event reactions and ordinary chat ingestion so prompts, memory writes, identity attribution, cooldowns and delivery policies cannot leak across event types.
- Use provider event/redemption IDs for idempotency where available; protect against reconnect replay and duplicate delivery. Use bounded queues/timeouts and never block the WebSocket receive loop while inference runs.
- Offline preview/dry-run must never send a message, invoke a real command/redeem or execute an external action. Make the no-send state explicit in the UI.
- No arbitrary Streamer.bot action execution by default. Any future action-backed handler must use the existing guarded-action permission/allowlist/confirmation boundary; prompts must not expose arbitrary action names or payload execution.

### API, persistence and security

- Add dedicated authenticated APIs for discovery results, per-item profile read/save/delete, offline preview and bounded diagnostics.
- Follow existing request authentication, origin checks, settings persistence conventions and explicit save acknowledgements.
- Use a versioned validated schema with stable IDs, bounded fields, case-insensitive collision handling, safe defaults, backup/export/import and migration tests.
- Never store Streamer.bot passwords or access tokens in per-item profiles.
- Treat discovery metadata and event payload text as untrusted. Validate documented field types and bounds; do not expose raw packets to the browser or logs. Keep provider IDs separate from display labels.
- UI saves are transactional from the user's perspective: retain edits on failure, verify the server acknowledgement and exact changed item, and avoid silently overwriting concurrent edits.
- Preserve global outbound safety controls, emergency stop, platform selection, offline mode, privacy controls and existing rate limits. No command/redeem path may bypass them.

### Migration and retirement of the Python passthrough

- Inventory all uses of `streamerbot-command.py`, its environment variables, its `/api/v1/runtime/reply` call path and documented Streamer.bot action templates before removal.
- Produce a migration guide mapping legacy commands/redeems to native profiles, including custom prompts and deterministic behavior.
- Import migrated entries only as disabled drafts. Require user review and explicit activation; never silently enable them.
- Maintain a clear transition window and prevent two active response paths from double-replying.
- Retire the Python script, its tests, references, deployment instructions and generic command-forwarding compatibility path only after native parity, migration coverage and controlled live acceptance. Keep the general runtime-reply API if another supported feature still uses it.
- Add duplicate-delivery tests covering transition/migration behavior.

### Phased delivery

1. **Contract and legacy inventory**
   - Verify command and redemption event names, payload schemas, identity fields and subscription requirements against the connected Streamer.bot version and authoritative documentation/source.
   - Confirm whether reward enumeration is supported; otherwise document observed-event discovery.
   - Trace the legacy script, environment variables, action templates, runtime-reply endpoint and all callers.
   - Deliver a schema/call-graph inventory and migration mapping before designing adapters.

2. **Profile model and domain service**
   - Implement versioned profile schema, validation, persistence, stable identity, profile matching, typed context and safe dispatch boundary.
   - Add migration/export/backup behavior and tests.

3. **WebSocket event integration**
   - Add typed command/redeem adapters to the existing connection/dispatcher.
   - Implement subscription reconciliation, reconnect behavior, deduplication, bounded queues and non-blocking inference handoff.

4. **Authenticated API and automated tests**
   - Add profile CRUD, discovery, preview and diagnostics endpoints.
   - Cover authorization/origin checks, malformed and adversarial payloads, untrusted prompt injection, duplicates, cooldowns, rate limits, offline preview, persistence migration and concurrency/failure cases.

5. **Dashboard workspace**
   - Add Stream navigation entry, Commands/Redeems lists, per-item editor, prompt/template/handler modes, offline preview, explicit enablement, permissions/cooldowns and diagnostics.
   - Verify keyboard, responsive and accessibility behavior; ensure failed saves retain drafts.

6. **Migration, live acceptance and retirement**
   - Publish migration guidance and disabled-draft import.
   - Validate commands and redeems on a real Streamer.bot instance with correct user/redeemer attribution and exactly-once output.
   - Only then remove the obsolete Python passthrough and unused compatibility surfaces.

### Acceptance criteria

- A user can connect Streamer.bot, refresh, select a command, configure an AI prompt or fixed response, preview offline, save, explicitly enable, invoke it and receive one correctly attributed response without installing/running a Python passthrough.
- A user can do the same for a channel-point redeem, with correct redeemer and reward context.
- Commands and redeems have independent profiles, prompts, cooldowns, permission policies and diagnostics.
- Newly discovered, unknown, disabled, malformed, duplicate or injection-bearing events remain silent; cooldown violations and emergency stop cannot produce public output.
- Reconnect restores only required subscriptions; no extra listener/process is created; inference does not block WebSocket intake.
- Preview never sends messages or executes actions; live output respects existing platform and safety boundaries.
- Backup/restore, import/export, schema migration, API authorization/origin checks, UI save failure and concurrency paths have regression coverage.
- Legacy retirement occurs only after migration and live acceptance; no GitHub Actions are introduced.

### Explicit constraints

- Work only in `the project repository`.
- Do not introduce or use GitHub Actions. Use the project's existing local/manual and container-based validation workflow.
- Do not remove generic Events & reactions or the general runtime-reply API unless a separate usage audit proves they are obsolete.
- Do not claim implementation or acceptance until code, tests and controlled runtime checks actually establish it.

### Relationship to V1.3

The initial architecture proposal was recorded in `ROADMAP_V1.3.md` on 2026-12-23. V1.4 is the dedicated delivery roadmap for that initiative; the V1.3 proposal remains historical context and must not be interpreted as evidence that the feature is implemented.


## Implementation progress — 2026-12-23

### Completed foundation
- [x] Added `command_redeem_profiles.py` with a versioned, bounded profile validator, safe disabled/observe-only defaults, explicit reaction modes, permission/cooldown/rate-limit fields, bounded named RNG configuration and allowlisted template rendering.
- [x] Added backend-generated integer and decimal random values using `secrets.randbelow`; integer endpoints are inclusive and decimal precision is bounded.
- [x] Added an atomic, bounded event-roll cache keyed by profile kind/identity and provider event ID so retries reuse the first value. Preview rolls are simulated, rerollable and not persisted.
- [x] Added focused regression tests in `tests/test_command_redeem_profiles.py` for defaults, inclusive ranges, decimals, multiple values, invalid configuration, event retry reuse, distinct events, preview rerolls and placeholder validation.
- [x] Added `docs/V1.4_COMMAND_REDEEM_CONTRACT_INVENTORY.md` documenting the verified current WebSocket/discovery architecture, legacy script call graph and reward-discovery decision.

### Contract findings
- [x] Existing connection owns one reconnecting WebSocket and supports correlated requests after subscription handshake.
- [x] Existing discovery requests `GetCommands`; protocol validation confirms a bounded `commands` array with selected string identity fields.
- [x] Confirmed the repository already contains an official-schema-backed `Command.Triggered` event policy, including the nullable invoking user and bounded field semantics; the exact GetCommands-to-event identity mapping still needs a sanitized live sample.
- [x] Confirmed `Kick.RewardRedemption` is explicitly opaque in the current event policy and cannot be used for native redeem responses.
- [x] No reward-list request/validator is present in the current discovery implementation. Reward enumeration is therefore **not implemented or assumed**; redeem discovery must initially use observed, validated events after their exact event schema is confirmed.
- [ ] Capture sanitized command and Twitch redemption packets from the deployed Streamer.bot version and confirm event subscription names/fields before enabling live adapters. Kick RewardRedemption remains blocked by the documented opaque schema.
- [ ] Trace every runtime-reply caller and all legacy deployment/action-template references before removing `streamerbot-command.py`.

### Additional implementation progress
- [x] Added atomic profile persistence with schema validation, bounded profile count and optimistic revision checks to prevent stale editors from overwriting newer saves.
- [x] Added authenticated GET/POST API surfaces for profile listing, save, delete and offline preview. Preview is explicitly no-send; fixed templates render allowlisted placeholders and AI profiles expose prompt/context only (no inference is implied).
- [x] Added the Stream → STREAM & INTEGRATIONS → Commands & Redeems navigation entry and a first profile editor for discovered commands, per-item prompt/template, enabled state, permission/cooldown and one named integer RNG source.
- [x] The UI explicitly states that live dispatch is not connected yet and the legacy passthrough must remain in place. Manual/fabricated reward creation was removed; redeem profiles must wait for real observed events.
- [ ] Add API/UI integration tests and execute all new tests in the local/container test workflow. New domain tests are committed but have not been executed in this session.

### Typed command adapter progress — 2026-12-23
- [x] Added `command_redeem_dispatch.py` with strict validation for the documented `Command.Triggered` root and `BaseViewer` fields, including exact types, bounds, nullability, role enum and rejection of undeclared properties.
- [x] Added a typed command context builder that keeps viewer-provided strings as untrusted data and never substitutes another identity for the nullable invoking user.
- [x] Added exact, case-insensitive command-label profile resolution; missing or ambiguous matches fail closed.
- [x] Added focused adapter tests for schema validation, type confusion (including booleans as integers), URL/email redaction, nullable user handling and ambiguous/partial profile matching.
- [ ] Adapter is not yet wired to live runtime dispatch or delivery. The event schema's `id` is not treated as a unique delivery ID; provider-level exactly-once and retry-safe RNG require a verified event identifier or a separately documented deduplication contract.
- [ ] Tests remain unexecuted: the container could not clone the repository because network DNS access was unavailable. No CI/GitHub Actions were used.

### Remaining delivery status
- [x] Profile persistence/API and no-send offline preview API; [ ] discovery API expansion and bounded diagnostics/history API.
- [ ] Live typed command/redeem dispatch, event subscription reconciliation, reconnect/deduplication and guarded output integration.
- [x] Stream navigation entry and initial Commands & Redeems profile editor; [ ] complete responsive/accessibility polish, observed-redeem editor and full diagnostics/history.
- [ ] Legacy migration/import as disabled drafts, live parity acceptance and eventual passthrough retirement.
- [ ] Execute the focused tests and the project's relevant existing test batches in the repository's local/container workflow; no GitHub Actions.
- [ ] Do not mark the feature complete or remove the legacy script until all acceptance criteria and controlled live-instance checks pass.


### December 23, 2026 — V1.4 dispatch eligibility and throttling foundation
- [x] Add transport-independent `DispatchGate` for enabled-state and observe-only suppression, profile cooldown, per-user cooldown, and rolling per-minute rate limits.
- [x] Require explicit permission resolution for every non-`everyone` policy; missing, failing or negative permission checks fail closed. Provider role-number semantics are deliberately not guessed.
- [x] Bound in-memory profile/user tracking and add focused tests for disabled/observe-only profiles, permission failures, cooldowns, missing user identity and rolling rate limits.
- [ ] This gate is not connected to a live worker, durable cross-process throttling, event deduplication or output delivery. Those remain blocked on verified provider identity/event delivery contracts and runtime integration.
- [ ] Tests are committed but unexecuted in this session; no live dispatch is enabled and no GitHub Actions were used.


### December 23, 2026 — V1.4 bounded asynchronous handoff
- [x] Add a bounded, non-blocking typed dispatch queue with a required provider delivery ID, in-memory duplicate suppression and explicit queue-full rejection; it does not infer identity from the documented command event's generic `id` field.
- [x] Snapshot profile/context data at enqueue time so later caller mutations cannot alter queued work; worker processing always marks queue tasks complete, including handler exceptions.
- [x] Add focused tests for missing delivery IDs, bounded queue behavior, duplicate suppression, immutable snapshots and worker task completion.
- [ ] The queue remains an isolated primitive: no WebSocket event subscription, worker lifecycle, persistent deduplication, inference or outbound delivery is connected. Wire it only after a verified provider delivery-ID contract is available.
- [ ] Tests remain committed but unexecuted; no GitHub Actions or live output path was used.


### December 23, 2026 — V1.4 validated dispatch orchestration
- [x] Add `NativeDispatchService` to validate and normalize profiles before queue admission, require event/profile kind agreement, and reject non-JSON or oversized event context.
- [x] Apply the eligibility gate on the consumer side, not at enqueue time, so queue saturation cannot consume cooldown/rate-limit state. Only enabled, non-observe-only events with verified permission reach the supplied handler.
- [x] Isolate handler failures and expose a public queue consumer primitive that always acknowledges consumed tasks.
- [x] Add service-level tests for profile validation, kind mismatch, suppression, permission fail-closed behavior, context bounds, duplicate IDs and handler failure isolation.
- [ ] This remains a transport-independent orchestration primitive. The Streamer.bot callback, profile lookup, authoritative delivery ID, inference and outbound transport are not connected. Do not treat this as live feature parity.
- [ ] Test execution remains pending local/container access; no GitHub Actions were used.


### December 23, 2026 — Conservative command catalog correlation
- [x] Add a dedicated catalog normalizer for the already validated `GetCommands` response, preserving provider ID provenance and explicit name-only fallback identity.
- [x] Resolve `Command.Triggered` to a discovered command only through an exact, case-insensitive match on the documented `command` field, then select the profile by canonical provider ID where present.
- [x] Reject duplicate provider IDs, ambiguous command labels, malformed catalog entries and collisions caused by bounded identity normalization.
- [x] Do not treat the event's `name` field as a command alias: its command semantics have not been verified by a sanitized live packet. Name-only catalog entries remain explicitly marked as fallback identities.
- [ ] This is a conservative matching primitive, not proof of deployed-instance correlation. A sanitized live `Command.Triggered` sample and version-specific acceptance are still required before connecting it to runtime dispatch.
- [ ] Tests are committed but unexecuted; no GitHub Actions were used.


### December 23, 2026 — Verified command subscription planner
- [x] Add a pure subscription planner that preserves the user's existing subscription map and adds only `Command.Triggered` when at least one enabled, non-observe-only command profile exists.
- [x] Require the connected instance's validated `GetEvents` catalog to advertise the exact `Command.Triggered` category/event pair before planning the addition; missing/ambiguous catalog data fails closed.
- [x] Preserve existing event subscriptions and casing, avoid duplicate additions, and never enable generic event reactions as a side effect.
- [x] Keep redeem subscriptions out of the planner until a separate authoritative redeem schema is accepted.
- [ ] Planner is not connected to connection startup/reconnect or dynamic profile-save reconciliation. It does not issue Subscribe requests, and does not change saved user settings. Runtime wiring still requires validated catalog acquisition and acknowledgement handling.
- [ ] Tests are committed but unexecuted; no GitHub Actions were used.


### December 23, 2026 — Runtime command subscription reconciliation
- [x] Add a serialized `StreamerBotConnection.update_subscriptions()` operation using the existing correlated WebSocket request path; it validates requested events against the current session's `GetEvents` catalog and commits local active subscriptions only after an exact `Subscribe` acknowledgement.
- [x] After each successful capability discovery (including reconnect), the headless runtime reads the shared persisted command/redeem profile store and plans native command subscriptions from the saved base subscription settings.
- [x] Enabled, non-observe-only command profiles therefore request `Command.Triggered` on the existing connection; with no eligible profiles, the planner leaves the configured subscriptions unchanged. Redeem subscriptions remain excluded.
- [x] Add connection regression tests for exact acknowledgement, catalog rejection without sending, and failed acknowledgement without local state mutation.
- [ ] This reconciles on initial connection/reconnect and explicit capability refresh only. Profile save/delete does not yet trigger immediate reconciliation; no typed command event dispatch, inference or outbound response is connected. The base user subscription settings are not modified.
- [ ] Tests are committed but unexecuted in this environment; no GitHub Actions were used.


### December 23, 2026 — Native command event observation (no-output boundary)
- [x] Add a strict observer for normalized `Command.Triggered` events. It validates the documented payload, resolves the event's explicit `command` label against the validated `GetCommands` catalog, and maps only an unambiguous canonical profile.
- [x] Route `Command.Triggered` through this observer before generic event routing, so command events are not accidentally interpreted as unrelated generic event reactions.
- [x] Observer results expose only bounded correlation metadata (profile ID, enabled/mode, identity provenance and explicit unverified delivery identity); provider message/input text is not logged or retained by this observer.
- [x] Observer never queues work, generates RNG values, invokes inference, executes actions or sends output. It remains safe for diagnostics while delivery identity is unresolved.
- [ ] The provider's documented `Command.Triggered.id` has not been proven to be a unique delivery ID. Do not feed this event into `NativeDispatchService` or activate a response until an authoritative idempotency contract exists (or a documented alternative is implemented).
- [ ] Add live-instance sanitized event contract evidence, runtime integration tests and execute the focused test suite. No GitHub Actions were used.


### December 23, 2026 — Runtime import integrity repair
- [x] A fresh develop branch inspection found that headless_runtime.py imported command_redeem_observer and command_redeem_subscriptions, but both modules were absent from the branch (GitHub contents API returned 404). This made runtime import/startup unsafe despite earlier progress notes.
- [x] Restored both modules with narrow, fail-closed contracts: observer only validates/correlates and emits bounded metadata; subscription planner preserves configured subscriptions and adds only Command.Triggered when an enabled non-observe-only command profile exists and the validated event catalog advertises it.
- [ ] Add and run focused tests for both restored modules, verify exact GetEvents catalog shape against current protocol validation, and run a runtime import/smoke test before claiming the runtime path healthy.
- [ ] This repair does not enable command responses, resolve delivery identity, or retire the Python passthrough. No GitHub Actions were used.


### December 23, 2026 — GetEvents shape correction and focused regression coverage
- [x] Corrected the subscription planner to consume the actual validated GetEvents shape (`events` as a category-keyed object whose values are arrays of event-name strings or `{name: ...}` descriptors). The previous planner expected a flat list, so it would silently fail to add the command subscription for the protocol's real response.
- [x] Planner now preserves existing categories/events, rejects malformed configured subscription shapes, handles category/event casing, requires exactly one advertised Command.Triggered descriptor, and adds no subscription for disabled, observe-only or redeem-only profiles.
- [x] Added focused tests for observer metadata redaction, malformed/unavailable/ambiguous inputs, verified event catalog formats, subscription preservation, duplicate prevention and safe no-subscription cases.
- [ ] Tests are committed but not executed in this environment. Runtime import/smoke test and live Streamer.bot acknowledgement validation remain outstanding.
- [ ] No response dispatch is enabled; delivery identity remains unverified and the Python passthrough remains active. No GitHub Actions were used.


## Follow-on architecture — V1.5 platform independence

A separate `ROADMAP_V1.5.md` has been added on `develop`. V1.5 is the follow-on initiative to make Streamer.bot optional and introduce direct platform adapters, beginning with a native Twitch implementation. V1.4 remains responsible for completing and validating the native Commands & Redeems domain using Streamer.bot as its initial event/output provider. Do not treat this V1.5 planning document as evidence that direct platform connectivity exists, and do not remove or bypass the V1.4 provider while the native replacement is incomplete. V1.5 must reuse V1.4's validated profiles, permissions, cooldowns, RNG, dispatch and safety boundaries rather than creating a parallel command engine.


### December 23, 2026 — Profile-mutation subscription refresh
- [x] After a command/redeem profile save or delete commits successfully, the API now requests asynchronous capability refresh when the runtime is connected. The existing successful-discovery path then recalculates and acknowledges the Command.Triggered subscription from the latest persisted profiles.
- [x] The API reports whether reconciliation was requested; disconnected/stopped runtimes defer naturally to the existing startup/reconnect reconciliation path.
- [ ] This is a refresh request, not a synchronous subscription-acknowledgement guarantee. The runtime diagnostics/logs remain authoritative for whether the provider accepted the updated subscription.
- [ ] This does not connect command event dispatch, inference, RNG, permission resolution or outbound responses. Delivery identity remains unverified; the Python passthrough stays active.
- [ ] Focused tests and runtime integration tests remain unexecuted in this environment. No GitHub Actions were used.


### December 23, 2026 — Runtime observer integration regression coverage
- [x] Confirmed the live runtime event consumer invokes the metadata-only command observer for normalized `Command.Triggered` packets before generic event routing. Command events therefore cannot fall through into generic event reactions.
- [x] Added runtime integration regression tests for bounded metadata-only logging, no viewer-input leakage, command-event short-circuiting, and rejection of non-object payloads without generic fallback.
- [ ] These tests are committed but have not been executed in this environment. Runtime import/smoke validation and controlled Streamer.bot packet capture remain required.
- [ ] This confirms only safe observation/correlation, not command response dispatch. A verified provider delivery identity, exact deployed event/catalog mapping, and live acceptance are still blockers. The Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Close unverified command-name alias path
- [x] Aligned the typed command adapter with the conservative catalog/runtime observer contract: profile resolution now uses only an exact case-insensitive match on the documented `command` field.
- [x] Removed the unverified `name` alias as a fallback both for profile matching and the typed command context; added regression coverage proving a matching `name` alone cannot select a profile.
- [ ] This is a contract-hardening change, not live dispatch. A sanitized event from the deployed Streamer.bot version is still needed to verify field semantics and delivery identity. Tests remain unexecuted; no GitHub Actions were used.


### December 23, 2026 — Validate persisted RNG cache on retry
- [x] Hardened `EventRollStore` so a retry no longer trusts cached JSON values blindly. Cached keys must exactly match the profile's configured RNG sources; integer values must be true integers within inclusive bounds; decimal values must be finite, in-range and match configured precision.
- [x] Added regression tests for boolean-as-integer, out-of-range values, unexpected/missing RNG keys, malformed cached structures and invalid decimal precision.
- [ ] Tests remain unexecuted in this environment. This strengthens the retry cache but does not solve the missing provider delivery-ID contract or connect RNG generation to live dispatch. No GitHub Actions were used.


### December 23, 2026 — Multi-source RNG editor
- [x] Replaced the single-integer RNG control in Commands & Redeems with a repeatable editor for up to 16 named sources, supporting integer and decimal types, inclusive bounds and decimal precision.
- [x] Existing profiles now load all configured random sources into the editor and save the complete collection rather than silently discarding every source after the first.
- [x] Template references remain `{random.name}` and the server-side profile validator remains authoritative for names, ranges, precision and duplicate detection.
- [ ] Browser-level interaction tests and server regression tests remain unexecuted. Decimal formatting, validation feedback, and a full multi-source preview/save/reload cycle still need verification. Live event dispatch and RNG integration remain blocked on the verified provider delivery identity. No GitHub Actions were used.


### December 23, 2026 — RNG precision and editor validation hardening
- [x] Server-side profile validation now rejects decimal RNG bounds that cannot be represented exactly at the configured precision, preventing profiles that save successfully but fail only when generating a roll.
- [x] Added regression coverage for bounds/precision mismatch.
- [x] Browser editor now validates variable names, case-insensitive duplicates, finite/bounded ranges, integer whole-number bounds and decimal precision before save or preview; generated labels are programmatically associated with their inputs.
- [ ] Browser interaction and Python regression suites still need execution. Decimal-bound representability remains authoritatively checked by the server. No live dispatch or output path is enabled; provider delivery identity remains unresolved and the Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Validate template substitution values
- [x] Hardened the shared fixed-template renderer so context substitutions accept only bounded scalar values; non-finite numeric context values and structured objects/lists are rejected rather than stringified into public output.
- [x] Random-value substitutions now reject NaN, infinities and values outside the same absolute range enforced by the RNG profile schema, in addition to existing name/type checks.
- [x] Added regression tests for non-finite/unbounded random values and non-scalar/non-finite context values.
- [ ] Focused Python tests remain unexecuted in this environment. This is output validation hardening only; it does not connect command dispatch or remove the Python passthrough. Provider delivery identity remains unresolved. No GitHub Actions were used.


### December 23, 2026 — Authoritative RNG orchestration boundary
- [x] Extended `NativeDispatchService` with an explicitly injected persistent `EventRollStore`. After the eligibility gate accepts an event, the service creates the configured random values using the provider delivery ID and attaches them to the typed context before handing it to the response processor.
- [x] Caller-supplied `context.random_values` are discarded; unconfigured profiles receive an empty RNG context. Configured RNG profiles fail closed if persistent RNG storage is unavailable or generation/cache validation fails.
- [x] Added regression coverage for caller-value forgery, restart/retry reuse through the persistent roll store, and missing-store suppression.
- [ ] This connects RNG only inside the transport-independent service primitive; the service is still not wired to live Streamer.bot events, inference or outbound delivery. The provider delivery ID remains unverified, so no runtime caller may supply the generic command `id` as a substitute. Focused tests remain unexecuted; no GitHub Actions were used.


### December 23, 2026 — Fix command subscription profile-schema mismatch
- [x] A fresh cross-module audit found the subscription planner was checking the obsolete `reaction_mode` property, while the canonical validated `ProfileStore` schema persists `mode`. Consequently, enabled profiles saved by the dashboard could fail to activate the Command.Triggered subscription.
- [x] Updated the planner to use the canonical `mode` field and updated regression fixtures to match the real profile schema.
- [x] Added a regression test using a normalized persisted profile to prove an enabled `fixed_template` command profile requests the documented subscription.
- [ ] Focused tests and live Streamer.bot subscription acknowledgement still need execution/verification. This repairs subscription planning only; command response dispatch remains disabled and delivery identity remains unverified. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Fail closed on unsupported subscription modes
- [x] Tightened native command subscription eligibility to the three supported response modes (`ai_prompt`, `fixed_template`, `built_in`). Missing or unknown mode values no longer trigger a provider subscription; `observe_only` remains unsubscribed.
- [x] Added regression cases for unknown and missing mode values in addition to the canonical persisted-profile test.
- [ ] Execute focused tests and verify provider subscription/unsubscription acknowledgement on a connected Streamer.bot instance. This remains subscription planning only; no native response dispatch or Python passthrough retirement. No GitHub Actions were used.


### December 23, 2026 — Subscription deactivation regression coverage
- [x] Added regression coverage proving disabled and observe-only command profiles do not request the native Command.Triggered subscription, while preserving the configured baseline subscriptions. This protects the profile-disable/delete reconciliation path from accidentally retaining a command subscription.
- [ ] Execute the focused test suite and verify that a live Streamer.bot Subscribe acknowledgement removes the event after the final eligible profile is disabled/deleted. No response dispatch is enabled; Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Transactional dispatch throttling
- [x] Replaced immediate throttle consumption in the native dispatch service with reservation/commit/release semantics. A pending reservation blocks concurrent events for the same profile (including zero-cooldown profiles) and counts against the rolling rate limit while processing is in flight. One in-flight reservation per profile keeps rollback unambiguous.
- [x] Successful handler completion commits cooldown and rate-limit accounting.
- [x] RNG-store absence, RNG generation failure and handler exceptions release the reservation, so failed processing does not permanently consume cooldown or burst capacity.
- [x] Kept the existing `evaluate()` API as a compatibility wrapper that reserves and immediately commits; the orchestration service uses the explicit transactional API.
- [x] Added regression coverage for concurrent reservation blocking, explicit commit, rollback, and service-level rollback after RNG or handler failure.
- [ ] Execute the focused test suites and add concurrency stress coverage before treating this primitive as validated. The service remains an isolated primitive and is not connected to live event dispatch or output delivery. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Retry transient dispatch failures safely
- [x] Added an explicit queue dedupe-release operation for a provider delivery ID when processing fails transiently.
- [x] The orchestration service now releases dedupe state after RNG-store absence, RNG generation/cache failure, handler exception, reservation loss or an unexpected processor failure. A provider redelivery can therefore retry the same event ID instead of being permanently rejected as a duplicate.
- [x] Terminal eligibility outcomes (disabled profile, permission denial, cooldown/rate-limit suppression, malformed context) remain deduplicated and are not automatically retried.
- [x] Added service regression cases proving the same delivery ID can be retried after handler and RNG-store failures.
- [ ] Execute focused suites and add concurrent duplicate/retry stress tests. This remains an in-memory queue/service primitive; it is not durable across process restarts and is not connected to the live Streamer.bot dispatcher or output pipeline. Exactly-once delivery remains unproven. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Protect in-flight IDs from dedupe eviction
- [x] Queue now tracks pending provider event IDs separately from the bounded historical dedupe cache. An ID remains protected while queued or being processed, even when the dedupe cache reaches its configured entry limit.
- [x] Dedupe pruning skips pending IDs and temporarily permits the cache to exceed its target only when every candidate is still pending; normal pruning resumes as work completes.
- [x] Explicit retry release refuses to remove an ID while its event is still pending, preventing a concurrent caller from enqueueing a second copy during processing.
- [x] Added regression coverage for pending-ID eviction protection and concurrent submissions of the same delivery ID (exactly one enqueue expected).
- [ ] Execute focused queue/service suites and add worker-level stress tests. This remains process-local deduplication; restart durability, provider identity scope, and exactly-once outbound delivery are not established. No live dispatch integration; Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Queue lifecycle regression follow-up
- [x] Corrected the older dedupe-eviction test to reflect the new invariant: pending IDs remain duplicates until their work completes; only completed historical IDs are eligible for bounded eviction.
- [x] Generic `run_one()` now releases the delivery ID after a handler exception, allowing a transient failure to be retried. Successful generic worker processing retains the ID in the historical dedupe cache.
- [x] Added regression coverage for same-ID retry after a generic worker failure.
- [ ] Execute queue and service tests in the project's local/container workflow; tests have not been run in this session. Multi-worker stress and process-restart durability remain outstanding. The service is still not wired into the live WebSocket dispatcher or outbound delivery; Python passthrough remains active. No GitHub Actions.


### December 23, 2026 — Empty worker polling behavior
- [x] Fixed `BoundedDispatchQueue.run_one()` so an empty non-blocking poll returns `False`, matching `process_one()` instead of leaking `queue.Empty` to a worker loop.
- [x] Added a regression test asserting empty polling is a normal idle condition and does not invoke the handler.
- [ ] Execute queue/service tests and stress concurrent consumers before runtime integration. The live Command.Triggered observer still deliberately stops before dispatch because a verified provider delivery/idempotency ID is not established; do not substitute the generic event `id`. Python passthrough remains active. No GitHub Actions.


### December 23, 2026 — Official provider identity contract review
- [x] Reviewed the official Streamer.bot WebSocket schemas for `Command.Triggered`, `Application.CommandAdded`, `Application.CommandUpdated` and the base event envelope; recorded the findings in `docs/V1.4_COMMAND_REDEEM_CONTRACT_INVENTORY.md`.
- [x] Confirmed that the root `Command.Triggered.data.id` has no documented delivery-ID uniqueness/idempotency guarantee; the nested `user.id` is viewer identity. Application command lifecycle `id` values identify command resources, not individual trigger deliveries.
- [x] Kept the live observer in no-output mode. No field, timestamp or locally generated fingerprint is being misrepresented as a provider delivery ID.
- [ ] Obtain a sanitized live command event from the deployed Streamer.bot version and authoritative confirmation of delivery identity/replay semantics. Until then, do not connect `NativeDispatchService` to public output.
- [ ] Continue with redeem schema verification independently; no redeem dispatch is authorized by this command-event finding. Queue/service tests remain unexecuted in this session, and no live dispatch or Python passthrough retirement has occurred. No GitHub Actions were used.


### December 23, 2026 — Prefer documented command resource identity
- [x] Followed up on the official Streamer.bot v0.2.7 changelog: Command ID and Name were added to WebSocket Command payloads. The root `Command.Triggered.data.id` is now used as command-resource identity and matched against `GetCommands[].id`.
- [x] Added regression tests proving provider command ID takes precedence over a contradictory label, and an unmatched supplied ID fails closed without label fallback.
- [x] Preserved exact unique command-label fallback only for older events that omit the root command ID.
- [x] Explicitly kept command resource ID separate from invocation/delivery identity. The documented `% msgId %` action variable is not part of the WebSocket Command.Triggered schema and is not assumed to be available.
- [ ] Execute focused tests and verify the deployed Streamer.bot version's live packet shape. A provider delivery/idempotency ID remains unverified, so the observer remains no-output and NativeDispatchService is not connected to public delivery. Python passthrough remains active. No GitHub Actions.

### December 23, 2026 — Repository terminology cleanup
- [x] Removed obsolete inference-provider branding from the active V1.4/V1.5 roadmaps and operator-facing setup instructions.
- [x] Renamed the backend image identity and aligned the test image expectation; deployment project identity is derived from the checkout directory to preserve existing Compose volume naming for the current checkout.
- [ ] Complete the tracked-file audit and operator validation of the renamed image/deployment path. The repository's immutable current URL still contains historical wording; changing that URL would require an explicit repository rename and is not included in this content cleanup.


### December 23, 2026 — Tracked-content terminology audit
- [x] Rechecked the latest V1.4/V1.5 roadmaps and the remaining large historical, runtime, backend and frontend files on `develop`; no retired-provider wording was found in the additional files inspected.
- [x] Ran repository-scoped GitHub code searches for the retired provider name, setting key and former image/project identifier; the search returned no matching tracked code results.
- [x] Confirmed the repository tree contains no file paths using the retired provider name.
- [ ] A byte-for-byte scan of every tracked blob and historical Git object has not been completed. GitHub code search and sampled file reads are not equivalent to a full local repository scan.
- [ ] The repository's own current URL/name is unchanged. Renaming it is a separate repository-level operation and is not included in this content cleanup.


### December 23, 2026 — Continued tracked-file scan
- [x] Expanded the direct `develop`-branch file-content audit to 74 of 219 text-like tracked blobs (the remaining tracked blob is a binary asset excluded from text scanning).
- [x] Found and removed obsolete repository/checkout wording and literal legacy volume names from `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md`; the guide now describes the retained volumes without exposing the retired branding.
- [ ] Continue scanning the remaining text-like tracked blobs, then validate deployment references and decide separately whether the repository's own name should change.


### December 23, 2026 — Continued tracked-file scan
- [x] Extended the direct content scan through 122 of 219 text-like tracked blobs.
- [x] Removed stale checkout paths from `test-results/environment.txt` and `test-results/summary.txt`; these are historical generated reports, not runtime configuration.
- [ ] Continue the remaining text-like files. Historical Git objects and the repository's own current name are outside this working-tree content pass.

### December 23, 2026 — Complete tracked text-file content scan
- [x] Completed direct content scanning of all 219 text-like tracked blobs on `develop` (the recursive tree was not truncated); no remaining matches for the retired provider branding, former service port, or old repository identifier were found in the final 97 files.
- [x] Replaced the final stale test-fixture port reference with a neutral local test port. The fixture still verifies that retired settings are ignored when loading old configuration.
- [x] The current tracked text-file content pass is complete. This does not scan historical Git objects, binary asset contents, external deployment copies, or GitHub's repository slug/URL.
- [ ] Run the project's local/container test suite and deployment validation; neither has been executed as part of this remote content audit. No GitHub Actions were used.
- [ ] Historical commit objects and the repository's own current name remain separate unresolved cleanup decisions; no history rewrite or repository rename has been performed.


### December 23, 2026 — Historical repository audit started
- [x] Reviewed the latest 300 first-parent commits reachable from `develop` through the GitHub commits API; the sampled commit subjects contain no retired-provider branding.
- [x] Confirmed the history is substantially larger than the current tracked-file set, so checking commit subjects is not a substitute for scanning historical trees/blobs.
- [ ] Historical blob/content audit remains incomplete. The remote GitHub connector does not provide a local object database or a complete packfile export, so a true all-object scan requires a local clone and scripted traversal of reachable Git objects.
- [ ] Continue with a local clone-based historical scan and run the project's documented local test/deployment checks. No GitHub Actions were used.


### December 23, 2026 — Extended historical commit-subject review
- [x] Extended the commit-subject review from the latest 300 to the latest 600 commits reachable from `develop`; no retired-provider branding, former service port, or old repository identifier appeared in the additional 300 subjects reviewed.
- [x] Reconfirmed the recursive `develop` tree is complete (`truncated: false`) and the test runner uses the isolated container path with networking disabled and source mounted read-only.
- [ ] The test runner has not been executed: the remote GitHub connector cannot inspect or run the user's local Docker image/host. The repository's documented local validation remains required.
- [ ] Historical file contents/blobs remain unscanned; commit subjects alone cannot establish that old content is absent. A full historical object scan still requires a local clone.


### December 23, 2026 — Historical metadata search
- [x] Queried GitHub's repository-scoped commit search for the retired product name, old service port, former class identifier and former repository identifier.
- [x] The old service port, class identifier and former repository identifier returned no matching commit subjects.
- [ ] The retired product name still appears in 20 historical commit subjects, including commits that introduced and later removed legacy files. These are immutable historical metadata, not current tracked-file content.
- [ ] Removing those historical subjects would require rewriting published Git history and force-updating branches/tags; this is intentionally not performed as part of routine cleanup.
- [ ] The repository slug itself also remains unchanged. A repository rename and any history rewrite require an explicit repository-level decision.
- [ ] Continue historical blob inspection where the GitHub API exposes individual commit trees/blobs; complete object-database verification and local test execution still require a local clone/checkout. No GitHub Actions were used.


### December 23, 2026 — Historical diff inspection
- [x] Extended the first-parent commit-subject review through pages 7–9 (commits 601–900); no matches for the retired product name, old service port, or former repository identifier appeared in those additional commits.
- [x] Inspected diffs for representative historical commits returned by the repository-scoped search. The remaining name-bearing history is associated with deleted legacy test/example/evaluation files and older documentation/roadmap edits; these are historical diffs, not files present in the current develop tree.
- [x] Confirmed the currently tracked-file audit and the historical-diff audit are distinct: a deleted file can still appear in its original commit diff even though it is absent from the current tree.
- [ ] Continue sampling the remaining historical matches and, where possible, inspect the exact old tree/blob objects. A complete reachable-object scan still requires a local clone.
- [ ] Local test-suite execution and deployment/volume validation remain outstanding. No GitHub Actions were used.


### December 23, 2026 — Historical commit diff review expanded
- [x] Inspected the next eight name-matching historical commits (search matches 9–16 of 20). They concern legacy GPU-selection tests, inference-specific settings, the retired model-evaluation harness, and historical documentation; these files/settings are not part of the current tracked-file scan.
- [x] Inspected the final four name-matching commits (matches 17–20), including the original application introduction. This confirms the retired terminology is embedded in the earliest application/configuration history and later legacy tooling/documentation commits.
- [x] Reviewed all 20 commits returned by the repository-scoped historical name search across the preceding and current passes. This is a review of matching commit diffs, not a scan of every historical tree/blob or every reachable Git object.
- [ ] Historical object completeness still requires a local clone and scripted traversal; no destructive history rewrite is authorized or performed.
- [ ] Run the local/container test suite and validate deployment/volume compatibility when a local checkout is available. No GitHub Actions were used.


### December 23, 2026 — Observer and subscription planner regression coverage
- [x] Added tests/test_command_redeem_observer.py for successful catalog correlation, privacy-safe result shape, disabled profiles, malformed inputs, unknown commands and ambiguous catalog entries.
- [x] Added tests/test_command_redeem_subscriptions.py for opt-in Command.Triggered planning, preserving existing subscriptions, no duplicate event insertion, observe-only/redeem suppression, malformed catalogs/settings and input immutability.
- [x] Kept the observer strictly no-output and the planner transport-independent; neither invents an invocation/delivery identifier or enables redeem subscriptions.
- [ ] Execute both focused test modules and the broader command/redeem regression batch using the documented local/container runner. These tests have been added but are not claimed as executed.
- [ ] Live packet verification and exactly-once delivery identity remain blockers for public command responses; redeem event/reward discovery remains a separate blocker. No GitHub Actions.


### December 23, 2026 — Dispatch foundation and acceptance boundary recheck
- [x] Re-read the current profile/domain implementation, persistent event-roll store, bounded queue, eligibility gate, native dispatch service and their focused regression modules on `develop`.
- [x] Confirmed the service attaches authoritative server-generated RNG values, ignores caller-supplied values, reuses persisted rolls for the same profile/event identity, and releases throttle reservations on transient processing failures.
- [x] Confirmed queue tests cover bounded non-blocking enqueue, required provider delivery identity, concurrent duplicate suppression, pending-ID retention, immutable envelope snapshots and retry release. Service tests cover disabled/observe-only/permission gates, invalid and oversized contexts, duplicate deliveries, transient failures, RNG persistence and cooldown rollback.
- [ ] These tests have not been executed in this remote session; no passing result is implied. Run the focused profile/queue/runtime/service test batch through the documented local runner before wiring any handler to public output.
- [ ] The provider delivery ID must be verified and provider-scoped before a live adapter can submit events. Command observation remains no-output; redeem schema/discovery and live acceptance remain blocked. UI, migration and passthrough retirement are not complete. No GitHub Actions were used.


### December 23, 2026 — Profile mutation subscription refresh coverage
- [x] Verified that profile save and delete request capability refresh when the runtime is connected; the discovery worker re-reads persisted profiles and reconciles the command subscription against the current validated event catalog.
- [x] Verified the disconnected/stopped path is deferred to the next connection rather than reporting an immediate refresh.
- [x] Added webapp regression tests for connected, disconnected and absent runtime cases.
- [ ] Execute the new webapp tests together with the command/redeem regression batch. They have not been run in this remote session; no passing result is implied.
- [ ] The refresh request is asynchronous: API acknowledgement means refresh was requested, not that the provider Subscribe acknowledgement has completed. Live packet identity, public dispatch, redeem support and controlled acceptance remain open. No GitHub Actions were used.


### December 23, 2026 — Local profile deletion in Commands & Redeems
- [x] Added an explicit Delete local profile control for saved command/redeem profiles. It is hidden for unsaved drafts and becomes available immediately after a successful first save.
- [x] Deletion requires confirmation, submits the current profile revision to the authenticated delete API, handles conflict/failure without discarding the editor state, and removes only the local profile; it does not delete or mutate the provider command/reward.
- [x] On successful deletion, the editor closes and the discovery list is refreshed from the updated local profile state.
- [x] Added static UI contract regression tests for the delete action, confirmation, revision guard and unsaved-draft behavior.
- [ ] Execute the focused webapp tests and browser-level interaction checks. These changes have not been run in the local/container test environment during this remote session.
- [ ] Provider delivery identity, public dispatch, redeem event contract, bounded diagnostics/history, migration acceptance and live verification remain open. No GitHub Actions were used.


### Platform-independence handoff — 2026-12-23

- [x] V1.5 now has an initial provider-neutral contract module and focused contract tests, tracked in `ROADMAP_V1.5.md`.
- [ ] This does not complete V1.4 or authorize retiring its current Streamer.bot-backed path. V1.4 test execution, validated command/redeem event contracts, live delivery identity and controlled acceptance remain release gates.


### V1.5 handoff update — runtime adapter integration

- [x] The existing runtime now routes provider callbacks through the compatibility adapter and retains the bounded queue and existing event-processing behavior.
- [ ] This is not a V1.4 acceptance milestone and does not change the open V1.4 test, verified delivery identity, redeem contract or controlled live-instance gates. See `ROADMAP_V1.5.md` for the integration details.



---

# Historical archive: V1.5

> Preserved verbatim from the former standalone roadmap. This section is historical context, not an active task list. The V2.0 sections above are authoritative for all current status and forward planning.

> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

# V1.5 Roadmap — Platform Independence

> Status: implementation in progress; provider-neutral contracts and compatibility integration exist, but no V1.5 release acceptance is implied.
> Branch: `develop`
> Scope: make the application own its event, command, redemption, response and output lifecycle, with Streamer.bot as an optional provider adapter.
> Repository constraint: this roadmap applies only to `the project repository`.

## Product objective

Remove Streamer.bot as a mandatory runtime dependency. The application must be able to connect directly to supported streaming platforms, receive their events, evaluate native Commands & Redeems profiles, generate configured values, produce responses and deliver chat output.

Streamer.bot remains supported as an optional compatibility/integration provider for users who want its broader automation ecosystem. Disconnecting or not installing Streamer.bot must not disable native platform features.

V1.5 builds on the V1.4 Commands & Redeems domain work. It must not bypass or replace the V1.4 safety, profile, preview, cooldown, permission, RNG, idempotency or migration requirements.

## Architectural direction

Introduce provider-neutral domain contracts between platform adapters and the existing application services:

```text
 Twitch / Kick / YouTube / Streamer.bot (optional)
                     |
             Provider adapters
       auth, events, discovery, output
                     |
             Normalized event bus
                     |
       Commands & Redeems / Event services
                     |
       profiles, permissions, cooldowns,
          rate limits, idempotency, RNG
                     |
          response / inference service
                     |
             Output dispatcher
                     |
       platform-specific chat transports
```

- The domain layer must not import provider SDKs or depend on provider-specific payload structures.
- Provider adapters translate documented provider payloads into versioned, validated normalized event contracts.
- Every normalized event retains provider/platform identity and a provider-scoped delivery identity when the provider supplies one. Never fabricate an exactly-once guarantee when the provider has no stable event ID.
- Profile identity is platform-aware and stable (provider + platform + resource identity). Display names are labels, not primary keys.
- A profile may target one platform or an explicitly configured set of platforms. Do not assume commands, reward systems, permissions or output capabilities are identical across platforms.
- Inbound event intake must remain responsive; inference and output run through bounded asynchronous workers.
- Global safety controls, emergency stop, outbound permissions, privacy settings and rate limits remain authoritative for every provider.
- No subprocess, shell/Python passthrough, second competing listener, arbitrary action execution or GitHub Actions.

## V1.5 scope and delivery order

### Phase 0 — V1.4 readiness and architecture gate

- Complete and validate the V1.4 native Commands & Redeems subsystem before migrating its transport assumptions.
- Audit the existing runtime, settings, token storage, output transport, generic Events & reactions, runtime-reply API and legacy Streamer.bot script call graph.
- Define provider-neutral contracts for connection state, authentication, capabilities, event envelopes, command/reward discovery, outbound chat, errors and reconnect.
- Define a capability matrix per provider and feature. Unsupported capabilities must be shown as unsupported, not simulated.
- Document token scopes, refresh/revocation behavior, secret storage, data retention and account/channel ownership requirements.
- Keep Streamer.bot as the active supported route until each direct provider feature passes acceptance. No premature removal of existing functionality.

### Phase 1 — Provider framework and application-owned event engine

- Add a provider registry and lifecycle manager (connect, authenticate, disconnect, reconnect, health, capability reporting).
- Add versioned normalized event contracts for chat messages, commands, redemptions/rewards, follows, subscriptions and stream lifecycle events where supported.
- Add a bounded event bus with provider-scoped deduplication, backpressure, queue diagnostics and graceful shutdown.
- Reuse V1.4 profile, validation, permissions, cooldowns, rate limits, RNG and dispatch services through provider-neutral interfaces.
- Keep provider-specific identity and attribution explicit; never substitute broadcaster identity for the triggering viewer/redeemer.
- Add safe offline fixtures and replay tests. Replay and preview must never send live messages or mutate platform state.
- Make the event engine operate with no Streamer.bot connection configured.

### Phase 2 — Native Twitch MVP

Twitch is the first direct provider and the reference implementation.

- Implement official Twitch OAuth authorization for the required broadcaster/bot roles and least-privilege scopes.
- Store and refresh credentials using the application's existing secure secret-storage conventions; never expose tokens in profile APIs, logs or browser state.
- Implement supported EventSub WebSocket/event delivery with reconnect, session recovery, subscription reconciliation and documented event validation.
- Implement native Twitch chat input and chat message output using the currently supported official interfaces.
- Implement command matching and response execution using the shared Commands & Redeems profile engine. Commands are application-managed; they must not require a Streamer.bot command definition.
- Implement channel point reward discovery/management and redemption intake only for capabilities and OAuth scopes officially supported by the selected Twitch APIs.
- Preserve correct redeemer, broadcaster, reward and redemption status attribution.
- Surface missing scopes, revoked authorization, unavailable reward management and platform limits as actionable UI states.
- Add controlled live acceptance for chat, commands, rewards and output, including duplicate/reconnect behavior and emergency stop.

### Phase 3 — Commands & Redeems platform-neutral UX

- Extend Commands & Redeems discovery to show provider/platform filters and per-platform availability.
- Allow users to create application-native commands without first creating them in Streamer.bot.
- Support provider-specific command registration only where a platform officially exposes it; otherwise document that the command is recognized by the application while listening to chat.
- Bind reward profiles to platform reward IDs and preserve platform-specific constraints such as title, cost, user input and redemption status.
- Allow a shared response profile to be reused across platforms only by explicit user choice; retain platform-specific overrides and capability validation.
- Display connection, discovery, authorization, event, cooldown, response and delivery diagnostics by provider.
- Keep unknown, disabled, malformed, unauthorized, duplicate and unsupported events silent.

### Phase 4 — Streamer.bot becomes optional

- Refactor the existing StreamerBotConnection into the optional Streamer.bot provider adapter without breaking its existing connection/settings workflow.
- Preserve the existing Streamer.bot discovery, event subscriptions, command/redeem compatibility and output behavior while routing normalized events into the shared engine.
- Add provider selection and clear status for native platform connections versus Streamer.bot.
- Prevent double processing when the same platform event can arrive through both a direct provider and Streamer.bot. Use verified event identities where possible; otherwise require an explicit single-source selection and fail safe.
- Support migration of existing Streamer.bot command/redeem profiles into platform-aware application profiles as disabled drafts, preserving prompts, templates, RNG and limits.
- Do not delete the Streamer.bot adapter or Python passthrough until V1.4 migration/retirement acceptance and V1.5 parity gates are met.
- Streamer.bot-only capabilities (for example custom actions) remain clearly labelled as requiring Streamer.bot; they must not be presented as native platform capabilities.

### Phase 5 — Additional platform adapters

- Add Kick and YouTube only against their current official, documented APIs and supported account capabilities.
- For each provider, document authentication, event transport, command recognition/registration, reward/redemption support, chat output, rate limits, reconnect and identity semantics before implementation.
- Implement only verified features. Where a platform lacks a capability, provide a precise unsupported/limited state and a safe alternative where one exists.
- Reuse the same normalized event and profile contracts; do not copy the command/redeem business logic into provider-specific modules.
- Require provider-specific contract fixtures, security tests and controlled live acceptance before enabling a feature by default.

### Phase 6 — Documentation, migration and release hardening

- Add setup and troubleshooting guides for native platform connections, OAuth scopes, token revocation, provider limitations and optional Streamer.bot usage.
- Provide export/backup and migration verification for profiles and platform bindings.
- Add upgrade tests for existing Streamer.bot-only installations; preserve settings and avoid surprise connection changes.
- Verify startup, shutdown, reconnect, offline mode, queue saturation, expired tokens, revoked scopes, API failures and partial provider outages.
- Remove any remaining mandatory Streamer.bot assumptions only after a clean-install test succeeds with no Streamer.bot configured.
- Retain generic Events & reactions and the general runtime-reply API unless a separate usage audit proves them obsolete.

## Security and reliability requirements

- OAuth uses least privilege and explicit consent; tokens are stored encrypted/using the established secret mechanism and redacted from all diagnostics.
- Validate provider signatures, session ownership and documented payload schemas where the provider protocol requires them.
- Treat chat, command arguments, reward titles, user input and external metadata as untrusted data.
- Enforce global outbound safety and emergency stop at the final delivery boundary, regardless of provider.
- Use bounded queues, timeouts, retry budgets and dead-letter/suppression diagnostics. Retries must not reroll RNG or create duplicate public output.
- Never claim exactly-once delivery without a provider-supported idempotency mechanism. Prefer at-most-once public delivery when identity is ambiguous.
- Keep user identity, channel identity, broadcaster identity and redeemer identity as separate typed fields.
- Avoid logging raw event packets or credential-bearing request/response data.

## Acceptance criteria

- A clean installation can connect directly to Twitch, receive supported events, execute an application-native command profile, process supported channel point redemptions and send a response without Streamer.bot installed or running.
- The same Commands & Redeems profile engine, permissions, cooldowns, RNG and safety controls are used by native Twitch and optional Streamer.bot event sources.
- Streamer.bot can be disconnected without disabling native Twitch features.
- The application can run its event engine with no Streamer.bot configuration.
- Platform capability gaps are explicit; no undocumented endpoints or invented event fields are used.
- Reconnect, duplicate delivery, expired/revoked tokens, missing scopes, malformed events, queue saturation, offline preview and emergency stop are covered by regression tests.
- Cross-provider event attribution and output routing are verified in controlled tests; ambiguous duplicate sources fail safe.
- Existing installations upgrade without losing Streamer.bot configuration or silently enabling migrated profiles.
- Kick and YouTube are marked complete only after their own documented contract and live acceptance gates pass.
- No GitHub Actions are added or used.

## Explicit non-goals

- Replacing OBS or requiring users to abandon Streamer.bot for its broader automation features.
- Promising feature parity across Twitch, Kick and YouTube where their APIs differ.
- Arbitrary platform account actions driven by model output or user-authored prompts.
- Removing generic event reactions, the runtime-reply API or Streamer.bot compatibility without a usage and migration audit.

## Relationship to earlier roadmaps

- V1.3 records the original architectural direction for native Commands & Redeems.
- V1.4 remains the delivery roadmap for completing the native Commands & Redeems subsystem using the existing Streamer.bot connection as its initial provider.
- V1.5 is the follow-on roadmap for removing Streamer.bot as a mandatory dependency and adding direct platform providers. V1.5 does not imply that V1.4 is complete.


## Readiness assessment — December 23, 2026

- [x] Rechecked the V1.4 roadmap and current implementation before advancing the platform-independence work.
- [x] Confirmed that V1.4 has a persisted Commands & Redeems profile model, authenticated profile save/delete and offline-preview APIs, a dashboard entry/editor, a typed command-event observer and subscription reconciliation through the existing Streamer.bot connection.
- [x] Confirmed that the current command observer is intentionally observation-only. The documented Streamer.bot command event does not provide a verified invocation/delivery idempotency key; its root command ID identifies the command resource, not an individual invocation. Connecting it to public response delivery would therefore risk duplicate output and incorrect RNG retry behavior.
- [x] Confirmed that reward discovery/dispatch is also not ready: no supported reward enumeration contract or validated redeem event schema is established in the current integration.
- [ ] V1.4 automated tests and local/container validation remain unexecuted; controlled live-instance evidence is also outstanding. These are release gates, not reasons to fabricate provider contracts.
- [ ] V1.5 implementation has not started. Do not remove or bypass the existing provider path yet. The next valid gate is to execute the committed V1.4 test batches and finish the provider-neutral event/capability contract inventory; then begin the direct Twitch adapter against current official API contracts, with Streamer.bot retained as an optional adapter until native parity is accepted.
- [ ] No GitHub Actions were introduced or used.


## Architecture inventory progress — December 23, 2026

- [x] Added `docs/V1.5_PROVIDER_INDEPENDENCE_CONTRACT_INVENTORY.md` with source-backed findings for runtime ownership, the existing WebSocket transport seam, reusable Commands & Redeems domain modules, and the missing provider-neutral contracts.
- [x] Recorded explicit gaps for lifecycle, authentication, capabilities, normalized events, deduplication, discovery, redemptions, output and diagnostics.
- [x] Recorded the required migration boundary: keep provider-specific payloads and subscription semantics inside adapters; preserve global safety at the final output boundary.
- [ ] Provider-neutral interfaces, registry and normalized event bus are not implemented. This inventory is documentation only.
- [ ] V1.4 tests/live evidence remain outstanding. Native Twitch OAuth, EventSub, chat input/output and live acceptance have not started.
- [ ] Next code gate: extract a minimal provider interface and normalized envelope with contract tests, while retaining the current Streamer.bot adapter unchanged. No GitHub Actions were added or used.


## First provider-neutral contract implementation — December 23, 2026

- [x] Added `provider_contracts.py` with provider/account identity, versioned normalized event envelope, explicit capability states, delivery results and a minimal adapter lifecycle Protocol.
- [x] Normalized event envelopes bound and validate identifiers, JSON-compatible payload size and contract version.
- [x] Delivery identity remains optional. The contract returns no deduplication key when an adapter cannot supply a verified delivery ID; it does not fabricate exactly-once semantics.
- [x] Added `tests/test_provider_contracts.py` for identity validation, event normalization, optional delivery identity, payload/version bounds, capability states and delivery-result validation.
- [ ] These tests have been added but not executed. No runtime is wired to the new contract yet; the existing Streamer.bot path is unchanged.
- [ ] Next: add an adapter wrapper around the existing transport and contract tests proving it emits normalized events, without moving provider-specific packet parsing into the domain layer.


## Streamer.bot compatibility adapter foundation — December 23, 2026

- [x] Added `streamerbot_provider_adapter.py`, a wrapper around an already-created connection. It delegates lifecycle calls and translates validated callback envelopes into the provider-neutral `NormalizedEvent` contract.
- [x] Adapter does not create a second WebSocket, infer the underlying platform/channel, or fabricate a delivery ID. Unknown platform and absent channel/delivery identity remain explicit.
- [x] Added bounded rejection diagnostics for malformed/oversized events and a conservative capability state based on whether a validated event catalog is available.
- [x] Kept output deliberately outside this adapter. The current guarded runtime output path remains authoritative; the connection class itself does not expose a chat-send method suitable for a generic delivery contract.
- [x] Made normalized event channel identity optional because the existing provider callback does not guarantee a channel identifier for every event.
- [x] Added `tests/test_streamerbot_provider_adapter.py` for lifecycle delegation, event translation, absent identity behavior, malformed/oversized rejection and capability reporting.
- [ ] Adapter is not wired into `HeadlessChatbotRuntime`; its current callback path remains unchanged. This avoids changing production event flow before integration tests and a migration plan are ready.
- [ ] Tests have been added but not executed. Next: wire adapter as a non-invasive callback boundary in the runtime and prove existing event behavior is unchanged with integration tests; separately define a guarded provider-neutral output service.


## Runtime adapter integration — December 23, 2026

- [x] Wired `HeadlessChatbotRuntime` to construct and own a `StreamerBotProviderAdapter` around its existing `StreamerBotConnection`.
- [x] Incoming transport callbacks now pass through the adapter's validated normalized-event contract before being translated at one compatibility boundary into the existing bounded runtime queue shape.
- [x] Runtime connection and shutdown now delegate through the adapter lifecycle methods. Existing subscription discovery/update still uses the underlying connection because that operation is currently provider-specific.
- [x] Preserved connection-generation checks, session-generation queue ownership, bounded queue behavior and the existing downstream event handler. Raw provider packet content is not forwarded into the runtime queue.
- [x] Added a runtime integration regression test asserting the callback traverses the adapter and the downstream queue receives the expected legacy-compatible event without raw packet data.
- [ ] Focused tests have not been executed. Verify the adapter, provider contracts and headless runtime test modules using the documented local/container runner before treating this integration as accepted.
- [ ] This is a compatibility seam, not provider independence: runtime startup still requires the existing connection settings, subscriptions and transport. Native Twitch authentication/EventSub, provider registry, generic output delivery and no-Streamer.bot startup remain unimplemented.
- [ ] V1.4 delivery/redeem acceptance gates remain open. No GitHub Actions were used.

### Clarification to earlier readiness notes

The earlier statement that V1.5 implementation had not started was accurate at the time of that assessment. The provider contract, compatibility adapter and runtime integration sections above record subsequent implementation progress; they do not supersede the outstanding V1.4 and live acceptance gates.


## Provider registry foundation — December 23, 2026

- [x] Added `provider_registry.py` with thread-safe registration, lookup, immutable identity snapshots, unregister and bulk connect/disconnect operations.
- [x] Registry keys adapters by provider, platform and account identity, allowing separate providers/accounts to coexist while rejecting duplicate registration for the same identity.
- [x] Bulk lifecycle operations isolate adapter failures and return bounded exception-type status rather than leaking exception messages or aborting other providers.
- [x] Added `tests/test_provider_registry.py` covering registration/lookup, duplicate rejection, provider coexistence, idempotent unregister and failure isolation.
- [ ] Registry is currently a domain foundation and is not yet owned by `HeadlessChatbotRuntime`. Runtime still directly owns the compatibility adapter; migration to registry ownership requires lifecycle and reconnect integration tests.
- [ ] Tests have not been executed. This does not add a native platform adapter or make Streamer.bot optional yet. Native Twitch auth/EventSub, provider-neutral output, and no-Streamer.bot startup remain open. No GitHub Actions were used.


## Runtime provider-registry ownership — December 23, 2026

- [x] Added targeted registry `connect(identity)` and `disconnect(identity)` operations for lifecycle ownership without iterating unrelated adapters.
- [x] `HeadlessChatbotRuntime` now owns a `ProviderRegistry`, registers its compatibility adapter at startup, starts it through the registry, and unregisters/disconnects it during shutdown.
- [x] Kept the concrete connection reference only for provider-specific capability discovery/subscription operations; generic adapter lifecycle now passes through the registry.
- [x] Extended runtime integration coverage to assert registry registration, lifecycle cleanup and rejection of a late callback from the previous connection generation.
- [ ] The focused provider contract/adapter/registry/runtime tests have not been executed. Run them and the broader runtime suite locally before acceptance.
- [ ] Registry currently hosts the one compatibility adapter. There is still no native Twitch adapter, OAuth/EventSub implementation, provider-neutral output service or startup path without the existing provider. Reconnect and failure-recovery acceptance remain open. No GitHub Actions were used.


## Provider-specific discovery/subscription boundary — December 23, 2026

- [x] Moved provider capability discovery behind the compatibility adapter.
- [x] Moved command-subscription planning, catalog validation and acknowledged subscription updates behind the adapter. The runtime now requests reconciliation using saved subscription configuration and local profiles; provider protocol parsing stays inside the adapter.
- [x] Runtime capability refresh now checks adapter health rather than inspecting the concrete transport connection for its connected state.
- [x] Added adapter tests for discovery delegation, changed subscription acknowledgement and no-op reconciliation when the active subscriptions already match.
- [ ] Execute the focused adapter, registry, provider-contract and runtime test modules; none are claimed as run.
- [ ] Other runtime features still use the concrete compatibility connection for provider-specific requests/output. This change does not add native Twitch, generic chat delivery, or no-compatibility-provider startup. V1.4 acceptance gates remain open. No GitHub Actions were used.


## Provider-neutral outbound chat boundary — December 23, 2026

- [x] Added the validated `OutboundMessage` contract with bounded text, supported platform validation and explicit bot/internal flags.
- [x] Added adapter-owned `send_chat`, returning a provider-neutral `DeliveryResult` with sent/retryable/unknown outcomes and redacted transport diagnostics.
- [x] Routed both guarded runtime chat-delivery paths through the adapter. Existing runtime checks for emergency stop, Offline mode, global chat permission, feature permissions, stream/session generation, destination changes, cooldowns and proactive limits remain before the adapter call.
- [x] Added adapter and contract tests for successful delivery, disconnected/retryable delivery, redacted failure details and outbound-message validation.
- [x] Updated runtime regression coverage for delivery through the adapter; legacy test-injected connections are adopted behind the adapter boundary.
- [ ] Execute provider-contract, adapter, registry and headless-runtime tests; no tests have been run in this remote session.
- [ ] This is an output seam around the existing transport, not native platform delivery. Other runtime operations still call provider-specific request APIs. Native Twitch auth/chat/EventSub, provider selection, startup without the compatibility provider, and V1.4 live acceptance remain outstanding. No GitHub Actions were used.


## Provider-neutral viewer identity and lookup — December 23, 2026

- [x] Added the `ViewerIdentity` contract with provider, platform, stable user ID and optional login/display name; identifiers are bounded and validated.
- [x] Moved active-viewer lookup and provider-specific response parsing into the compatibility adapter. Login matching is case-insensitive and preferred over display-name matching; ambiguous display names and malformed catalogs fail closed.
- [x] Runtime `resolve_twitch_user_id` now delegates through the adapter and returns only the stable user ID needed by existing viewer-memory/command flows.
- [x] Added contract and adapter tests for identity validation, login precedence, platform isolation, ambiguous display names and malformed responses. Existing runtime compatibility tests remain in place.
- [ ] Execute provider-contract, adapter and headless-runtime tests; they have not been run in this remote session.
- [ ] This is a provider-neutral domain result over the existing active-viewer API, not native identity resolution. The compatibility provider still supplies the active viewer list; direct Twitch API identity lookup, OAuth scopes, viewer-not-in-active-list handling and non-Twitch resolvers remain open. Other provider-specific action requests and startup dependencies remain. No GitHub Actions were used.


### Architecture clarification — optional automation actions

The remaining direct `DoAction` request is an optional automation-integration feature, not a platform chat/event capability. It must not be rebranded as a generic Twitch action. V1.5 should isolate it behind an optional automation integration contract and allow the core runtime to operate when that integration is absent. See the updated provider-independence contract inventory.


## Native Twitch viewer lookup contract research — December 23, 2026

- [x] Verified the official Get Users contract: Helix `GET /helix/users`, lookup by login or ID, stable ID/login/display-name fields, and a maximum of 100 combined lookup values.
- [x] Verified Get Users accepts either app or user access tokens and requires matching `Authorization: Bearer` and `Client-Id` headers. The `user:read:email` scope is only needed for verified email; this application does not need or request email for viewer identity.
- [x] Recorded Client Credentials token flow and credential-handling constraints, including treating access tokens and client secrets as passwords.
- [x] Added `docs/V1.5_TWITCH_NATIVE_VIEWER_LOOKUP_CONTRACT.md` with expected success, not-found, auth, rate-limit and transient failure mapping.
- [ ] Implement secure app-token acquisition/storage and the native Helix resolver only after the app's credential/configuration and secret-storage path is selected. No OAuth or native Twitch API implementation is claimed.
- [ ] Add mocked HTTP tests for headers, login encoding, empty results, malformed/oversized responses, 401, 429, 5xx and redaction before enabling the native resolver. No GitHub Actions were used.


## Twitch application credential storage foundation — December 23, 2026

- [x] Selected the existing application data directory's private-file convention, matching the established OBS credential storage pattern; Twitch credentials are kept outside `settings.json` and browser-readable settings.
- [x] Added `twitch_credentials.py` for bounded client ID/client secret validation, atomic mode-0600 storage, no-follow regular-file reads, environment fallback, explicit clearing and non-secret revision identifiers.
- [x] Access tokens are explicitly not persisted by this module; token acquisition/cache lifecycle remains a separate implementation task.
- [x] Added `tests/test_twitch_credentials.py` for round-trip storage, file permissions, environment fallback, precedence, clearing, validation, symlink rejection and malformed-file handling.
- [ ] Execute the focused credential tests and the existing credential/configuration regression tests locally. They have been added but are not claimed as run.
- [ ] Dashboard credential management, OAuth token acquisition/expiry handling, native Helix viewer lookup and mocked HTTP contract tests remain outstanding. No GitHub Actions were used.


## Twitch application token lifecycle — December 23, 2026

- [x] Added `twitch_app_token.py` using the official Client Credentials grant endpoint and the existing private credential store.
- [x] Access tokens are cached only in memory, keyed to the credential pair, and expire early using a monotonic clock safety margin. Credential changes and explicit invalidation force reacquisition.
- [x] Concurrent callers serialize acquisition so they share one token request rather than creating a request burst.
- [x] Token requests have bounded connect/read timeouts. Non-success responses, malformed payloads and transport failures produce sanitized errors without response bodies or credential material.
- [x] Added `tests/test_twitch_app_token.py` for caching, expiry, invalidation, credential rotation, missing credentials, sanitized failures, malformed responses and concurrent access.
- [ ] Tests have been added but not executed. The provider is not yet wired to Helix requests or a dashboard credential workflow.
- [ ] Next: implement the Helix client using this token provider, with explicit response/error mapping and mocked HTTP contract tests. Keep OAuth user-consent flows separate; this app token is only for server-to-server endpoints that accept application tokens.


## Native Twitch Helix viewer lookup — December 23, 2026

- [x] Added `twitch_helix.py` using the official Helix Get Users endpoint and the in-memory application token provider.
- [x] Supports lookup by login or stable user ID, including batches bounded to Twitch's documented maximum of 100 combined values.
- [x] Sends the required Bearer authorization and matching Client-Id headers; request parameters are passed separately for correct URL encoding.
- [x] Maps only stable ID, login and display name into `ViewerIdentity`; response email or other fields are not retained.
- [x] Maps unauthorized responses to token invalidation/authentication errors, rate limits separately, server/network failures to transient errors, and malformed/unexpected responses to sanitized request errors.
- [x] Added `tests/test_twitch_helix.py` for headers, parameters, mapping, empty results, count limits, auth invalidation, 429/5xx, malformed/oversized responses and redaction.
- [ ] Mocked tests have been added but not executed. The Helix client is not yet wired into runtime viewer resolution or dashboard configuration.
- [ ] Next: integrate native resolver behind an explicit provider selection/fallback policy, then add credential management UI and validate the focused test suite locally. No GitHub Actions were used.


## Runtime integration of native Twitch viewer lookup — December 23, 2026

- [x] Added an explicit `native_twitch_viewer_lookup_enabled` runtime setting gate. The default/absent setting preserves the existing compatibility-provider lookup path.
- [x] When explicitly enabled, runtime viewer resolution uses the native Helix client and secure application credential/token providers; it no longer requires a compatibility-provider connection for this operation.
- [x] Native resolution can find users who are not present in the current active-viewer list.
- [x] A native not-found result fails closed and does not silently fall back to the compatibility viewer catalogue, avoiding mixed identity-source semantics.
- [x] Runtime integration tests cover native resolution without a compatibility connection and no-fallback behavior for missing users.
- [ ] Native lookup is not enabled by default and no dashboard control has been added. Credential configuration still uses the private file/environment mechanism.
- [ ] Tests have been added but not executed. Validate credential/token/Helix/runtime test modules locally before enabling this setting in a release.
- [ ] Next: add authenticated dashboard credential management and an explicit source selector/status display, then execute the focused tests and fix any failures. No GitHub Actions were used.


## Native Twitch application credential dashboard — December 23, 2026

- [x] Added authenticated `GET /api/v1/twitch/credentials/status` returning only configured state, source and a non-secret revision. Credential values and secrets are never returned.
- [x] Added authenticated, origin-checked `POST /api/v1/twitch/credentials` with revision conflict protection, private-file persistence and explicit clear behavior.
- [x] Added dashboard fields and save/clear/refresh controls. The secret input is cleared after a successful save; the browser never receives a stored secret.
- [x] Environment-provided credentials remain supported. Clearing dashboard storage does not delete or override environment configuration.
- [x] Dashboard controls manage application credentials and the separate native viewer-lookup selection. They do not complete broadcaster/bot OAuth consent or establish EventSub/chat connectivity.
- [ ] Credential API and browser integration tests have not been executed. Add focused endpoint tests and verify that unauthenticated, cross-origin, stale-revision and malformed requests cannot change credential storage.
- [x] Added explicit native viewer-lookup source selection and persisted setting; see the December 23 source-selection section below.
- [ ] Next: document native Twitch user OAuth only after its exact required roles/scopes and callback/deployment model are established. No GitHub Actions were used.


## Native Twitch viewer-lookup source selection — December 23, 2026

- [x] Added persisted boolean `native_twitch_viewer_lookup_enabled`, defaulting to false in the UI-independent runtime settings model and the dashboard's validated settings store.
- [x] Added explicit Stream & Integrations selector and save control. It uses the existing revision-checked settings bulk API, so stale edits are rejected rather than silently overwriting another session's change.
- [x] Added settings apply metadata: selection takes effect on the next viewer lookup/event; no runtime restart is requested.
- [x] Dashboard copy distinguishes native Helix lookup (can resolve non-active users; requires app credentials) from compatibility-provider lookup (active-viewer catalogue only), and explicitly states that this does not replace chat input, EventSub or output.
- [x] Added tests for default-off behavior, persistence, strict boolean validation, settings inventory metadata and dashboard control presence. Tests have been added but not executed.
- [ ] Native lookup currently has no dashboard live probe; credential status is displayed separately. Add a safe test-lookup/connection status only after rate-limit and privacy behavior is defined.
- [ ] Execute focused tests for runtime settings, web settings, credential storage, token lifecycle, Helix and runtime integration. Review any failures before recommending enablement.
- [ ] Next: verify end-to-end settings propagation from dashboard through the runtime's settings provider and prove native lookup works with a configured application credential. Then document the separate user-consent OAuth contract needed for user-scoped operations. No GitHub Actions were used.


### Follow-up verification of native viewer-lookup selection

- [x] Verified the web runtime is constructed with `settings_provider=safe_settings`; the persisted selector therefore feeds the same settings snapshot consumed by `HeadlessChatbotRuntime.resolve_twitch_user_id()`.
- [x] Added a regression test that saves the enabled setting through the validated settings path and confirms `safe_settings()` exposes it to the runtime.
- [x] Corrected apply metadata from the generic provider-event label to `next_viewer_lookup`, matching the actual per-lookup settings read. No reconnect/restart is needed.
- [x] Added a regression assertion for the precise apply mode and description.
- [ ] The focused tests remain unexecuted. This is static/injected integration coverage, not a live Twitch credential/API acceptance test.
- [ ] Next: run the focused settings, credential, token, Helix and runtime tests in the project's supported local/container environment; then verify a real non-sensitive lookup with configured application credentials. Keep V1.4's command/redeem contract and controlled acceptance gates open until separately satisfied. No GitHub Actions were used.


## Native Twitch chat OAuth and EventSub contract — December 23, 2026

- [x] Researched current official Twitch OAuth, chat authentication, EventSub WebSocket, subscription management and Send Chat Message documentation.
- [x] Added `docs/V1.5_TWITCH_NATIVE_CHAT_OAUTH_EVENTSUB_CONTRACT.md` defining broadcaster vs bot identity, the initial local WebSocket architecture, least-privilege scopes, token lifecycle/storage, session/reconnect handling, normalized delivery identity, outbound result semantics, dashboard status and implementation gates.
- [x] Initial local chat scope is deliberately limited to bot user consent for `user:read:chat` and `user:write:chat`. WebSocket subscriptions require a user access token; the app-token chatbot authorization model (`user:bot` plus broadcaster `channel:bot`, subject to Twitch's documented conditions) is documented separately and is not mixed into this first implementation.
- [x] The contract preserves the provider-neutral event/delivery boundaries and existing runtime safety gates; EventSub callbacks must enter the bounded queue and must never send directly to public chat.
- [ ] OAuth callback, state/PKCE handling, user-token storage/refresh, EventSub WebSocket client, subscription creation, native chat send and dashboard controls are not implemented by this research contract.
- [ ] Tests and live Twitch acceptance remain outstanding. The remote GitHub connector cannot execute the repository's local/container test runner; no test result is claimed. Do not use GitHub Actions.
- [ ] Next implementation slice: build the isolated user-token lifecycle (OAuth callback state/PKCE, validation, atomic rotating refresh-token storage and revocation) with unit tests before adding the EventSub socket.


## Twitch user OAuth lifecycle primitives — December 23, 2026

- [x] Added `twitch_user_oauth.py` with short-lived single-use OAuth state, session-binding hash, PKCE S256 verifier/challenge generation and consume-once validation.
- [x] Added private atomic user-token storage with no-follow regular-file reads, bounded JSON, mode `0600`, atomic replacement, explicit clearing and a non-secret status projection.
- [x] Added Authorization Code exchange, exact application-client validation, Twitch token validation, required-scope verification, bot identity capture, in-memory access-token use, serialized refresh and atomic rotating refresh-token persistence.
- [x] Added explicit remote revocation; local token material is retained if remote revocation fails rather than silently pretending the account was disconnected.
- [x] Added `tests/test_twitch_user_oauth.py` for state/session/expiry/single-use, PKCE, private storage, symlink rejection, least-privilege scopes, client identity, token validation, refresh rotation, bot identity continuity, redaction and revocation behavior.
- [ ] These tests have not been executed. No local/container runtime is available through the remote repository connector; no passing result is implied. Do not use GitHub Actions.
- [ ] This slice intentionally does not expose a callback route or dashboard action yet. The callback must bind state to an authenticated dashboard session using a short-lived HttpOnly/SameSite cookie or equivalent server-side session binding, enforce the exact registered redirect URI, and reject OAuth error/malformed/duplicate parameters before the token exchange.
- [ ] Next: implement the authenticated connect initiation and narrowly scoped OAuth callback/status/disconnect routes with callback-origin, session-binding and redirect-URI tests. Only then add the EventSub WebSocket transport.


## OAuth storage validation hardening — December 23, 2026

- [x] Tightened persisted Twitch user-token validation so JSON boolean values cannot pass as integer expiry timestamps when loading an existing token file. This matches the strict validation already applied when saving tokens.
- [x] Added a regression test for a tampered token record containing `expires_at: true`.
- [ ] The focused OAuth tests have not been executed.
- [ ] Before adding browser callback routes, replace the single global pending OAuth transaction slot with bounded multi-transaction storage so separate dashboard sessions do not overwrite each other's state. Ensure invalid state/session attempts cannot consume another session's transaction, while valid transactions remain single-use and expire automatically.
- [ ] The web application currently authenticates API requests with bearer auth or LAN mode; it has no demonstrated browser-session binding suitable for OAuth callback correlation. Do not expose connect/callback routes until a secure HttpOnly session-binding mechanism, exact configured redirect URI, callback origin/Host validation, and callback error handling have tests.
- [ ] Next: design and test that session-binding/callback boundary first; only then add authenticated connect initiation, callback, status and disconnect controls. No live authorization or EventSub connection has been performed. No GitHub Actions were used.


## Bounded concurrent OAuth transactions — December 23, 2026

- [x] Replaced the single global pending OAuth transaction file with independent state-hash-named transaction files. Separate dashboard sessions can now begin authorization without overwriting one another.
- [x] Added a strict cap of 16 pending transactions and automatic expiry pruning before new transactions are created. Each transaction retains the existing short TTL, PKCE verifier and hashed session binding.
- [x] Callback consumption now resolves only the file derived from the supplied state, validates the exact state and session binding before deletion, and preserves the legitimate transaction when a callback arrives from the wrong browser session.
- [x] Valid callbacks delete their own transaction under the store lock, preserving single-use semantics; expired/malformed matching records are rejected and removed.
- [x] Added regression coverage for concurrent sessions, cross-session non-consumption, single-use, capacity limits and expired-record cleanup.
- [ ] The focused OAuth tests have not been executed. The lock is process-local; this store assumes the current single-process web application deployment. If the service is later run with multiple worker processes, transaction mutation must gain an inter-process lock or shared transactional store before enabling OAuth callbacks.
- [ ] Browser-session binding and callback routes remain unimplemented. Next: define and test the HttpOnly/SameSite session-binding cookie lifecycle and exact configured redirect/callback request validation before wiring connect/callback/status/disconnect endpoints. No live authorization or EventSub connection has been performed. No GitHub Actions were used.


## Browser OAuth session and callback boundary — December 23, 2026

- [x] Added an isolated browser OAuth boundary module for high-entropy session-binding cookies, strict cookie parsing, and callback query validation.
- [x] Session cookies are HttpOnly, SameSite=Lax, narrowly path-scoped, short-lived and optionally Secure; Secure must be selected by trusted deployment configuration rather than an untrusted forwarded-protocol header.
- [x] Cookie parsing rejects duplicate session-cookie names and malformed values. OAuth callback parsing rejects duplicate, unknown, mixed success/error, missing and oversized parameters before state consumption or token exchange.
- [x] Added an exact redirect-URI validator requiring an absolute local HTTP(S) callback URI with no userinfo, query or fragment. The callback handler must use the same configured URI for authorization and exchange; it must never accept a redirect URI from callback input.
- [ ] This is a tested boundary primitive only. No cookie issuance, callback route, connect/disconnect API, dashboard action or live Twitch authorization has been wired. The existing API supports bearer/LAN authentication but does not yet provide browser login sessions; the route integration must preserve those auth semantics and set the binding cookie only after an authenticated, same-origin connect initiation.
- [ ] Tests have been added but not executed. No live authorization or EventSub connection has been performed. No GitHub Actions were used.
- [ ] Before route integration, review deployment URL/HTTPS configuration and add handler-level tests proving cookie issuance, callback Host/origin checks, exact redirect URI reuse, state consumption ordering, safe Twitch error handling and cookie clearing.


## Authenticated OAuth connect initiation — December 23, 2026

- [x] Added an authenticated, same-origin POST initiation endpoint at `/api/v1/twitch/oauth/connect`. It rejects missing/cross-origin browser Origin values even though generic local API clients may omit Origin.
- [x] The endpoint validates a fixed, configured local callback URI (`TWITCH_OAUTH_REDIRECT_URI`) and requires its origin to match the dashboard request origin. Callback URI is never accepted from request JSON.
- [x] Initiation reuses a valid HttpOnly browser-binding cookie or issues a new 256-bit opaque cookie with HttpOnly, SameSite=Lax, narrow path and explicit deployment-controlled Secure policy.
- [x] Creates a bounded single-use state/PKCE transaction bound to that browser cookie and returns only the Twitch authorization URL and expiry; no access/refresh token is returned to the browser.
- [x] Added an application-credential preflight before transaction creation so a misconfigured app does not leave an orphan pending state.
- [x] Callback, connected-status and disconnect routes were subsequently implemented; see the later callback and dashboard lifecycle sections below.
- [ ] No dashboard connect button is wired yet. The endpoint requires the dashboard's existing authenticated API request and a same-origin Origin header; deployment must configure a reachable local callback URI and matching Twitch developer-console redirect.
- [ ] Handler-level tests and all repository tests remain unexecuted. No live Twitch authorization or EventSub connection was performed. No GitHub Actions were used.


## Browser OAuth callback integration — December 23, 2026

- [x] Added the exact local Twitch OAuth callback route before the dashboard bearer-token gate; the route remains protected by local Host validation, strict callback parsing, the single-use state transaction and the HttpOnly browser-session binding.
- [x] Callback validates the request Host against the fixed configured redirect host/port and exchanges only the validated authorization code using the stored PKCE verifier and the exact configured redirect URI.
- [x] Provider denial consumes the matching state transaction without attempting token exchange. Success and failure responses are bounded, do not expose provider descriptions, codes, state or tokens, and clear the browser binding cookie.
- [x] Callback responses use the existing no-store, nosniff JSON response boundary; audit events record only coarse outcome names.
- [x] Dashboard connect/status/disconnect controls were subsequently implemented; see the lifecycle section below. Handler-level callback tests were added in `tests/test_twitch_oauth_webapp.py`.
- [ ] Multi-process transaction-store locking and deployment-specific TLS/proxy configuration remain deployment considerations; the callback currently accepts only the configured local callback host model.


## Native Twitch bot account dashboard lifecycle — December 23, 2026

- [x] Added authenticated `GET /api/v1/twitch/oauth/status`, returning only connected state, bot account ID/login, granted scopes, missing required scopes and whether application credentials are configured. Access and refresh tokens are never returned.
- [x] Added authenticated same-origin `POST /api/v1/twitch/oauth/disconnect`. It performs remote token revocation before clearing local token storage; on revocation failure the local grant is retained and the API returns a generic failure.
- [x] Added a Native Twitch bot account card in Stream & Integrations with connect, refresh-status and revoke/disconnect controls. Connect validates the returned authorization URL before navigating; disconnect requires explicit confirmation.
- [x] Dashboard initialization refreshes account status independently of other panels. The UI distinguishes application credentials from the separately authorized bot account.
- [x] Added HTTP handler regression tests for authenticated status, unauthenticated status rejection, disconnect, successful browser-bound callback and wrong-session rejection in `tests/test_twitch_oauth_webapp.py`.
- [ ] Browser automation tests and the automated Python test suite remain unexecuted.
- [ ] No live Twitch authorization, token refresh/revocation or EventSub/chat transport acceptance has been performed. The OAuth grant currently provides chat scopes only; native chat and EventSub are still separate implementation phases.
- [ ] The callback uses the local HTTP deployment model currently enforced by the initiation handler. HTTPS/reverse-proxy support needs an explicit trusted-proxy and origin policy before enabling Secure-cookie deployments. No GitHub Actions were used.


## Twitch OAuth handler regression coverage — December 23, 2026

- [x] Added an offline HTTP-server integration test module for the actual dashboard handler routes.
- [x] Covers authenticated status and token redaction, unauthenticated status rejection, authenticated disconnect delegation, successful callback with exact configured redirect URI and stored PKCE verifier, cookie clearing and single-use state, plus rejection of a callback from the wrong browser session.
- [ ] Tests have been committed but not executed in this remote GitHub-only session. No live Twitch authorization/revocation or browser automation has been performed.
- [ ] HTTPS/reverse-proxy support remains intentionally unsupported by the current local HTTP same-origin initiation policy; do not enable Secure-cookie deployment until trusted-proxy/origin handling is designed and tested.


### OAuth callback test refinement — December 23, 2026

- [x] Expanded the handler integration suite to prove Twitch provider denial consumes the browser-bound state, clears the cookie, does not exchange a code and does not expose the provider error description.
- [x] Tightened callback assertions to verify the exact stored PKCE verifier is passed to the exchange client and that consumed state cannot be reused.
- [ ] The focused tests remain unexecuted; no test result is claimed.


## Native Twitch EventSub protocol foundation — December 23, 2026

- [x] Added `twitch_eventsub.py` with bounded JSON frame parsing, strict message envelope checks, provider-native delivery identity preservation, chat notification normalization and the exact `channel.chat.message` WebSocket subscription request shape.
- [x] Added a Helix subscription client that uses the authorized bot user access token (never the application access token), sends distinct broadcaster and bot IDs, and accepts only a 202 response whose subscription is enabled and attached to the expected WebSocket session.
- [x] Added fixture-driven tests for malformed/oversized frames, identity mapping, wrong broadcaster, missing delivery ID, subscription request headers/body and rejected/non-enabled acknowledgements.
- [ ] WebSocket connection lifecycle, welcome deadline, keepalive timeout, reconnect handoff, revocation handling and bounded retry loop are not implemented yet.
- [ ] No EventSub socket or Twitch API call has been run; tests are committed but unexecuted. Runtime queue integration and live acceptance remain outstanding.
- [ ] Re-read Twitch's current EventSub WebSocket and Chat Message docs before transport implementation. No GitHub Actions.


## Native Twitch EventSub WebSocket lifecycle — December 23, 2026

- [x] Added a managed WebSocket worker using the existing `websocket-client` dependency; no new package or GitHub Actions workflow was introduced.
- [x] Implements welcome-first validation, bounded welcome deadline, session subscription on a fresh connection, keepalive deadline monitoring, and standard WebSocket ping/pong handling.
- [x] Implements Twitch's reconnect handoff: opens the exact supplied reconnect URL, continues processing buffered old-session notifications while awaiting the replacement welcome, then retires the old socket only after the new welcome.
- [x] Handles chat subscription revocation as an explicit authorization-revoked state and stops reconnect attempts for that revoked grant.
- [x] Adds lifecycle fixtures for welcome, invalid first message, ping/pong, notification callback, reconnect URL preservation and revocation.
- [ ] Runtime ownership, broadcaster identity configuration, bounded queue integration and dashboard connection status are not wired yet.
- [ ] Test modules have not been executed. No live socket, Twitch subscription or account was used. Reconnection/backoff behavior still requires deterministic end-to-end fixture validation and Twitch CLI mock-server acceptance. No GitHub Actions.


### EventSub welcome-window hardening — December 23, 2026

- [x] Twitch documents a 10-second default window to create a subscription after the welcome frame. The Helix subscription request now has explicit connect/read timeouts of 3/5 seconds, keeping its configured network wait below that window.
- [x] Added a regression assertion for the subscription timeout contract.
- [ ] Runtime startup/stop ownership and normalized queue delivery are still not integrated. The existing event consumer still assumes the compatibility transport is connected; do not mark native runtime operation complete until that lifecycle dependency is removed.
- [ ] Tests remain unexecuted; no live Twitch or mock-server session has been run.


### EventSub worker shutdown regression — December 23, 2026

- [x] Fixed a shutdown-path NameError: threading was previously imported only inside the constructor/start methods but referenced by stop(). It is now a module-level dependency.
- [x] Added a regression test for calling stop from the worker thread, where joining the current thread must be avoided.
- [ ] Native transport ownership and provider-independent runtime readiness remain open. No runtime native chat integration is claimed.
- [ ] Tests are committed but have not been executed. No live Twitch connection was attempted. No GitHub Actions.


### Provider-independent event-consumer gate — December 23, 2026

- [x] Event queue consumption now checks whether the runtime session is active and the event generation is current, rather than requiring the compatibility transport's connected flag.
- [x] Added a focused regression test proving a current event is eligible while a provider transport is disconnected, while stale generations and stopped runtimes remain rejected.
- [ ] Native EventSub must still be wired into the normalized bounded queue; provider lifecycle ownership, stream-state source reconciliation and native outbound delivery remain open.
- [ ] Tests have not been executed. No live Twitch session or GitHub Actions.


### EventSub reconnect handoff resilience — December 23, 2026

- [x] Hardened the replacement-session welcome wait: if the previous WebSocket closes while Twitch is handing over to the reconnect URL, the new session continues waiting for its own welcome instead of treating the old socket closure as a failed reconnect.
- [x] Added a fixture regression test covering an old-session close frame followed by a valid replacement welcome.
- [ ] EventSub lifecycle tests remain unexecuted; reconnect behavior still needs deterministic end-to-end fixture validation and Twitch CLI/mock acceptance.
- [ ] Runtime ownership, native event queue integration, native chat delivery and provider-independent stream-state/output gates remain open. No live Twitch connection was attempted; no GitHub Actions were used.


### EventSub closed-socket exception handling — December 23, 2026

- [x] Normalized the WebSocket client's explicit connection-closed exception into the same bounded transient-failure path used for a received close frame. This covers websocket-client versions/transports that raise on receive rather than returning an opcode.
- [x] Added a focused fixture asserting the exception is classified as transient, so the reconnect handoff can tolerate old-session termination consistently.
- [ ] Runtime ownership, native queue integration and provider-independent stream-state/output gates remain open. The generic event-reaction pipeline still intentionally retains its existing safety checks; do not remove its compatibility connection checks until a provider-neutral stream-state and delivery authority is available.
- [ ] Tests remain unexecuted; no live Twitch or mock-server connection was attempted. No GitHub Actions were used.


## Native Twitch Helix chat sender — December 23, 2026

- [x] Added `twitch_chat_sender.py` as a transport-only implementation of Helix Send Chat Message using the separately authorized bot user token and the configured broadcaster ID.
- [x] Sender derives the sender ID from the validated OAuth token-store identity, requires `user:write:chat`, and keeps broadcaster and bot identities distinct.
- [x] Maps confirmed `is_sent` acknowledgements to `sent`, policy/auth rejection to non-retryable outcomes, rate-limit/server failures to retryable outcomes, and request timeouts or ambiguous acknowledgements to `unknown` to avoid duplicate public messages.
- [x] Bounds message and response sizes, applies explicit network timeouts, and returns sanitized diagnostics without token, response-body or exception text leakage.
- [x] Added offline fixture tests for successful delivery identity/headers/body, rejected acknowledgement, missing scope, timeout ambiguity, rate limiting and platform rejection in `tests/test_twitch_chat_sender.py`.
- [ ] Tests have been committed but not executed in this remote GitHub-only session. No live Twitch chat message has been sent.
- [ ] The sender is not yet registered as a runtime provider adapter or wired to the final runtime output interlock. Runtime-owned provider lifecycle, broadcaster configuration/verification, native event queue integration, and provider-independent stream-state/output gates remain open. No GitHub Actions were used.
- [ ] Next: integrate the sender behind a native Twitch provider adapter while retaining the existing final safety interlock, and add tests proving native output is impossible when stream state, permissions, emergency stop or session generation are invalid.


## Native Twitch provider adapter composition — December 23, 2026

- [x] Added `twitch_provider_adapter.py` implementing the shared provider lifecycle identity and capability contracts for the native Twitch path.
- [x] Composes the bot OAuth client, EventSub subscription/WebSocket lifecycle and Helix chat sender behind one adapter boundary.
- [x] Validates the connected bot account and both required chat scopes before starting EventSub; broadcaster and bot identities remain distinct.
- [x] Refuses to reuse a WebSocket instance if the authorized bot identity has changed; adapter identity is scoped to the configured broadcaster.
- [x] Exposes explicit capability states: chat receive/send supported, stream lifecycle and moderation unsupported (not silently inferred).
- [x] Added offline adapter tests for identity, lifecycle start/stop, missing scopes, changed bot identity and outbound delegation. Fixtures use the private credential store's canonical filename and provide the OAuth token-provider interface expected by the EventSub subscription client.
- [ ] Tests are committed but have not been executed. No live EventSub connection or chat delivery has been performed.
- [ ] The adapter is not yet registered/selected by `HeadlessChatbotRuntime`. Its normalized event callback still needs a provider-neutral bounded-queue bridge; runtime stream-state authority and final output safety interlock must be decoupled from the compatibility connection before native activation. Broadcaster ID still needs a verified dashboard configuration flow. No GitHub Actions were used.
- [ ] Next: integrate the adapter into runtime lifecycle without changing the existing default path, then add queue mapping/dedup and explicit stream-state provider contracts with fail-closed output tests.


### Native Twitch chat-to-runtime event contract mapping — December 23, 2026

- [x] Added a strict mapping helper in `twitch_provider_adapter.py` from the normalized `channel.chat.message` contract to the runtime's existing `Twitch.ChatMessage` internal envelope.
- [x] Preserves the provider's actual EventSub message ID in both the envelope and metadata so the runtime can use real delivery identity; it does not fabricate identifiers.
- [x] Maps only reviewed chat fields (message text, stable viewer ID, login and display name). It rejects other Twitch event types and incomplete identities instead of promoting unreviewed payload fields.
- [x] Added focused fixtures for the mapping and rejection of unsupported event types.
- [ ] This is a tested-by-fixture mapping helper, not yet the live runtime bridge: the native adapter callback is not yet connected to `HeadlessChatbotRuntime._queue_event`, and the runtime still starts its compatibility transport as its only active session provider. Native lifecycle ownership, provider-neutral stream state, and final native output gating remain open.
- [ ] Tests are committed but unexecuted. No live EventSub session or Twitch chat delivery was performed. No GitHub Actions were used.
- [ ] Next: add a runtime-owned provider lifecycle selection and generation-bound callback that enqueues this mapped envelope into the existing bounded queue, without weakening current session and output safety gates.


## Native Actions workspace — full automation-editor parity — December 23, 2026

The requested Actions tab is a native replacement capability, not a remote-control skin for an external automation application. Target: a 1:1 functional workflow model and familiar three-pane editing experience, implemented here so the long-term runtime does not depend on an external automation host.

### Workspace shell
- [x] Added a dedicated top-level Actions tab and navigation for Action editor, Queues, Pending and History.
- [x] Added the three-pane editor foundation: grouped Actions list, selected-action Triggers pane, and ordered Sub-Actions pane.
- [x] Added separate queue, pending-execution and history workspace panels.
- [ ] Connect to a versioned native action-definition store and authenticated CRUD APIs. Current panels are placeholders; no action editing or execution is claimed.

### Functional parity target
- [ ] Actions: create/edit/delete/duplicate, stable IDs, names, groups, enabled state, queue assignment, Random Action with weighted choices, Concurrent execution, Always Run, and history exclusion.
- [ ] Organization: collapsible groups, search/filter, context menus, copy ID, expand/collapse all, keyboard navigation and drag/drop.
- [ ] Triggers: categorized searchable catalogue, multiple triggers per action, trigger-specific configuration, enable/disable, test invocation, and event-to-action fan-out.
- [ ] Sub-actions: categorized searchable catalogue; typed configuration forms; favorites; nested groups; enabled flags; random groups and weights; copy/paste/duplicate/delete; move top/up/down/bottom; drag/drop; validation and inline help.
- [ ] Execution: ordered sequential execution, concurrent execution, nested action invocation, delay semantics, cancellation, bounded concurrency and deterministic error propagation.
- [ ] Argument stack: typed per-execution variables, scope/inheritance rules, safe interpolation, sub-action-produced values, trigger arguments, inspectable snapshots.
- [ ] Queues: default non-blocking queue, named blocking/non-blocking queues, pause/resume, Always Run semantics, pending/completed counts and isolation.
- [ ] Pending: inspect queued/running work, cancellation where safe, queue and action metadata.
- [ ] History: bounded execution records, state/duration/timestamps/queue/variable counts, inspect queued and final snapshots, requeue and clear history.
- [ ] Portability/editing: import/export with schema validation, safe preview and conflict handling; undo/redo and recoverable drafts.
- [ ] Runtime integration: map normalized provider events into native triggers; integrations behind capability adapters; usable without the legacy automation host.
- [ ] Safety: every side effect must pass emergency stop, global and feature permissions, stream/session generation and destination interlocks. Definitions cannot self-grant permissions or bypass outbound controls.
- [ ] Compatibility: preserve a read-only import path for existing automation definitions where feasible; never silently execute imported code.

### Acceptance gates
- [ ] No placeholder may imply an action was saved, queued or executed.
- [ ] CRUD, ordering, trigger matching, random weighting, concurrent/serial queues, nested invocation, variable scopes, retries/cancellation and import/export have deterministic fixture coverage.
- [ ] Public side effects are tested with deny-by-default permission and emergency-stop fixtures.
- [ ] UI parity is reviewed against the documented Actions/Triggers/Sub-Actions three-pane model and Queues/Pending/History workflows.
- [ ] Local tests and browser interaction checks run before live action execution is enabled. No GitHub Actions.


### Native Actions definition model and persistent store — December 23, 2026

- [x] Added `action_definitions.py` with a versioned action-definition schema covering stable action IDs, names/groups/descriptions, enabled state, options (concurrency, Always Run, history exclusion, random weight and queue), multiple typed triggers, and ordered sub-actions.
- [x] Added bounded validation for supported trigger and sub-action types, JSON-only configuration, delay/random-number bounds, nested groups, nesting depth, per-action trigger/step limits, and unique step/trigger IDs. Arbitrary executable/code/shell sub-actions are rejected.
- [x] Added atomic JSON persistence with schema/revision validation, snapshots, create/update/delete, optimistic revision conflict checks, and duplicate identity protection.
- [x] Initialized the store under the runtime data directory as `action_definitions.json`; this only establishes definition persistence and does not execute any workflow.
- [x] Added fixture coverage for normalization/order, unsupported types/fields, invalid bounds, nested groups, duplicate IDs, CRUD/revision conflicts, and corrupt documents.
- [ ] Authenticated dashboard CRUD APIs and a functional editor (create/select/edit/reorder/save/delete) remain open. The current Actions panes remain explicitly non-editable placeholders until those APIs are implemented.
- [ ] No execution engine exists yet. Trigger dispatch, sub-action implementations, variable scopes, queue scheduling, history, import/export and all side-effect safety interlocks remain open. A saved definition must never be treated as permission to execute it.
- [ ] Tests are committed but not executed in this remote GitHub-only session. No live actions were run and no GitHub Actions were used.
- [ ] Next: expose revision-checked, authenticated action-definition list/save/delete APIs, then connect the three-pane editor without enabling execution.


### Native Actions authenticated definition APIs — December 23, 2026

- [x] Added authenticated `GET /api/v1/actions/definitions` to return the current action list and store revision.
- [x] Added authenticated, origin-checked `POST /api/v1/actions/definitions/save` and `POST /api/v1/actions/definitions/delete`; both require the expected store revision and return HTTP 409 on stale edits.
- [x] Definition writes use the validated atomic store; audit events record only a hash of the action ID, not action configuration contents.
- [x] Added the new definition module to the Docker image packaging list.
- [x] Added API contract and container-packaging regression coverage.
- [ ] The dashboard editor is not connected yet. No UI save/create/delete behavior is available until the client-side editor is implemented.
- [ ] Definitions remain inert: no trigger dispatch or action execution API has been added. The separate legacy action execution endpoint is not used by this native definition store.
- [ ] Tests are committed but unexecuted in this remote GitHub-only session. No GitHub Actions were used.
- [ ] Next: connect the Actions workspace to list/create/select/edit/reorder/save/delete using the revision-aware APIs; retain an explicit non-executable draft state.


### Native Actions editor connected to definition storage — December 23, 2026

- [x] Replaced the non-functional Actions editor placeholder with create, select, search, edit and delete controls backed by the native definition APIs.
- [x] Added editable action metadata and options: name, group, queue, enabled state, concurrency, Always Run, history exclusion and random weight.
- [x] Added trigger assignment for the currently supported typed trigger catalogue.
- [x] Added sub-action insertion for the currently defined native step types, plus ordered step display, move up/down and deletion.
- [x] The editor uses the server revision for saves/deletes, surfaces stale-revision conflicts, and explicitly reports that definitions are stored only and are not queued or executed.
- [x] Added static UI/API integration regression coverage.
- [ ] The editor is an initial functional slice, not yet full parity: per-trigger configuration editing, full per-step configuration editing, nested group creation/editing, drag/drop, favorites, context menus, keyboard parity, clipboard operations, undo/redo and recoverable drafts remain open.
- [ ] No execution engine, queue scheduler, pending list or execution history is connected. The editor cannot invoke workflows.
- [ ] Tests are committed but unexecuted in this remote GitHub-only session; browser interaction checks remain open. No GitHub Actions were used.
- [ ] Next: improve typed trigger/sub-action configuration editors and nested group authoring before implementing any execution engine.


- [x] Follow-up editor fix: field edits are mirrored into the draft model immediately, so filtering the action list does not discard unsaved field changes; failed initial loads can be retried by reopening the Actions tab.


### Native Actions trigger and sub-action configuration — December 23, 2026

- [x] Trigger entries now expose enabled/disabled state and editable JSON-object configuration with validation before applying changes to the draft.
- [x] Sub-action entries now expose enabled/disabled state, editable names and JSON-object configuration with validation before applying changes to the draft.
- [x] Added native nested group authoring, nested child insertion, group naming, sequential/random selection toggle and per-child integer selection weights.
- [x] Added persisted per-step weights (1–1,000,000) with model validation; group random-selection configuration is explicitly boolean-validated.
- [x] Nested groups render in parent-before-child order and support ordered child editing/movement/deletion.
- [x] Added regression coverage for UI configuration controls, nested group support, weight bounds and random-selection flag validation.
- [ ] These are configuration editors, not an execution implementation. The supported trigger catalogue is not yet a complete provider event catalogue; no trigger test/dispatch, sub-action runner, queue scheduler, pending execution or history is enabled.
- [ ] Full parity still open: categorized searchable sub-action palette, trigger-specific guided forms, favorites, drag-and-drop, context menus, clipboard, keyboard parity, undo/redo, draft recovery and import/export.
- [ ] Tests remain committed but unexecuted; browser interaction checks remain open. No GitHub Actions were used.
- [ ] Next: replace raw JSON configuration textareas with schema-driven guided forms and build the searchable categorized sub-action palette. Keep definitions inert until the runtime execution safety architecture is ready.


### Supplied Actions reference archive reviewed — December 23, 2026

- [x] Reviewed the user-supplied reference archive's feature register, architecture baseline, Core sub-action inventory, reviewed trigger sample, contract audit, action-definition persistence and execution code.
- [x] Recorded the transferable findings and limitations in `docs/NATIVE_ACTIONS_REFERENCE_AUDIT.md`.
- [x] Confirmed the archive contains inventory metadata for 82 Core sub-action pages and a reviewed sample containing all 37 Core trigger pages; the full reference corpus includes 422 sub-action and 455 trigger pages across active and deferred categories.
- [x] Identified reusable design patterns: documentation-keyed executor contracts, explicit execution-flow outcomes, per-step result records, cancellation propagation, separate action/instance identity, and distinct argument versus variable contexts.
- [x] Recorded critical gaps in the supplied implementation: its engine is sequential only; queue scheduling, trigger dispatch, durable history, nested invocation and loop ownership are not complete. Its SQLite JSON entity is an internal definition model, not an upstream export DTO.
- [x] Added a reference-only index of all 82 Core sub-action documentation entries at `data/reference/sub_actions.core.index.json`. The index stores documentation keys, display titles and categories only; it is not an executable palette or a compatibility claim.
- [ ] Enrich the index with source-linked parameter schemas, output variables and explicit active/deferred scope after auditing each entry. Do not infer serialized fields or runtime behavior from documentation labels.
- [ ] Replace the limited hard-coded editor palette with a categorized searchable catalogue and schema-driven forms.
- [ ] Continue toward a native execution engine in separate safety-reviewed layers; do not copy the reference runtime wholesale or enable public side effects before local tests and browser checks.
- [ ] The archive review did not execute either project's code or tests and does not establish 1:1 behavioral compatibility. No GitHub Actions were used.


### Reference material archive — December 23, 2026

- [x] Created `reference-material/` as the repository home for the supplied Actions reference corpus and its provenance/usage rules.
- [x] Preserved the reviewed Core sub-action index at `data/reference/sub_actions.core.index.json` and the transfer audit at `docs/NATIVE_ACTIONS_REFERENCE_AUDIT.md`.
- [ ] The original uploaded ZIP (approximately 51.5 MB) is not yet stored byte-for-byte in Git. The repository contents API is text-oriented; preserve the original ZIP as a downloadable release/asset or split binary artifact only if a suitable upload path is made available. Do not claim the full archive is committed.
- [ ] Expand the curated reference set with source-linked catalogue schemas, trigger inventories, and the audited domain/execution source excerpts needed for implementation.


## Reference archive expansion — December 23, 2026

- [x] Added `reference-material/ARCHIVE_CONTENT_MAP.md` with source-backed counts and category breakdowns for 421 individual sub-action documentation pages and 454 individual trigger documentation pages, plus the index pages.
- [x] Added `reference-material/EXECUTION_ENGINE_REVIEW.md` after inspecting the reference action engine, sequence runner, Core control-flow executors, definition records and variable/argument contexts.
- [x] Recorded the critical distinction between catalogue presence and executable support. The inspected reference engine is sequential, stops on unsupported executors, and explicitly does not provide queue scheduling, nested-action contexts or complete loop semantics.
- [x] Recorded that only Break, Loop Break and Loop Continue are registered in the inspected Core control-flow executor factory; variable casing, collision, precedence and scope semantics remain unverified in the inspected implementation.
- [ ] Extract the full trigger and sub-action catalogue into machine-readable indexes with source paths, titles, categories and configuration-schema status.
- [ ] Build the searchable categorized native Actions palette from the curated index, displaying only actions that have a reviewed native implementation as executable; other catalogue entries remain clearly marked as reference/planned/unsupported.
- [ ] The original ZIP remains an external supplied archive and is not committed byte-for-byte; the curated indexes and audit documents are the repository-preserved reference set.


## Native Actions reference browser — December 23, 2026

- [x] Added an authenticated read-only endpoint for the curated Core sub-action documentation index.
- [x] Packaged the curated index into the application container image.
- [x] Added a collapsible Actions-panel browser with title/key search and category filters for the 82 indexed Core entries.
- [x] Every catalogue entry is explicitly labelled **Reference only · not executable**. Browsing the reference does not add a step to an action or imply implementation support.
- [ ] Expand the same extraction pipeline to the remaining 339 documented non-Core sub-actions and 454 individual trigger pages, retaining original source paths and configuration-schema status.
- [ ] Build typed native parameter forms only from reviewed schemas; do not generate executable steps from documentation titles alone.
- [ ] Verify endpoint authorization, container packaging and browser behavior through local tests before marking this UI work validated.


### Reference browser regression coverage — December 23, 2026

- [x] Added static regression checks for the authenticated catalogue route, bounded catalogue envelope, container packaging and non-executable UI labels.
- [ ] Execute the focused tests and perform a browser smoke test; these checks are committed but not run in this remote-only session.


## Native action execution foundation — December 23, 2026

- [x] Added explicit execution status/result records, per-step timing records and per-invocation argument/variable context.
- [x] Added a thread-safe executor registry that requires explicit native executor registration and rejects duplicate registrations.
- [x] Added a deterministic sequential engine with disabled-step skipping, ordered execution, sequential nested groups, cancellation checks, wall-clock/step/depth bounds and fail-closed unsupported-step handling.
- [x] Executor exceptions and failures are represented with sanitized history messages; exception details are not copied into execution records.
- [x] No default executors are registered. No chat, provider, filesystem, process or other public side-effect executor is enabled by this foundation.
- [x] Added focused regression tests for ordering, unsupported steps, disabled steps/actions, sanitized failures, nested sequential groups, cancellation, limits and registry uniqueness.
- [ ] This is an inert execution foundation, not a complete parity engine. Random groups, loops, conditions, queue scheduling, pending inspection, durable history, argument interpolation, variable scopes and all side-effect executors remain unimplemented.
- [ ] Tests are committed but not executed in this remote GitHub-only session. No GitHub Actions were used.
- [ ] Next: define typed execution argument/variable scope semantics and durable per-step history before registering any side-effecting executors.


## Typed execution arguments and variables — December 23, 2026

- [x] Added bounded JSON-compatible execution values with finite-number checks, entry limits, nesting limits and serialized-size limits.
- [x] Added a read-only argument stack: newest frame wins, frames can be pushed/popped, names are case-sensitive, and explicit JSON null remains distinguishable from a missing name.
- [x] Added mutable local variable scopes with explicit parent read inheritance, local shadowing, isolated child writes, snapshots and numeric increment.
- [x] Defined resolution precedence as local/inherited variables first, then argument frames. Arguments remain read-only through this API.
- [x] Added safe scalar interpolation for `${name}` tokens. Missing names and compound values fail closed; null becomes an empty string and booleans use lowercase JSON text.
- [x] Integrated typed argument and variable scopes into each action execution context, including explicit child-context creation and argument shadowing.
- [x] Added tests for scope inheritance/isolation, case sensitivity, missing versus null, frame precedence, numeric mutation, bounds and interpolation.
- [ ] Persistent/global variables, cross-action shared state, typed runtime output variables, provider event argument mapping and reference-compatible variable semantics remain undefined.
- [ ] The execution engine remains inert by default: no side-effect executors, queue scheduler or durable execution history are enabled. Tests are committed but not executed in this remote session. No GitHub Actions were used.
- [ ] Next: define durable execution-history records and a bounded history store, then design queue scheduling separately from sequence execution.


## Durable native Actions execution history — December 23, 2026

- [x] Added a versioned atomic JSON history store with bounded file size, configurable bounded retention (maximum 500 records), newest-first snapshots and revision-checked clear.
- [x] Persisted action/step statuses, sanitized error summaries, UTC start/finish timestamps and durations. Monotonic execution timings are converted to UTC-relative timestamps at persistence time.
- [x] History deliberately excludes argument values, variable values, metadata, credentials and arbitrary executor payloads.
- [x] Added an optional history-store hook to the execution engine; callers can opt into durable recording without coupling sequence execution to the web application. Disabled invocations are recorded as well.
- [x] Added authenticated history read API with bounded limit and an origin-checked, revision-protected clear endpoint.
- [x] Added History tab controls for refresh, retention-window selection, step-level inspection and explicit confirmed clear.
- [x] Added focused history-store, engine-integration and webapp contract tests.
- [ ] The web application does not yet construct and pass a history store into a live native action execution service. The history view will remain empty until that service is introduced and safely wired to triggers/manual execution.
- [ ] History is a single-process atomic JSON store; cross-process locking, export, filtering, pagination and configurable retention are future work. Tests and browser checks are committed but not executed in this remote-only session. No GitHub Actions were used.
- [ ] Next: build a bounded queue scheduler and pending-execution lifecycle separately, then introduce a runtime-owned native execution service with safety gates before connecting any triggers or side-effect executors.


## Native action queue scheduler and Pending workspace — December 23, 2026

- [x] Added an in-process queue scheduler independent of the action sequence engine.
- [x] Supports named queues with bounded capacity (1–1000), bounded concurrency (1–8 workers per queue) and a bounded global worker pool.
- [x] Default submission is non-blocking and fails explicitly when full; callers may opt into bounded blocking submission with a timeout.
- [x] Added queue pause/resume, pending-job cancellation and cooperative cancellation signaling for running jobs.
- [x] Added bounded retained job metadata (maximum 2,000 records) and active queue/job snapshots.
- [x] Added authenticated queue inventory, pause/resume and pending cancellation APIs with same-origin mutation checks and audit events.
- [x] Connected the Queues and Pending panels to live queue state, pause/resume and cancellation controls.
- [x] Added scheduler unit tests and webapp API/UI contract tests.
- [ ] The web application does not yet submit native action executions to this scheduler. No public enqueue endpoint was added: enqueue must be owned by a trusted runtime service after safety gates and definition validation.
- [ ] Queue configuration is currently in-memory and resets on process restart; per-action queue options, blocking semantics parity, Always Run policy, priority/fairness, queue deletion and durable pending state remain outstanding.
- [ ] Running cancellation is cooperative: an executor must observe its cancellation event. Tests and browser verification are committed but not executed in this remote-only session. No GitHub Actions were used.
- [ ] Next: create the runtime-owned native execution service that validates saved definitions, checks global/emergency/stream/session permissions, then submits jobs to this scheduler and connects the durable history store.


### Native Actions runtime bridge — 2026-12-23
- [x] Add `NativeActionService` to resolve saved, enabled definitions and submit them to the bounded queue scheduler.
- [x] Re-check runtime safety immediately before worker execution; reject submissions when the runtime interlock fails.
- [x] Connect the service to the headless runtime's session generation, connected/live state, global action switch, Offline mode and emergency stop.
- [x] Route execution results into the existing privacy-conscious durable history store.
- [x] Keep the executor registry empty by default: unsupported sub-actions fail closed and no public side effects are enabled by this bridge.
- [x] Add focused service tests and include the module in the container image.
- [ ] Add reviewed native executors one capability at a time, beginning with non-public internal operations; only then design guarded chat output.
- [ ] Add a manual invocation API/UI that invokes the runtime-owned service and exposes queue job IDs, cancellation and result state without bypassing runtime interlocks.
- [ ] Execute the test suite locally and perform browser/container verification; remote commits do not establish test success.


### Native Actions safe primitive executors — December 23, 2026
- [x] Register native `variable.set` and `variable.increment` executors against the per-invocation variable scope.
- [x] Register native `random.number` using a system-backed random source, inclusive validated bounds and a configurable result variable (default `random_number`).
- [x] Register cooperative, cancellation-aware `delay` execution with bounded polling; the engine's overall execution deadline remains authoritative between steps.
- [x] Keep provider output, filesystem/process access, nested action invocation and logging unregistered; no public side effects are enabled by these primitives.
- [x] Add focused tests for variable mutation, deterministic random bounds and cancellation-aware delay behavior.
- [ ] Review executor-registry injection semantics and add explicit composition so custom executors cannot accidentally suppress required safe primitives.
- [ ] Add lifecycle-managed scheduler shutdown/restart and guarded manual invocation APIs before enabling UI-triggered execution.
- [ ] Run focused and full tests locally; remote GitHub operations do not execute tests. No GitHub Actions.


### Native Actions weighted random groups — December 23, 2026
- [x] Implement random group selection using each enabled child's validated positive integer weight and a system-backed random source.
- [x] Execute exactly one eligible child in a random group; disabled and unselected children are represented as skipped in step history.
- [x] Empty/all-disabled random groups complete without side effects; malformed modes and invalid weights fail closed.
- [x] Preserve sequential group behavior and the engine's shared step/depth/deadline/cancellation bounds.
- [x] Add regression coverage for one-child selection and all-disabled groups.
- [ ] Nested action invocation remains blocked until cross-action recursion/cycle detection and shared execution-budget semantics are implemented.
- [ ] Trigger routing, lifecycle-managed scheduler shutdown, manual invocation UI/API and reviewed output executors remain open. Tests are committed but not executed; no GitHub Actions.


### Native Actions executor composition and variable validation — December 23, 2026
- [x] Fix injected executor registries so safe built-in primitives are added individually when absent instead of being entirely skipped when any custom executor exists.
- [x] Preserve explicitly injected handlers for matching sub-action types; defaults never overwrite caller registrations.
- [x] Validate `variable.increment` names and finite numeric amounts at definition-save time.
- [x] Validate optional `random.number` result-variable names at definition-save time.
- [x] Add focused regression tests for registry composition and malformed variable configuration.
- [ ] Nested `action.run` remains disabled until recursion/cycle detection and a shared cross-action execution budget are implemented.
- [ ] Scheduler lifecycle management, guarded manual invocation, trigger routing, public output executors and full Actions parity remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions nested action execution — December 23, 2026
- [x] Add a shared execution-budget object covering the root invocation and nested actions: total step count, wall-clock deadline and nested action depth.
- [x] Track the active action-ID stack and reject direct or indirect recursive action references at execution time.
- [x] Register the native `action.run` executor; it resolves the latest saved definition, rejects missing/disabled targets and executes inline rather than submitting another queue job.
- [x] Child actions receive a child argument/variable context: parent values are readable through inherited scope, while child variable writes remain isolated from the parent.
- [x] Propagate the same cancellation event and shared step/deadline/depth budget through nested calls; nested executions are recorded in durable history.
- [x] Bound optional nested argument payloads during definition validation.
- [x] Add regression coverage for nested execution, self-cycle rejection and shared step-budget exhaustion.
- [x] Add direct and indirect cycle rejection plus parent-cancellation propagation regression cases.
- [ ] Add an explicit nested-depth boundary regression and decide argument/variable write-back semantics before offering shared mutable scopes.
- [ ] Queue lifecycle management, guarded manual invocation APIs, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions scheduler lifecycle and concurrency — December 23, 2026
- [x] Add per-action non-concurrent serialization across queues; an action configured for concurrent execution can overlap its own invocations, subject to queue worker/capacity limits.
- [x] Add graceful queue shutdown that unpauses and drains pending work, alongside immediate shutdown that cancels pending and signals running jobs.
- [x] Expose scheduler stopped state and prevent service restart until all prior worker threads have actually exited.
- [x] Add NativeActionService shutdown/start lifecycle; owned schedulers are recreated on restart, while injected schedulers remain caller-owned.
- [x] Bind the native action service lifecycle to runtime Start/Stop so pending jobs are cancelled and running jobs receive cooperative cancellation at Stop.
- [x] Pass the saved action concurrency option into scheduler submission.
- [x] Add regression coverage for same-action serialization, concurrent overlap, graceful drain, service shutdown and restart.
- [ ] Define and implement Streamer.bot-compatible Always Run semantics only after validating the exact reference behaviour; do not infer it from the option name.
- [ ] Add explicit non-cooperative worker shutdown timeout tests and verify runtime restart handling when a worker has not exited.
- [ ] Guarded manual invocation API/UI, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions shutdown and nested-depth regression coverage — December 23, 2026
- [x] Add a bounded-shutdown test proving a non-cooperative executor does not make shutdown wait indefinitely and that the scheduler remains marked active until its worker exits.
- [x] Add a nested-action depth-boundary test for the maximum permitted chain and the first rejected nested invocation.
- [x] Keep nested-depth failure surfaced as a failed parent step with sanitized diagnostics; do not expose internal stack details.
- [ ] Execute focused queue, action execution, action service and runtime lifecycle tests locally; remote GitHub editing cannot execute them.
- [ ] Always Run semantics remain intentionally unimplemented pending reliable reference evidence. Manual invocation, trigger routing and reviewed provider-output executors remain open. No GitHub Actions.


### Native Actions guarded manual execution — December 23, 2026
- [x] Add an authenticated POST endpoint accepting only a saved action ID; callers cannot supply action definitions, arbitrary execution context or arguments.
- [x] Route manual requests through the runtime-owned NativeActionService and its generation, connected/live-stream, global action switch, Offline mode and emergency-stop checks.
- [x] Return a queued job ID rather than claiming synchronous completion; audit only a hash of the action ID.
- [x] Add a confirmation-gated Run now control in the Actions editor; unsaved drafts and dirty edits cannot be run.
- [x] Make queue snapshots, pause/resume and pending cancellation operate on the runtime-owned scheduler rather than the separate webapp scheduler.
- [x] Add API/UI contract regression coverage for guarded manual invocation and runtime-owned queue routing.
- [ ] Verify endpoint behavior with authenticated HTTP integration tests, including absent runtime, disabled action, offline mode, unknown stream state, emergency stop, generation change and successful enqueue.
- [ ] Queue configuration APIs still need a clear ownership/persistence design; Always Run semantics, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed. No GitHub Actions.


### Native Actions manual-run boundary hardening — December 23, 2026
- [x] Keep Run now disabled for disabled definitions as well as unsaved/dirty drafts; server-side validation remains authoritative.
- [x] Return a not-found response for unknown action IDs instead of an unhandled server error.
- [x] Preserve fail-closed behavior when the runtime is absent, the action is disabled, or any runtime interlock rejects execution.
- [ ] Add executable authenticated HTTP integration tests and a browser interaction pass before enabling this control in a live deployment. No tests were executed in this remote session; no GitHub Actions.


### Runtime Stop interlock ordering — December 23, 2026
- [x] Invalidate the runtime session generation and clear connected/live state before shutting down native action workers.
- [x] Ensure a worker racing with Stop fails its final runtime safety check before it can begin a new action execution.
- [x] Add a regression assertion for interlock invalidation ordering.
- [ ] Execute runtime/action queue regression tests locally and perform a controlled Stop/Start exercise before live use. No tests were executed in this remote session; no GitHub Actions.


### Native normalized-event trigger routing — December 23, 2026
- [x] Add a provider-neutral trigger router accepting only validated NormalizedEvent envelopes.
- [x] Match supported event types to enabled action triggers and enabled actions; one action is queued once even if multiple of its triggers match.
- [x] Support exact platform/channel/actor filters and bounded case-insensitive message-contains filtering; unknown filter keys and event types fail closed.
- [x] Pass bounded event context (event payload, type, provider, platform, channel, actor, timestamp and real delivery ID) into the execution argument stack.
- [x] Deduplicate only when the provider supplied a real delivery ID, scoped by provider and platform, with bounded in-memory retention.
- [x] Dispatch matching normalized native Twitch chat events from the runtime into the native action service; preserve channel identity at the adapter mapping boundary.
- [x] Reuse the same runtime session, connection, live-stream, global action switch, Offline mode and emergency-stop interlocks as manual execution.
- [x] Add focused router, service-dispatch, adapter-mapping and runtime-interlock regression coverage; package the router and provider contract modules in the container image.
- [ ] Native trigger integration currently activates only native Twitch chat-message events. Chat command parsing, follow/subscription/raid/reward and stream lifecycle subscriptions, timer/manual triggers, and compatibility-provider event normalization remain open.
- [ ] Trigger configuration UI needs typed filter editors and validation. Tests are committed but not executed; no GitHub Actions.

- [x] Add an explicit runtime entry point for supported normalized Twitch chat events; it maps into the established event envelope and enters the existing bounded queue with the active runtime generation.
- [ ] Native Twitch adapter lifecycle is not yet attached to this entry point. Runtime-owned provider selection, stream lifecycle authority and native EventSub online/offline subscriptions must be completed before claiming end-to-end native trigger operation.


### Native Twitch stream lifecycle EventSub — December 23, 2026
- [x] Add version-1 WebSocket subscriptions for `stream.online` and `stream.offline` alongside native chat messages, using the broadcaster ID and the existing user-token WebSocket session.
- [x] Validate each subscription acknowledgement (enabled status, exact event type and exact session ID); transient/auth/rejection outcomes remain bounded and sanitized.
- [x] Normalize lifecycle notifications only after validating provider event type, real EventSub message ID and exact broadcaster identity.
- [x] Map lifecycle events into the runtime event envelope with provider, channel and delivery identity preserved.
- [x] Update runtime stream state from native EventSub lifecycle notifications; stream state remains unknown until an authoritative lifecycle event is received.
- [x] Add fixtures for request bodies, both event normalizers, WebSocket callback delivery, adapter mapping and runtime live/offline transitions.
- [ ] Native adapter lifecycle still needs to be selected and started by the runtime. The current runtime startup still starts the compatibility transport; broadcaster-account configuration and provider selection must be implemented before native operation can replace it.
- [ ] Offline-trigger execution remains blocked by the current live-stream action interlock and needs an explicit, narrowly scoped lifecycle safety policy. Tests are committed but not executed. No GitHub Actions.

- [x] Harden lifecycle type parsing against non-string/unhashable JSON values and make trigger routing skip malformed action snapshots rather than raising.
- [x] Add regression fixtures for malformed lifecycle types and malformed action snapshot structures.


### Runtime-owned native Twitch provider selection — December 23, 2026
- [x] Add persisted provider selection with a compatibility default and an explicit native Twitch mode; settings validation requires a numeric broadcaster user ID for native mode.
- [x] Add dashboard controls for provider selection and broadcaster identity. Both settings use optimistic expected-value checks and are marked runtime-restart-bound.
- [x] Start the native Twitch adapter through ProviderRegistry when native mode is selected; do not construct or connect the compatibility transport in that mode.
- [x] Wire native normalized EventSub callbacks into the existing bounded runtime queue and bind callbacks/status changes to a connection generation.
- [x] Expose native provider connection status and declared capabilities to the runtime; reset connection/live authority and discard queued work on reconnect/failure/stop boundaries.
- [x] Stop/unregister the native adapter through the registry lifecycle and preserve the existing emergency stop, runtime generation, stream-live, Offline mode and global action execution gates.
- [x] Route runtime-generated chat output through the active provider adapter so native Twitch mode can use Helix Send Chat Message instead of requiring a compatibility connection.
- [x] Package provider registry, adapter, EventSub, OAuth, credential, token, Helix and chat sender modules in the application container image.
- [x] Add regression coverage for native-vs-compatibility startup selection, missing broadcaster configuration, settings persistence/validation, dashboard controls and restart metadata.
- [ ] Native mode requires saved Twitch application credentials and a connected bot OAuth identity with the required chat scopes. No live OAuth/EventSub/Helix test has been performed.
- [x] On native EventSub connection, query Twitch Helix Get Streams for the configured broadcaster on a background thread; set stream state to live/offline only from a validated response. API failures leave state unknown, and a stream-state revision guard prevents a late query result from overwriting a newer EventSub lifecycle notification.
- [ ] Runtime status and capability dashboard presentation still needs native-provider-specific labels; some older dashboard copy is compatibility-oriented.
- [ ] Native command/redeem event schemas, chat command parsing, follow/subscription/raid/reward triggers, timer triggers, offline-trigger safety semantics and complete Actions sub-action output execution remain open.
- [ ] Tests are committed but not executed in this remote session. Perform local unit tests, container build, browser interaction and controlled native Twitch acceptance before enabling this mode on a live channel. No GitHub Actions.
- [x] Reject clearing or replacing the broadcaster identity with non-numeric text while native Twitch mode is selected.


### Native Twitch startup stream-state reconciliation — December 23, 2026
- [x] Extend the existing Helix client with bounded Get Streams lookup using the application token, validated broadcaster identity and sanitized failure categories.
- [x] Validate stream response identity and required fields; retain only broadcaster ID, stream ID and start timestamp. An empty data array is an authoritative offline result.
- [x] Schedule reconciliation on a background thread after EventSub reports connected; never block the WebSocket receive loop or runtime startup.
- [x] Keep stream state unknown when credentials or API access are unavailable; do not infer offline from a failed request.
- [x] Guard the result with connection generation and stream-state revision so stale requests cannot overwrite newer EventSub lifecycle notifications or a stopped/replaced runtime.
- [x] Add fixtures for live, offline, malformed/mismatched response, authentication failure and EventSub-vs-query race behavior.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch API request or controlled live-channel acceptance has been performed. No GitHub Actions.
- [x] Make native provider status visible in the runtime dashboard: identify native Twitch mode, show live/offline/unknown state, authoritative state source, last-check time and diagnostic detail.
- [ ] Continue native event coverage (follow, subscription, raid and reward redemption) and complete native Actions output executors.


### Native Twitch runtime diagnostics UI — December 23, 2026
- [x] Detect native Twitch mode from the active runtime-start snapshot rather than from saved settings, so pending restart changes cannot mislabel the active provider.
- [x] Show a native-specific connected/live/offline/unknown status label.
- [x] Surface the authoritative stream-state source, last successful check timestamp and safe diagnostic detail in runtime status.
- [x] Keep compatibility-mode status behavior unchanged.
- [x] Add static regression coverage for native mode detection and stream-state diagnostics.
- [ ] Execute dashboard/webapp regression tests and browser interaction checks locally; not run in this remote session. No GitHub Actions.
- [ ] Next: implement native Twitch follow EventSub subscription, normalization, mapping and runtime routing, then proceed to subscription/raid/reward events. Complete native Actions output executors remains a parallel milestone.


### Native Twitch follow EventSub v2 — December 23, 2026
- [x] Add a version-2 `channel.follow` WebSocket subscription scoped to the configured broadcaster and authorized moderator account.
- [x] Validate follow notifications against the exact broadcaster identity, real EventSub delivery ID, follower ID/login/display name and followed timestamp before normalization.
- [x] Dispatch follow notifications through the WebSocket callback and preserve provider, channel, actor and delivery identity in the runtime event mapping.
- [x] Route native follow events into the native action trigger router using the existing live-stream, session, action-enabled, Offline mode and emergency-stop safety interlocks.
- [x] Request Twitch `moderator:read:followers` during user OAuth and require it before starting native EventSub; existing authorizations must reconnect and grant the added permission.
- [x] Advertise the native `channel.follow` capability and add fixture coverage for subscription body, normalization, broadcaster mismatch, websocket delivery, mapping and action dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser test has been performed. No GitHub Actions.
- [ ] Next: implement native subscription notifications, then raids and reward redemptions; review OAuth migration messaging and capability behavior when individual event scopes are unavailable.


### Native Twitch incoming raid EventSub — December 23, 2026
- [x] Add the `channel.raid` v1 WebSocket subscription scoped to the configured target broadcaster. Twitch documents this event as requiring no event-specific authorization scope.
- [x] Validate notification type, actual EventSub message ID, exact target broadcaster, source/target identities and bounded non-negative viewer count.
- [x] Normalize and map incoming raids to the native runtime `Raid` event while preserving source broadcaster, target channel, viewer count and provider delivery identity.
- [x] Route native raid events into the Actions trigger dispatcher with the existing live-stream, session-generation, action-enabled, Offline mode and emergency-stop interlocks.
- [x] Add fixture coverage for subscription setup, valid normalization, target mismatch, invalid viewer count, WebSocket delivery, runtime mapping and guarded Actions dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch EventSub or browser acceptance test has been performed. No GitHub Actions.
- [ ] Next: subscription notifications require a separately designed broadcaster authorization grant for `channel:read:subscriptions`; do not assume the bot moderator's chat token is authorized as the broadcaster. Then implement reward redemptions with their precise authorization and reward identity contract.


### Native Twitch subscription notifications and broadcaster authorization — December 23, 2026
- [x] Add an independent broadcaster OAuth transaction namespace and private token file; bot chat/follow credentials and broadcaster subscription credentials cannot overwrite or revoke one another.
- [x] Request only `channel:read:subscriptions` for the broadcaster grant and validate that exact required scope in both the token response and Twitch token-validation response.
- [x] Add authenticated dashboard connect/status/disconnect APIs and separate UI controls for broadcaster authorization. OAuth callback state is resolved against the two isolated transaction namespaces and remains browser-session-bound, single-use and PKCE-protected.
- [x] Compose subscription EventSub requests with the broadcaster user token only when its validated Twitch user ID exactly matches the configured broadcaster ID and the required scope is present. The bot token remains responsible for chat/follow/raid subscriptions.
- [x] Subscribe to `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end` v1 over the existing WebSocket, using the broadcaster-authorized token.
- [x] Validate broadcaster identity, actual EventSub delivery ID, typed scalar payload fields and bounded resubscription message text; normalize all four variants into the shared native `channel.subscription` Actions trigger while retaining the exact subtype in event arguments.
- [x] Add tests for separate token storage/scope requests, isolated transaction namespaces, broadcaster-only status, broadcaster identity matching, subscription setup/normalization, malformed field rejection, runtime mapping and guarded Actions dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser interaction test has been performed. Existing bot and broadcaster grants must be authorized separately; after connecting/revoking the broadcaster grant, restart the native runtime so EventSub subscriptions are reconciled. No GitHub Actions.
- [ ] Next: native Channel Points reward redemption EventSub with broadcaster authorization (`channel:read:redemptions`), then complete event-specific trigger filter controls and native Actions output executors.


### Native Twitch Channel Points reward redemptions — December 23, 2026
- [x] Extend the isolated broadcaster OAuth grant to request and validate both `channel:read:subscriptions` and `channel:read:redemptions`; allow existing grants with missing newly-required scopes to be reauthorized from the dashboard.
- [x] Add `channel.channel_points_custom_reward_redemption.add` v1 subscription using the broadcaster's own user token and exact broadcaster identity on the existing EventSub WebSocket.
- [x] Validate broadcaster and redeemer identity, actual EventSub delivery ID, redemption ID/status/timestamp, bounded user input and reward ID/title/prompt/cost before normalization.
- [x] Map redemptions into native `channel.reward_redemption` events and dispatch matching Actions triggers with the existing live-stream/session/action-enabled/Offline-mode/emergency-stop interlocks.
- [x] Expose the redemption capability and update dashboard authorization guidance to list both broadcaster scopes.
- [x] Add tests for reward normalization, malformed reward cost, wrong broadcaster, WebSocket delivery, adapter mapping and guarded runtime action dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser interaction test has been performed. Existing broadcaster grants must be reauthorized to add the redemption scope, then the native runtime restarted. No GitHub Actions.
- [ ] Next: add reward-specific trigger filters and fulfil/cancel handling only after the required moderation/update permissions and safe side-effect contract are designed; continue native Actions output executors and full trigger configuration UI.

- [x] Final regression fixtures also verify that the broadcaster EventSub client sends the separate broadcaster user token on subscription-creation requests and that both broadcaster scopes are mandatory in the independent grant.
- [x] Isolate broadcaster-only EventSub authorization/subscription failures: native chat, follow and raid transport remains active, while subscription/redemption capabilities stay unknown until their subscriptions are successfully enabled.


### Native Actions — Channel Points reward-specific trigger filters — December 23, 2026
- [x] Add strict persisted trigger-filter validation for exact reward ID/title, redemption status, minimum/maximum point cost and case-insensitive user-input substring; enforce bounded strings, allowed status values, integer cost bounds and ordered cost ranges.
- [x] Extend the native trigger router to match reward filters against normalized redemption identity/status/reward/user-input data; malformed or unsupported filters fail closed.
- [x] Replace raw JSON editing for reward-redemption triggers with structured dashboard controls while preserving JSON configuration editing for other trigger types.
- [x] Add regression coverage for valid/invalid filter definitions, matching and non-matching reward events, unknown filter rejection and dashboard control presence.
- [ ] Tests have been committed but not executed in this remote session. Perform focused action-definition/router/webapp tests and browser interaction checks locally before relying on filters in a live channel. No GitHub Actions.
- [ ] Next: finish typed configuration for the remaining trigger types, implement native chat output sub-actions with the provider adapter and existing safety/delivery semantics, then design broadcaster-authorized redemption fulfil/cancel operations separately.
- [x] Harden status-filter validation against non-string JSON values (including arrays) and add a regression case; malformed values are rejected as validation errors rather than escaping as type errors.


### Native Actions — provider-backed chat.send sub-action — December 23, 2026
- [x] Add strict `chat.send` definition validation for a bounded non-empty message template and an optional supported chat platform; reject unknown configuration fields and malformed platform values.
- [x] Register a native `chat.send` executor that resolves bounded scalar argument/variable interpolation, constructs a provider-neutral outbound message and fails closed if no provider sender is configured.
- [x] Route native action output through the runtime's active provider adapter (native Twitch or the compatibility adapter) rather than bypassing the provider contract.
- [x] Recheck session/stream/action permission/Offline-mode/emergency-stop interlocks at execution and again at the outbound transport boundary under the outbound-effect lock.
- [x] Treat any delivery result other than confirmed `sent` as execution failure; never automatically retry unknown/ambiguous delivery acknowledgements, preventing duplicate public messages.
- [x] Add structured dashboard editing for chat message templates and platform selection; other sub-action configuration remains on its existing editor pending typed forms.
- [x] Add regression coverage for message/platform validation, interpolation, provider dispatch, safety changes between queue and send, ambiguous delivery non-retry and dashboard controls.
- [ ] Tests have been committed but not executed in this remote session. Run focused action service/definition/runtime/webapp tests and browser acceptance locally before enabling public output in a live channel. No GitHub Actions.
- [ ] Next: implement chat.reply semantics and typed editors for remaining sub-actions; then continue provider-neutral output coverage and full Actions parity.
- [x] Apply Twitch's 500-character outbound message bound both to saved definitions and again after variable interpolation at execution time; oversized dynamic messages are rejected before reaching the provider. Regression coverage added.
- [x] New chat-send steps start with an empty message template instead of a whitespace placeholder, so the action cannot be saved with an invisible unintended public message.
- [x] Refine the transport-boundary regression so the safety callback changes after the executor's pre-send check and is denied by the runtime sender itself; update the service contract documentation to reflect the now-enabled guarded chat output path.


### Native Actions — verified Twitch chat.reply sub-action — December 23, 2026
- [x] Extend the provider-neutral outbound chat contract with an optional bounded reply-parent message ID.
- [x] Preserve the actual Twitch chat event `message_id` independently from the EventSub notification delivery ID; reject chat notifications without a valid message ID so reply targets are never fabricated.
- [x] Add `chat.reply` definition validation with a bounded non-empty message and no caller-supplied reply target.
- [x] Implement `chat.reply` using the triggering event's verified message ID, Twitch-only platform scope and the same variable interpolation, delivery acknowledgement and runtime safety checks as `chat.send`.
- [x] Send the parent identity through Twitch Helix `reply_parent_message_id`; expose native Twitch reply capability and explicitly reject replies through the compatibility transport rather than silently degrading to a normal chat message.
- [x] Add a structured dashboard editor explaining that replies target the triggering Twitch chat message.
- [x] Add regression coverage for EventSub message identity, outbound contract validation, Helix reply payload, missing-target fail-closed behavior, definition validation, compatibility rejection and editor controls.
- [ ] Tests have been committed but not executed in this remote session. Run focused EventSub, provider-contract, adapter, action-definition, action-service and webapp tests; complete browser verification before live use. No GitHub Actions.
- [ ] Next: continue typed configuration and native implementations for the remaining sub-actions; then add richer action argument/trigger context and queue/history parity.
- [x] Add an explicit native Twitch capability regression asserting `chat.reply` is supported; compatibility capability remains explicitly unsupported whether or not its event catalogue has been discovered.


### Native Actions — typed configuration for local sub-actions — December 23, 2026
- [x] Replace raw JSON configuration editing with dedicated controls for delay duration, variable assignment (JSON-typed value), variable increment (numeric amount), random number bounds/result variable, and nested action target/arguments.
- [x] Keep chat.send and chat.reply on their existing dedicated message editors; group selection remains represented by the native nested group controls.
- [x] Tighten definition validation for delay, variable.set, variable.increment, random.number and action.run: reject unknown fields, invalid numeric values, and malformed nested action config.
- [x] Add regression coverage for typed editor presence, unknown configuration fields, invalid delay bounds, non-finite increments, invalid random ranges and empty result-variable names.
- [ ] Tests have been committed but not executed in this remote session. Run focused action definition and webapp tests, then browser-check each editor's save/reload behavior. No GitHub Actions.
- [x] Implemented the bounded native log.write executor and typed log editor below. Remaining gaps: additional provider-specific output and moderation sub-actions, followed by browser acceptance and full Actions parity.
- [x] Add a native `log.write` executor that interpolates bounded templates into the application's named logger only; no arbitrary file paths, shell commands or external destinations are accepted. Add severity controls (debug/info/warning/error), strict schema validation and execution/definition/UI regression coverage.
- [x] Harden numeric editor application so empty delay, increment and random-bound fields are rejected instead of silently becoming zero; reject non-string log severity values safely.


### Native Actions — typed chat message and command triggers — December 23, 2026
- [x] Add strict typed configuration for `chat.message` substring filters and `chat.command` exact command-token filters, including optional provider/platform, channel and actor constraints.
- [x] Route native chat command triggers from normalized chat message events; match the first whitespace-delimited command token, case-insensitive by default with an explicit case-sensitive option.
- [x] Keep unsupported filter fields and malformed command tokens fail-closed; enforce bounded strings and boolean case sensitivity at definition save. Normalize the earlier `contains` draft key to `message_contains` for compatibility.
- [x] Add dedicated dashboard controls for chat message and command trigger filters rather than raw JSON.
- [x] Add definition validation, router behavior and dashboard regression coverage.
- [ ] Tests have been committed but not executed in this remote session. Browser verification and live provider acceptance remain outstanding. No GitHub Actions.
- [ ] Next: expand typed configuration to lifecycle and subscription triggers, then implement additional provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed subscription trigger filters — December 23, 2026

- [x] Add strict subscription trigger filters for Twitch subscription tier (1000/2000/3000) and gifted versus non-gifted subscriptions.
- [x] Route normalized subscription, gift, message and end event variants into the shared subscription trigger type; gifted events default to gifted only when the normalized event does not explicitly provide the flag.
- [x] Add typed dashboard controls for tier and gift status, alongside optional platform/channel/actor filters.
- [x] Add definition validation, router matching and dashboard regression coverage.
- [ ] Tests are committed but have not been executed in this remote session. Browser verification and live EventSub acceptance remain outstanding. No GitHub Actions.
- [ ] Next: add typed filters for raid and follow triggers, then implement additional provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed Follow and Raid trigger filters — December 23, 2026

- [x] Add strict Follow trigger configuration for optional platform, target channel and follower identity.
- [x] Add strict Raid trigger configuration for optional target channel, source channel and bounded minimum/maximum viewer counts.
- [x] Route Follow and Raid filters against normalized provider identity and raid source/viewer metadata; malformed or unsupported fields fail closed.
- [x] Add dedicated typed dashboard editors for Follow identity filters and Raid source/viewer filters.
- [x] Add definition validation, router matching and dashboard contract regression coverage.
- [ ] Tests have been committed but have not been executed in this remote session. Browser verification and live provider acceptance remain outstanding. No GitHub Actions.
- [ ] Next: review and complete lifecycle trigger semantics, then continue native moderation and provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed stream lifecycle trigger configuration — December 23, 2026

- [x] Add strict typed configuration for stream.online and stream.offline triggers using optional platform, channel and actor identity filters.
- [x] Add dedicated dashboard controls for both lifecycle trigger types; unsupported fields are rejected at definition save.
- [x] Keep router matching bound to normalized event platform/channel/actor identity and preserve existing stream lifecycle safety policy at dispatch.
- [x] Add definition validation, router identity matching and dashboard contract regression tests.
- [ ] Tests are committed but have not been executed in this remote session. Browser verification and native EventSub lifecycle acceptance remain outstanding.
- [ ] Important safety boundary: stream.offline trigger matching does not relax the runtime's live-stream execution gate; offline actions require a separately reviewed lifecycle execution policy before they can run while offline.
- [ ] Next: design the narrow lifecycle execution policy for offline-only actions, then continue native moderation sub-actions behind explicit provider capability and authorization checks. No GitHub Actions.


### Native Actions — restricted offline lifecycle execution policy — December 23, 2026

- [x] Add an explicit opt-in `offline_safe` action option, default false and strictly boolean.
- [x] Permit Stream Offline triggers only for actions opted into offline-safe execution.
- [x] Restrict offline-safe definitions to local-only delay, variable, random-number, log and nested group primitives; reject chat output and nested action invocation to prevent indirect external effects.
- [x] Add a separate runtime safety gate requiring confirmed offline state, active provider connection, current session generation, global action execution permission, Offline test mode disabled and emergency stop inactive.
- [x] Dispatch native Twitch Stream Offline events only after the runtime has committed the offline state and advanced the session generation.
- [x] Add regression coverage for option validation, safe/unsafe action filtering, nested action rejection and runtime interlocks.
- [ ] Tests have been committed but not executed in this remote session. Browser verification and native EventSub lifecycle acceptance remain outstanding.
- [ ] Offline-safe actions intentionally cannot send chat, invoke other actions or perform provider operations. Expand only after each new operation has an explicit offline safety classification and dedicated tests. No GitHub Actions.
- [ ] Next: native moderation sub-actions, beginning with a capability/authorization design and no implicit permission escalation.


### Native Actions — Twitch timeout moderation — December 23, 2026

- [x] Add a dedicated timeout transport using Twitch Helix Ban User with a bounded 1-second to 14-day duration and response identity verification.
- [x] Add a `moderation.timeout` definition schema with bounded duration and reason; target is sourced only from the normalized triggering event's actor ID, never a caller-provided user ID.
- [x] Inject moderation through the native Twitch adapter and recheck runtime safety under the outbound side-effect lock.
- [x] Add a separate least-privilege moderator OAuth token store and OAuth connect/status/disconnect endpoints requesting only `moderator:manage:banned_users`; existing chat and broadcaster grants remain independent.
- [x] Add a dedicated dashboard authorization card and structured timeout editor.
- [ ] Add focused transport, OAuth callback, adapter, action-service and webapp regression tests; tests are not yet executed.
- [ ] Verify OAuth callback/browser behavior and moderator membership with a controlled account. No live moderation call has been made.
- [ ] Add further moderation operations only with separate schemas, permissions, audit treatment and response verification. No GitHub Actions.


#### Twitch timeout moderation — integration and verification update

- [x] Wire the dedicated moderator OAuth grant into the native Twitch adapter without changing chat or broadcaster OAuth scopes.
- [x] Register the timeout executor in the native action service and route it through the runtime's outbound side-effect lock and current safety callback.
- [x] Add regression coverage for Helix timeout response identity, missing scope, invalid duration, ambiguous network outcomes, trusted event actor targeting, and isolated OAuth route/store configuration.
- [x] Expose the timeout action in the Actions sub-action selector and add duration/reason controls; dashboard JavaScript was syntax-parsed successfully.
- [ ] Python test suite remains unexecuted; no live Twitch authorization or moderation request has been performed.
- [ ] Browser-level OAuth callback and controlled moderator membership acceptance remain release gates. No GitHub Actions.


### Native Actions — Twitch permanent ban and unban — December 23, 2026

- [x] Add permanent ban through Twitch Helix moderation bans with no duration field; require a verified 200 response matching broadcaster, moderator and target identities.
- [x] Add unban through the Helix DELETE operation; accept only the documented 204 No Content acknowledgement.
- [x] Reuse the dedicated moderator OAuth grant and existing least-privilege scope; no new scopes or credentials are requested.
- [x] Add strict `moderation.ban` and `moderation.unban` action schemas. Ban reason is bounded; unban accepts no configuration fields.
- [x] Derive both targets only from the normalized triggering event's trusted `actor_id`; caller-supplied user IDs are rejected.
- [x] Route both operations through the native provider adapter and runtime outbound-effect lock with the current safety callback.
- [x] Add structured Actions editors and regression coverage for transport acknowledgements, ambiguous timeouts, schema validation, actor targeting and dashboard controls.
- [ ] Execute focused Python tests and full regression suite locally; tests are committed but not executed in this remote session.
- [ ] Verify OAuth callback/browser behavior and controlled moderator membership. No live ban or unban request has been made.
- [ ] Review audit visibility and add explicit operator confirmation for permanent ban before production enablement. No GitHub Actions.


#### Permanent-ban operator opt-in safeguard

- [x] Require `operator_confirmed: true` in the saved `moderation.ban` definition; missing or false confirmation is rejected by schema validation.
- [x] Add an unchecked-by-default explicit confirmation checkbox to the Actions editor. The saved definition must carry the operator's opt-in before a permanent ban action can be saved.
- [x] Extend schema and dashboard regression coverage for the opt-in boundary.
- [ ] This is configuration-time authorization, not per-event approval. Operators should only enable a ban action when they intentionally want its configured trigger to permanently ban matching users. Live acceptance and audit review remain required.


#### Permanent moderation operations — implementation verification snapshot

- [x] Ban/unban methods are exposed by the native Twitch adapter and share the existing moderator grant; capability text now describes all three operations.
- [x] Dashboard authorization copy identifies timeout, permanent ban and unban.
- [x] Dashboard JavaScript parsed successfully after the editor changes.
- [x] Repository source checks confirmed the service registrations, runtime safety callback, schema types, transport methods, UI options and regression test additions are present.
- [ ] These source checks are not a substitute for executing Python tests; all Python regression tests remain unexecuted in this remote session.
- [ ] Permanent-ban opt-in is saved with the action definition and applies to all events that trigger that action. Review trigger scope carefully before enabling. No live moderation calls were made.


### Native Actions — moderation audit and permanent-ban trigger safeguards — December 23, 2026

- [x] Add a dedicated bounded moderation audit store with atomic writes, restrictive file permissions and a 500-record retention ceiling.
- [x] Record timeout, permanent-ban and unban transport outcomes with timestamp, operation, status and a short target fingerprint. Never persist plaintext target IDs, moderation reasons, access tokens or secrets.
- [x] Expose the audit snapshot through the authenticated `GET /api/v1/actions/moderation-audit` endpoint with a bounded limit.
- [x] Add a Moderation Audit panel to Actions → History with manual refresh and privacy explanation.
- [x] Package the audit store in the application image and wire the runtime to record confirmed, rejected, retryable, permanent-failure and unknown transport results.
- [x] Restrict permanent-ban definitions to enabled `chat.command` triggers only; reject broad event triggers and actions with no enabled command trigger. Existing explicit operator opt-in remains required.
- [x] Add regression coverage for audit retention, privacy, permissions, invalid records, route/dashboard presence, runtime wiring and broad-trigger rejection.
- [ ] Execute the Python audit, action-definition, action-service, runtime and webapp regression tests locally; they are committed but not executed in this remote session.
- [ ] Browser-check the audit panel, validate file persistence across container restart and review audit file backup/retention behavior.
- [ ] Controlled moderator-account acceptance remains outstanding. No live timeout, ban or unban operation has been made. No GitHub Actions.


#### Permanent-ban runtime context enforcement

- [x] Router now attaches the exact trigger types that matched a normalized event to the execution argument context.
- [x] The permanent-ban executor independently requires a Twitch chat-message event whose matched trigger type is exactly `chat.command`; nested/manual/broad-event contexts without that provenance fail closed.
- [x] Added router and executor regression fixtures for the provenance context.
- [ ] Execute the focused router, action-service and definition test modules locally. No Python tests have been run in this remote session.


### Native moderation audit — privacy and file-integrity hardening — December 23, 2026

- [x] Replace predictable SHA-256 target fingerprints for new records with installation-keyed HMAC-SHA-256 fingerprints, preventing offline guessing of low-entropy identifiers from an audit-file disclosure.
- [x] Create and persist a random 256-bit fingerprint key with restrictive permissions; reject symlinked, non-regular, incorrectly sized or overly permissive key files.
- [x] Label new records with `fingerprint_scheme: hmac-sha256-v1`; continue reading legacy schema-v1 records so existing audit history is not discarded. Legacy unkeyed fingerprints remain until normal retention removes them.
- [x] Harden audit reads against symlinks, non-regular files, oversized files and permissive file modes; validate every record's exact field set, types, operation, status and fingerprint format.
- [x] Serialize in-process fingerprint-key creation with audit append and reject malformed non-string operation/status inputs without leaking TypeError.
- [x] Add regression coverage for keyed fingerprint stability, key permissions, legacy-compatible schema reading, malformed records, unsafe file types, symlinks and invalid input types.
- [ ] Execute `tests/test_moderation_audit.py` and the broader moderation/action regression batch locally. Tests are committed but not executed in this remote session.
- [ ] Validate key and audit persistence across container recreation using the configured persistent data volume. Back up the audit file and its adjacent `.key` file together; losing the key prevents correlating fingerprints across old/new records.
- [ ] Browser and controlled moderator-account acceptance remain outstanding. No live moderation request has been made. No GitHub Actions.


#### Legacy audit compatibility regression

- [x] Add an explicit fixture proving pre-HMAC schema-v1 records remain readable without requiring or creating a new fingerprint key during read-only access.
- [ ] Execute the expanded audit test module locally; test execution remains outstanding.


### Native Actions — execution outcome and history-failure consistency — December 23, 2026

- [x] Make action-history persistence best-effort at the execution-engine boundary: a disk/serialization failure is logged but cannot turn an already-completed side effect into an apparent execution failure or mask the actual disabled-action result.
- [x] Preserve the native execution result status in queue job state instead of reporting every non-throwing runner return as `completed`. Queue snapshots now distinguish `failed`, `cancelled`, `timed_out`, `unsupported` and `not_enabled` outcomes from successful completion.
- [x] Keep unexpected runner exceptions as generic failed jobs and avoid exposing exception details in queue snapshots.
- [x] Add regression coverage for history write failures and propagation of native execution outcomes into queue snapshots.
- [ ] Execute `tests/test_action_execution.py`, `tests/test_action_queue.py`, `tests/test_action_service.py` and the broader Actions regression batch locally. These tests are committed but not executed in this remote session.
- [ ] Verify dashboard rendering for every expanded queue status and inspect whether the UI offers a safe refresh path after a failure. Browser-level verification remains outstanding.
- [ ] History persistence still needs an operator-visible health signal; best-effort behavior prevents duplicate-side-effect ambiguity but must not hide a degraded history store from diagnostics. No GitHub Actions.


### Native Actions — operator-visible runtime health diagnostics — December 23, 2026

- [x] Track execution-history write attempts, failures, last successful write, last failed write and a bounded exception category without exposing filesystem paths, exception messages or action arguments.
- [x] Distinguish history persistence states: `not_configured`, `not_checked`, `healthy` and `degraded`; a successful later write clears the active degraded state while retaining cumulative failure counters and timestamps.
- [x] Add a service health snapshot combining scheduler lifecycle, queue count, pending/running/paused workload, retained job outcome counts and history persistence health.
- [x] Expose the snapshot through authenticated `GET /api/v1/actions/health`; an absent runtime reports unavailable rather than fabricating a healthy state.
- [x] Add a Runtime Health panel to Actions → Queues, including scheduler, workload, history status, write counters and last success/failure details.
- [x] Add regression coverage for history degradation/recovery, unchecked/unconfigured states, service health aggregation and dashboard/API contracts.
- [ ] Execute `tests/test_action_execution.py`, `tests/test_action_service.py`, `tests/test_webapp.py` and the queue/runtime regression batch locally. Tests are committed but not executed in this remote session.
- [ ] Browser-check the health panel with an intentionally unavailable history path and after recovery; confirm status refresh and mobile layout.
- [ ] Add persistent-store read/permission/space preflight diagnostics without making health probes mutate history or perform provider side effects. No GitHub Actions.


### Native Actions — persistent history-store preflight diagnostics — December 23, 2026

- [x] Add a read-only history storage preflight that checks parent/file safety, regular-file status, file size, restrictive permissions, JSON/schema readability, write access and available disk space.
- [x] Report bounded categories only; never expose storage paths, raw OS errors, history content or credentials.
- [x] Keep the probe non-mutating: it does not create directories/files, write test data, clear history or contact providers.
- [x] Include persistent-store health in the authenticated Actions health snapshot while retaining the execution-time write/recovery counters.
- [x] Add regression coverage for uninitialized, healthy, corrupt and symlinked stores, including the no-path-leak boundary.
- [ ] Execute focused Python tests and browser-check health rendering; tests remain committed but unexecuted in this remote session.
- [ ] Confirm disk-space and permission diagnostics on the deployment's actual persistent volume. A read-only preflight is advisory; only a real atomic write can prove end-to-end write success. No GitHub Actions.


### Native Actions — queue degradation and stalled-work diagnostics — December 23, 2026

- [x] Extend runtime health with oldest pending/running ages, threshold counts, worker availability, retained job records and retention capacity.
- [x] Flag bounded degradation reasons for pending jobs older than 120 seconds, running jobs older than 300 seconds, missing workers and metadata nearing retention capacity.
- [x] Surface queue diagnostics in Actions → Queues Runtime Health without exposing runner callables, exception details or execution arguments.
- [x] Correct retention pruning so timed-out, unsupported and disabled terminal outcomes can also be evicted.
- [x] Add scheduler, service-health and dashboard contract regression coverage.
- [ ] Execute focused Python tests and browser-check stalled/healthy states; tests remain committed but unexecuted in this remote session.
- [ ] Validate alert thresholds against real workloads; diagnostics do not automatically cancel or retry jobs. No GitHub Actions.


### Native Actions — live execution sub-action inspection — December 23, 2026

- [x] Publish bounded step-start and step-finish progress events from the native execution engine.
- [x] Carry progress through the queue's synchronized job record and expose it in queue snapshots only for active work.
- [x] Connect service execution contexts to scheduler progress updates, including nested execution contexts that inherit the observer.
- [x] Show the current sub-action name/type and state in Actions → Pending.
- [x] Keep progress payloads restricted to step ID, type, display name and state; never expose configuration, arguments, variables, provider data or executor details.
- [x] Add engine, scheduler, service integration and dashboard contract regression tests.
- [ ] Execute focused Python tests and browser-check progress while nested and concurrent actions run. Tests remain committed but unexecuted in this remote session.
- [x] Follow-up: add elapsed-time display, nested depth and visible-panel polling below.

### Native Actions — live nested execution timing and refresh — December 23, 2026

- [x] Include current action identity and bounded nested execution depth in live progress, without exposing arguments or configuration.
- [x] Calculate total action elapsed time and current sub-action elapsed time from monotonic timestamps in the scheduler snapshot.
- [x] Track progress update age for diagnosing stale progress reports.
- [x] Refresh Actions → Pending every two seconds only while that panel is visible; stop polling when hidden.
- [x] Display current sub-action timing, total action timing and nested depth.
- [x] Add regression coverage for nested progress identity, elapsed-time fields, invalid progress rejection and visible-panel polling lifecycle.
- [ ] Execute focused Python tests and browser-check nested/concurrent progress and polling lifecycle. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — trigger organization controls — December 23, 2026

- [x] Add per-trigger move-up/move-down controls to reorder multiple triggers within an action.
- [x] Add trigger duplication with a fresh stable ID and a deep copy of its configuration; require review before saving.
- [x] Preserve existing explicit Apply filters and Remove trigger controls.
- [x] Add dashboard regression coverage for trigger reorder, duplicate ID generation and removal.
- [ ] Browser-check trigger reorder/duplicate/edit/save/reload behavior and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — recursive sub-action duplication — December 23, 2026

- [x] Add a Duplicate control to each native sub-action editor card.
- [x] Deep-copy the selected sub-action configuration without sharing mutable nested objects.
- [x] Regenerate the IDs of the duplicated step and every nested child, preserving group structure and execution order.
- [x] Insert the duplicate immediately after its source within the same parent sequence.
- [x] Add dashboard regression coverage for recursive ID regeneration and insertion.
- [ ] Browser-check duplicate/edit/save/reload behavior for nested groups and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — sub-action drag-and-drop ordering — December 23, 2026

- [x] Add a dedicated draggable handle to each sub-action card without making form controls draggable.
- [x] Reorder steps through native drag-and-drop within the same parent sequence, including nested groups.
- [x] Stop nested drop events from bubbling into parent groups; never move a step across parent sequences.
- [x] Preserve move-up/move-down controls as the keyboard-accessible alternative.
- [x] Mark the action draft dirty and rerender after a successful reorder; persistence remains through the existing revision-checked save flow.
- [x] Add dashboard regression checks for drag handles, bounded same-sequence reorder and nested event isolation.
- [ ] Browser-check pointer and keyboard ordering across root and nested groups and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set storage and API — December 23, 2026

- [x] Add a separate versioned store for reusable sub-action templates, independent of action definitions.
- [x] Validate every stored step using the native sub-action schema, including nested groups, bounds and unique IDs.
- [x] Add atomic restrictive-permission persistence and optimistic revision checks for create/update/delete.
- [x] Expose authenticated read/save/delete endpoints with conflict handling and hashed-ID audit events.
- [x] Package the store in the application image and add validation, persistence and API contract tests.
- [ ] Add editor controls to save selected workflows as reusable sets, browse/import sets into an action with fresh recursive IDs, and browser-check round-trip behavior. Focused Python tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set editor workflow — December 23, 2026

- [x] Add an Actions editor picker that loads persisted reusable sub-action sets.
- [x] Save the selected action's complete ordered sub-action workflow as a named reusable template.
- [x] Insert a selected template into the current action as a deep copy, recursively regenerating every nested sub-action ID.
- [x] Keep inserted steps as an unsaved action draft until the operator explicitly saves the action.
- [x] Delete reusable templates with confirmation; existing action definitions containing previously copied steps remain unchanged.
- [x] Add dashboard regression checks for save/list/insert/delete controls and recursive ID regeneration.
- [ ] Browser-check save, refresh, insert, nested-group ID uniqueness and delete; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sets from selected sub-actions — December 23, 2026

- [x] Add per-step selection controls in the Sub-Actions editor.
- [x] Save only selected sub-actions as a reusable set, rather than requiring the full workflow.
- [x] Preserve nested group structure when selected descendants are saved, retaining group containers needed to represent their hierarchy.
- [x] When a group itself is selected, include its full nested contents.
- [x] Clear selected-step state when switching or creating actions to prevent cross-action selection leakage.
- [x] Add regression coverage for selected-step extraction, nested group preservation and selection isolation.
- [ ] Browser-check partial nested selections, selected parent groups and set insertion; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set editing — December 23, 2026

- [x] Add an editor for the selected reusable template's name and description.
- [x] Update an existing template in place, preserving its stable ID and using the existing optimistic revision check.
- [x] Replace template contents from an action workflow or only the selected steps, preserving nested groups and their current configuration.
- [x] Keep template editing separate from saved action definitions; editing a reusable set never silently mutates actions that previously copied it.
- [x] Disable template editing controls until a valid template is selected and add dashboard regression coverage.
- [ ] Browser-check rename, selected-step replacement, full-workflow replacement and stale-revision conflict behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set portability — December 23, 2026

- [x] Add a versioned JSON export package containing validated reusable templates only.
- [x] Add all-or-nothing package validation and import with explicit keep-existing or replace-on-ID-conflict policy.
- [x] Preserve stable template and nested step IDs across export/import; insertion into actions continues to regenerate step IDs.
- [x] Use revision checks and bounded import size/count; audit aggregate import counts without recording template contents.
- [x] Add dashboard export/download and JSON import controls with explicit confirmation; importing never mutates existing action definitions.
- [x] Add store and API/dashboard regression coverage for round-trip, conflict policies, invalid packages and stale revisions.
- [ ] Browser-check download/upload and run focused Python tests, including maximum package and stale revision cases. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set library organization — December 23, 2026

- [x] Add optional backward-compatible category and tag metadata to reusable templates and portable packages.
- [x] Validate and normalize category and tag labels with bounded lengths and counts.
- [x] Add library search across template name, description, category and tags.
- [x] Add a category filter and display tags in template picker entries.
- [x] Allow category and tag editing alongside existing template metadata without changing template identity.
- [x] Add validation and dashboard regression coverage; existing packages without metadata normalize to General with no tags.
- [ ] Browser-check search/filter combinations and edit/import/export round trips; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — favorite and recently used sub-actions — December 23, 2026

- [x] Add per-step controls to favorite/unfavorite a sub-action type.
- [x] Persist favorites and recent type history in browser-local storage, independent of action definitions and server state.
- [x] Add quick-add buttons for favorite and recently used types, including insertion into the currently targeted nested group.
- [x] Bound favorites to 20 types and recent history to the latest 5 types; ignore stale type IDs no longer present in the editor catalogue.
- [x] Add static dashboard regression coverage; no action definition is changed until the operator explicitly saves.
- [ ] Browser-check favorite toggling, storage persistence, quick-add and nested-group insertion; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — contextual sub-action help — December 23, 2026

- [x] Add selector-level help for each implemented native sub-action type.
- [x] Document purpose, configuration and runtime requirements for chat, moderation, flow, variable, logging, nested action and group steps.
- [x] Add expandable per-step help inside the workflow editor so existing steps remain self-documenting.
- [x] Explain verified event identity, provider capabilities, authorization and safety gates where relevant.
- [x] Keep documentation-only catalogue entries explicitly separate from executable native sub-actions.
- [x] Add static regression coverage for all documented native types and help surfaces.
- [ ] Browser-check help rendering, selector changes and nested step cards; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — editor undo and redo — December 23, 2026

- [x] Add per-selected-action draft undo and redo controls.
- [x] Capture complete action snapshots so metadata, triggers, sub-actions, nested groups and configuration changes can be restored together.
- [x] Bound undo and redo history to 100 snapshots per selected draft.
- [x] Clear redo history when a new edit is made.
- [x] Reset history when switching actions, loading definitions, creating a new draft, saving or deleting.
- [x] Keep undo/redo draft-only: restored definitions remain unsaved and manual execution stays disabled until saved.
- [x] Add regression coverage for UI controls, bounded snapshots, restore flow and lifecycle resets.
- [ ] Browser-check mixed edits, nested group changes, undo/redo branching and save/reset behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — trigger and sub-action clipboard — December 23, 2026

- [x] Add copy and cut controls to individual trigger rows and sub-action cards.
- [x] Add paste-after controls to rows and paste-to-end controls for each top-level workflow list.
- [x] Keep clipboard contents in editor memory and distinguish reusable copy from one-time cut.
- [x] Deep-copy trigger filters and sub-action configuration; preserve nested group structure.
- [x] Regenerate trigger IDs on paste and recursively regenerate every sub-action ID, including nested descendants.
- [x] Keep clipboard operations draft-only and require explicit Save action to persist.
- [x] Add regression coverage for trigger/sub-action copy, cut, paste and nested ID regeneration.
- [ ] Browser-check cross-action clipboard use, cut consumption, paste-after ordering, nested group IDs and undo/redo integration; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — multi-selection and bulk organization — December 23, 2026

- [x] Add independent multi-selection for triggers and sub-actions.
- [x] Add select-all and clear-selection controls for each collection.
- [x] Add bulk delete with confirmation and draft-only persistence.
- [x] Add stable bulk move-up and move-down operations that preserve relative order and move selected items within their own sibling sequence.
- [x] Apply sub-action bulk operations recursively within each nested group; selections are scoped to the current action and cleared when switching actions.
- [x] Keep bulk changes compatible with draft undo/redo and explicit save.
- [x] Add regression coverage for controls, recursive selection, ordering and delete operations.
- [ ] Browser-check mixed selections, nested-group movement, confirmation, undo/redo and save behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — bulk enable, disable and duplicate — December 23, 2026

- [x] Add bulk enable and disable controls for selected triggers and sub-actions.
- [x] Apply enabled-state changes recursively to selected nested sub-actions.
- [x] Add confirmed bulk duplication for selected triggers and sub-actions.
- [x] Insert duplicates adjacent to their originals while preserving relative order.
- [x] Regenerate unique IDs for duplicated triggers and recursively for every nested sub-action.
- [x] Keep operations draft-only and compatible with existing undo/redo and explicit save.
- [x] Add regression coverage for controls, recursive enablement, duplicate placement and ID regeneration.
- [ ] Browser-check nested selection combinations, duplicate ordering, enabled-state persistence, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — action-group organization and bulk management — December 23, 2026

- [x] Add a live group filter alongside the existing action search.
- [x] Add collapsible action-group headings with visible action counts; collapse state remains browser-local.
- [x] Add action multi-selection and select-visible / clear-selection controls.
- [x] Add bulk enable and disable for selected actions.
- [x] Add bulk move-to-group with bounded group-name validation.
- [x] Add group rename that updates every action in the selected group without changing action IDs or workflows.
- [x] Keep group edits in the existing unsaved draft and explicit-save workflow.
- [x] Add regression coverage for group filtering, collapse, selection and bulk group operations.
- [ ] Browser-check group filtering/collapse, mixed selections, rename/move, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — drag-and-drop between action groups — December 23, 2026

- [x] Add dedicated drag handles to action rows without making selection checkboxes or action buttons draggable.
- [x] Make group headings explicit drop targets with drag-over feedback.
- [x] Drag one action, or drag the current multi-selection together when the grabbed action is selected.
- [x] Validate and bound the internal drag payload; preserve action IDs, definitions and relative order.
- [x] Keep group moves in the unsaved draft and retain the moved selection.
- [x] Add regression coverage for drag payload, row handles, group drop targets and multi-selection behavior.
- [ ] Browser-check single and multi-action drops, collapsed destination groups, filtering, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — custom group ordering, duplication and safe deletion — December 23, 2026

- [x] Add per-group move-up/move-down controls and preserve custom group order in browser-local storage.
- [x] Duplicate the currently filtered group into a uniquely named group with fresh action, trigger and recursive sub-action IDs.
- [x] Preserve source definitions and configurations when duplicating; cloned actions remain drafts until explicitly saved.
- [x] Delete a group only by explicitly reassigning every action to another existing group first.
- [x] Reject invalid reassignment targets and prevent deletion of the last remaining group.
- [x] Keep group deletion non-destructive: no action definition is deleted by the group operation.
- [x] Add regression coverage for ordering, fresh IDs, and safe reassignment.
- [ ] Browser-check group ordering persistence, duplicate nested workflows, reassignment, filtering, and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [x] Add an explicit save-all operation so group-wide rename, reassignment and duplicated definitions can be persisted across the full action collection with sequential revision checks.
- [x] Preserve remaining drafts and report partial progress if a later definition save fails.
 
### Native Actions — action-group import and export — December 23, 2026

- [x] Add a versioned JSON package format for one action group.
- [x] Export a selected group through an authenticated read endpoint.
- [x] Validate package shape, schema version, action definitions, group membership and duplicate IDs before import.
- [x] Support explicit skip-existing-ID and replace-existing-ID conflict policies.
- [x] Support importing into a bounded target group name without modifying the source package.
- [x] Apply imports atomically with optimistic revision checks and the global action-count limit.
- [x] Add authenticated import/export APIs and aggregate-only audit records.
- [x] Add dashboard file import/export, a 2 MiB upload limit, explicit target-group selection and conflict confirmation.
- [x] Preserve unsaved drafts by refusing imports while the editor has dirty changes.
- [x] Add regression coverage for round trips, conflicts, schema rejection, revision conflicts and UI/API wiring.
- [ ] Run focused Python tests and browser-check export, import, conflict policies, target-group retargeting and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — action-group import preview and validation report — December 23, 2026

- [x] Add a read-only preview operation that runs the same action-definition validators as import.
- [x] Report source and destination groups, revision, conflict policy, and add/replace/skip counts.
- [x] Show per-action name, stable ID, enabled state, trigger count, top-level sub-action count and planned outcome.
- [x] Reject invalid schema, duplicate IDs, mixed group membership, unsupported definitions and capacity overflow before any write.
- [x] Keep preview read-only and bind final import to the exact revision observed during preview.
- [x] Require a deliberate Apply import click after the operator has reviewed the rendered report; Cancel leaves storage unchanged.
- [x] Add focused storage and dashboard/API regression tests.
- [x] Reject boolean schema versions and non-string conflict policies; return bounded generic validation errors rather than echoing submitted data.
- [ ] Run focused Python tests and browser-check preview rendering, cancel, apply and stale-revision behavior. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — package integrity and import recovery — December 23, 2026

- [x] Add canonical SHA-256 integrity checks to newly exported action-group packages.
- [x] Verify package checksums during both preview and import; reject modified or malformed integrity metadata.
- [x] Continue accepting legacy schema-v1 packages without checksums and label them as unverified rather than treating them as authenticated.
- [x] Explain that checksums detect accidental modification, not publisher identity or malicious replacement.
- [x] Add authenticated full-store backup export with a revision and integrity checksum.
- [x] Automatically download a matching pre-import backup before applying a group import; abort if backup revision does not match the reviewed preview.
- [x] Add integrity-checked, revision-guarded full-store restore with strict action validation, duplicate-ID rejection and atomic replacement.
- [x] Add dashboard recovery controls with explicit confirmation and a 5 MiB file limit.
- [x] Raise request-body limits only for package preview/import and restore routes, retaining bounded limits and the existing 64 KiB default elsewhere.
- [x] Cap full-store backup export and restore payloads at 40 MiB; reject oversized snapshots before generating or applying recovery files.
- [x] Add regression coverage for checksum tampering, legacy compatibility, backup generation, restore integrity, stale revisions and UI/API wiring.
- [ ] Run focused Python tests and browser-check package checksum failures, backup download, restore confirmation and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — full backup restore preview — December 23, 2026

- [x] Reuse one strict backup validator for preview and restore, including canonical checksum, size, action schema and duplicate-ID checks.
- [x] Add an authenticated read-only preview endpoint bound to the current action-store revision.
- [x] Report backup revision, action count, enabled/disabled totals and per-group counts without returning action configuration.
- [x] Require review of the validated report and a separate explicit restore confirmation.
- [x] Bind restore to the exact current revision observed during preview; stale state requires a fresh preview.
- [x] Add Cancel behavior that discards the pending backup without mutating definitions.
- [x] Add storage tests for checksum failures, stale revisions and no-mutation preview behavior, plus dashboard/API workflow checks.
- [ ] Run focused Python tests and browser-check valid/invalid backups, preview/cancel, restore confirmation and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — synthetic trigger match tester — December 23, 2026

- [x] Add an authenticated trigger-test endpoint that validates a bounded normalized synthetic event and resolves the selected saved action/trigger.
- [x] Reuse the production trigger matcher for exact filter behavior, including chat, follow, subscription, raid, reward and lifecycle trigger types.
- [x] Keep the operation preview-only: no delivery ID, deduplication mutation, queue submission, execution, or provider side effect.
- [x] Add a per-trigger editor control that lets the operator supply synthetic event data and displays match/no-match feedback.
- [x] Explicitly explain that the test never queues or executes the action.
- [x] Add regression coverage for matcher behavior and ensure the API route cannot invoke execution.
- [ ] Run focused router/webapp tests and browser-check event fixtures, invalid JSON, matching/non-matching results and disabled-trigger behavior. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — searchable categorized trigger catalogue — December 23, 2026

- [x] Add a machine-readable trigger catalogue with stable type IDs, display names, categories, descriptions and typed field metadata.
- [x] Mark runtime support explicitly, including the offline lifecycle safety gate and configuration-only timer/manual entries.
- [x] Expose the catalogue through the authenticated dashboard API and package it in the application image.
- [x] Add trigger search and category filtering to the Actions editor.
- [x] Preserve the selected trigger type while filtering; show status/description and prevent adding configuration-only trigger types as if they were executable.
- [x] Add focused catalogue metadata, detached-schema and API/UI regression tests.
- [ ] Run focused Python tests and browser-check filtering, category changes, status labels and existing saved trigger editing. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Full parity remains open: timer scheduling, manual trigger dispatch, full provider event catalogue and comprehensive Streamer.bot trigger behavior.

### Native Actions — guarded manual trigger invocation — December 23, 2026

- [x] Add an authenticated manual-trigger invocation endpoint accepting only a saved action ID and trigger ID.
- [x] Resolve both IDs from the persisted action snapshot; require the trigger to be enabled and exactly type `manual`, and require the action to be enabled.
- [x] Invoke through the runtime-owned native action service and its existing live-session, global execution, Offline-mode and emergency-stop interlocks.
- [x] Pass explicit `event_type=manual` and `matched_trigger_types=[manual]` provenance; do not synthesize provider identity, actor IDs, delivery IDs or chat-command provenance.
- [x] Add an editor control only for manual triggers; block invocation while the editor has unsaved drafts and require operator confirmation.
- [x] Promote the manual trigger catalogue entry from configuration-only to supported now that the guarded invocation path exists; timer.interval remains configuration-only.
- [x] Return the queued job ID and audit only a hashed action identifier.
- [x] Add regression coverage for endpoint validation, saved-trigger checks, provenance and UI gating.
- [ ] Run focused Python tests and browser-check enabled/disabled manual triggers, unsaved drafts, queue status and runtime safety denial. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Native timer scheduling remains unimplemented; manual trigger invocation does not make timer.interval executable.

### Native Actions — bounded timer trigger scheduler — December 23, 2026

- [x] Add strict server-side interval validation: integer seconds from 5 through 86,400; booleans and coercible strings are rejected.
- [x] Add one bounded daemon scheduler thread owned by the native action service; no per-trigger threads or external scheduler dependency.
- [x] Start the timer loop with the runtime and stop/join it during runtime shutdown and restart.
- [x] Scan only saved, enabled actions and enabled timer triggers; remove stale trigger deadlines when definitions are deleted or disabled.
- [x] Delay the first invocation by one complete interval, submit at most one job per due interval, and skip missed ticks rather than replaying a burst.
- [x] Recheck runtime safety before queue submission and preserve the existing worker-time safety recheck and action queue limits.
- [x] Supply explicit timer provenance without fabricated provider, actor or delivery identifiers.
- [x] Promote the timer catalogue entry to supported and package the scheduler in the application image.
- [x] Add focused tests for interval bounds, first-tick delay, no catch-up bursts, disabled definitions, safety denial and scheduler shutdown.
- [ ] Execute focused Python tests and browser-check timer configuration, saved edits, runtime start/stop and queue/history visibility. Tests are committed but have not been executed in this remote session. No GitHub Actions.
- [ ] Add operator-visible timer health/next-fire diagnostics and evaluate per-trigger jitter and overlap policy before release.

### Native Actions — timer health and next-fire visibility — December 23, 2026

- [x] Expose scheduler lifecycle, tracked timer count, polling cadence and bounded error category in the existing authenticated runtime health response.
- [x] Report up to 200 timer next-fire estimates using monotonic time; explicitly indicate when the list is truncated.
- [x] Display timer scheduler state, tracked triggers and next-fire estimates in Actions → Queues → Runtime health.
- [x] Synchronize timer deadline mutation and health snapshots so diagnostics cannot iterate a concurrently-mutated deadline map.
- [x] Add focused scheduler and dashboard contract regression tests.
- [ ] Execute focused Python tests and browser-check live countdown refresh, stopped runtime, large timer inventories and queue submission. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Evaluate per-trigger jitter and overlap policy before release; current policy skips missed ticks and delegates overlap/concurrency to the configured native action queue.

### Native Actions — timer overlap prevention — December 23, 2026

- [x] Add a synchronized queue query for whether an action already has a pending or running job, across all queues.
- [x] Before a timer tick is submitted, skip it when that action is already pending/running, including actions configured for concurrent execution; timer triggers do not accumulate backlog.
- [x] Advance the next deadline after an overlap skip, so missed ticks are not replayed later.
- [x] Keep queue submission and worker-time safety checks intact; a failed active-job lookup fails closed and retries after a short bounded delay.
- [x] Count skipped overlaps and expose the count in runtime health and the Actions dashboard.
- [x] Add regression coverage for active/inactive action checks, overlap skip, deadline advancement and dashboard diagnostics.
- [ ] Execute focused queue, timer scheduler and webapp tests; browser-check long-running actions, multiple timers on one action and queue transitions. Tests are committed but not executed in this remote session. No GitHub Actions.
- [ ] Review jitter and cross-process scheduling semantics before release; current scheduler is intentionally single-process and uses monotonic deadlines.

### Native Actions — bounded timer jitter — December 23, 2026

- [x] Add positive-only randomized jitter to initial and subsequent timer deadlines to spread synchronized workloads without firing earlier than the configured interval.
- [x] Bound jitter to the smaller of 10% of the configured interval or 30 seconds.
- [x] Apply jitter after normal ticks and overlap skips; retain no-catch-up semantics and bounded retry behavior on safety or queue errors.
- [x] Expose the selected per-trigger jitter in bounded next-fire diagnostics and the Actions runtime health panel.
- [x] Add deterministic regression coverage for jitter bounds and deadline calculation.
- [ ] Execute focused timer/queue/webapp Python tests and browser-check multiple timers with synchronized intervals. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Review cross-process coordination and persistence semantics before multi-instance deployment; jitter reduces synchronized bursts but is not a distributed lock.

### Native Actions — timer restart and missed-tick policy — December 23, 2026

- [x] Define restart semantics explicitly: timer deadlines are process-local monotonic values and are never persisted to disk.
- [x] On every scheduler start/restart, clear all previous deadlines; each enabled timer waits a fresh full configured interval plus bounded positive jitter before its first invocation.
- [x] Do not replay ticks missed during downtime, shutdown, safety denial, queue pressure or process suspension; normal scheduling resumes from a new future deadline.
- [x] Preserve overlap protection and the worker-time safety recheck; a timer action is never run merely because the application restarted.
- [x] Expose restart policy, missed-tick policy and deadline-persistence status in authenticated runtime health and the dashboard.
- [x] Add regression coverage proving stale deadlines are discarded and the first post-restart tick is not immediate.
- [ ] Execute focused timer, queue and webapp tests; browser-check stop/start, process restart, long downtime and queue recovery. Tests are committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Revisit durable scheduling only if a future requirement explicitly needs wall-clock schedules; any such design must use persisted UTC timestamps, schema/versioning and an explicit missed-run policy rather than persisting monotonic deadlines.

### Native Actions — timer and queue lifecycle race hardening — December 23, 2026

- [x] Separate timer iteration serialization from the scheduler state lock; definition snapshots, safety callbacks, active-job checks and queue submission no longer run while holding the state lock.
- [x] Make timer shutdown signal immediately without waiting to acquire a lock held by user/runtime callbacks; the worker exits at the next safe boundary.
- [x] Pass a stop-aware, generation-bound safety callback to queued timer work so a job from an earlier scheduler generation cannot become authorized after a later restart.
- [x] Reject a timer restart while its previous worker is still stopping; clear both deadline and jitter state on a valid new start.
- [x] Serialize NativeActionService start/shutdown transitions with a dedicated lifecycle lock while keeping timer join outside the queue lock, preventing start-after-shutdown races and lock inversion.
- [x] Add regression coverage for callback lock isolation, stale queued timer authorization after restart, and concurrent service start/shutdown ordering.
- [ ] Execute focused timer scheduler, queue and action service tests; run threaded stress tests and browser/runtime stop-start checks. Tests are committed but not executed in this remote session. No GitHub Actions.
- [ ] Validate non-cooperative callbacks and worker shutdown timeouts in a local runtime; a timed-out timer worker remains fenced from side effects by its generation-bound safety callback.

### Native Actions — queue shutdown and non-cooperative worker diagnostics — December 23, 2026

- [x] Add a synchronized queue lifecycle snapshot for stop/drain state, live worker count, pending/running counts and incomplete shutdown.
- [x] Record whether a bounded shutdown wait timed out, without falsely marking a still-running non-cooperative worker as stopped.
- [x] Preserve running job status as running until its worker actually exits; pending jobs are cancelled immediately when cancel-pending shutdown is requested.
- [x] Make repeated service shutdown calls retry worker joins after an earlier timeout instead of returning early.
- [x] Report service lifecycle as stopping until all worker threads exit; expose incomplete/timeout/drain diagnostics to runtime health.
- [x] Display shutdown state and previous timeout in the Actions runtime health panel.
- [x] Add regression coverage for non-cooperative workers, pending cancellation, bounded timeout, eventual worker exit and repeated shutdown joins.
- [ ] Execute focused queue/service/webapp tests and local threaded stress tests; verify process shutdown behavior under a genuinely non-cooperative executor. Tests are committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — fair queue and per-action scheduling — December 23, 2026

- [x] Add round-robin queue selection so dictionary insertion order cannot let a continuously busy queue monopolize global workers.
- [x] Add per-queue action rotation: when multiple actions have eligible pending jobs, prefer an action other than the one most recently dispatched from that queue.
- [x] Preserve FIFO order within each action while allowing other eligible actions to make progress.
- [x] Keep serial-action exclusion intact; pending work for an already-running serial action does not block eligible work from other actions.
- [x] Add regression coverage for repeated submissions from one concurrent action and a busy default queue competing with a later-created queue.
- [ ] Execute focused queue/service tests and sustained-load stress tests locally. Fairness applies to dispatch of eligible pending work; already-running, non-cooperative actions cannot be preempted and may still occupy all worker capacity. No GitHub Actions.

### Native Actions — failure, cancellation and noisy-action isolation — December 23, 2026

- [x] Bound each action to at most one quarter of its queue capacity (minimum one slot), counting pending and running jobs together; reject or bounded-wait when that action's share is full.
- [x] Bound concurrently running jobs for a single action to at most half of its queue worker allocation (rounded up, minimum two when the queue has at least two workers, capped at the queue worker count); a single-worker queue remains serial by capacity.
- [x] Preserve existing serial-action exclusion and per-action FIFO/fair rotation while enforcing the concurrent-action worker share.
- [x] Confirm worker cleanup always releases queue running slots and serial-action locks after success, execution failure, timeout status, exception or cooperative cancellation.
- [x] Confirm pending cancellation removes the job and wakes capacity waiters; running cancellation remains cooperative and releases capacity only when the runner exits.
- [x] Add regression coverage for failed/timed-out/cancelled jobs followed by healthy work, running cancellation handoff, queue-share rejection and worker-share fairness.
- [ ] Execute focused queue/service tests and stress tests locally, including blocking submitters and repeated failure bursts. A non-cooperative runner cannot be forcibly preempted; it continues to occupy its worker until it returns, but its action's admission share remains bounded. No GitHub Actions.

### Native Actions — configurable per-action queue shares — December 23, 2026

- [x] Make per-action pending-plus-running queue admission share configurable per named queue (integer percentage, 1–100; default 25%).
- [x] Make per-action concurrent worker share configurable per named queue (integer percentage, 1–100; default 50%; at least two workers when a queue has two or more workers, capped by queue worker count).
- [x] Validate configuration strictly, reject booleans and out-of-range values, and prevent reconfiguration while that queue has pending or running work.
- [x] Expose active share policy in queue snapshots for operator diagnostics.
- [x] Add regression coverage for configured admission limits, invalid percentages and active-queue reconfiguration.
- [ ] Add authenticated dashboard controls and persisted per-queue policy settings; current configuration is supplied through the trusted scheduler configure interface and resets to defaults when recreated.
- [ ] Execute focused queue/service tests and stress tests locally. No GitHub Actions.


### Native Actions — dashboard queue policy controls — December 23, 2026

- [x] Add an authenticated, origin-checked API to configure per-action slot and worker shares for an existing named queue.
- [x] Preserve each queue's capacity and worker count while changing only its share percentages.
- [x] Reject malformed payloads, booleans, invalid percentages, unknown queues and changes while jobs are active.
- [x] Add per-queue dashboard controls with current policy visibility and immediate refresh after a successful update.
- [ ] Persist queue policies across runtime recreation and application restarts; current controls update the live scheduler only.
- [ ] Execute focused API, queue and browser tests, then verify policy behavior under concurrent load. Tests are committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — persistent queue scheduling policies — December 23, 2026

- [x] Add a versioned, bounded queue-policy document with strict queue IDs, capacity/worker bounds and percentage validation.
- [x] Persist policy updates atomically with restrictive file permissions.
- [x] Reject symbolic links, permissive file modes, malformed schemas and invalid numeric values on load.
- [x] Restore saved queue capacity, worker count and per-action shares before the runtime is returned.
- [x] Package the policy store in the application image.
- [x] Add storage round-trip, validation and unsafe-file regression tests.
- [ ] Execute focused storage, queue and web API tests and verify restart recovery in a running deployment.
- [ ] Add operator-visible recovery diagnostics for rejected policy files. No GitHub Actions.


### Native Actions — queue policy recovery diagnostics — December 23, 2026

- [x] Distinguish missing policy file, successfully restored policies and recovery errors.
- [x] Classify permission, invalid JSON, unsafe/invalid document and storage failures without exposing paths or raw OS details.
- [x] Expose authenticated read-only recovery status endpoint.
- [x] Display recovery status and safe category in Actions → Queues.
- [x] Add regression coverage for endpoint and dashboard diagnostics.
- [ ] Execute focused web/API and policy-store tests; validate corrupt-file and permission failures in a running deployment. No GitHub Actions.


### Native Actions — confirmed queue policy recovery reset — December 23, 2026

- [x] Add an atomic store operation that replaces an invalid saved policy document with an empty schema-validated default document and restrictive file permissions.
- [x] Expose a dedicated authenticated, origin-checked reset mutation; require an exact confirmation payload and permit it only while recovery status is an error.
- [x] Keep the reset narrowly scoped to the queue-policy document; do not alter action definitions, queue history or other runtime data.
- [x] Show an explicit destructive-change confirmation in Actions → Queues and explain that runtime restart is required before defaults are guaranteed active.
- [x] Record a coarse audit event and expose a persistent reset-pending-restart state.
- [x] Add regression coverage for atomic store reset, required confirmation, recovery-state gate and dashboard control.
- [ ] Execute focused store/webapp tests and validate reset against malformed, symlink and permission-restricted files in a running deployment. No GitHub Actions.


### Native Actions — queue policy persistence/live scheduler consistency — December 23, 2026

- [x] If durable policy persistence fails after a live scheduler update, attempt to restore the previous capacity, worker count and per-action shares before returning failure.
- [x] If live rollback also fails (for example, because concurrent work made reconfiguration unsafe), expose a recovery error category and explicit operator-attention response instead of silently reporting a normal save failure.
- [x] Ensure atomic policy writes have no fallible permission adjustment after the atomic replace; restrictive permissions are applied to the temporary file before publication.
- [x] Add regression coverage for failed atomic replace preserving the previous document and for API rollback/recovery handling.
- [ ] Execute focused queue-policy store and webapp tests; exercise concurrent queue activity during persistence failure and verify recovery status in a running deployment. No GitHub Actions.


### Native Actions — live queue-policy reconciliation — December 23, 2026

- [x] Add an atomic scheduler batch-configuration operation that validates every saved queue policy and checks all affected queues are idle before changing any queue.
- [x] Preserve each queue's paused state during reconciliation and prevent worker dispatch from racing the batch update by holding the scheduler condition lock.
- [x] Add an authenticated, origin-checked reconciliation endpoint restricted to the `live_persistence_mismatch` recovery state and an exact operator confirmation.
- [x] Reapply the validated saved policy document to the running scheduler without restarting the runtime; keep the saved document unchanged and restore healthy/not-configured diagnostics on success.
- [x] Retain the exact pre-failure live policy in bounded in-memory recovery state when rollback is blocked by active work; reconciliation merges this target with saved policies so even a previously unpersisted default policy can be restored. Block further policy edits until reconciliation completes.
- [x] Add an Actions → Queues control visible only for the live/saved mismatch state, with explicit idle-queue and no-data-loss confirmation.
- [x] Add regression coverage for batch validation, all-or-nothing behavior when any affected queue is busy, API gating and dashboard visibility.
- [ ] Execute focused scheduler, queue-policy and webapp tests; verify reconciliation under concurrent submissions and in a running deployment. No GitHub Actions.


### Native Actions — automatic saved/live queue-policy drift detection — December 23, 2026

- [x] Compare validated durable queue policies against the live scheduler without mutating either source.
- [x] Detect saved policies whose queue is missing live, live non-default policies absent from durable storage, and field-level saved/live mismatches.
- [x] Treat unsaved scheduler defaults as expected defaults rather than false-positive drift.
- [x] Expose bounded drift details, changed field names, status and check timestamp through the authenticated queue-policy health endpoint.
- [x] Display drift state and per-queue diagnostics in Actions → Queues; distinguish clear, detected, unavailable and not-yet-checked states.
- [x] Add regression coverage for clean defaults, changed fields, missing queues, unsaved live policies, bounded inventories and read-only health reporting.
- [ ] Execute focused webapp tests and verify out-of-band policy edits, runtime-only policy changes, file permission errors and recovery reconciliation against a running deployment. No GitHub Actions.


### Native Actions — operator-directed queue-policy drift repair — December 23, 2026

- [x] Add an explicit **Apply saved policies to runtime** operation; saved policy values become authoritative and only drifted queues are reconfigured.
- [x] Require affected queues to be idle; scheduler batch validation remains atomic and preserves queue pause state.
- [x] Add an explicit **Save live policies as authoritative** operation; atomically replace the complete durable policy set without changing the running scheduler.
- [x] Require exact confirmation payloads, authenticated/origin-checked write routes, existing-runtime checks, drift revalidation and recovery-state guards.
- [x] Serialize queue-policy configure, reset, reconcile and repair operations to prevent conflicting dashboard writes.
- [x] Add atomic QueuePolicyStore.replace_all() with validated schema, restrictive file permissions and failure cleanup.
- [x] Add separate dashboard controls with clear descriptions of which side changes; keep recovery-only reconciliation separate.
- [x] Add storage, API-source and dashboard regression coverage for both repair directions and atomic replacement.
- [ ] Execute focused queue-policy storage, scheduler and webapp tests; exercise simultaneous configuration/repair requests and verify restart restoration on a running deployment. No GitHub Actions.


### Native Actions — queue-policy repair previews and preview-bound confirmation — December 23, 2026

- [x] Add an authenticated read-only preview endpoint for both saved-to-runtime and live-to-saved repair directions.
- [x] Show exact queue-by-queue before/after values, operations (create/update/reset/remove), affected fields and current pending/running/paused context before confirmation.
- [x] Identify queues that are currently busy when applying saved policies; retain the scheduler's atomic idle check as the final authority at mutation time.
- [x] Bind each repair confirmation to a SHA-256 digest of the exact saved/live queue membership and policy values previewed; reject stale previews and require a fresh preview.
- [x] Keep preview digests independent of volatile pending/running counts so ordinary job completion does not invalidate an otherwise identical policy preview.
- [x] Update both dashboard repair flows to fetch and display the preview before presenting the final confirmation dialog.
- [x] Add regression coverage for exact field previews, new/reset/remove operations, busy queues, digest changes, volatile queue activity, stale-preview guards and dashboard wiring.
- [ ] Execute focused webapp tests and browser validation; verify stale-preview rejection under concurrent policy edits and busy-queue changes in a running deployment. No GitHub Actions.


### Native Actions — end-to-end queue-policy repair workflow regression coverage — December 23, 2026

- [x] Exercise the authenticated WSGI preview and repair routes against a real `ActionQueueScheduler` and a temporary on-disk `QueuePolicyStore`.
- [x] Verify saved-to-runtime preview and repair updates live scheduler values while leaving the durable saved document unchanged.
- [x] Verify a saved-policy edit after preview causes preview-bound confirmation to return HTTP 409 without changing the live scheduler.
- [x] Verify a live scheduler policy edit after the adoption preview causes HTTP 409 without changing the durable saved policy document.
- [x] Hold a real scheduler job running, verify the preview reports the busy queue, and verify repair is rejected atomically without changing its policy.
- [x] Verify live-to-saved preview and repair persist the scheduler's actual policy while leaving the live scheduler unchanged.
- [ ] Execute the focused integration tests in a local project environment and validate browser confirmation flows against a running deployment. No GitHub Actions.


### Native Actions — confirmed failure recovery retry — December 23, 2026

- [x] Add an explicit scheduler operation to retry retained failed or timed-out jobs using their original trusted runner and queue policy.
- [x] Require explicit operator confirmation; retries are never automatic because a failed invocation may already have produced an external side effect.
- [x] Give each retry a new job ID and preserve the original terminal record for audit/diagnostics.
- [x] Reuse normal queue admission, capacity, worker-share and scheduler-stopping checks when submitting a retry.
- [x] Reject retries for pending, running, successful, cancelled, unsupported and not-enabled jobs.
- [x] Add regression coverage for confirmation, retry outcome, original-record preservation and ineligible states.
- [ ] Expose a guarded retry control in the Pending/History operator UI with a duplicate-side-effect warning and authenticated API.
- [ ] Add durable invocation journaling and startup reconciliation that marks interrupted work as unknown/interrupted without replaying it automatically.
- [ ] Execute focused queue tests and controlled failure/retry tests locally. No GitHub Actions.

**Safety note:** this is operator-directed retry, not exactly-once delivery. A timeout or failure can occur after an external side effect; operators must verify destination state before retrying. Process-crash recovery must remain non-replaying until idempotency is established.


### Native Actions — durable non-replaying invocation journal — December 23, 2026

- [x] Add a versioned, bounded durable journal for invocation identity and lifecycle state (pending, running and terminal).
- [x] Persist updates atomically with fsync, restrictive 0600 permissions, bounded document size and record retention.
- [x] Store only job/action/queue identifiers, lifecycle status and timestamps; never persist invocation arguments, variables, sub-action configuration or secrets.
- [x] Enforce valid state transitions and immutable terminal records.
- [x] On journal initialization, classify prior pending/running invocations as **interrupted**; do not replay or enqueue them.
- [x] Reject symlink, non-regular, oversized and permissively-modeled journal files.
- [x] Add regression coverage for lifecycle transitions, restart reconciliation, no-replay behavior, privacy and unsafe-file rejection.
- [x] Package the journal module in the application image.
- [ ] Integrate journal writes into scheduler admission, worker start and terminal completion; fail closed before executing if the durable running transition cannot be committed.
- [ ] Expose interrupted invocation diagnostics and operator acknowledgement/reconciliation in the dashboard/API; do not offer automatic replay.
- [ ] Execute journal tests and crash/restart integration tests locally. No GitHub Actions.

**Recovery semantics:** an interrupted invocation has an unknown external outcome. It is never automatically retried; an operator must inspect destination state before deciding whether a new invocation is safe.


### Native Actions — scheduler-integrated durable invocation journal — December 23, 2026

- [x] Instantiate the durable invocation journal in the application data directory and inject it into the native action scheduler.
- [x] Persist a pending record before a submitted job becomes visible to scheduler workers; admission fails closed if this write fails.
- [x] Persist the running transition before invoking the trusted runner; a failed durable start write prevents runner execution and external side effects.
- [x] Persist terminal outcomes after execution and persist pending-job cancellation.
- [x] Expose journal-enabled and journal-degraded flags in scheduler lifecycle diagnostics.
- [x] Add scheduler integration tests for pending/running/terminal persistence and fail-closed behavior when the running transition cannot be written.
- [x] Add authenticated dashboard/API diagnostics for interrupted records and an operator acknowledgement workflow; acknowledgement is review-only and never permits automatic replay (details below).
- [x] Harden journal commit durability: require POSIX parent-directory fsync after atomic replace; uncertain post-replace failures remain fail-closed and are reconciled as interrupted when the durable state is still pending/running.
- [x] Coordinate journal retention with active invocation safety: evict terminal records first, never prune pending/running records, and reject new admissions when the bounded journal is full of active records.
- [x] Persist pending-job cancellation during scheduler shutdown as well as explicit cancellation; surface journal degradation if terminal persistence fails.
- [ ] Add further process-kill fault-injection coverage for crashes around atomic replace and directory fsync; execute journal/scheduler tests locally.
- [ ] Execute scheduler/journal integration tests and process-kill/restart tests locally. No GitHub Actions.

**Operational caveat:** the scheduler refuses to start an action if the durable running transition cannot be written. If terminal persistence fails after an action has run, the in-memory result remains available and journal health is marked degraded; on restart the durable record remains pending/running and is conservatively classified as interrupted.


### Native Actions — operator-facing interrupted invocation recovery — December 23, 2026

- [x] Add an authenticated, read-only invocation journal endpoint with bounded records, interrupted/unacknowledged counts, recovery metadata and explicit no-replay status.
- [x] Add a separate authenticated acknowledgement endpoint requiring the exact operator confirmation and one or more retained interrupted job IDs.
- [x] Keep invocation status immutable as interrupted; acknowledgement adds only a timestamp and never changes execution state or queues work.
- [x] Reject acknowledgement of pending, running, completed, failed, missing or duplicate invocation IDs.
- [x] Add an Actions → Queues recovery panel showing action/queue/job identity, timestamps, unknown-outcome warning and review-only acknowledgement controls.
- [x] Require explicit per-record operator selection and a second confirmation before recording acknowledgement.
- [x] Keep the control plane available if the journal file is missing unsafe/corrupt; expose journal diagnostics as unavailable and fail closed on all new action admissions rather than silently resetting the journal.
- [x] Surface journal-enabled/degraded state in scheduler health and keep the degraded flag sticky after admission or pre-execution persistence failures; expose all retained interrupted records within the journal's bounded retention.
- [x] Add journal, scheduler, authenticated WSGI API and dashboard source regression coverage for acknowledgement and no-replay behavior.
- [x] Harden crash consistency for terminal-write failures and retention/pruning coordination between in-memory jobs and durable records (see crash-failure coverage below).
- [ ] Execute journal, scheduler and WSGI integration tests plus process-kill/restart tests locally. No GitHub Actions.

**Operator rule:** acknowledgement means the operator has inspected the uncertain external outcome. It is not proof that the action succeeded or failed, and it does not authorize an automatic retry.


### Native Actions — journal crash-failure injection coverage — December 23, 2026

- [x] Inject atomic replacement failure and verify the previous durable pending record remains intact and is classified as interrupted on restart.
- [x] Inject file-data fsync failure before replacement and verify no running transition is committed and restart does not replay the invocation.
- [x] Inject parent-directory fsync failure after replacement and verify the possibly committed running transition is conservatively classified as interrupted on restart.
- [x] Assert all injected crash paths explicitly report no replay.
- [ ] Execute these fault-injection tests and the complete scheduler/journal/WSGI suites locally; verify process-kill/restart behavior on the supported deployment filesystem. No GitHub Actions.

Crash semantics: a persistence exception can mean either the old or new directory entry is durable. Recovery deliberately treats either retained pending or running state as interrupted, so no uncertain invocation is replayed.


### Native Actions — cancellation during durable start — December 23, 2026

- [x] Recheck the cancellation event after the durable pending-to-running journal transition and immediately before entering the trusted action runner.
- [x] If cancellation arrives while the running transition is being persisted, record the invocation as cancelled and skip the runner entirely.
- [x] Add a deterministic scheduler regression test that blocks the journal's running write, cancels the selected job, releases the write, and verifies no runner side effect occurs.
- [ ] Execute scheduler/journal tests locally, including this cancellation race test. No GitHub Actions.

Safety invariant: a cancellation accepted before the runner begins prevents the runner from being entered, even if the worker has already selected the job and is waiting for durable start persistence.


### Native Actions — graceful drain preserves active invocations — December 23, 2026


**2026-12-26 Native Twitch incoming-raid timestamp contract — implemented, untested:** the native `channel.raid` EventSub v1 normalizer now requires `metadata.message_timestamp` to be a bounded, control-free, timezone-aware ISO-8601 timestamp before publishing it as the normalized event time. Previously a missing or malformed timestamp could pass through as `None` or arbitrary text, unlike the stricter follow, subscription and stream lifecycle contracts. Added regression cases for missing, malformed, timezone-naive and control-character timestamps. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD valid/invalid raid notification acceptance remains open.

**2026-12-26 P3 Twitch ad-break participant identity hardening — implemented, untested:** `channel.ad_break.begin` now applies the shared bounded safe-text validator to every optional broadcaster/requester login and display-name field, rejecting control characters and unpaired surrogate code points rather than merely checking type, non-emptiness and length. Optional requester identity remains optional; when present it must be safe. Regression cases cover unsafe broadcaster login/display name and requester ID/login/display name. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `26062fddf85630a9ba68da6dbb6f2db12e19c302`; regression commit: `8034b76489aed241bea08c475ec6479df5efa5b9`.

**2026-12-26 P3 Twitch chat payload text hardening — implemented, untested:** `channel.chat.message` normalization now applies the shared bounded safe-text validator to message text (empty text remains allowed), the provider chat-message ID, and every badge `set_id`. This rejects control characters and unpaired surrogate code points on direct normalizer calls as well as parsed WebSocket frames, preventing malformed provider strings from entering action arguments or role derivation. Regression cases cover unsafe message text, message ID and badge identity. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `380be47780eb55e7c67f0e42bc4fc3e40554b875`; regression commit: `8c32f1fe15d934949e4ff0317015a6db0348eb17`.

**2026-12-26 P3 Twitch reward redemption payload text hardening — implemented, untested:** the shared normalizer for new and updated Channel Points redemptions now validates redeemer ID/login/display name, redemption ID, user input, reward ID/title and reward prompt through the common bounded safe-text validator. Required identity/definition fields remain non-empty; user input and reward prompt may be empty; all reject controls and unpaired surrogate code points. Because redemption updates reuse the same normalizer, both notification families receive the fix. Added regression cases for each affected field. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction. Source commit: `59e1e959f3451ce06f75fbfb804a0ab8e111095f`; regression commit: `267b3a7bc053d35c41f5d8744a330642bf630fc4`.

**2026-12-26 P3 OBS WebSocket frame-boundary hardening — implemented, untested:** hardened the existing OBS WebSocket receive boundary: 1 MiB frame cap, strict UTF-8 for binary frames, JSON object/op/data envelope validation, non-finite-number rejection, and limits on JSON nesting, node count, object keys, array items and string lengths. Added deterministic parser regression tests. This is transport groundwork only; all nine OBS trigger pages remain unsupported until persistent authenticated event subscriptions, normalized events, trigger schemas/editor and router wiring are implemented. No tests, compilation, build, browser or live OBS checks were run. Source commits: `fe7526d3f34f204c5449821bb3cd0cc2e0011124`, `b91714198e2937011e8a618fc5e67abe760c7340`; regression commit: `22b69eb3e63f4f95ce6b34450d0d18ff33f279da`.


**2026-12-26 P3 OBS persistent WebSocket lifecycle foundation — implemented, untested:** added `obs_event_client.py`, an owned OBS WebSocket v5 event client requiring an explicit stable configured connection ID. It performs Hello/Identify with OBS challenge-response authentication, subscribes to the Scenes, Outputs and Vendors event intents, validates every received frame through the bounded shared OBS JSON-envelope parser, and emits versioned event envelopes tagged with connection ID and monotonically increasing connection generation. It owns a reconnecting worker with capped exponential backoff, bounded connect/read/shutdown timeouts, explicit connecting/connected/reconnecting/stopped health callbacks and socket-close shutdown. Events are rejected when their socket or generation is no longer current. This is lifecycle/transport groundwork only: no runtime manager owns instances yet, no normalized OBS trigger event types/router/editor wiring exists, and the generic OBS Event trigger's arbitrary event-category coverage is not yet complete. No tests, compilation, build, browser or live OBS checks were run per functionality-first direction. Implementation commit: `1ed14f4c6a4872ad76cca5aa833a1cd91b29466e`. Next mandatory work: add runtime ownership/configuration reconciliation for per-connection clients and then normalize the subscribed connection, stream, recording, scene and vendor event families before exposing trigger types.


**2026-12-26 P3 OBS runtime-owned connection reconciliation — implemented, untested:** added `OBSConnectionManager` alongside the persistent client. It reconciles the configured OBS endpoint into one runtime-owned client with a stable logical connection ID (`default` unless an explicit ID is supplied), detects endpoint/credential/identity changes without retaining a second plaintext password fingerprint, replaces the prior client safely, and exposes a bounded health snapshot. `HeadlessChatbotRuntime` now owns the manager, starts/reconciles the optional OBS event transport in both compatibility and native-Twitch runtime modes, retains incoming raw event envelopes in a bounded 256-item buffer pending normalization/router work, reports connection health transitions, and closes the OBS client during normal shutdown and both provider-startup rollback paths. OBS remains optional and its connection failure does not block the primary runtime. No tests, compilation, build, browser or live OBS checks were run. Implementation commits: manager `eb6c605a654136b1f83a50ea32210b9ec2f508ab`, identity/fingerprint hardening `5dd9a251be4d2750ca4d5ce1896323bf9712525d`, runtime lifecycle wiring `bb7761244a53f538edfbfe96c33c03dc8defb662`, startup rollback cleanup `24253027c6fee9118d9f89f216aac60d9dcd3c07`. Remaining next work: normalize OBS event families and drain the bounded raw-event buffer through the shared normalized-event/action admission pipeline; then add trigger schemas, editor filters and generic event flattening. All nine OBS source trigger types remain unsupported.


**2026-12-26 OBS runtime lifecycle wiring follow-up — implemented, untested:** completed the actual `HeadlessChatbotRuntime` integration: it now instantiates and owns `OBSConnectionManager`, reconciles/starts the optional OBS event transport on both compatibility and native-Twitch starts, accepts only bounded raw event envelopes into a 256-entry in-memory buffer pending normalization, records transport health transitions, and stops/clears the OBS transport and buffer during normal shutdown. Both provider startup rollback paths also stop the OBS manager. The earlier manager implementation note described the manager itself; this follow-up records the runtime ownership wiring that makes it active. Commits: runtime ownership/startup `857a9e985b925230f740a569be9c557026b33714`, shutdown `ae981e774fcbef891b0133d336390cdaefe95c5f`, import correction `41d911f1b5146bd1bc26646ffbdf4818f8434ac9`. No tests, compilation, build, browser or live OBS checks were run. Next: normalize buffered OBS event families and dispatch through the shared normalized-event/action admission pipeline; then implement trigger schemas/editor and generic event flattening. All nine OBS trigger families remain unsupported.


**2026-12-26 P3 OBS event normalization and native-action trigger integration — implemented, untested:** added `obs_event_normalizer.py` to convert validated v5 transport envelopes into versioned shared `NormalizedEvent` records. It emits distinct lifecycle types for OBS connection/disconnection, streaming started/stopped, recording started/stopped, scene changed, generic OBS event and vendor event. Generic payloads are flattened into deterministic dotted keys with collision, depth, field-count and text bounds; vendor payloads remain separate. Scene UUID and previous-scene values are included only when OBS supplies them. Each normalized type receives its own delivery ID so the specific trigger and generic OBS Event trigger do not suppress each other in deduplication. `HeadlessChatbotRuntime` now normalizes events at the transport callback and submits them to `NativeActionService.dispatch_event` with the existing runtime safety check; connection transitions use the same path. `action_trigger_router.py` now matches all nine OBS trigger families and supports connection-ID, scene-name, event-name, vendor-name and vendor-event filters; it exposes OBS connection/event/scene/vendor variables and flattened generic event data to action contexts. `trigger_catalogue.py` now advertises all nine trigger definitions for the editor. Scope note: the generic OBS Event trigger currently receives the subscribed Scenes, Outputs and Vendors categories only; arbitrary OBS categories are not yet subscribed. All event paths remain untested and no tests, compilation, build, browser or live OBS checks were run by design. Implementation commits: normalizer `6b75fa5d34fd39795d0d4c6d567aafbe4e78a677`, router `0733006ec28639b02bd0844955c690ee466b4045`, catalogue `01fbd540ace3f8e6a5d3e29ab873a9fb96963be7`, runtime dispatch `4cf3f8c3fe4306ad38bfc33e53a91d23eee5c95e`, event identity/scene optionality `0773a2dceb1b063d27cd63e6e3ef83027f9f6c4c` and `163f3c17bc6d7def715f79196c26079b3894292c`, action variables `02e42ad314a46f8c1d7fd6ab470a3d30b3db1f96` and `df56c6a663f9077a99d092b50a0c1331db32bcf5`, manager deadlock/ownership hardening `73a37bf6ecdbf74d8527ac00cab8a38748aa7d39` and `22dc3eb18ad93914246480ba214432b5e0283806`, raw staging-buffer removal `7f67dfeddb4d768c566c9c68b3e961639390668b`. Next: implement generic OBS event property filters and expand event category subscriptions only where trigger contracts require them; then reconcile the remaining Core/OBS trigger matrix and add regression fixtures when testing is authorized.


**2026-12-26 P0 container import-surface audit — second blocker fixed, untested:** static comparison of the production entrypoint imports (`webapp.py` and `headless_runtime.py`) against the explicit backend image `COPY` list found two additional root-level modules required during web application startup but absent from the image: `sub_counter.py` (directly imported by `webapp.py`) and `action_recovery_audit.py` (also directly imported by `webapp.py`). Added both to the Dockerfile module copy instruction. Their imports are standard-library-only, so no additional project-module copy dependency was identified from their import declarations. This is a source-level correction only; no Docker build, import execution, compilation or tests were run. Commit: `78a49411daad2cb0daba40e46b5cf0e0a668d444`. P0 remains open: continue static deployment/import closure review, then defer documented baseline execution until testing is authorized.

**2026-12-26 P0 transitive image import blocker — fixed, untested:** continued the static Docker import-closure audit beyond the two application entrypoints. `webapp.py` imports `action_service.py`, whose module-level imports also require `action_file_tail_scheduler.py`, `action_local_signals.py`, `action_quotes.py` and `action_points.py`. These four root-level modules existed in the repository but were omitted from the explicit backend image copy list, so importing the application could still fail during startup despite the earlier entrypoint fixes. Added all four dependencies to the Dockerfile. Commit: `76719f7a91e068ebf430b19fa300d44ddfce5683`. Their own imports are being checked as part of the same static closure review. No build, import execution, compilation or tests were run. P0 remains open pending closure review and later authorized runtime verification.
**2026-12-26 P3 Core trigger audit reconciliation — implemented in source inventory:** corrected stale dispositions in `reference-material/CORE_TRIGGER_CONTRACT_GAPS.md`. The previous audit incorrectly described file-tail, quote and user-membership capabilities as wholly absent. Current source has a sandboxed `file.tail` trigger, native quote-added/shown events, and provider-qualified membership-group CRUD. These are partial/implemented adjacent capabilities, not blanket parity for all reference pages: generic file/folder watcher events and membership-group lifecycle triggers remain outstanding. No runtime behavior changed and no tests/builds were run. Next Core trigger priority is the missing host-dependent event families (filesystem/process/input/MIDI/voice) and the explicitly scoped WebSocket/cron contracts; do not mark unsupported desktop-host features as supported in the container runtime.\n\n
**2026-12-26 P3 Core global-variable audit reconciliation — source inventory corrected:** the previous gap text incorrectly said there was no persistent global/user-global store. `GlobalVariableStore` and native global get/set/clear operations are present in the current implementation. This does not close the four documented Core global-variable trigger pages: no created/updated/deleted event contract or corresponding native trigger routing was identified, so this remains partial rather than supported parity. No runtime source changed; no tests/builds were run. Next implementation should add explicit mutation event semantics (including clear behavior, user scope, old/new values and recursion/deduplication policy) before exposing trigger definitions.\n\n
**2026-12-26 P3 native global-variable change trigger — implemented, untested:** added `global.variable.changed` to the native trigger catalogue, definition validator and event router. Successful native global/user-global writes now capture the prior value and emit a bounded normalized event containing variable name, scope, persistence, created/updated operation, old value and new value. The trigger supports optional name/scope/operation filters. No-op writes do not emit events. Actions invoked by a global-variable-change event may still update variables, but their writes do not recursively emit another global-variable-change event, preventing unbounded trigger fan-out. The event delivery ID is locally generated; no provider identity is inferred. Non-persisted clear operations do not yet emit per-variable deletion events, and this trigger does not claim parity for external changes to the store. No tests, compilation, build, browser or runtime checks were run by owner direction; focused validation and acceptance remain pending.\n\n
**2026-12-26 P3 global-variable deletion events — implemented, untested:** the ephemeral global store now exposes atomic clear-and-return-old-values operations while preserving the existing count-returning clear APIs. Native clear sub-actions emit one `global.variable.changed` event per removed value with `operation=deleted`, the previous value, `new_value=null`, scope and `persisted=false`; user-global events retain the provider/platform/account/actor scope identity. Trigger schema and catalogue now accept the deleted operation. Clear actions invoked by a global-variable-change trigger do not fan out recursive change events. Persistent globals are intentionally not cleared by these ephemeral-clear actions. The event fan-out is bounded by the store's existing global/user value caps, but queue-capacity behavior for large clears remains unverified. No tests, builds or compilation were run.\n\n
**2026-12-26 P3 global-variable trigger argument parity — implemented, untested:** `global.variable.changed` action contexts now expose `globalVariableName`, `globalVariableScope`, `globalVariableOperation`, `globalVariablePersisted`, `globalVariableOldValue` and `globalVariableNewValue`. Old/new values retain their validated JSON types rather than being coerced to strings; absent values are omitted (a deleted value has explicit `globalVariableNewValue=null` in the event payload, but the current argument projection omits null-valued fields). No user identity is copied into action arguments. Persistent deletion and external-store observation remain outstanding. No tests, builds or compilation were run.


**2026-12-26 P3 global-variable clear queue-pressure reporting — implemented, untested:** native ephemeral global/user-global clear actions now check cancellation and runtime safety between deletion-event admissions, count fully admitted events and action jobs, and return an explicit partial-delivery outcome when the bounded action scheduler rejects an event or safety/cancellation interrupts fan-out. This closes the silent-success reporting gap but does not make store clearing and multi-event queue admission atomic: values are removed before fan-out, and an interrupted batch can still leave later deletion events undelivered. A durable retry/outbox or atomic scheduler batch-admission design remains required before large clears can claim lossless trigger delivery. No tests, builds or compilation were run.

**2026-12-26 P3 native global-variable deletion — implemented, untested:** added `GlobalVariableStore.delete()` for atomic single-value deletion across persistent and ephemeral global/user-global scopes. It returns `(found, old_value)`, preserves JSON value types, performs provider-qualified legacy-scope migration under the persistent store lock, increments the persisted revision only when a value exists, and removes empty persisted user scopes. Added validated `global.delete` native sub-action with scope/persistence controls and optional found-result variable. Successful deletion emits `global.variable.changed` with `operation=deleted`, old value and explicit null new value; deletion actions invoked by that trigger do not recursively fan out. Persistent deletion is guarded by the runtime safety policy. A post-delete safety/queue failure is reported honestly because the store mutation cannot be rolled back. Editor presentation and end-to-end acceptance remain outstanding. No tests, builds or compilation were run.
2026-12-26 P3 global.delete editor parity — implemented, untested: added a dedicated action-editor form for the `global.delete` native sub-action and exposed it in the sub-action type picker. The editor configures the variable name, global vs user scope, persistent vs ephemeral storage, and optional found-result variable; it explains that persistent deletion is safety-gated and successful deletion emits `global.variable.changed`. This closes the editor-presentation item recorded in the previous global-delete implementation note. No tests, browser checks, builds or compilation were run, consistent with functionality-first direction. Commits: editor form `40f4ead6009bce6b6530bb5025d9c827db7ac93f`; picker `e4041637270b7821fbf2c24e279cd308c1760831`. Next P3 Core work: reconcile the four reference global-variable trigger pages and their variables/actions without claiming parity for external store mutation; then continue the remaining Core trigger inventory in priority order.


**2026-12-26 P3 global-variable user identity propagation — implemented, untested:** native `global.set` events for user-scoped values now include the validated `user_identity` tuple already used to address the store; `action_trigger_router.py` projects it to the `globalVariableUserIdentity` action argument when present. This brings create/update events into line with user-scoped delete and ephemeral-clear events, without deriving identity from display/login fields. Application-global events omit the field. No tests/builds/compilation were run. Commits: event payload `3a6ab08639f865dcf221d625f0287c51e7050c45`; trigger argument projection `b809e83ca5c2c0087bb75aba6558cc70dfa39b69`. Next: continue Core global-variable reference reconciliation and remaining high-priority Core trigger gaps.


**2026-12-26 P3 global-variable persistence filtering — implemented, untested:** `global.variable.changed` trigger definitions now accept an optional strict boolean `persisted` filter. The router rejects non-boolean filter values and matches only events whose persistence flag is the same boolean; this distinguishes persistent from ephemeral mutations without inferring storage from scope. The native trigger catalogue exposes the filter in the editor. Existing name/scope/operation filters and typed event arguments are unchanged. This does not add external-store observation or transactional clear-event delivery. No tests, builds, compilation or browser checks were run.


**2026-12-26 P3 Core global-variable reference-page reconciliation — implemented with one explicit partial contract, untested:** compared the four supplied reference pages (`Global Variable Created`, `Global Variable Updated`, `Global Variable Deleted`, `User Global Variable Updated`) directly against their frontmatter parameters and documented variables. Added page-specific native trigger types for the three application-global operations and user-global update, all routed from the validated `global.variable.changed` event with strict scope/operation matching. Added persisted/name filters and user-global platform/user-ID filters; exposed them in the trigger catalogue. Action contexts now also expose the historical dotted aliases when authoritative event data exists: `global.name`, `global.persisted`, `global.lastWrite` (normalized event timestamp), `global.value`/`global.newValue`, `global.oldValue`, and user `global.userId`/`global.userType`. The user-global page remains partial: its historical User Login filter and `global.userLogin`/`global.userName` values are not fabricated because the canonical viewer identity contains provider/platform/account/actor IDs, not login/display names. Global created/deleted/updated semantics apply only to native mutations; external store mutations remain unobserved. The consolidated `global.variable.changed` trigger remains available and continues to accept either scope. No tests/builds/compilation/browser checks were run.


**Global trigger configuration hardening:** page-specific application-global trigger definitions now reject conflicting user scope or operation settings at save/validation time and normalize their fixed global scope/operation. This prevents configurations that would be accepted but could never match. Commit: `88de2bd98cd40c202e91c4a8b4399d4c8eb97170`.


**2026-12-26 continuation checkpoint — next Core implementation is sandboxed file/folder watcher parity (not host filesystem access):** re-read the current Core audit and source at `a9a6e63d3073cc762cfb552d609ae1b9b4e695c8`. The existing `file.tail` service is descriptor-relative and rooted beneath `data/action-files`; it is not a general watcher. The four reference watcher pages are Changed, Created, Deleted and Renamed, with named-watcher/Any selection and distinct variable contracts. The next implementation must reuse the action-files sandbox root, reject absolute/traversal/symlink paths, bound recursive depth, entry count, polling work and event queue admission, and dispatch through the normal action queue plus runtime safety gate. It must not expose arbitrary host paths or claim desktop-host watcher parity. Preserve file-tail behavior as a separate trigger. After the watcher service, wire all four types through action-definition validation, router/catalogue/editor, runtime lifecycle and Docker imports, then update the Core contract matrix. Do not begin cron or generic WebSocket triggers ahead of this higher-priority Core gap. Testing/build/compilation remain deferred by owner direction.


**2026-12-26 P3 sandboxed file/folder watcher vertical slice — implemented, untested, partial:** added `action_file_watcher_scheduler.py` with four native trigger types (`file.folder.changed`, `.created`, `.deleted`, `.renamed`), sandbox-relative path/name/glob configuration, descriptor-relative traversal beneath `data/action-files`, no-follow symlink handling, initial baseline suppression, eight-level recursion limit, 2,000-entry scan cap, 100-event tick cap, safety-gated queue submission and retry by retaining prior snapshots when admission fails. Changed events include bounded UTF-8 metadata/indexed lines; renamed events include old path/name. Wired the scheduler into `NativeActionService` start/shutdown, the Docker image, action-definition validation, trigger catalogue and editor. Existing `file.tail` remains separate. Commits: scheduler `b9fee6027a42666812b35af3f669e58ce9850864`, validation `4248a0d95e5663a2ae81943f131da8cf3722147a`, lifecycle `0c4c4189a808376fd12dc7376d4068191ae85579`, Docker `a172efacf642c85dd3abd08a37aed1f466ccaac3`, catalogue `dd346e1be4451e1d45f7aa0c673d30b12568d592`, editor `5f882db744278b93d27edcead2714dad27c5c322`, queue retry `26bba99658eda3f47d46dbbbbe0c561e0235b714`, scan bounds `a4f77999429bc1dc902c2c6a750ddad6ec50f7db`, budget retention `269c15e3f55267bfd81dab3cc4c105c1d88aa3cf`. Remaining: the reference Services-tab watcher registry and `Any` selector are not implemented; no host filesystem access; polling can miss transient changes; no durable outbox; runtime acceptance and tests are deferred. Keep this item partial and continue closing the watcher contract (especially shared watcher configuration/selector semantics and exact line-variable aliases) before advancing to cron or generic WebSocket triggers. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 file/folder watcher selector reconciliation — implemented, untested and partial: the watcher scheduler now routes a source watcher event to triggers using the same sandbox path and glob filter whose selector is either the exact source watcher name or the reserved `Any` selector. `watcherName` in the event arguments identifies the source watcher, including for `Any` subscribers. The editor/catalogue now describe the selector rather than calling it a local label. All observation remains confined to `data/action-files`; the registry is still derived from enabled action trigger definitions, not a Services-tab watcher manager, and duplicate definitions may still cause redundant scans/delivery. Named watcher configuration CRUD, shared Services-tab lifecycle, durable outbox, transient-event guarantees and exact host path aliases remain open. No tests, builds, compilation or browser checks were run. Next: implement a true shared watcher registry/configuration surface and deduplicate scans by watcher identity before moving to cron or WebSocket triggers.
**2026-12-26 P3 watcher scan-sharing follow-up — implemented, untested:** file/folder watcher scans are now keyed by selector, sandbox path and glob filter, so the four event-trigger types using one named watcher share a single baseline and scan per scheduler tick. `Any` selector configs act as fallback sources only when no named watcher exists for the same path/filter; when named sources exist, `Any` subscribes to their events rather than creating a duplicate source scan. Multiple distinct named watchers over the same path/filter remain distinct sources. The runtime still derives definitions from action triggers; a real Services-tab registry and CRUD lifecycle remain outstanding. No verification runs were performed.
**2026-12-26 P3 shared watcher registry backend — implemented, UI/verification outstanding:** added `action_file_watcher_registry.py`, an atomic, bounded JSON registry with optimistic revision checks, unique IDs/names, strict sandbox-relative path validation, enabled state and save/delete operations. The authenticated web API now exposes `GET /api/v1/actions/file-watchers`, `POST /api/v1/actions/file-watchers/save` and `POST /api/v1/actions/file-watchers/delete`. The headless runtime injects the same persisted registry into the watcher scheduler; when at least one enabled registry watcher exists, registry objects are authoritative scan sources and action trigger definitions are subscribers selected by exact watcher name or `Any`. With an empty registry, the prior trigger-derived behavior remains as a compatibility fallback. Docker packaging includes the new module. Still outstanding: a first-class dashboard Services/File Watchers management panel, migration/import UX, reconciliation for action triggers that reference missing/disabled registry entries, exact Streamer.bot path/variable aliases, durable outbox and host-agent boundary. Do not mark watcher parity complete. No tests/builds/compilation/browser checks were run.


**2026-12-26 Shared file watcher management UI — implemented, untested:** added an Actions workspace panel for listing, creating, editing, enabling/disabling and deleting persistent shared watcher definitions through the authenticated registry APIs. The editor exposes bounded name, sandbox-relative path, glob filter and enabled state; revision conflicts are surfaced and require reload. The panel warns that dependent triggers stop receiving events when a watcher is disabled/deleted. This completes the basic dashboard CRUD surface, not full parity: trigger selectors still need registry-backed dropdowns and stale-reference warnings; migration from legacy trigger-derived definitions, host filesystem support and durable event delivery remain outstanding. No tests, builds, compilation or browser checks were run.


**2026-12-26 P3 legacy watcher migration — implemented, untested:** added an authenticated, revision-checked `POST /api/v1/actions/file-watchers/import-legacy` operation and dashboard control. It scans enabled native action definitions, imports unique named watcher `(name, path, filter)` sources, skips `Any` selectors and malformed/unsafe entries, avoids duplicating already represented definitions, and assigns deterministic IDs. Existing name collisions receive a suffixed registry name; actions are deliberately not rewritten automatically, so affected triggers must be manually changed to the imported name in the action editor. The migration is additive and does not alter action definitions. If no watchers are imported, registry revision remains unchanged. This supersedes older notes claiming there is no migration UX. Remaining watcher priorities: warn before disabling/deleting referenced watchers, provide a safe selector-reference migration/repair workflow for name collisions, reconcile exact reference variable aliases and file-vs-folder semantics, and address durable delivery. Host filesystem access remains outside this container boundary. No tests/builds/compilation/browser checks were run.
2026-12-26 P3 shared watcher reference-impact safeguards — implemented, untested: watcher save now detects referenced action triggers before disabling, renaming or changing a source path/filter; delete detects references before removal. Both authenticated APIs return HTTP 409 with a bounded dependent-action summary and require an explicit `confirm_references: true` retry. The dashboard presents the affected action/trigger names and requires confirmation; action definitions are never silently rewritten. The safeguard is advisory confirmation, not automatic selector repair. Remaining watcher priorities: guided repair/migration for missing or conflicting selectors, exact Streamer.bot file/folder variable and semantics reconciliation, durable delivery/outbox, and an explicitly authorized host-agent boundary. Polling can still miss transient changes. No tests/builds/compilation/browser checks were run by owner direction. Commits: backend safeguards `986f3f4a28130ac811ea1c589d3fd6614c222715`; dashboard confirmation `34d29eb9289915d9bc7baa75a87d96f81fc26bea`.

**Watcher `Any` impact follow-up — implemented, untested:** reference-impact checks now include `Any` subscribers when a source is deleted, disabled or its path/filter changes; those subscribers are matched by the source's old path/filter. Renaming a source alone does not count as disrupting `Any`, because the source remains available. The confirmation UI identifies the selector type. This closes a false-negative in the first safeguards pass; selector repair remains outstanding. Commit: `00b3b29547fd7d29e5bd442439798a0845cf022e` (backend), `6f7cbf0eaea931ea1b990a0dc7886fb51db7ebcf` (UI).

**2026-12-26 P3 guided watcher selector repair — implemented, untested:** the watcher registry GET response now includes action-definition revision and diagnostics for named file/folder trigger selectors that are missing, disabled or whose stored path/filter no longer matches the registry source. The watcher workspace lists each affected action/trigger and offers an enabled-watcher selector. The authenticated `POST /api/v1/actions/file-watchers/repair-reference` validates action/trigger/watcher identities and both revision state and enabled source, then updates only that trigger's selector/name/path/filter through the revision-checked action store. It does not silently rewrite other actions or triggers. `Any` remains a valid fan-out selector and is not included in orphan diagnostics. Remaining: import collision-assisted bulk repair, exact reference variable/file-folder semantics, durable outbox and authorized host-agent boundary. No tests/builds/compilation/browser checks were run by owner direction. Commits: API `3e28a1886529124c33ce50e5490ef02af1eebeff`; UI `a58b2e38e0c9df3344c647d412f7204e2a06f1de`, `c386ac4c542fcec80f4eec14474545c65a297e43`.

**Watcher variable-contract audit — documented, partial:** checked the four supplied Streamer.bot file/folder watcher pages against scheduler projection. The common variables, Changed-only metadata/line aliases and Renamed old-path aliases are present. Paths intentionally remain sandbox-relative instead of host absolute; exact host path parity requires an authorized host-agent design and is not implemented. Reference pages do not provide additional semantics for distinguishing file-target and folder-target events beyond describing both supported selection modes. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 file-watcher restart checkpoint — implemented, untested (partial recovery only):** watcher scan baselines are now stored in a bounded, schema-validated JSON checkpoint adjacent to the sandbox root. Writes use a private temporary file, fsync, atomic replace and directory fsync; malformed, oversized or structurally invalid checkpoints fail startup closed rather than silently resetting the baseline. A checkpoint is committed only after all matching action jobs for the observed delta have been admitted, so failed admission or checkpoint persistence leaves the old baseline available for retry. On restart, changes still present relative to the last committed baseline can therefore be detected. This is not a durable event outbox: transient create/delete cycles between scans remain invisible, and a crash after queue admission but before checkpoint commit can cause duplicate dispatch. The in-memory action queue is not restored from the checkpoint. Next: implement durable pending-event delivery with stable event identity/idempotent queue admission before claiming lossless recovery. No tests/builds/compilation/browser checks were run by owner direction. Commits: checkpoint 092e644b343b3980514b41c27569f5c1fbad554a; fail-closed startup ordering 0f9e4ba0fd7e1ecef38d07ddfbd1a0794adccb4e.


**2026-12-26 P3 watcher checkpoint integrity hardening — implemented, untested:** checkpoint loading now rejects duplicate JSON object keys, non-standard numeric constants, boolean schema-version values, duplicate file paths, hard-linked files and (on POSIX) files not owned by the runtime user or accessible by group/other users. This prevents ambiguous checkpoint interpretation and rejects externally replaceable/shared checkpoint files. It remains a scan baseline only, not a pending-delivery outbox. Before adding replay, the queue/journal contract must distinguish never-started pending jobs from interrupted running jobs: the current invocation journal deliberately marks both interrupted and never replays them because side effects may already have occurred. Blind outbox replay would therefore risk duplicate external effects. Next design must preserve this non-replay safety property while providing idempotent admission for watcher event identities. Commit: `437847d529aefa631d977869a7ed8bdfee12dbd8`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher event identity and in-process idempotent admission — implemented, untested; durable recovery still open:** watcher dispatch now derives a deterministic SHA-256 identity from source selector/path/filter, event kind, relative file path, old path, observed file identity/size/mtime metadata, and target action/trigger. The identity is exposed as `eventId` and passed through `NativeActionService` to `ActionQueueScheduler`. Queue admission now returns the original job ID when the same key is submitted again in the same process, rejects reuse against a different action/queue, and retains the mapping while the corresponding job record is retained. This closes the duplicate-admission window for repeated polling/retries within one process, including the case where the first admission succeeded but the checkpoint write did not. It does not provide durable idempotency across restart: keys are not stored in the invocation journal, and pending/running journal records remain interrupted and are never replayed. A crash can still leave an ambiguous admitted event; no automatic replay is introduced. Identity is metadata-derived, so repeated writes that preserve all observed metadata may be indistinguishable; transient changes between polls remain undetectable. Next: design a durable event ledger with explicit ambiguous-admission/operator recovery semantics, bounded retention and journal integration without replaying interrupted side effects. No tests/builds/compilation/browser checks were run by owner direction. Commits: queue `d8b24d6634011da26cabb83688cccb0567d5e3f0`; service `6bc34345f03569568058803d707f9188da60d0cc`; watcher `64fb526270e615dd2f3907da75f9cb08d6939733`.

**2026-12-26 P3 durable watcher idempotency guard — implemented, untested; ambiguity is blocked, not replayed:** watcher idempotency keys now persist in the native action invocation journal alongside the pending invocation record, before the job becomes visible to a worker. Journal schema validation accepts optional bounded unique keys while retaining compatibility with older records. Queue admission consults retained journal identities after the in-process map, rejects a previously recorded key (including interrupted/terminal outcomes) rather than replaying it, and rejects key reuse against a different action/queue. Terminal journal records carrying idempotency keys are protected from normal terminal-record pruning; when the bounded journal cannot retain more records it fails admission closed. This closes the restart duplicate-admission window for retained identities, but it deliberately does not recover/replay work: a crash after durable journal write but before queue visibility is indistinguishable from an admitted job, so the event is blocked for operator review. No event-ledger UI/acknowledgement workflow exists yet; journal's existing interrupted acknowledgement is not permission to replay. Keys can only be protected while retained within journal capacity. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal key persistence fb34c4d614b93abae641447b7228c29cb3aac6c3; queue durable duplicate guard 636cc6f2695b84865b9cedbdc6f8177a6733ec71; retention protection c4112211cb44c4833dff93f5c0a85c15707c4062.


**2026-12-26 P3 watcher identity operator visibility — implemented, untested:** the existing durable invocation-recovery workspace now includes a dedicated File watcher delivery identities section. It identifies retained `file-watcher:` journal keys, shows a bounded latest-100 view with event digest, action, job and durable status, and explains that interrupted/pending-at-crash outcomes remain unknown and are not replayed. The existing operator acknowledgement controls remain review-only and do not clear identities or authorize retry. This reuses the established authenticated journal endpoint and acknowledgement/audit flow rather than creating a parallel recovery API. The view is bounded and does not expose file contents or full event payloads. Journal retention remains bounded; keyed terminal identities are preserved, so capacity exhaustion continues to fail admission closed. No tests/builds/compilation/browser checks were run by owner direction. UI commit: d0cbe985bbe803a507e698801c961842c3469331.


**2026-12-26 P3 invocation-journal capacity isolation — implemented, untested:** durable idempotency records now have a separate admission quota capped at 75% of the configured invocation journal record capacity (with a minimum quota of one). The remaining 25% is reserved for ordinary non-idempotent native action admissions. Existing idempotency records are never evicted to make room; once their quota is full, new idempotent deliveries fail closed while ordinary actions can continue using their reserved slots. The authenticated invocation snapshot/API and recovery UI now report total capacity, protected identity usage/quota, and free ordinary-action reserve; a visible warning appears when the idempotency quota is exhausted. This isolates unrelated native actions from watcher-identity growth but does not make the watcher ledger unbounded or authorize identity deletion/replay. If ordinary active records consume the reserved capacity, normal fail-closed admission still applies. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal `6a6ad4612c93f29c59b0877df623ab555aa35d3a`; UI `7591a4c980b57e8997d3014b1978bbca97b5553a`; API `33e7ac59344c866dc440e4ab3e96c2c46e5117e7`.


**2026-12-26 P3 watcher event identity content fingerprint — implemented, untested:** changed-file watcher delivery identities now include a SHA-256 fingerprint of the observed file bytes when the file is within the existing 1 MB read bound. The digest is computed through the sandboxed no-follow file descriptor, only when descriptor metadata matches the scan observation, and only accepted if the file remains the same size/identity/mtime through the read. The digest itself is used only in the event identity; it is not exposed as an action variable or persisted as file content. Oversized, unstable or unreadable files retain metadata-only identity. This reduces collisions between different contents that share observed metadata but does not distinguish repeated writes of identical bytes, does not detect transient changes between polls, and is not an outbox or replay mechanism. Existing journal tombstones still block duplicate admission after restart. No tests/builds/compilation/browser checks were run by owner direction. Commit: `4855acdf58cdde71ef4704695dc00d5d42f5b9fb`.

**2026-12-26 P3 created-file watcher identity refinement — implemented, untested:** Created events now use the same bounded SHA-256 content fingerprint as Changed events when the file is within the 1 MB limit and descriptor metadata remains stable during the no-follow read. This makes distinct created-file contents less likely to share an identity even when observed metadata matches. Oversized, unreadable or concurrently changing files retain metadata-only identity; Deleted and Renamed events continue to use their observed metadata because their prior content may no longer be safely available. This is identity hardening only, not durable outbox/replay. No tests/builds/compilation/browser checks were run by owner direction. Commit: `fff9d915bfb67b5ccfd87fa695bc8d91741ff585`.

**2026-12-26 P3 renamed-file watcher identity refinement — implemented, untested:** Renamed events now fingerprint the destination file when it can be opened through the existing sandboxed no-follow descriptor path and its observed metadata remains stable during the bounded read (maximum 1 MB). This is safe because the rename event's new relative path identifies the post-rename file; it does not attempt to read the old path. Oversized, unreadable or concurrently changing destinations retain metadata-only identity. Deleted events remain metadata-based. This strengthens duplicate-admission identity for renamed files without storing contents or enabling replay. No tests/builds/compilation/browser checks were run by owner direction. Commit: `eda088119fc73a740b88b3b9763d793d06937f59`.

**2026-12-26 P3 protected watcher identity archive export — implemented, untested:** the invocation journal now exposes a read-only export of every retained idempotency-bearing invocation, including the complete key and bounded job/action/queue/status/timestamp metadata. The export includes its source journal revision, export timestamp, record count and SHA-256 checksum over canonical JSON. An authenticated GET endpoint is available at `/api/v1/actions/invocations/idempotency-archive`. Export does not mutate the journal, remove identities, authorize replay or reduce quota usage; operators must preserve the downloaded document outside the runtime data directory. This is the safe archival/export foundation only, not a retention migration. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal `cc7859bc94933b9d0769faaee7956c5f7a698ec9`; API `70b68812d183f5e89e87fcc9f3c1ddb6b3df2a03`.

**2026-12-26 P3 idempotency archive verification — implemented, untested:** added `POST /api/v1/actions/invocations/idempotency-archive/verify`. It strictly validates the archive schema, unique keys, bounded metadata and UTC timestamps, recomputes the canonical SHA-256 checksum, and compares every currently retained idempotency identity against the archive using immutable identity fields (key, job, action, queue and creation timestamp). Historical extra archive entries are allowed; missing or mismatched live identities return an incomplete result. Mutable job status/timestamps are not used to invalidate a valid older snapshot. Verification is read-only and explicitly returns `retention_authorized: false`, `records_removed: 0`, and `replayed: false`. This proves coverage at verification time only; it does not yet provide an atomic verify-and-prune transaction or durable external storage guarantee. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal `a7cc944f79c18b2b8d991abcbec700b4809034b9`, checksum correction `25eecb1d9002b2e3bd5cb215510d38702fbe790e`, API `3ec35b2d37bf44625929feaed9ea44c74784310d`, immutable comparison `4f98f53578d24d166c59fc8fc419b9e6ca0b180c`.

**2026-12-26 P3 archive verifier hardening — implemented, untested:** tightened archive verification to reject duplicate job IDs in addition to duplicate idempotency keys, bound canonical archive size to the journal's 4 MB limit, and constrained source revisions to the supported signed 64-bit range. This prevents a syntactically valid but oversized or internally inconsistent archive from being treated as verified. Retention remains intentionally blocked: archived keys are not yet consulted by queue admission, so deleting their active journal tombstones would reopen duplicate side-effect execution. A safe migration must first add a durable external archive index to the admission lookup path and fail closed if that index is unavailable or corrupt. No tests/builds/compilation/browser checks were run by owner direction. Commit: `aba220f2239a4abde316e683e045264ff32f6bef`.

**2026-12-26 P3 archive chronology validation — implemented, untested:** the idempotency archive verifier now rejects impossible revision/count combinations (the source journal revision cannot be lower than the number of exported keyed records) and records whose update timestamp is later than the archive export timestamp. Existing per-record creation/update ordering remains enforced. This narrows acceptance of internally inconsistent archive documents; it does not attest external durability or authorize retention. No tests/builds/compilation/browser checks were run by owner direction. Commit: `09550b11c5b27c4910896dc34c01b2c0eba398ad`.

**2026-12-26 P3 idempotency archive schema type hardening — implemented, untested:** archive verification now validates `record_count` as a non-boolean integer before comparing it with the source journal revision, requires `records_removed` to be exactly an integer zero (not a float or boolean), and rejects non-string status values before set membership checks. Malformed JSON values therefore fail through the verifier's controlled validation path rather than leaking Python type errors. This is validation hardening only: it does not add durable archive lookup, independent storage, retention, deletion or replay. No tests/builds/compilation/browser checks were run by owner direction. Commit: `001133804e0a332609d159647f2ef74b5a92ea69`.


**2026-12-26 P3 configured external idempotency archive lookup — implemented, untested; retention still disabled:** `ActionInvocationJournal` now accepts an optional `ACTION_IDEMPOTENCY_ARCHIVE_PATH` configured at startup. The configured archive must resolve outside the active runtime data directory. When a key is absent from the live journal, lookup opens the archive without following a final-component symlink, requires a regular single-link file with bounded size and private POSIX ownership/permissions, checks file metadata stability during read, parses strict JSON, and runs the existing checksum/schema/current-live-identity verifier before returning an archived key. A missing, corrupt, stale/incomplete, unsafe or unreadable configured archive raises an error and therefore blocks queue admission rather than treating the key as unused. The archive is read-only and lookup does not replay work. Operators must refresh the external archive from the authenticated export whenever new keyed identities are admitted; until the refreshed export covers every currently live key, configured archive lookup deliberately fails closed. This is a lookup foundation, not a write-through archive, independent-backup attestation, or authorization to prune active tombstones. The configured path must be on separately managed durable storage; merely placing a file outside the data directory does not prove independent failure-domain durability. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal `b789404f8c0a0160f5832ce215cf24e434a04afa`; startup configuration `9b1c7a34751405f50caf9a4db0f2b3f9912fc0e5`.


**2026-12-26 P3 write-through external idempotency archive — implemented, untested; no retention authorization:** when `ACTION_IDEMPOTENCY_ARCHIVE_PATH` is configured, every keyed invocation journal transition now commits the active journal first and then atomically refreshes the external archive using a private temporary file, file `fsync`, atomic replace and parent-directory `fsync`. The refresh validates the existing archive checksum, schema, revision ordering, record count, unique keys/job IDs, identity bounds and timestamp ordering before merging current journal identities while preserving historical archive entries. Archive write failure is surfaced after the journal commit; the active journal therefore remains the duplicate guard, and a later lookup fails closed if the external copy is stale. A crash between journal commit and archive replacement similarly leaves a stale archive that cannot authorize a missing-key admission. The archive must be bootstrapped from the authenticated export before enabling this configuration, stored on separately managed durable storage, and kept private (POSIX owner-only file and directory). The path being outside `/data` alone is not proof of an independent failure domain. No archive pruning, journal tombstone deletion, replay, or exactly-once guarantee is introduced. No tests/builds/compilation/browser checks were run by owner direction. Commits: write-through `8c534d5dc14efdc3e82d1d4bf34321bd9ff6af14`; archive input validation `8b91932dd735728bbb1c94c357f705b2bed9d059`; type-check ordering `dd48503124596d6706ab9a8f2a969b049778d7b1`.


**2026-12-26 P3 external archive bounds follow-up — implemented, untested:** write-through refresh now also bounds the existing archive record count to `MAX_RECORDS`, requires source revision to be at least its record count, and enforces the canonical archive byte limit before merging. This closes malformed metadata and oversized-payload cases at the write-through boundary. Retention remains disabled. Commit: `d6fc7a518877f4adf0f22e4286c613347fea82a3`.


**2026-12-26 P3 external idempotency archive bootstrap — implemented, untested:** added authenticated `POST /api/v1/actions/invocations/idempotency-archive/bootstrap`. It accepts a strict export document, verifies checksum/schema/timestamps and complete coverage of the current live journal, then installs it only when the configured target does not already exist. Installation requires an existing runtime-owned private directory, uses exclusive no-follow creation, mode 0600, complete-write checks and file/directory fsync, then reads the archive back. Existing files are never overwritten; a crash-partial file blocks future lookup and requires operator preservation/recovery. Bootstrap does not prune, replay, or authorize retention. No tests/builds/compilation were run. Commits: e6fc122cb3698f70479fff86ee3c657ced85aee8, d9e9891c0ca90df16700324f502013da6ab539a5.

**2026-12-26 P3 atomic archive bootstrap coverage — implemented, untested:** closed a race between archive coverage verification and exclusive archive installation. Bootstrap now holds the same cross-process invocation-journal lock from the fresh journal snapshot and archive verification through file creation, fsync and read-back. Concurrent keyed admissions/transitions cannot slip into the active journal after coverage is checked but before the external archive is installed. Verification has a lock-aware internal path so the operation does not recursively acquire the OS file lock. The existing create-once, no-overwrite and fail-closed behavior is unchanged; this does not prove external storage failure-domain independence or authorize retention. No tests/builds/compilation were run by owner direction. Commit: `06d10bf3d36e7617f5717d0f0dc095b62f8a6005`.

**2026-12-26 P3 pinned external archive filesystem operations — implemented, untested:** configured archive directory access is now pinned to a validated private directory descriptor. Archive reads, write-through replacement and create-once bootstrap use descriptor-relative opens/renames rather than reopening the archive by pathname after validation. The writer validates and reads the existing archive through the same pinned directory, creates an exclusive private temporary file, fsyncs it, atomically replaces the basename relative to that directory, and fsyncs the directory. Bootstrap performs its read-back through the same pinned descriptor before releasing it. Ambiguous file-descriptor close failures are not retried using a potentially reused descriptor number. This narrows path-swap races and ensures the parent directory's ownership/privacy is checked for reads as well as writes; it does not prove that the configured storage is a separate failure domain or authorize retention/replay. No tests/builds/compilation were run by owner direction. Commits: `458dd942b4207f20b6bdd5ff3221ad162845ad9e`, `99478962c52b5c09ae399c530cf0314bdca0cd54`, `a3810233dfed5abdc66591668ce16e4bd0d8c425`.

**2026-12-26 P3 operator-visible configured archive inspection — implemented, untested:** added `ActionInvocationJournal.inspect_configured_idempotency_archive()` and authenticated read-only `GET /api/v1/actions/invocations/idempotency-archive/status`. It reads the configured archive through the pinned private directory descriptor, verifies its schema/checksum and coverage against a journal snapshot held under the cross-process lock, and reports verification status, record counts, source/current revisions, archive digest/size, and explicit `storage_independence_verified=false`, `retention_authorized=false`, `replayed=false`, `records_removed=0`. Unconfigured storage is reported distinctly; unsafe, missing or unverifiable storage returns an unavailable response without exposing filesystem paths or archive contents. This makes the installed archive's current consistency inspectable without exporting/re-uploading it, but cannot prove a separate failure domain, backup restoreability or power-loss durability. No tests/builds/compilation were run by owner direction. Commits: `56ab5e7a82b38392f6d4666b41e9edae889c080f`, `791657a5cdd6fabeb154e067880c0977b111ddba`, `887d886eed915b42acf21726b5c2dbab2f20f35f`.

**2026-12-26 P3 external idempotency backup verification workflow — implemented, untested:** the invocation-recovery workspace now exposes the configured archive's read-only status, downloads a fresh retained-identity archive, accepts a JSON backup copied back from external storage, submits that copy to the existing strict checksum/schema/current-identity verifier, and downloads a fingerprinted verification receipt. The verifier receipt records the artifact SHA-256/size, archive record count, source and current journal revisions, verification timestamp and coverage result; it explicitly records `storage_independence_verified=false`, `retention_authorized=false`, `replayed=false`, `records_removed=0`. Successful and incomplete verification attempts are appended to the recovery audit using only the archive digest, bounded counts/revisions and outcome. This creates a practical export → external copy → read-back → verify → receipt workflow; it does not prove a separate failure domain, cryptographic authenticity, restoreability of the storage medium under disaster conditions, or power-loss durability. No retention/pruning/replay was added. No tests/builds/compilation/browser checks were run per owner direction. Commits: `5411c9e6b2492435bd8131e790e98205a1c78b96`, `1bceb436d99db054b6bb9d6725a7229626cc25ad`, `10d61b365121d8f7a7ec8b6e15e4b593912b068c`, `24ad431c361294a76324c29e90e5d34053a9aeda`.

**2026-12-26 P3 uploaded archive strict-parser preservation — implemented, untested:** the browser now submits the selected backup's original UTF-8 JSON text directly to the authenticated verifier instead of parsing and re-serializing it first. This preserves the backend's duplicate-object-key and non-standard JSON constant rejection; the UI no longer silently normalizes malformed input before server validation. The file remains bounded by the endpoint's 5 MB request limit. No tests/browser checks were run.

**2026-12-26 P3 atomic external idempotency lookup and write-through read-back — implemented, untested:** `find_by_idempotency_key()` now holds the journal's cross-process lock from the active-journal lookup through pinned external archive read and archive coverage verification. This uses the same lock as keyed journal transitions/write-through, preventing a concurrent admission from changing the journal/archive relationship between snapshot and duplicate lookup. Each write-through archive refresh now reads the just-replaced file back through the same pinned directory descriptor after file and directory fsync, and compares the complete parsed archive with the intended committed snapshot; mismatch or read-back failure is surfaced as a failed write-through and the caller remains fail-closed. Archive reader cleanup now closes its owned directory descriptor even if closing the file descriptor raises. This strengthens consistency and detects immediate read-back mismatch; it does not prove physical-media durability or independent failure-domain storage. No tests/builds/compilation were run per owner direction.

**2026-12-26 P3 durable archive recovery across local journal revision reset — implemented, untested:** removed the invalid assumption that an external archive's local source revision must be less than or equal to the current journal revision. Revisions are per-journal counters, not globally unique lineage identifiers; after local journal loss/reinitialization, the durable archive can legitimately be ahead of the replacement journal. Verification now uses the meaningful condition: every current live idempotency key must be present with the same immutable identity, while archive-only historical keys remain available as duplicate guards. Write-through preserves the maximum of the archive's prior source revision and the current journal revision, so a lower replacement-journal counter cannot move archive provenance backwards. This enables configured archive-backed duplicate lookup after a local journal revision reset without importing or replaying archived jobs. It does not authenticate the archive, prove independent storage, restore invocation outcomes into the active journal, or authorize pruning. No tests/builds/compilation were run.

**2026-12-26 P3 archive-preserving export after local journal reset — implemented, untested:** `export_idempotency_archive()` now reads and validates the configured external archive while holding the journal lock, requires it to cover all current local keyed identities, merges current journal records over matching archived records, and retains archive-only historical identities in the exported document. It preserves the highest archive/current source revision and rejects immutable identity conflicts, oversized record sets or unavailable/incomplete configured archives. A fresh export can therefore no longer silently discard older duplicate guards after local journal loss/reinitialization. Export remains read-only and does not restore invocation outcomes, replay jobs or authorize retention. No tests/builds/compilation were run.

**2026-12-26 P3 merged archive record-count integrity guard — implemented, untested:** the write-through merger now enforces `MAX_RECORDS` after combining historical archive-only tombstones with the current journal and before creating/replacing the external archive. Previously, a local journal reset followed by enough new keyed events could make the merged archive exceed the strict reader's record-count ceiling while still fitting the byte-size limit; that would publish an archive that the next read rejected. The writer now refuses the over-capacity update and leaves the prior valid archive untouched. It does not prune historical identities or increase the supported archive capacity. No tests/builds/compilation were run.

**2026-12-26 P3 merged archive cross-key job identity guard — implemented, untested:** after merging current journal identities with historical archive-only tombstones, write-through now also enforces global uniqueness of `job_id` across the merged set. Two different idempotency keys cannot be allowed to claim the same durable job identity; otherwise the writer could publish a document rejected by the strict archive verifier. Conflicts now fail closed before replacement, alongside the record-count and byte-size limits. No records are pruned and no replay is enabled. No tests/builds/compilation were run.

**2026-12-26 P3 merged archive revision/count lineage correction — implemented, untested:** removed the invalid constraint that `source_journal_revision` must be greater than or equal to the merged archive's record count. That relationship only holds for a single journal lineage. After a local journal reset, an archive can legitimately contain historical identities from an earlier lineage plus new identities from the replacement journal; the merged unique-key count can exceed either lineage's revision high-water mark. The field remains a bounded non-negative revision high-water mark, and archive verification still requires strict schema/checksum validation plus complete immutable-identity coverage of the current journal. Writer and verifier now agree on the cross-lineage semantics; no identities are pruned and no replay is enabled. No tests/builds/compilation were run.

2026-12-26 P3 archive-only ambiguous invocation state — implemented, untested: when an idempotency key is absent from the active journal but found in the verified external archive, lookup now marks returned `pending`/`running` records as `interrupted` and identifies the result as recovered from archive. An archive-only tombstone proves prior admission, not execution completion; presenting stale pending/running state as live work could mislead recovery operators. The external archive remains unchanged, no job is resumed or replayed, and completed/failed terminal outcomes are preserved. This is a response projection only, not restoration of the lost invocation journal or proof of the real-world side-effect outcome. No tests/builds/compilation were run.

2026-12-26 P3 archive recovery audit fidelity — implemented, untested: archive-only lookup projections now retain the original `archived_status` when an archived `pending`/`running` record is conservatively exposed as effective `interrupted`, and include `recovery_reason=archive_only_execution_outcome_unknown`. The source archive remains unchanged. This separates historical evidence from the safe effective recovery state so operators do not mistake a projection for the persisted outcome. No replay or retention authorization was added; no tests/builds/compilation were run.


**2026-12-26 P3 read-only archive-only invocation history — implemented, untested:** added a bounded read-only journal query and authenticated `GET /api/v1/actions/invocations/idempotency-archive/history?limit=100`. It fully verifies the configured archive against the active journal under the cross-process lock, then returns only archived identities absent from the active journal, newest first (maximum 200 per request). Archive-only `pending`/`running` snapshots are projected as `interrupted` while preserving `archived_status` and the unknown-outcome reason. The invocation-recovery workspace now displays this history separately from active-journal records. No archive or journal mutation, restore, acknowledgement, retry, replay, or retention authorization is performed. No tests/builds/compilation/browser checks were run per owner direction. Commits: `4eb42af1b6cddbda3422fcd1b9833b9124757ddc`, `b09f466c69f7f2d74dcfd64890a69c9563a0cc19`, `426f4254ef2775f0f5f60a60afeab3aa43dd2749`.

**2026-12-26 P3 archive-only operator review receipt — implemented, untested:** added an explicit recovery-workspace action and authenticated POST /api/v1/actions/invocations/idempotency-archive/review. Under the invocation journal lock, the backend re-reads and fully verifies the configured archive against active live identities, counts the archive-only records and records the archive SHA-256 in the independent recovery audit via the normal audit publisher/checkpoint path. The UI displays the count, archive digest and audit sequence. This receipt means only that an operator reviewed the archive-only history snapshot; it does not acknowledge individual execution outcomes, mutate either journal, restore jobs, retry/replay work, authorize retention or remove records. No tests/builds/compilation/browser checks were run. Commits: f669b19a, af072ee7, 6b428c5c, c5d90cbb.

**2026-12-26 P3 per-invocation archive-only assessment — implemented, untested:** added an authenticated per-record assessment endpoint and recovery-workspace controls for ambiguous archive-only `pending`/`running` identities. The journal re-verifies the configured archive and active-key coverage under its cross-process lock, confirms the selected key remains archive-only and ambiguous, hashes the identity, and records the selected operator assessment (`outcome_unknown`, `operator_reports_completed`, or `operator_reports_not_executed`) in the hash-chained recovery audit alongside the archive digest. The UI explicitly labels this as an operator assertion, not independently verified fact. Assessment never changes journal/archive contents, acknowledges or removes keys, changes admission, or enables restore/retry/replay/retention. The audit publisher now returns its durable recovery receipt so both per-record assessment and archive-wide review can show sequence/hash accurately. No tests/builds/compilation/browser checks were run. Commits: 130a9641, b9db064c, 124f496c, 10308650, de1b9c25.

**2026-12-26 P3 prior archive-only assessments in history — implemented, untested:** the bounded archive-only history response now includes the latest matching per-invocation assessment recovered from the verified hash-chained recovery audit. Lookup hashes the page's idempotency keys and matches only the audit's `candidate_sha256`; raw keys are never stored in or exposed from the audit. The dashboard displays the latest assessment, audit sequence and timestamp, labels it as an unverified operator assertion, and suppresses further assessment controls for identities already assessed to avoid accidental duplicate decisions. Audit-chain integrity is revalidated on read; a damaged/unavailable audit causes the history request to fail closed rather than silently presenting an incomplete review history. This remains annotation only: no journal/archive mutation, retry/replay, acknowledgement or retention authorization. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 archive-only history filters and pagination — implemented, untested:** added bounded offset pagination (50 default, maximum 100 per page) and server-side execution-state filters (`all`, `ambiguous`, `terminal`) plus assessment-state filters (`all`, `assessed`, `unassessed`). Counts and `has_more` reflect the filtered result set. Assessment filtering correlates the bounded archive identity set against the hash-chained audit using SHA-256 identity digests. The recovery workspace now provides both filters and previous/next navigation, and refreshes the current page after an assessment. No archive/journal mutation, replay, retry, acknowledgement or retention authorization. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 filtered archive-only review evidence export — implemented, untested:** added an authenticated JSON export for archive-only records, using the current execution-status and assessment-status filters. The backend re-verifies the configured archive against the active journal under its lock, then validates and correlates the complete recovery audit chain. Export separates original archive records from operator-assessment assertions; assessments are represented by identity digest and retain audit receipt metadata. The manifest includes source archive digest, journal revisions, export time, filter values and explicit integrity caveats: SHA-256 is not a signature, operator assessments are assertions, and no retention/replay authority is conveyed. The dashboard downloads the filtered evidence as JSON. No archive/journal/audit mutation. No tests/builds/compilation/browser checks were run.

Export integrity detail: the assessment lookup now validates the complete recovery audit chain even when the filtered archive export contains zero records, so an empty result cannot bypass audit-integrity validation.

**2026-12-26 P3 archive-only review export verification preview — implemented, untested:** review exports now carry a canonical SHA-256 integrity digest over the complete filtered manifest. Added authenticated POST `/api/v1/actions/invocations/idempotency-archive/history/export/verify` and dashboard file-selection preview. Verification checks strict schema, bounded size/count, canonical export checksum, archive-record schema/timestamps/unique identities, filter consistency, and every included operator assertion against the current verified hash-chained audit (including completeness of the assessment set). It does not import the file or mutate journal/archive/audit state. A matching export digest is integrity detection, not a signature; audit matching is only against the verifier's current local audit chain. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 portable audit-chain evidence verification — implemented, untested:** added a read-only verifier that accepts the review export together with a separately exported recovery-audit chain. The supplied audit archive is independently checked for strict schema, bounded size/count, continuous sequence, previous-hash linkage, per-record canonical hashes, final head and archive fingerprint. Assessment assertions are reconstructed from that validated chain and compared with the review manifest, without requiring the original machine's audit store. The dashboard can export the audit chain and select it alongside the review export. This proves internal hash-chain consistency and matching evidence only; an untrusted party can fabricate and re-hash a chain, so it is not authenticity or trusted-anchor proof. No state is imported or mutated. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 trusted-checkpoint-bound portable review verification — implemented, untested:** portable review-export verification can now accept a separately supplied trusted checkpoint alongside the review export and portable audit archive. It validates the checkpoint fingerprint and requires the supplied archive's hash chain to contain the exact checkpoint sequence/head prefix. Only operator assessments at or before that trusted sequence are eligible to satisfy the review export; assertions after the checkpoint are not treated as trusted evidence. Results distinguish checkpoint-bound verification from self-consistency-only verification and report that checkpoint authenticity still depends on obtaining the checkpoint through an independently pinned/trusted channel. The workflow remains read-only; no import, replay, retention or mutation is enabled. No tests/builds/compilation/browser checks were run.

**Dashboard follow-up:** the portable review preview now accepts the independently retained checkpoint already used by the recovery workspace. When supplied with both the review export and portable audit archive, the UI submits all three documents and reports the matched checkpoint sequence/ID; without it, the result is explicitly labeled self-consistency-only. No tests or browser checks were run.


**2026-12-26 P3 trusted checkpoint lifecycle and stale-head handling — implemented, untested:** trusted-anchor verification now distinguishes a current checkpoint from a valid-but-stale chain prefix and reports how many audit records have been appended since it was pinned. New pin/rotation requests reject stale supplied checkpoints and require the current audit head. The pin endpoint records the operator request before creating and pinning the resulting current checkpoint, avoiding the previous ordering bug where the pin receipt itself immediately made the newly pinned head stale. Delivery status and dashboard now expose stale-anchor warnings and rotation guidance. Rotation remains monotonic: lower sequences and same-sequence forks are rejected. No checkpoint is silently refreshed and no evidence is deleted. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 append-only checkpoint rotation history — implemented, untested:** the trusted-anchor store now maintains a separate bounded append-only checkpoint-history JSONL alongside the current single-head anchor. Each entry contains the checkpoint document, sequence, previous-entry hash and canonical entry hash; reads validate strict schema, monotonic checkpoint sequence, file identity, permissions, size and the complete history chain. History is fsynced on append and capped at 4,096 entries / 2 MiB; capacity exhaustion fails closed rather than pruning old evidence. Added authenticated read-only GET `/api/v1/actions/invocations/recovery-audit/checkpoint/history` and dashboard export to JSON for off-host retention. The history is local and shares the application's storage failure domain until exported; unkeyed hashes do not establish authenticity. Entries are durably prepared before replacing the current anchor, so a crash between those writes can leave a valid history entry whose pin completion must be reconciled against the current anchor. No automatic pruning or replay. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 checkpoint-history reconciliation and portable verification — implemented, untested:** added read-only reconciliation between the append-only rotation history, active anchor and current audit chain. It distinguishes synchronized state, a prepared history entry whose anchor replacement was interrupted, missing/legacy anchors, anchors absent from history, history tails behind the active anchor, and historical checkpoints no longer present in the audit chain. Delivery diagnostics and the dashboard expose these states with operator guidance; no automatic repair occurs. Added strict portable-history export verification (schema, 2 MiB / 4,096-entry bounds, export digest, checkpoint fingerprints, monotonic sequences and entry hash links) plus comparison against local history to detect matching copies, prefix extensions and conflicting tails. Verification is preview-only and never imports or mutates. Anchor restore now refuses checkpoints older than the retained history tail and records accepted restored checkpoints in history before replacing the active anchor. Corrected JSONL newline framing and added duplicate-key rejection and owner validation. Hash chains remain unkeyed integrity evidence, not authenticity. No tests/builds/compilation/browser checks were run.


**Reconciliation efficiency refinement:** historical checkpoints are now verified in one bounded audit-chain read (`verify_checkpoints`, maximum 4,096 checkpoints) rather than reopening and reparsing the complete audit file for each history entry. This preserves per-checkpoint fingerprint/prefix checks while avoiding repeated full-chain scans. Untested; no build or runtime checks were run.


**2026-12-26 P3 explicit interrupted checkpoint-rotation recovery — implemented, untested:** added authenticated preview/apply endpoints and dashboard controls for the two verified prepared-rotation states (history tail ahead of active anchor, or active anchor missing). Preview binds a deterministic token to the active-anchor fingerprint, history-file fingerprint, history head/tail entry and checkpoint identity, and current audit-chain head. Apply requires the exact `RECOVER_PREPARED_CHECKPOINT_ROTATION` confirmation, recomputes the preview under the anchor-store lock, verifies that the history tail is the current audit head, preserves any existing anchor as forensic evidence before installing the tail, atomically writes/fsyncs the replacement, and reads it back. Corrupt history, stale previews, conflicting/ahead anchors, non-current audit tails and failed evidence preservation fail closed. No history is pruned or rewritten; no invocation replay occurs. Backend restart is required after recovery. Hash-chain evidence remains unkeyed and is not an authenticity proof. No tests/builds/compilation/browser checks were run per owner direction.


**Recovery hardening follow-up (2026-12-26):** strengthened prepared-rotation recovery preview binding to include the active anchor's device/inode/mtime/ctime as well as content hash and size; apply compares the full identity after evidence preservation and again immediately before replacement. Active anchors now require current-user ownership and a single hard link in addition to private permissions; the evidence-preservation reader enforces the same ownership/link-count/private-mode constraints. This narrows same-content replacement and hard-link ambiguity. It does not provide a kernel-level compare-and-swap against a hostile concurrent writer; the storage directory must remain trusted. No tests/builds/compilation/browser checks were run.


**2026-12-26 interrupted-rotation evidence idempotency — implemented, untested:** recovery evidence publication now uses a deterministic filename derived from the exact preview token and source-anchor SHA-256. It writes and fsyncs a private temporary file, publishes with an atomic no-overwrite hard link, fsyncs the evidence directory, then removes the temporary name and fsyncs again. On retry, an existing evidence file is opened without following links and byte-for-byte verified against the unchanged source; a crash between publication and temporary-link cleanup is recognized and safely finalized only when the extra hard link is the matching private temporary file. Unexpected/mismatched evidence is never overwritten. This makes retries after evidence publication idempotent and avoids duplicate evidence copies for the same preview. Recovery now passes its preview token as the idempotency key. No tests/builds/compilation/browser checks were run.


**2026-12-26 checkpoint anchor cross-process serialization — implemented, untested:** `RecoveryAuditAnchorStore` now uses a private sidecar lock file with POSIX `flock` / Windows byte-range locking, wrapped in a re-entrant thread lock. Lock state is shared among store instances in the same process, and nested operations such as recovery preview/revalidation do not deadlock. The lock file is opened without following a final symlink and must be a private, runtime-user-owned regular file with one hard link. This serializes cooperating anchor-store readers/writers across processes and closes the prior gap where separate workers could concurrently append history or replace the active anchor based only on per-instance thread locks. It does not protect against a hostile process that can alter the trusted parent directory or ignore the lock protocol. No tests/builds/compilation/browser checks were run.


**2026-12-26 checkpoint lock-path replacement hardening — implemented, untested:** after acquiring the OS lock, `_AnchorStoreLock` now re-stats the lock pathname and compares its device/inode with the already-locked descriptor. It revalidates regular-file type, single-link status, and (on POSIX) runtime-user ownership/private permissions. If the lock file was unlinked or replaced while waiting for the lock, acquisition fails closed rather than continuing under a detached inode and silently splitting cooperating processes across two locks. This narrows lock-path substitution races; it does not secure hostile writable parent directories or non-cooperating writers. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher durable admission-intent ledger — implemented, untested; delivery recovery remains partial:** added a bounded persistent watcher outbox at `.action-file-watcher-outbox.json` alongside the scan checkpoint. Before queue submission, each deterministic `file-watcher:` identity is persisted with action/trigger, event type, sandbox-relative file path, change kind and creation time; the document is atomically replaced, fsynced and its parent directory fsynced. Successful queue admission is then recorded with the returned job ID. A crash between intent persistence and the admission receipt leaves `pending`; startup conservatively converts it to `outcome_unknown`, never automatically replays it, and holds the corresponding source snapshot so later events do not silently pass it. Within the same process, pending submissions may retry using the same queue idempotency key; already-admitted identities are not resubmitted. The ledger rejects duplicate JSON keys, malformed schemas, unsafe ownership/permissions, hard links, oversized documents and more than 4,096 records; capacity exhaustion fails closed. Authenticated watcher-registry diagnostics now expose bounded recent delivery identities and counts; the dashboard surfaces pending/unknown/full warnings. This is local evidence, not an independent failure domain or lossless delivery guarantee. Operator disposition/export/retention workflows and transient polling gaps remain outstanding. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher unknown-outcome operator acknowledgement — implemented, untested; no replay authorization:** added an authenticated POST /api/v1/actions/file-watchers/outbox/review operation requiring an exact confirmation phrase and a full deterministic event identity. It only transitions outcome_unknown to reviewed_unknown, records a review timestamp and appends a privacy-bounded audit event containing only an identity hash. The operation does not claim that execution completed or failed, does not remove the identity, does not advance the scan checkpoint, and does not authorize replay. Reviewed identities remain permanent no-replay tombstones, including across restart, so this is acknowledgement of unresolved risk rather than reconciliation of execution truth. The outbox remains capacity-bounded and has no prune/export facility; tests/builds/compilation/browser checks were not run.

**2026-12-26 P3 watcher outbox evidence export — implemented, untested; read-only:** added `GET /api/v1/actions/file-watchers/outbox/export`. It returns a lock-consistent snapshot of all retained watcher delivery records, source outbox revision, export timestamp, record count and SHA-256 over canonical JSON. The endpoint does not mutate or prune local records, change admission state, acknowledge unknown outcomes or authorize replay. Operators must download and preserve the export outside the runtime's local failure domain; the checksum detects accidental alteration but is not a signature or independent authenticity proof. There is no import/restore or retention-deletion operation. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher portable export verification preview — implemented, untested; read-only:** added `NativeActionFileWatcherScheduler.verify_outbox_export()` and authenticated POST `/api/v1/actions/file-watchers/outbox/export/verify`. The verifier enforces exact top-level and record schemas, schema/version and timestamp integer types, bounded record count and encoded size, unique complete `file-watcher:` identities, status/job/review timestamp consistency, source revision/count consistency, and canonical SHA-256 checksum equality. It returns metadata and explicit `imported=false`, `state_changed=false`, `replay_authorized=false`. It does not import, merge, restore, reconcile execution outcomes, mutate the local ledger or authorize replay. The checksum remains unkeyed integrity evidence, not authenticity. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher portable evidence workspace — implemented, untested; read-only:** added dashboard controls to select a previously exported watcher outbox JSON file and submit it to the authenticated verifier. The UI displays verification metadata and clearly states that checksum/schema validation is not exporter authentication. Added a current-ledger export download control that saves the full JSON evidence with a timestamped filename and reports its record count, source revision and digest. Client-side file-size checks are advisory; the server remains authoritative. Neither control imports, merges, restores, deletes, acknowledges, reconciles or replays records. Off-host preservation remains operator responsibility. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher cross-ledger reconciliation preview — implemented, untested; read-only:** added `preview_outbox_reconciliation(document)` and authenticated POST `/api/v1/actions/file-watchers/outbox/reconcile/preview`, plus a dashboard action enabled after portable export verification. It compares every exported identity against a lock-consistent local-ledger snapshot and classifies records as `identical`, `local_ahead` (only recognized forward status transitions), `export_only`, `local_only` or `conflict`. Results include bounded differing-record details and source/local revisions. Immutable identity metadata mismatches and divergent status/job/review metadata are conflicts. This is not proof of action execution or export authenticity. No records are merged, restored, deleted, acknowledged or replayed; neither ledger changes. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher outbox state-invariant hardening — implemented, untested:** startup ledger loading and portable-export verification now enforce the same admission-state invariants: `admitted` records must have a non-empty bounded job ID, all other states must have no job ID, and a review timestamp must not precede the record creation timestamp. This prevents malformed persisted records from being accepted at startup when the portable verifier would reject them. No migration or repair is attempted; inconsistent existing evidence fails closed. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher outbox durable-receipt rollback hardening — implemented, untested:** admission receipt persistence now restores the in-memory record to its last durable status/job ID if the atomic outbox save fails. Because queue admission may already have occurred before the receipt write fails, the exception remains an ambiguous delivery outcome; the change prevents the live process from falsely reporting an admitted durable record and does not retry or replay it. Operator review timestamps are clamped to at least the original creation timestamp so a backwards wall-clock adjustment cannot write evidence that fails the persisted ordering invariant. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher persisted-ledger/export validation parity — implemented, untested:** startup loading now rejects a ledger revision lower than its retained record count, matching portable export verification, and both paths explicitly require a string status before status-set membership validation. Malformed persisted state therefore fails closed consistently instead of surfacing a type error or accepting revision metadata the export verifier rejects. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher portable status-type validation parity — implemented, untested:** removed a redundant persisted-ledger string-type guard and added the same explicit string check to portable-export verification before status-set membership. Malformed unhashable status values now fail through the verifier's normal invalid-evidence path rather than leaking a `TypeError`; both local and portable validation consistently reject non-string statuses. No schema migration, repair, replay or state mutation was added. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher shared-state single-owner guard — implemented, untested:** the scheduler now acquires a private no-follow advisory lock file in the checkpoint/outbox directory before loading either ledger and holds the exclusive non-blocking lock for the scheduler lifetime. A second process sharing that directory fails startup instead of independently loading stale revisions and overwriting checkpoint/outbox updates. Startup failures release the lock; a normal stop releases it only after the worker thread has stopped. Platforms without the advisory-lock facility fail watcher startup closed rather than silently running without cross-process protection. The lock coordinates watcher scheduler instances that honor this lock protocol; it is not a distributed lock for network filesystems and does not provide multi-host fencing. No evidence is pruned or replayed. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher lock-path substitution hardening — implemented, untested:** after acquiring the exclusive watcher state-directory advisory lock, startup now re-stats the lock pathname without following symlinks and compares its device/inode with the locked descriptor. It revalidates regular-file type, single-link status and (on POSIX) runtime-user ownership/private permissions. If the pathname was unlinked, replaced or made unsafe while acquisition was in progress, startup fails closed rather than continuing with a detached lock inode. This narrows lock-path substitution races; it does not protect hostile writable parent directories or non-cooperating processes. No evidence is pruned or replayed. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 watcher checkpoint path/source binding — implemented, untested:** persisted checkpoint loading now validates source paths with the same sandbox-relative path rules used by scanning, rejects unsafe filter separators/NULs, and validates every retained entry path before accepting it. Each entry must be exactly the watched file path or a descendant of the configured watched directory; traversal, absolute paths and entries outside their source are rejected. This prevents malformed checkpoint evidence from injecting arbitrary relative names into synthetic change/delete events. Invalid checkpoints fail closed without repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher checkpoint read-stability guard — implemented, untested:** checkpoint loading now reads the bounded file through its no-follow descriptor, then re-stats that same descriptor and verifies byte count, device/inode, size, mtime and ctime are unchanged across the read. A concurrent in-place mutation or truncation/growth therefore fails startup closed instead of parsing a potentially torn checkpoint. This complements the existing single-owner lock for cooperating schedulers; it is not protection against hostile mutation of the trusted storage directory. No repair, replay or pruning was added. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher ledger pathname-binding guard — implemented, untested:** after reading the checkpoint or outbox through its no-follow descriptor, the loader now also stats the current pathname without following symlinks and requires it still names the same device/inode as the descriptor, with regular-file and single-link checks. This rejects unlink/replacement races where a stable old descriptor could otherwise be parsed even though subsequent writes would target a different pathname object. It narrows pathname substitution during load but does not defend against hostile parent-directory mutation after validation. No evidence repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher ledger pathname-permission revalidation — implemented, untested:** checkpoint and outbox readers now repeat POSIX runtime-user ownership and private-mode checks on the pathname object after the descriptor read, in addition to the existing no-follow inode-identity, regular-file and single-link checks. This ensures the pathname still identifies a private file at the end of validation, rather than relying only on metadata captured before reading. It remains a load-time check and cannot prevent later hostile directory mutation. No repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher checkpoint canonical-path validation — implemented, untested:** persisted checkpoint source and entry paths must now already be in canonical sandbox-relative form. The loader rejects backslash-separated aliases and paths that would be changed by whitespace trimming or separator normalization, rather than validating a normalized interpretation while retaining the original string for prefix comparisons. This keeps source containment checks and subsequent scan/event path identities aligned. Invalid evidence fails closed; no repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher checkpoint metadata range validation — implemented, untested:** persisted file identity tuples now require exact integers within platform-neutral signed 64-bit bounds: device, inode and size are non-negative; nanosecond modification time is signed to preserve valid pre-epoch filesystem timestamps. Booleans and out-of-range integers are rejected. This prevents malformed numeric evidence from being accepted while retaining legitimate negative mtimes. Invalid checkpoint evidence fails closed; no repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher checkpoint filter control-character validation correction — implemented, untested:** corrected the persisted filter validator to test for an actual NUL character and a single backslash, rather than the literal escape-text sequences. This closes a validation gap in malformed checkpoint filters. No schema migration, repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 watcher checkpoint source-key validation alignment — implemented, untested:** persisted watcher selectors now accept only the legacy `default`, the reserved `Any` selector, or the registry's safe watcher-name character/length contract. Persisted filters now enforce the same 128-character limit and reject all ASCII control characters and path separators as the registry does. This prevents malformed checkpoint keys from bypassing the constraints applied to live registry entries. Invalid evidence fails closed; no repair, replay or pruning. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher outbox descriptor inheritance hardening — implemented, untested:** the durable watcher outbox now opens its read descriptor with close-on-exec where supported, matching the checkpoint reader. This prevents the sensitive ledger descriptor from unintentionally surviving an exec boundary while preserving no-follow opening, bounded stable reads and private-file checks. No schema or delivery semantics changed. No tests/builds/compilation/browser checks were run. Code commit: 3b7e31d0050fe0593e43a12ef35575ef4704a7b0.

**2026-12-26 P3 watcher outbox record contract hardening — implemented, untested:** persisted outbox loading and portable-export verification now reject control characters and unpaired surrogate code points in record identity/context strings, and enforce the four supported file watcher event-type/change-label pairs. This prevents malformed but checksummed exports or edited local ledgers from claiming internally inconsistent event semantics. Persisted and portable validators use the same rules. No outbox import, replay, retention or repair was added. No tests/builds/compilation/browser checks were run. Code commit: d1fe4dda0ed82a837ff9ea9d3e9555e4e4cd7c22.

**2026-12-26 P3 watcher outbox path binding — implemented, untested:** persisted ledger loading and portable export verification now require canonical sandbox-relative watcher/file paths and ensure every recorded file is either the watched file itself or a descendant of the watched directory. This prevents a syntactically valid evidence record from attributing an unrelated sandbox path to a watcher source. No import/replay/repair or retention behavior changed. No tests/builds/compilation/browser checks were run. Code commit: 0f8add75c51b3a5ac505e1911d4b988b442ed29e.

**2026-12-26 P3 watcher outbox timestamp bounds — implemented, untested:** persisted records and portable exports now constrain creation, review and export timestamps to non-boolean signed 64-bit nanosecond values; review timestamps must not precede record creation. This aligns durable evidence with the runtime's bounded integer representation and rejects oversized attacker-controlled JSON integers. No delivery/replay/retention semantics changed. No tests/builds/compilation/browser checks were run. Code commit: dc4b4183fd0e177ac3b836b7a22404b35ce9ed5a.

**2026-12-26 P3 watcher persistence revision bounds — implemented, untested:** checkpoint and outbox persisted revisions, portable outbox `source_revision`, and both save-side revision increments now enforce exact non-boolean signed 64-bit bounds. This prevents oversized JSON integers from being accepted as local or exported evidence and prevents revision overflow when writing new state. Invalid evidence fails closed; no repair, replay, import or pruning. No tests/builds/compilation/browser checks were run. Code commit: 7b7981eff2b43d6ad5e9469e96d2c68ab2247739.

**2026-12-26 P3 watcher atomic-replacement failure semantics — implemented, untested:** checkpoint/outbox save paths now advance their in-memory revision immediately after atomic pathname replacement, before directory fsync. Outbox pending creation, admission receipt and unknown-outcome review roll back only when replacement did not advance the revision; if directory fsync fails after replacement, the visible in-memory record is retained and the operation still reports failure/ambiguous durability. This prevents the running process from forgetting a ledger transition that may already be visible and then reusing the prior revision. It does not claim crash durability after a failed directory fsync, exactly-once delivery or safe replay. No tests/builds/compilation/browser checks were run. Code commits: `c860778adbd71f4567fd6cc7d9c91681ca10f7cb`, `15c3b3403a8152a6948418a414688cfdd131ee98`.

**2026-12-26 P3 watcher state-directory trust boundary — implemented, untested:** checkpoint, outbox and process-lock operations now validate the complete absolute state-directory ancestor chain using descriptor-relative no-follow directory opens. The final state directory must remain the same directory inode, be owned by the runtime user, and not be group/world writable. Validation is repeated before atomic checkpoint/outbox replacement and before lock acquisition. This closes the previous gap where private state files could still be reached through a symlinked or attacker-writable parent directory. It does not defend against privileged ancestors changing after validation, nor replace OS-level isolation. No tests/builds/compilation/browser checks were run. Code commit: 1f8da50272bf1b83018d5b16daf0e865aea279c0.
**2026-12-26 P3 watcher state ancestor protection — implemented, untested:** extended watcher state-directory validation beyond symlink rejection and final-directory ownership. Every ancestor is now inspected through no-follow descriptor-relative opens; group/world-writable ancestors are rejected unless the sticky bit protects entries (supporting standard protected temporary directories). The final state directory remains required to be runtime-owned and not group/world writable. This reduces parent replacement risk from writable ancestors; privileged races remain possible. No tests/builds/compilation/browser checks were run. Code commit: 18b31c93c9975f7f2c2731576383c76c1ee62276.

**2026-12-26 P3 watcher state-directory replacement-window hardening — implemented, untested:** checkpoint and outbox atomic-save paths now revalidate the state-directory ancestor chain after writing/fsyncing the temporary file and immediately before `os.replace`. This catches a directory-path substitution that occurs during the potentially slow temporary-file write, rather than relying only on the pre-write validation. Descriptor-relative replacement is still not used, so a narrow race remains between final validation and replacement. No tests/builds/compilation/browser checks were run. Code commit: da3b04890dd7716ddb2ad8853f5780c566b64852.

**2026-12-26 P3 watcher atomic-state replacement hardening — implemented, untested:** checkpoint and outbox persistence now opens and pins the validated state directory through a descriptor, verifies the temporary file relative to that descriptor, and performs `os.replace` with source/destination directory descriptors. Directory fsync uses the same pinned descriptor. Platforms lacking the required no-follow and dir-fd operations fail closed. This removes the prior pathname substitution window between final validation and replacement. No tests/builds/compilation/browser checks were run. Code commits: 388b044f47a550aa5507415cc7e4e4e2b350dba6, a77c717c2884de0572d1e9774f8c74cc69e97cae.

**2026-12-26 P3 Core command-cooldown contract gate — source audit, implementation deferred:** inspected the supplied Streamer.bot Core Command Cooldown reference and current native command path. The reference trigger is selected-command scoped and publishes `command`, `commandId`, `commandSource`, `commandType`, `cooldownLeft`, `globalCooldownLeft` and `userCooldownLeft`. The current native `chat.command` trigger only matches the first token of an incoming normalized chat message; the separate Streamer.bot `Command.Triggered` observer correlates command resource identity but does not own or observe Streamer.bot's global/user cooldown state. Event-reaction cooldowns are unrelated policy state and cannot be reused. Adding a trigger now would invent cooldown ownership, command selection and duration semantics. Next prerequisite: define whether cooldown state is provider-owned (and identify an authoritative event/API carrying remaining values) or native-owned (including command configuration, global/user keys, reset/expiry, persistence and user identity rules). Until then, keep Core command cooldown partial/unsupported. No code or tests changed in this audit.


**2026-12-26 P3 native timer shutdown argument validation — implemented, untested:** `NativeActionTimerScheduler.stop()` now rejects booleans, non-numeric values, NaN, infinities and negative timeouts before attempting a thread join. Previously malformed values could produce runtime type errors or non-deterministic join behavior during shutdown. Valid finite timeouts retain the existing 0–5 second clamp and stop semantics. Code commit: 304e9044b069ae276733aa854b6a9421c0b09033. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 native timer shutdown integer-boundary correction — implemented, untested:** `NativeActionTimerScheduler.stop()` now checks finiteness only for float inputs and validates non-negativity without converting arbitrary-precision integers to float. This prevents a very large non-negative integer timeout from raising `OverflowError`; the existing 0–5 second join clamp remains authoritative. Boolean and non-numeric inputs remain rejected, as do non-finite floats and negative values. Code commit: `5d9fe625e8ec9b08f384283bb3cb0cb55df7c31a`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 shutdown timeout integer-boundary audit — implemented, untested:** extended the arbitrary-precision integer timeout correction to the remaining runtime shutdown path. `NativeActionFileTailScheduler.stop()` now validates timeout type, finiteness for floats and non-negativity before joining; `ActionService.shutdown()` and `ActionQueueScheduler.shutdown()` no longer convert accepted integers to float before applying their existing 2/5/30-second clamps. This prevents huge non-negative integer timeouts from raising `OverflowError` during shutdown while retaining rejection of booleans, non-numeric values, negative values and non-finite floats. Code commits: `345a631c56c40627534465de2ce23be6bcdfd407`, `d629d74fc96c33755724a70a08ae0a1e0495cf88`, `59f10942492d41a273fda10514cf7d21d108df50`, `d5aab4447dc2434ccd6483d49bb89eb7442e9a6c`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup worker lifecycle — implemented, untested:** `backup_scheduler.py` now owns a persistent stop event rather than creating a fresh, unobservable event for each 60-second wait. `stop_backup_scheduler(timeout=5.0)` requests shutdown, wakes an idle worker immediately, joins with a bounded 0.1–30 second timeout, and reports `False` if an in-progress archive has not finished by the deadline. The live thread reference is retained on timeout so a second worker cannot be started concurrently; a later stop can complete cleanup. Starting a stopped scheduler clears the stop event. The webapp registers the stop function with `atexit` after starting the scheduler. Active backup creation/pruning is not forcibly interrupted, and process-exit shutdown remains bounded rather than guaranteeing an in-progress backup completes. Code commits: `febc06d333513826e349402ba7fead5bfcf844b8`, `b5f58941943fc8f13df768a01c8f8602afaf1e80`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup metadata crash durability — implemented, untested:** `backup_scheduler._write()` now applies mode `0600` before syncing the temporary schedule file, atomically replaces the target, then opens and fsyncs the containing directory so the rename is included in the durability boundary. A failure after replacement is surfaced as an explicit ambiguous-durability `RuntimeError`; cleanup is attempted only before replacement, and callers are instructed to reload before retrying rather than assuming the old schedule remains installed. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup metadata parser hardening — implemented, untested:** `backup_scheduler._read_schedule()` now rejects duplicate object keys and non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`) instead of silently accepting Python's permissive JSON extensions or last-key-wins ambiguity. The parser uses a dedicated duplicate-key object hook and explicit constant rejection before the existing exact schema/type validation. Code commit: `6cc1a9a01ee51b2e8a3daa6dd9f6d10913457750`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 backup archive manifest parser hardening — implemented, untested:** `backup_manager._validate_archive()` now parses manifests with duplicate-object-key rejection and rejects non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`). This prevents ambiguous last-key-wins metadata and Python-specific numeric extensions from influencing archive scope, schema and file-record validation. The scheduled-backup metadata parser received the same strict JSON treatment in code commit `6cc1a9a01ee51b2e8a3daa6dd9f6d10913457750`. Code commit: `fbaa2f743bf623735a4e781233962d40913554c6`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 compressed backup archive size bound — implemented, untested:** `backup_manager._validate_archive()` now checks the byte length of its seekable input before opening the gzip tar stream and rejects archives larger than a conservative cap derived from the maximum uncompressed payload, manifest limit, bounded tar headers and gzip overhead. This bounds compressed input consumption as well as existing member-count, manifest-size and uncompressed-content limits. The check runs on the same pinned file object used for archive validation/restore. Code commit: `a0e3d8965972cedec00ec682617a249a3ebda657`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 backup archive size-cap compatibility adjustment — implemented, untested:** the compressed-size cap now budgets up to three tar header blocks per file (including extended/PAX metadata) plus fixed trailer/manifest overhead, avoiding an unnecessarily tight one-header-per-entry assumption while retaining a finite input bound. Code commit: `d0e6a3346e302fb290885c8b438790fe3358313b`.


**2026-12-26 P3 backup archive publication durability — implemented, untested:** `create_backup()` now fsyncs the completed temporary archive inode before publishing it with atomic replacement, then fsyncs the backup directory so the final filename is included in the durability boundary. If the directory cannot be opened/synced after replacement, the operation reports an explicit ambiguous-publication error and instructs the caller to reload the backup list before retrying; it does not claim the archive was absent. Pre-publication failures still remove the temporary file. No tests/builds/compilation/browser checks were run. Code commit: `8b8e9dc567facb5799816a9dfad63a9613812116`.


**2026-12-26 P3 backup publication directory identity check — implemented, untested:** the post-publication directory durability step now opens the backup directory with no-follow semantics where supported, compares the opened descriptor's device/inode with a no-follow stat of the configured pathname, and fsyncs only after confirming both identify the same directory. This detects a directory substitution before the durability confirmation; it does not make the earlier pathname-based temporary creation/replacement fully descriptor-relative. Ambiguous post-replacement failures remain explicit. Code commit: `807cdda14544f986d36ee826832fc1ef3af1c7c9`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup archive publication descriptor pinning — implemented, untested: `backup_manager.create_backup()` now requires descriptor-relative open/stat/unlink/replace support, pins and validates the backup directory once, creates its owner-only temporary archive with `O_EXCL|O_NOFOLLOW` relative to that descriptor, validates and fsyncs the open archive inode, and publishes/cleans up with descriptor-relative operations. The directory is fsynced through the same pinned descriptor; the final entry is checked as a regular file before reporting its size. Unsupported platforms fail closed rather than falling back to pathname-based publication. This closes the temp-creation, replace and cleanup pathname substitution windows in backup creation. Restore staging and the wider source-file walk still use path-based operations and remain separate audit work. Code commit: `72e791704390fc25dd5bbcab7068f34744c83207`. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 backup publication capability-probe correction — implemented, untested:** the descriptor-relative capability gate now checks `os.rename` (the capability advertised by CPython for the shared `rename`/`replace` dirfd implementation) while continuing to invoke `os.replace` with `src_dir_fd` and `dst_dir_fd`. This avoids falsely rejecting supported platforms because `os.replace` itself is not listed in `os.supports_dir_fd`. Code commit: `e5ac8b2db03f0f247f10658b81ba66ec7ed14707`.

**2026-12-26 P3 restore transaction directory pinning and durability — implemented, untested:** `restore_backup()` now opens and identity-checks the application-data, staging and rollback directories before transaction moves. Top-level moves into rollback, installation from staging and rollback restoration use descriptor-relative `os.replace` calls instead of resolving those directory paths for each rename. The transaction fsyncs rollback, staging and application-data directory descriptors before declaring commit; if rollback moves succeed after an error, it fsyncs both affected directories and reports an explicit ambiguous-durability error if that confirmation fails. Nested staging extraction, symlink inventory, installed-entry cleanup and recursive stage/rollback cleanup still contain pathname-based operations and remain follow-up hardening. Code commits: `3ac0a49bb2c8bf191fbd6e69a923ffa8abc54608`, `1a36a9f801fef08ff8dd7bff28abc2a8828a4203`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 restore preflight and no-op failure correction — implemented, untested:** `restore_backup()` now checks for descriptor-relative `open`, `stat` and rename support before creating a checkpoint or mutating restore state. A platform without these primitives fails closed rather than reaching pathname-based transaction moves. The failure path now fsyncs rollback/data directories only when at least one original entry was moved; setup failures before the first move no longer attempt `fsync(-1)` and incorrectly report ambiguous rollback durability. Nested extraction, symlink inventory and installed-entry cleanup remain pathname-based follow-up work. Code commit: `0afb3f141f501e3c22490fd154db6bd2e2811c96`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 restore staging extraction descriptor pinning — implemented, untested:** archive members are now extracted by walking/creating parent directories relative to the already pinned staging-directory descriptor, opening every directory with no-follow semantics, creating files relative to the final parent descriptor with exclusive/no-follow/close-on-exec flags, applying permissions through the file descriptor, and fsyncing file and containing directory entries. Newly created directory entries are fsynced in their parent. Restore now preflights descriptor-relative mkdir and unlink support as well. A follow-up correction ensures an archive stream is not opened until its destination file descriptor exists, and cleans up the just-created destination if the archive member cannot be opened. Symlink inventory, installed-entry rollback cleanup and recursive transaction-directory cleanup remain pathname-based. Code commits: `3445dba5f6028a9c3d5bd7f239fb8f7c70dff3c5`, `7c34fe9522ef2a7776137384adcd309d931a73ec`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 restore inventory and installed-entry cleanup descriptor hardening — implemented, untested:** `restore_backup()` now inventories the existing application-data tree from its pinned directory descriptor, rejects symlinks without pathname traversal, verifies opened child-directory identities, and applies explicit depth/entry bounds. Failed-install cleanup now removes only transaction-installed entries through descriptor-relative no-follow traversal and unlink/rmdir operations. If cleanup is incomplete, restore stops before moving originals back over a potentially partial install and preserves the rollback directory for manual recovery. The capability gate now requires descriptor-relative `rmdir` and descriptor-based `listdir`. Remaining pathname-based work includes stage/rollback transaction-directory cleanup and rollback diagnostics. Commits: `2c365f47057e524c19c0607b6269c554f6e7cb6`, `08063c11e6f5e9bc8b16936c0829cc8cf94d0c0d`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 restore transaction cleanup descriptor pinning — implemented, untested:** top-level data/stage enumeration and rollback diagnostics now use pinned directory descriptors. Recursive removal of transaction-installed staging entries and committed pre-restore rollback contents uses bounded no-follow descriptor-relative traversal, identity-checks opened directories, and descriptor-relative unlink/rmdir. Stage cleanup on exit and removal of an empty rollback directory also stay anchored to pinned descriptors. A post-commit cleanup/fsync failure is reported explicitly as a committed restore with cleanup durability unconfirmed; non-empty rollback data is retained. The initial temporary-directory setup-failure cleanup still uses best-effort path-based `shutil.rmtree` before transaction descriptors are established. Commits: `ce8bf7effef4663d41fe122d95cfdd156670d6a8`, `fed73135cc8859ab940bb1801bf2dca08cbcbc34`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup retention directory identity — implemented, untested: scheduled retention now compares the opened no-follow backup-directory descriptor with a no-follow stat of the configured backup path before deleting any archives. If the directory name was substituted or detached during inventory, pruning aborts rather than deleting entries from an unexpected directory. Deletions remain descriptor-relative; a narrow name-to-unlink race remains inherent to unlink-by-name. Code commit: `eca75bb44f181997b03cf6a0c83bc7850a9446cd`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 retention candidate identity — implemented, untested: scheduled pruning now opens each retention candidate relative to the pinned backup-directory descriptor with no-follow/nonblocking/close-on-exec flags, verifies the opened descriptor is regular, then compares its device/inode with a no-follow stat of the candidate name before unlinking. Missing, unsafe or substituted candidates are preserved for a later pass. Unlink remains name-based, so a narrow stat-to-unlink race cannot be eliminated by this check. Code commit: `a0dda32239abf288955c9064c2a60997a2f1c933`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 retention inventory completeness — implemented, untested: before pruning, scheduled retention now lists names through the pinned backup-directory descriptor and compares every archive-pattern filename with the verified `list_backups` inventory. If any archive-shaped entry is corrupt, unreadable, missing from the verified listing or otherwise omitted, retention aborts without deleting backups. This prevents the display-oriented listing behavior (which skips invalid archives) from being mistaken for a complete retention inventory. Code commit: `bbfde03c05869ba724d75e0adf20f2b0c26ea03b`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 retention validation-to-delete identity binding — implemented, untested: retention now captures each archive-pattern entry's device/inode from the pinned backup directory before content validation, then requires the later deletion descriptor to match that original identity as well as a fresh no-follow name stat. It rechecks that the configured backup path still names the pinned directory after the path-based archive-validation pass. This prevents a same-name replacement introduced between validation and deletion from being treated as the archive that was verified. The final name-based unlink still has an unavoidable narrow stat-to-unlink race. Code commits: `11e059479d8768e5eab06fe1c0706d6f03f3fa8d`, `e91b776ab6ccfded1cbb56286ce0f1b91b06eb41`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 retention archive metadata stability — implemented, untested: retention now captures each archive candidate's device, inode, size, mtime and ctime before content validation. Immediately before deletion, both the opened descriptor and fresh no-follow name stat must still match that complete metadata tuple. This detects in-place archive mutation during the validation window as well as name replacement; it remains change detection, not an immutable snapshot, and the final name-based unlink retains a narrow race. Code commit: `2030fe59b59ecf92997213c96cb455518972933b`. No tests/builds/compilation/browser checks were run.


2026-12-26 P3 backup source descendant-symlink traversal hardening — implemented, untested: backup creation now opens each inventoried source file by walking its relative components from the application-data root using pinned directory descriptors and no-follow opens. Intermediate directory symlinks are no longer followed when opening a source for archiving; the final file remains bound to the previously inventoried device/inode and its descriptor metadata/byte count are checked after reading. This narrows the prior gap where a no-follow open of the final filename could still follow a substituted intermediate parent symlink. The application-data root itself is opened as the traversal anchor; no filesystem-wide atomic snapshot is claimed. Code commit: `2a561d4e9efd11dab8566f9f68b820717e96efb7`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source-root identity verification — implemented, untested: descriptor-relative backup source traversal now compares the opened application-data root descriptor with a no-follow stat of the configured root before walking source components. If the root pathname was substituted or detached during opening, source access fails closed rather than treating an unexpected directory as the backup root. This is a race-detection check, not an atomic filesystem snapshot. Code commit: `889884426d5cf55cfc1d8e0c0a9cd4e41ee9bccb`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup compressed-output bound — implemented, untested: archive creation now wraps the temporary archive stream with a bounded writer that checks the compressed output position before every write and rejects any write that would exceed `_MAX_ARCHIVE_BYTES`. Previously the limit was enforced only when validating the completed temporary archive, allowing an oversized compressed archive to consume disk space before rejection. The existing pre-publication archive validation and fsync remain. This is a hard output bound, not a guarantee of available disk space. Code commit: `d1865834c1b3ab039665d8abe04346ae8c3a0331`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup enumeration-root identity continuity — implemented, untested: `_source_files()` now captures the device/inode identity of the root directory descriptor yielded by `os.fwalk()` and verifies it against a no-follow stat of the configured application-data path. Each inventoried file carries that root identity forward; `_open_source_file()` requires its newly pinned root descriptor to match the exact root used during enumeration, in addition to the current pathname check. This prevents a root-directory replacement between inventory and per-file opening from silently mixing files from different trees. It remains race detection rather than a filesystem-wide atomic snapshot. Code commit: `e3d7ab7aefb9070f26bcfbf1266ee5e6b75d0786`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 temporary backup archive identity continuity — implemented, untested: backup creation now captures the exclusive temporary archive's device/inode identity immediately after creation and requires it to remain a singly-linked regular file. After writing and validation, the open descriptor is rechecked, and the temporary directory entry must still name that exact inode before atomic publication. Failure cleanup also unlinks the temporary name only when a fresh no-follow stat still identifies the original singly-linked temporary file, avoiding deletion of a substituted entry. A narrow check-to-rename/unlink race remains because these operations act on names. Code commit: `32b427c39e6ce3eef64686e2dcb4ed43a30c2497`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 scheduled-backup temporary-file identity continuity — implemented, untested: `_write()` now captures the exclusive temporary schedule file's device/inode identity immediately after creation, requires a singly-linked regular file, and checks that the temporary name still refers to that exact inode after the file is written and fsynced but before descriptor-relative replacement. Failure cleanup now unlinks only when a fresh no-follow stat still identifies the original singly-linked temporary file, rather than blindly unlinking the generated name. The final name-based check-to-replace/unlink race remains an OS name-operation limitation. Code commit: `d455175db8a022880104da73485cfc6c167d03a5`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 OBS trigger editor configuration — implemented, untested: the native action editor now renders the configuration fields already accepted by OBS trigger validation/routing: optional connection ID for all OBS trigger families; optional exact scene name; required exact event name and optional paired flattened property-path/exact-string-value filter for `obs.event`; and optional vendor/event-type filters for vendor events. The property value may intentionally be an empty string, matching the validator's contract. This closes an editor-surface gap only; it does not broaden OBS event subscriptions, add unsupported metadata, or claim runtime acceptance. No tests, builds, compilation, browser or live OBS checks were run. Code commits: `036193e16f981766a52b61e27a6f3fc10c096480`, `c076dbce139b211a1360657f243fd96ccb4b1b3d`.

2026-12-26 P3 OBS synthetic trigger preview — implemented, untested: the action editor's existing non-executing Test trigger match flow now maps all native OBS trigger types to their normalized event identities and supplies editable synthetic payload defaults for lifecycle, scene, generic event and vendor-event triggers. Generic OBS previews include the configured exact event name and optional flattened property/value pair; connection ID filters are reflected in the synthetic payload. The preview still calls only the trigger-test matcher and does not enqueue or execute actions. This is a local synthetic matching aid, not live OBS validation or proof of transport delivery. Code commit: `3e9530eefe56c128647a03978278e7456df625a2`. No tests/builds/compilation/browser/live OBS checks were run.

2026-12-26 P3 native interval trigger editor — implemented, untested: the action editor now provides a numeric `interval_seconds` control for `timer.interval`, bounded to the backend contract of 5–86,400 whole seconds. Draft validation rejects empty, fractional, unsafe-integer and out-of-range values before save. The editor explains existing runtime semantics: first tick after one full interval, no missed-tick replay, and scheduling only while connected/live with runtime safety interlocks permitting execution. This is the existing interval scheduler, not Cron or Streamer.bot Timed Actions parity. No tests/builds/compilation/browser checks were run. Code commit: `cf55a36c6decfd783b05f9509c9a49c131efdc3b`.

2026-12-26 P3 native global-variable trigger editor — implemented, untested: the action editor now exposes the validated filters for the five native global-variable trigger families: optional exact variable name and persistence; configurable scope/operation for the consolidated `global.variable.changed` trigger; and optional canonical user platform/user ID filters for `user.global.variable.updated`. Page-specific created/updated/deleted and user-updated triggers remain fixed to their corresponding scope/operation, matching server validation rather than presenting editable controls that would be rejected. The editor also discloses that external store mutations and login/display-name matching are not supported. No tests/builds/compilation/browser checks were run. Code commit: `3aeb2ddbaee8d8302c537c9a77817902a235a838`.

2026-12-26 P3 global-variable synthetic trigger preview — implemented, untested: the action editor's non-executing Test trigger match flow now maps all five global-variable trigger types to the normalized `global.variable.changed` event and generates editable sample payloads that reflect configured name, persistence, scope/operation and canonical user platform/ID filters. Page-specific trigger types use their fixed scope and operation. The preview still invokes only the trigger matcher; it does not mutate the global store, enqueue jobs or execute actions. Synthetic user identity is illustrative and does not prove a live provider identity. No tests/builds/compilation/browser checks were run. Code commit: `dea3993dbf6a8991394982c66c43f35ebf9b17dd`.


2026-12-26 P3 custom-event trigger editor and synthetic preview — implemented, untested: the action editor now provides a dedicated required exact-name field for `custom.event` instead of exposing raw JSON configuration. Its Test trigger match flow maps the trigger to the local `custom.event` event identity and supplies an editable sample payload using the configured event name. The editor clarifies that custom events are emitted locally and are not provider events. Preview remains synthetic and does not emit a custom event, enqueue work or execute actions. No tests/builds/compilation/browser checks were run. Code commit: `a0a9bc1e0320ce48a27fa448a94152bb4bca64b1`.


**2026-12-26 provider lifecycle diagnostics state parity — implemented, untested:** the dashboard diagnostics allowlist now preserves the full provider lifecycle vocabulary exposed by `ProviderLifecycleState`, including `reconnecting` and `handoff`. Previously these valid transitional states were silently omitted from native-provider health, obscuring reconnect/handoff behavior during incident diagnosis. Added a focused regression covering both states and the existing registered state, including degraded aggregate status without falsely counting transitional states as terminal errors. Source commit: `a82b280228b26f08192ff2ad22607433ae02cdab`; test commit: `359006acc7a31b853bd40d4522b2b75813e37022`. Tests/builds/compilation/browser checks remain deferred; exact-HEAD acceptance is open.

**2026-12-26 provider lifecycle operation diagnostics — implemented, untested:** native-provider health rows now expose the provider registry's bounded `last_operation` (`register`, `connect`, `disconnect`, `unregister`) alongside lifecycle state. Unknown or malformed values, including unhashable objects, safely become `unknown` rather than breaking diagnostics aggregation. Regression coverage extends transitional-state reporting and malformed operation metadata. Implementation commits: `5a29db9f572eee20fc7fda3ee76a49b1e8d2aa02`, `06a45ceb6d2532a0592d3e0e8c750ab2d4ae6a48`; test commits: `72bf92b6a3cfb580c6568d6abeff4de2a27a6730`, `93d92d70008fe3eef319af6c1e36dfee9c75dbb8`. No tests/builds/compilation/browser checks run.

**2026-12-26 final-boundary provider ownership revalidation — implemented, untested:** the native Actions chat, timeout and ban/unban paths previously checked that the selected adapter was still current, then called the final authorization helper. That helper reads settings, an integration callback which can itself replace the active adapter. The transport could therefore be invoked on a stale adapter even though the final safety/settings check passed. Reordered the boundary so owner controls/emergency stop are revalidated first, then adapter ownership is checked again immediately before transport. Added a regression covering chat, timeout and ban when the second settings read swaps the active adapter; no provider call should occur. Source: `0aafd5f0b6e054ebde7fd765ae8e7f6f8ec8aaf5`; regression: `ea989a40282301fe454405b3413184298698b3d6`. No tests/builds/compilation/browser checks run.

**2026-12-26 P1 command-viewer lookup provider ownership — implemented, untested:** the compatibility-provider branch of `resolve_twitch_user_id()` now verifies that the adapter selected for active-viewer identity resolution is still the active provider immediately before invoking `resolve_viewer()`. A changed provider fails closed with a retryable connection error. Added a focused regression asserting that stale-adapter resolution is not invoked. This narrows the adapter replacement window but does not claim atomicity against a concurrent swap after the identity check. Source: `b86776739855798c5626e9c3b3bf499fee643de0`; regression: `3de8c6be0596048bd408387eed2bc037517dbf94`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 command-subscription reconciliation ownership revalidation — implemented, untested:** capability refresh previously checked the active Streamer.bot adapter before taking the command-profile snapshot, then invoked subscription reconciliation without checking whether the profile-store boundary had replaced the provider. Refresh now rechecks adapter ownership, connection state and runtime shutdown immediately before the subscription side effect; stale reconciliation is skipped with an actionable log. Added regression coverage for provider replacement during profile snapshot acquisition. Source `3253f37ea477c949e178e7b84fec2ca8e9452ed6`; regression `a21992539b130f0e3c12c09a60a333f634056787`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 capability-query provider ownership revalidation — implemented, untested:** `refresh_capabilities()` captured the compatibility adapter before launching a worker, but the worker could be delayed until after that adapter had been replaced. It now revalidates the captured adapter's active ownership, connection state and runtime-stop state at worker execution immediately before `discover_capabilities()`, and skips the stale query with a diagnostic. It also uses the shared ownership helper before accepting query results. Regression covers a stale captured adapter and asserts no capability query occurs. Source `99e98da96e3359dca49079beb61e35cb571ccec8`; test `9933d541818f10c324803dbff6bc9c0d004f597a`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 native capability snapshot adapter binding — implemented, untested:** native Twitch `connected` handling previously accepted capability rows when the current adapter merely had the same provider/account identity as the adapter whose lifecycle callback triggered the snapshot. A replacement for the same account could therefore inherit capability data queried from its predecessor. The snapshot result is now applied only when the exact reporting adapter instance is still active and the connection generation/state remain current. Added regression coverage for same-identity adapter replacement during registry snapshotting. Source `a5dcdc6b05280dd1eaa0e6e880c5d53cd5d4f173`; test `93b21c97ec81f87987dafa50d9939df316530d72`. No tests/builds/compilation/browser checks were run.

2026-12-26 P1 OBS handshake shutdown ownership — implemented, untested: OBS event transport now rechecks that its stop signal is clear and the socket is still the manager-owned socket after identification completes, before publishing `connected` or incrementing the connection generation. A stop/reconcile during the handshake therefore cannot emit a stale connected transition. Added a focused regression that stops the client during identification and asserts no connected state is published. Source `0343fda8c4a50ae85970d0b2e07190d2e9e48ecb`; regression `2d6d65014794dd495665878fa6c9c9927295c1de`. Tests/builds/compilation/browser checks were not run.

**2026-12-26 P1 OBS connected-notification ordering follow-up — implemented, untested:** tightened the previous handshake shutdown guard. The client now publishes `connected` only through a socket-ownership-checked helper that holds its re-entrant lifecycle lock through the state callback. This prevents stop/reconciliation from overtaking the connected transition and delivering a stale callback after shutdown notification. Added regression coverage for refusing connected publication once stop is set. Source `16cefcbd1ea7f4a155ef048c761ab869b229e390`; regression `916e7625c35410f64d628347828313cd6b64e9a2`. Tests/builds/compilation/browser checks remain deferred.

**2026-12-26 P1 OBS reconnect/stop callback race — implemented, untested:** lifecycle review found that a worker exception could pass its stop check, then publish `reconnecting` after `stop()` had begun. Stop and worker callbacks could also publish duplicate `stopped` notifications. Lifecycle state updates now serialize state and callback delivery under the client lock, suppress non-terminal worker transitions once stop is set, and emit at most one stopped notification per start/stop cycle while preserving the initial explicit stop notification. Added regression coverage for late reconnecting and duplicate stopped callbacks. Source `9fb9bd05cae4115f044e1803f592aceaf9db1953` and `d7e58c0a7aee0dba22f91b0d8a3a83458c3fe0b5`; test `2791c18b101454b315aa83619aeb87670d1f4b29`. Tests/builds/compilation/browser checks remain deferred.

**2026-12-26 P1 OBS connection-manager transaction ownership — implemented, untested:** concurrent `reconcile()` calls could both capture the same previous client, release the manager state lock while stopping it, and then install replacements in completion order rather than request order. A concurrent `stop()` could similarly interleave with replacement installation. Added a dedicated re-entrant lifecycle lock around complete manager reconcile/stop transactions while retaining the existing rule that the state lock is not held during worker joins. Added a threaded regression that blocks the old client shutdown, races two reconciliations, and asserts replacement installation remains serialized in call order. This is connection ownership/lifecycle safety only; OBS event subscriptions and Core trigger semantics are unchanged. Source `692b32917a1018acbe49b834a780ce748a2215e7`; regression `e7d09328948fea38695047dc97e69044df11b64b`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS retired-generation event delivery guard — implemented, untested:** the event reader previously checked stop/socket/generation ownership under the client lock, released it, and only then invoked `on_event`. A concurrent stop or connection replacement could therefore overtake the check and allow an event from a retired socket to reach runtime routing. Delivery now occurs inside the same re-entrant ownership critical section as validation, serializing callback start with stop/reconcile ownership changes. Added a regression that verifies the callback executes while the ownership lock is held. A callback already in progress is allowed to finish before shutdown acquires the lock; no exactly-once or lossless delivery guarantee is implied. Source `098287322f824040634e47c5201c39c0f6eb277e`; regression `f899fd7decdd5d7de7445168df8876242bec53db`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS candidate cleanup after failed start — implemented, untested:** `OBSConnectionManager` previously cleared a candidate from its ownership slot when `client.start()` raised, but did not call `stop()`. A start implementation that partially launched a worker before raising could therefore leave an unowned OBS connection loop alive. The manager now clears candidate ownership, attempts bounded shutdown outside its state lock, and preserves the original start exception when cleanup succeeds. If cleanup also fails, it raises an explicit cleanup-unconfirmed error and records both exception classes in the bounded diagnostic. Added regression coverage for a partially-started candidate whose `start()` raises. Source `1a678155bf73315403fea0477e2dfda7857a61d0`; regression `1ff334878b0853cd81070342984044f2c6396baf`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS manager/client lock-order deadlock prevention — implemented, untested:** source audit of manager recovery paths found `OBSConnectionManager.state` and `snapshot()` held the manager lock while reading client-owned state; OBS lifecycle callbacks execute under the client lock and enter the manager, creating an inverse lock order and a potential deadlock. Manager accessors now capture the client reference and diagnostic value under the manager lock, then read client state/generation after releasing it. Reconnecting-state diagnostics likewise read client generation outside the manager lock. Added regression coverage asserting client state reads do not retain the manager lock. Source `760adf34fb8828d04d1755c3ea2b27c07c422841`; regression `c8f7e34df20f8529e8a9ed34586d1017a1a1faac`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS failed-start cleanup ownership retention — implemented, untested:** follow-up review found the previous cleanup fix cleared the manager's candidate reference before attempting `stop()`. If shutdown timed out or raised, the worker could remain alive but become unreachable for future cleanup retries. The manager now retains ownership of the failed candidate when cleanup cannot be confirmed, clears its fingerprint to force the next reconciliation through cleanup, and records bounded startup/cleanup exception diagnostics. A later `manager.stop()` or `reconcile()` can retry shutdown; successful cleanup clears the slot. Added regression coverage for first-attempt timeout followed by successful manager-level cleanup. Source `dace31da1f497fa1f571f368de3a71fcfe7545b7`; regression `f2090f51670717b9bcfc26444ee41a28214aa537`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS shutdown failure diagnostics — implemented, untested:** manager-level shutdown and replacement reconciliation now retain the existing client ownership on stop failure and expose a bounded `stop:<ExceptionType>` diagnostic. Successful retry clears the diagnostic when ownership is released. This makes timed-out shutdown visible rather than leaving a configured-but-stuck connection with stale/empty error state. Added regression coverage for manager stop timeout, retained ownership, successful retry and diagnostic clearing. Source `3f0edb7108564271474274d0784d623858415ef8`; regression `f4359cced9a00e944928c06584a1c4e0f008d12e`. Tests/builds/compilation/browser/live OBS checks remain deferred.

**2026-12-26 P1 OBS client construction diagnostics — implemented, untested:** a fresh manager lifecycle audit found that exceptions raised by `client_factory` after an old client had been retired left the manager without an actionable error. Candidate construction is now guarded; failures record bounded `create:<ExceptionType>` diagnostics and re-raise the original exception. A later successful installation clears the diagnostic. Added regression coverage for construction failure, unconfigured state, and successful recovery. Source `4ba793eac9895344da5b5252d37ca2842e726ab8`; regression `094f3fcd1c4e3a4822d4493d13a7bba699ac0915`. Tests/builds/compilation/browser/live OBS checks remain deferred.


**2026-12-26 P1 OBS interrupted socket setup cleanup — implemented, untested:** follow-up review found `_connect()` closed a partially configured socket only for `Exception`; `SystemExit`, `KeyboardInterrupt` or another `BaseException` during `settimeout()` could still leak the socket. The setup boundary now closes best-effort for `BaseException` while preserving the original interruption. Added a `SystemExit` regression asserting the socket closes. Runtime `f96a72b290b53e46373c748c9bb384821f0c2a09`; regression `73067742bf9bd63d0743ec9fbabea52e76b043e3`. Tests/builds/compilation/browser checks remain deferred.


**2026-12-26 P1 OBS cleanup interruption preservation — implemented, untested:** the partial-socket setup cleanup already handled process-control exceptions, but a second interruption raised by `connection.close()` could mask the original `settimeout()` failure. Cleanup now suppresses `BaseException` only within the best-effort close operation, then re-raises the original setup exception. Added regression where setup raises `SystemExit` and close raises `KeyboardInterrupt`, asserting the original failure is preserved. Runtime `f6d33c53d275d371ca620d9e3eb6aa3f8d45875e`; regression `75d21da402629bd6e0ac7fa420f29425ced1cffe`. Tests/builds/compilation/browser checks remain deferred.


**2026-12-26 P1 OBS socket-close interruption containment — implemented, untested:** lifecycle review found best-effort socket close operations in client shutdown and worker-finally cleanup caught Exception only. A socket wrapper raising KeyboardInterrupt or another BaseException could interrupt cleanup and prevent the worker from publishing its terminal stopped state. Centralized best-effort socket retirement now contains BaseException consistently across explicit stop, worker finalization and partial-setup cleanup, preserving the enclosing lifecycle flow. Added a regression that forces KeyboardInterrupt from socket close during worker finalization and checks the client reaches stopped with no owned socket. Runtime 946647ddda74e9a62798f222375305cc79609566; regression ec5d6a585271aa48dcc13fc4abb6842407f40047. Tests/builds/compilation/browser/live OBS checks were not run.
\n\n**2026-12-26 P0 Dockerfile COPY whitespace parsing — implemented, untested:** source review found the static Docker import inventory split instructions only on a literal space and required the instruction keyword at column zero. Dockerfile instructions may be indented and separated from arguments by tabs, so valid `COPY` instructions could be silently ignored. The parser now recognizes leading whitespace and arbitrary instruction/argument whitespace while retaining case-insensitive instruction matching. Added regression coverage for indented and tab-separated lowercase `copy` forms. Validator `e0a4e733e5b2529017b5af8af1ca107aa9f6739e`; regression `1c64fc002b3cee366047de53e2259e79d593ecac`. Tests were not run; static parsing still does not establish final-stage image contents or clean-container startup.\n

**2026-12-26 P0 Docker COPY continuation regression-fixture repair — implemented, untested:** re-reading the Docker import validator suite found the multi-line COPY fixture had lost its Dockerfile continuation backslash: it wrote an empty COPY line followed by a separate non-instruction line. The test therefore did not exercise the continuation handling it claimed to cover. Restored the backslash-newline in the Python fixture so the Dockerfile presents one continued instruction with all three source paths. Test fixture commit: 372a0e64061df1b56070df4f0593180a68e306d9. No tests were run; P0 still requires owner-authorized verification and clean-image acceptance.


**2026-12-26 P0 Docker COPY option-prefix parsing — implemented, untested:** source review found the static inventory discarded every shell-form COPY token beginning with `--`, even after the leading option prefix. A legitimate later source such as `--helper.py` could therefore be silently omitted from the inventory. Shell-form parsing now consumes only leading option tokens (including the separated `--from` value) and preserves subsequent source operands. Added a regression with a normal first source and a dash-prefixed transitive helper. Validator `8b5604c49d230b058967647e97b75a778698cea7`; regression `baa2404dfddd31cd0b32f0965f0139baf47d0bf6`; fixture line-ending correction `00bbbb55f7d6e9846ef98c012fad46de12badd6e`. Tests were not run. P0 remains open pending owner-authorized verification and clean-image acceptance; static parsing does not prove Docker build-context or final-stage contents.


**2026-12-26 P0 Docker wildcard COPY source coverage — implemented, untested:** static inventory review found `_is_copied()` treated every COPY source as a literal path or directory, so valid wildcard sources such as `helpers/*.py` could not satisfy imports actually copied by Docker. Coverage now also matches normalized module paths against Docker COPY source patterns using `PurePosixPath.match()`. Added a package-import regression for wildcard-copied Python files and corrected its fixture line endings. Validator `353920cda93be0187f0506fe3147d46f0fae8efa`; regression `4d25a6878f07d47198f6de842aeda0be2504bce8`; fixture correction `5128a7446c5a4f240fab390668eeafbe8724f3c8`. No tests were run. This remains a static approximation; Docker wildcard expansion, exclusions, context rules and final-stage contents still require actual image acceptance.


**2026-12-26 P0 comma-character-class glob regression accuracy correction — implemented, untested:** source review caught that the comma-glob regression used `[a,b]elper.py` while asserting it copied `helper.py`; that character class cannot match the leading `h`, so the test did not represent a valid coverage case. Corrected the fixture to `[h,a]elper.py`, which genuinely matches `helper.py` while retaining the comma needed to exercise the shell-glob/JSON-intent distinction. Test commit `1c8a06a9a9e1dd0285a253b6dc447791633af057`. No tests, compilation or Docker build were run; P0 acceptance remains pending.


**2026-12-26 P1 provider-neutral identity regression fixture correction — implemented, untested:** the provider contract suite's DEL-control-character case constructed `ViewerIdentity` with only three positional identity dimensions, omitting the required account ID/user ID pair. The call raised `TypeError` before exercising the intended `_bounded_text` validation, while the test expected `ValueError`. Corrected the fixture to provide explicit account and user identities so the regression reaches the shared text validator. No tests, compilation or runtime checks were run; P1 contract acceptance remains open.


**2026-12-26 P1 compatibility-provider viewer identity account scoping — implemented, untested:** the Streamer.bot adapter's active-viewer resolver constructed the shared `ViewerIdentity` without its required `account_id`. Every otherwise valid Twitch viewer result therefore failed contract construction and was silently skipped, making viewer resolution return not-found. The adapter now scopes the resolved immutable user ID to its registered Streamer.bot instance identity; regression assertions verify the account dimension and canonical key. This preserves separation between provider instance identity and platform user identity. No tests, compilation, build, browser or runtime checks were run; the broader provider-neutral contract requirement remains open.


**2026-12-26 P1 delivery identity regression alignment — implemented, untested:** the provider-neutral event contract deliberately stopped deriving delivery scope from `channel_id`; deduplication now requires an explicit `account_id`. Two older tests still asserted the superseded channel-scoped behavior and constructed events without an account, making the collision test compare `None` values and the channel-scope test expect distinct keys where the contract correctly returns no key. Updated coverage to verify canonical delimiter-safe keys with explicit account scope, channel independence, and fail-closed behavior when account identity is absent. No runtime source changed. Tests remain deferred; provider-neutral contract acceptance remains open.


**2026-12-26 P1 compatibility chat ambiguous-delivery correction — implemented, untested:** Streamer.bot compatibility chat previously classified `ConnectionError` and `TimeoutError` thrown after entering `SendMessage` as `retryable_failure`. The request may already have reached Streamer.bot before the transport failed, so retrying can duplicate a public message. These post-invocation transport failures now return `unknown`, matching the existing conservative handling of other request exceptions. The disconnected-before-request path remains `retryable_failure`, because no send was attempted. Added regression coverage for timeout and connection-loss ambiguity. Tests remain deferred; provider-neutral delivery acceptance remains open.


**2026-12-26 P1 Twitch chat HTTP delivery classification — implemented, untested:** native Helix chat previously grouped HTTP 429 and all 5xx responses as retryable. A 5xx response can occur after Twitch has accepted the message, so treating it as safely retryable could duplicate public chat output. HTTP 5xx now returns unknown with a fixed ambiguity diagnostic; HTTP 429 remains retryable_failure because it is an explicit rate-limit rejection. Added regressions for 500/502/503/504 ambiguity and 429 retryability, including response cleanup. No tests, compilation, build, browser or live Twitch checks were run. Retry scheduling/backoff remains the responsibility of the caller; this change only classifies delivery safety.


**2026-12-26 P1 Streamer.bot explicit chat rejection classification — implemented, untested:** the correlated WebSocket request layer previously raised an undifferentiated RuntimeError for both provider `status=error` replies and locally synthesized errors used when a connection drops. The adapter therefore classified a definitive provider rejection as `unknown`. Added a dedicated `StreamerBotRequestRejected` exception for actual correlated provider error replies, while marking locally synthesized pending-request failures as transport failures so they remain ambiguous. The compatibility chat adapter now maps only the typed provider rejection to `rejected`; timeout/disconnect and other failures remain `unknown`. Provider-supplied error text is not exposed. Added connection and adapter regressions. No tests, builds, compilation, browser or live Streamer.bot checks were run.


**2026-12-26 P1 compatibility-provider shutdown event admission — implemented, untested:** the event admission guard previously treated `connection_generation=None` as current even after `stop_event` had been set. Compatibility-provider callbacks do not always carry a connection generation, so a late callback during adapter disconnect could repopulate the queue after the shutdown drain. The next runtime start could then consume that stale event under its new session generation. Admission now rejects every callback once shutdown begins, while still allowing generation-less compatibility events during an active session. Added a regression proving late compatibility admission is rejected, the queue remains empty and stale-event diagnostics increment. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 Streamer.bot worker shutdown confirmation — implemented, untested:** `StreamerBotConnection.stop()` previously cleared its connected flag and joined the transport worker for a bounded timeout, but returned successfully even if the worker remained alive. `StreamerBotProviderAdapter.is_connected` reads only that cleared flag, so `ProviderRegistry.unregister()` could interpret the transport as stopped and remove its registration while the WebSocket worker still owned resources. Stop now raises a fixed retryable lifecycle error when the worker survives the join deadline; the registry therefore retains the adapter/identity for another Stop attempt. Added a regression using a worker that remains alive after join. No tests, builds, compilation, browser or live Streamer.bot checks were run.


**2026-12-26 P1 provider lifecycle callback generation fencing — implemented, untested:** provider lifecycle callbacks now carry a mandatory non-negative operation-generation token. The registry increments this generation whenever connect, disconnect or unregister begins, exposes the current generation for the registered adapter to capture at operation initiation, and rejects callbacks whose captured generation no longer matches. This closes the rapid retry race where a delayed REGISTERED callback from a failed disconnect could otherwise be accepted during a later connect and incorrectly publish the provider as stopped. Added a regression covering a failed disconnect, successful reconnect and stale prior-generation callback. Important remaining integration: any asynchronous adapter callback producer must capture the generation when its operation starts and pass that exact value unchanged; looking it up when the callback fires is not safe. Tests/builds/compilation were not run by owner direction. Source commit c1ab3ad22e8b5986edd600b992cad24dbddfba66; regression commit c866ece8d902d6d9e5fd9fcde1779a207c3dc75b.


**2026-12-26 P1 operation-bound lifecycle reporter factory — implemented, untested:** `ProviderRegistry.lifecycle_reporter()` now creates a callback permanently bound to the exact registered adapter, identity and operation-generation token. The returned callable forwards lifecycle states using that captured token; it never looks up a newer generation when invoked. Reporter creation fails closed if the supplied generation is already stale. Added regression coverage showing a reporter from a failed disconnect is rejected after a successful reconnect, and that stale reporters cannot be recreated. This provides the safe adapter integration seam, but Twitch and Streamer.bot callback producers are not yet wired to capture/use it; adapter-level lifecycle integration remains outstanding. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 Streamer.bot lifecycle callback generation propagation — implemented, untested:** `ProviderRegistry` now detects an optional `set_lifecycle_reporter` adapter hook and supplies a reporter bound to the exact operation generation before invoking connect/disconnect. `StreamerBotProviderAdapter` captures that reporter for the operation. Its connect worker receives a per-worker status callback, maps connecting/reconnecting/connected/disconnected states to provider lifecycle states, and retains the connect reporter for the lifetime of that worker; a later disconnect/reconnect cannot replace the callback already captured by an older worker. Disconnect publishes REGISTERED only after transport stop returns successfully. `StreamerBotConnection` scopes worker status notifications to the callback captured at start while preserving its originally configured status callback. Added adapter regressions for connected/reconnecting reporting and confirmed disconnect completion. Tests/builds/compilation/browser/live-provider checks remain deferred. Native Twitch lifecycle callback propagation remains outstanding.

**Follow-up correction — unregister lifecycle injection:** the same operation-bound reporter is now injected before `ProviderRegistry.unregister()` calls adapter disconnect, so shutdown callbacks are fenced by the unregister generation too. This closes the third lifecycle entry path; it does not change the remaining Twitch integration gap.

**2026-12-26 P1 Twitch EventSub lifecycle callback generation propagation — implemented, untested:** `TwitchEventSubWebSocketClient.start()` now accepts a worker-specific status observer and the worker retains it in thread-local context for every lifecycle transition, including reconnect handoffs and terminal exit. Notifications emitted by a retiring worker therefore keep the reporter captured when that worker started; they cannot consult or adopt a later operation's reporter. `NativeTwitchProviderAdapter` accepts the registry's operation-bound reporter, maps connected/connecting/reconnecting and terminal worker states into provider lifecycle contracts, and reports REGISTERED after `stop()` confirms shutdown. Status observer failures are isolated from lifecycle reporting. Added adapter regressions for captured worker reporting, reconnect state and successful disconnect completion. Tests/builds/compilation/browser/live-provider checks remain deferred.

**2026-12-26 P1 provider-neutral adapter delivery protocol completion — implemented, untested:** the runtime-checkable `ProviderAdapter` protocol previously described identity, connect/disconnect and capability discovery but omitted the shared outbound delivery operation, even though `DeliveryResult` and `OutboundMessage` were already defined and both native adapters implement `send_chat`. Added `send_chat(OutboundMessage) -> DeliveryResult` to the protocol and a structural conformance regression. The broader identity/event/capability/delivery/error/lifecycle/health contract checkbox remains open pending focused verification and end-to-end contract audit; no tests/builds/compilation were run.

**2026-12-26 P1 native Twitch event account-boundary enforcement — implemented, untested:** audited the EventSub normalizers and runtime mapper; current normalizers populate broadcaster account identity, but the adapter previously forwarded any callback object directly to runtime intake. Added a final adapter-owned admission boundary requiring a NormalizedEvent with provider twitch, platform twitch, and both authoritative account_id and channel_id equal to the adapter's verified broadcaster ID. Missing, cross-account, cross-channel and wrong-type callbacks are dropped before runtime intake. Added a regression covering missing account identity, mismatched account, mismatched channel and valid delivery. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 Streamer.bot compatibility event account ownership — implemented, untested:** the compatibility envelope has no authenticated platform account or channel identity, so the adapter must not infer one from event source/payload. It now stamps each normalized event with the immutable registered Streamer.bot instance ID as its provider-account scope, matching the existing account dimension used by compatibility viewer identities. Platform remains unknown, channel and delivery IDs remain absent, so no false platform/channel attribution or deduplication key is created. Regression asserts the event account matches the registered instance identity. Tests/builds/compilation/browser/live-provider checks remain deferred.

**2026-12-26 P1 compatibility event deduplication scope — implemented, untested:** compatibility normalized-event admission now carries the registered Streamer.bot instance scope beside the legacy event envelope, outside provider-controlled payload data. Runtime deduplication uses that trusted account scope for genuine event/message IDs, ignores payload-supplied provider delivery IDs on this path, and refuses timestamp/payload fingerprint fallback when no stable ID exists. This prevents same-ID collisions across local instances without inventing delivery identity or changing Core trigger payloads. Added policy/runtime regressions. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 provider teardown retry identity anchoring — implemented, untested:** runtime Stop previously called `ProviderRegistry.unregister(adapter.identity)`. The registry deliberately captures the identity at registration, but adapter identity is an extension-owned attribute and may later be mutated or become malformed; a teardown retry could then address the wrong key and strand the retained registration permanently. Added `identity_for_adapter()` to resolve the exact registration's captured identity by adapter object identity, and changed native Twitch and Streamer.bot Stop cleanup to use it before unregister/recheck. Added a registry regression proving lookup remains anchored to the registered identity after adapter identity mutation. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 retained-provider reconnect admission fence — implemented, untested:** a retained registration after failed or unconfirmed `disconnect`/`unregister` could still be passed to `ProviderRegistry.connect()`. That could start a replacement worker while the old provider transport remained live or uncertain. Lifecycle connect now fails closed while the previous teardown is still `disconnecting` or `error`; shutdown retry remains permitted, and reconnect becomes available only after authoritative teardown reaches `registered`. Added regressions for both thrown disconnect failure and asynchronous shutdown without terminal confirmation. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 provider lifecycle re-entry fence — implemented, untested:** per-account lifecycle serialization used `threading.RLock`, which serialized competing threads but allowed an adapter hook to synchronously re-enter `connect`, `disconnect` or `unregister` on the same thread. That could recursively invoke teardown or mutate lifecycle generation while an outer adapter operation was still active. Per-account guards now use non-reentrant locks and explicitly reject same-thread re-entry with a bounded `RuntimeError`; concurrent operations still serialize, and capability discovery uses the same guard. Added a regression where adapter `connect()` attempts nested unregister and confirms no nested disconnect occurs. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 provider capability snapshot lock isolation — implemented, untested:** capability discovery invoked adapter code while holding the per-account lifecycle lock, allowing a slow or re-entrant capability implementation to delay disconnect/unregister indefinitely. Capability inventories are now collected outside lifecycle locks; registry ownership is checked both before and after the adapter call, and stale results from replaced/unregistered adapters are discarded. Health diagnostics were already executed outside lifecycle locks and retain their post-call ownership check. Added a concurrency regression proving disconnect can complete while capability discovery is blocked. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 provider health snapshot generation consistency — implemented, untested:** `health_snapshot()` correctly called adapter diagnostics outside lifecycle locks and rechecked registration identity, but it could still combine diagnostics sampled before a disconnect/reconnect with registry health sampled afterward. Each snapshot now captures the lifecycle operation generation before invoking adapter code and discards adapter diagnostics if that generation changed before publication; the current registry health row remains available. Added a concurrency regression that blocks diagnostics, completes disconnect, then confirms stale `connected` transport detail is omitted beside the newer `registered` lifecycle state. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 provider lifecycle callback transition fencing — implemented, untested:** lifecycle reporters were already bound to adapter identity and operation generation, but a callback carrying the current shutdown generation could still publish `connecting`, `connected`, or `reconnecting`, overwriting `disconnecting` and potentially preventing a clean unregister confirmation. Callback admission now validates state against the active operation vocabulary: connect generations accept startup/connected/reconnecting/handoff/error states; disconnect and unregister generations accept disconnecting/registered/handoff/error states. Added regressions for cross-direction progress callbacks while retaining valid terminal shutdown confirmation. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 EventSub close-diagnostic regression coverage — added, unexecuted:** added adapter regressions for mixed-type sanitization, legacy scalar fallback, zero-count stale-field clearing, positive-count `UnknownError` fallback and diagnostics-reader `BaseException`; added ProviderRegistry regressions for consistent summaries, malformed/unsorted/duplicate/inconsistent lists and diagnostics-reader exceptions. These tests are intentionally not executed in functionality-first mode. Adapter/runtime behavior is unchanged; P1 verification remains deferred.


**2026-12-26 P1 Streamer.bot lifecycle callback input hardening — implemented, untested:** the compatibility adapter's asynchronous status callback now accepts only exact, non-empty strings within the existing 128-character status bound before applying lifecycle mapping. Previously a malformed value could reach `startswith()` or status consumers, and a string subclass could execute overridden behavior at this shared boundary; the transport callback wrapper swallowed resulting exceptions, silently losing status publication. Added regressions for `None`, non-string values, empty/oversized strings and string subclasses, plus a valid reconnect transition. No tests/builds/compilation/browser/runtime checks were run.


**2026-12-26 P1 stale lifecycle callback across unregister/re-register — regression added, unexecuted:** added a ProviderRegistry regression that captures an operation-bound reporter from an original adapter, unregisters it, registers/connects a replacement under the same ProviderIdentity, then delivers the old adapter's terminal `REGISTERED` callback. The callback must be rejected and replacement health must remain `connected`. Source audit confirms callback publication checks both exact registered adapter object and captured registration identity before accessing health. No runtime change was needed. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 lifecycle callback ordering within an operation generation — implemented, untested:** callback audit found that generation and operation-vocabulary checks alone still allowed delayed progress to overwrite a terminal state in the same generation. In particular, a late `CONNECTING` could regress an established `CONNECTED` state, and late `DISCONNECTING`/`HANDOFF` could reopen a shutdown after authoritative `REGISTERED`. ProviderRegistry now rejects those regressions while preserving valid reconnect/handoff progress before terminal confirmation. Added focused regression coverage for established-connect and completed-shutdown cases. No tests/builds/compilation/browser/live-provider checks were run.

2026-12-26 P1 reconnect-worker lifecycle generation audit — reviewed, no runtime change required: ProviderRegistry advances `operation_generation` for each registry-owned connect/disconnect/unregister operation, and each adapter worker captures the operation-bound reporter once when its worker starts. Streamer.bot's internal reconnect loop retains that same worker/reporter, while each socket session has a separate `_socket_generation` fence for receive, handshake, request and event ownership. A subsequent `start()` cannot overlap a live prior worker: it joins a stopping worker and fails if it remains alive. Twitch EventSub similarly retains one reporter in worker-local status context across reconnect/handoff attempts; `start()` rejects a stopping live worker, pending close workers, or retained sockets before creating a replacement. Therefore an earlier reconnect worker cannot adopt the reporter of a newer registry operation, and a replacement worker is admitted only after the previous worker has exited and transport cleanup is clear. No concrete lifecycle race was found in the audited paths; no runtime or test changes were made. Verification remains deferred; no tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 retiring-session event admission audit — reviewed, no runtime change required:** Streamer.bot event delivery is serialized by `_event_admission_lock`; `_emit_event()` validates the captured socket generation, active socket identity, connected state and acknowledged subscriptions while holding that admission fence through synchronous queue callback. Socket retirement/replacement takes the same lock before invalidating the generation, so an old-session callback either completes admission before retirement or is rejected afterward. Twitch EventSub's worker processes one socket/session at a time. During Twitch's explicit reconnect handoff, `_welcome()` may drain best-effort notifications from the old socket while the replacement is still awaiting its welcome; after the replacement welcome succeeds, the worker switches its active candidate, retires the old socket and serves only the replacement. Stop and notification admission share `_notification_lock`, preventing post-stop enqueue. Thus no retiring-session event can be admitted after the replacement session becomes active in the audited paths. No concrete defect or useful runtime change was found. No tests/builds/compilation/browser/live-provider checks were run; verification remains deferred.

**2026-12-26 P1 provider delivery deduplication/reconnect replay audit — reviewed, no runtime change required:** Native Twitch EventSub notifications carry the provider `message_id` into `NormalizedEvent.delivery_id`; `normalized_twitch_event_to_runtime()` preserves it in the runtime envelope and matching-provider `meta.delivery_id` together with the verified broadcaster `account_id`. The runtime's stable event-key builder uses that provider delivery ID only when provider metadata matches the event source, scopes it to the explicit account ID, and combines it with provider/event type before hashing. `_handle_event()` applies the bounded, lock-protected TTL dedupe before command/redeem/native-action dispatch; duplicate hits do not refresh retention and the cache is capped at 5,000 entries. Twitch's reconnect handoff is serial and the same runtime dedupe cache spans transport session changes, so a replayed delivery inside the configured dedupe window is suppressed across handoff. Streamer.bot compatibility events remain separate: they use provider-account scope and stable envelope identity where available, without pretending a transport session ID is a delivery ID. No concrete defect found; no runtime/test changes. Verification remains deferred; no tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 concurrent event admission/deduplication ordering audit — reviewed, no runtime change required:** Runtime queue admission intentionally does not reserve dedupe keys: producers validate/snapshot and enqueue under the FIFO admission condition, while one dedicated `_consume_events` worker executes handlers serially under `_event_execution_lock`. Every normal and compatibility event reaches `_handle_event()` on that consumer path; its `_is_duplicate_event()` performs atomic check-and-insert under `_event_dedupe_lock` before side-effect dispatch. Concurrent duplicate callbacks may both be admitted (including into bounded overflow), but cannot concurrently pass the dedupe fence or dispatch twice. Overflow admission preserves FIFO by routing later arrivals behind an existing overflow backlog; the consumer drains the primary FIFO before overflow, and admission prevents new primary inserts while overflow exists. Queue saturation can reject a delivery, which is an explicit loss/backpressure outcome rather than a duplicate-dispatch path. The dedupe cache remains a bounded, TTL best-effort fence: entries can age out or be evicted under >5,000 unique deliveries, so it is not durable exactly-once processing. No concrete concurrency/ordering defect found; no runtime/test changes. Verification remains deferred; no tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 shared actor identity serialization — implemented, untested:** the native Twitch adapter serialized the shared `ViewerIdentity` as camelCase (`accountId`/`userId`), while Native Actions' user-global variable boundary requires the canonical snake_case dimensions (`account_id`/`actor_id`). As a result, verified Twitch actors could not access account-scoped user-global variables even though the provider identity key was present. The adapter now emits the exact shared runtime shape; focused mapper assertions cover provider, platform, account, actor, and canonical key. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 native Twitch chat-to-Native-Actions dispatch — implemented, untested:** the native Twitch adapter normalized `channel.chat.message` into the runtime's compatibility `ChatMessage` envelope, but `_handle_event()` only routed that envelope to command/redeem processing and AI replies. It never forwarded the native chat event to `NativeActionService`, despite the trigger router explicitly supporting `chat.message` and `chat.command`. The runtime now dispatches a provider/account/actor-scoped `NormalizedEvent` with the EventSub delivery ID and message/user fields, under the existing runtime safety-generation check. This enables native chat triggers without changing Streamer.bot compatibility-event behavior. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 native Twitch chat trigger payload alignment — implemented, untested:** the native EventSub chat-to-Native-Actions bridge populated `NormalizedEvent.data.message`, while the shared trigger router evaluates `chat.message` substring filters and `chat.command` tokens from `data.text`. Consequently, native Twitch chat actions could dispatch but never match either chat trigger type. The runtime now supplies the canonical `text` field alongside the existing `message` compatibility field, preserving user/account/delivery metadata and existing consumers. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 native Twitch command-trigger grammar alignment — implemented, untested:** command/redeem dispatch admits only bang-prefixed ASCII command names (`![A-Za-z0-9_-]{1,120}`) and resolves them against account-scoped saved command profiles. Native Actions `chat.command` matching previously accepted arbitrary first tokens and command labels outside that grammar, so a trigger could fire for text that the command pipeline would reject. The shared router now validates both configured labels and incoming first tokens against the same grammar while retaining configured case-sensitivity behavior. Focused regression cases were added; no tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 native Twitch command actor boundary — implemented, untested:** native Twitch chat-command resolution already scoped saved profiles to the verified broadcaster/channel ID, but it admitted events without a valid actor ID. Such events could reach permission and per-user cooldown gates with an empty identity. The resolver now requires a numeric EventSub actor ID and validates the bounded role vocabulary before queue admission. Missing/malformed actors and roles fail closed. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 command permission provenance — implemented, untested:** native Twitch chat-command badge permissions are now accepted only for the active native Twitch session, matching the configured broadcaster account, with a numeric actor ID and bounded known role list. Non-command contexts, disconnected/stale sessions and cross-account contexts fail closed. Reward permissions continue to use authenticated Helix role resolution. Verification deferred.


**2026-12-26 P1 Twitch chat role normalization — implemented, untested:** the native EventSub-to-runtime chat mapper previously passed arbitrary role strings through unchanged. It now accepts only the bounded supported vocabulary (`broadcaster`, `moderator`, `vip`, `subscriber`, `founder`), canonicalizes ordering and removes duplicates. Missing roles remain empty and grant no privilege. Verification deferred.


**2026-12-26 P1 EventSub badge provenance — implemented, untested:** native chat role extraction now maps only provider badge sets for subscriber/moderator/VIP/founder; broadcaster authority is derived exclusively from the authenticated chatter and configured broadcaster IDs, never from a badge. Badge IDs are validated before use. Verification deferred.


**2026-12-26 P1 founder permission implication — implemented, untested:** Twitch `founder` badge now satisfies subscriber-level command permission, alongside subscriber/moderator/broadcaster. It does not grant VIP or moderator permissions. Verification deferred.


**2026-12-26 P1 Native Actions role projection — implemented, untested:** the chat action-variable projection now accepts only a bounded list of known Twitch role strings before mapping Streamer.bot-compatible numeric roles. Malformed values (including a bare string such as `moderator`) safely project as viewer instead of gaining elevated role through substring membership. Founder remains subscriber-level and does not imply VIP. Verification deferred.


**2026-12-26 P1 Native Actions chat identity scope — implemented, untested:** Twitch chat identity projection now requires numeric actor and broadcaster IDs and exact agreement between the EventSub broadcaster ID and normalized channel scope. Invalid/mismatched identity suppresses identity fields and elevated role evidence; broadcaster role additionally requires actor ID to equal broadcaster ID. Verification deferred.


**2026-12-26 P1 Native Actions reward identity scope — implemented, untested:** Twitch reward-redemption compatibility variables now require bounded numeric actor/broadcaster IDs and broadcaster equality with normalized channel scope. Invalid identity suppresses user/broadcaster identity variables while retaining independently validated reward metadata. Verification deferred.


**2026-12-26 P1 Native Actions follow/subscription/raid identity scope — implemented, untested:** follow and subscription broadcaster identity now requires broadcaster/channel scope equality; user identity additionally requires bounded numeric actor ID. Raid destination must match channel scope and source identity must be numeric before projection. Anonymous subscription gift events retain valid broadcaster/reward context without fabricating a user. Verification deferred.


**2026-12-26 P1 Twitch EventSub identity scope correction/completion — implemented, untested:** corrected follow/subscription/raid identity gates to validate raw IDs before projection (including the ID fields themselves), and applied equivalent broadcaster/channel validation to ad-break and stream lifecycle projections. Ad-break requester identity requires a bounded numeric requester ID and valid broadcaster scope. Verification deferred.


**2026-12-26 P1 Twitch chat identity fail-closed refinement — implemented, untested:** invalid actor/broadcaster scope now suppresses `userType` and the role compatibility field as well as identity IDs/names and elevated role evidence. Valid chatters without elevated badges retain viewer role. Verification deferred.


**2026-12-26 P1 EventSub numeric identity boundary — implemented, untested:** introduced a shared bounded decimal Twitch account-ID validator and applied it to follow, subscription, raid, ad-break broadcaster/requester and stream broadcaster normalization. Malformed provider IDs are rejected before normalized events are published. Verification deferred.


**2026-12-26 P1 Twitch chat/reward identity validation — implemented, untested:** chat broadcaster, chatter and configured bot IDs now require bounded decimal Twitch IDs; reward redemption broadcaster and redeemer IDs receive the same validation. Invalid identity envelopes are rejected before normalization. Verification deferred.


**2026-12-26 P1 Twitch subscription builder identity boundary — implemented, untested:** follow subscriptions require bounded decimal broadcaster and moderator IDs; raid, stream-lifecycle and ad-break subscriptions require bounded decimal broadcaster IDs. Opaque WebSocket session IDs retain bounded safe-text validation. Follow notification broadcaster scope is validated before normalization.


**2026-12-26 P1 EventSub reconciliation scope — implemented, untested:** desired and inventory conditions now validate nested `*_user_id` values as bounded decimal Twitch IDs. Current-session subscriptions outside desired type/condition families are explicitly reported as unrelated rather than silently omitted. Session IDs remain opaque bounded safe text.


**2026-12-26 P1 EventSub create contract — implemented, untested:** subscription creation now validates the outgoing type/version/condition/transport envelope before network I/O, validates nested Twitch account IDs, and rejects malformed response subscription IDs or account conditions in addition to exact type/version/condition/session matching.


**2026-12-26 P1 EventSub inventory validation — implemented, untested:** paginated inventory now bounds page size and status/type/version/ID/cursor fields, rejects duplicate subscription IDs across pages, validates nested Twitch account IDs and transport-method/session consistency, and rejects unexpected pagination fields or malformed cursors.


**2026-12-26 P1 reconciliation retry isolation — implemented, untested:** EventSub 409 conflict retries are now budgeted independently per desired subscription, so contention on one event family cannot consume the retry allowance for later subscriptions in the same reconciliation batch. Aggregate recovered-conflict diagnostics remain available.


**2026-12-26 P1 reconciliation outcomes — implemented, untested:** `reconcile_subscriptions()` now returns a per-desired-subscription `outcomes` ledger distinguishing already matched, newly created, recovered after a provider conflict, and still missing. A conflict is classified as recovered only from an exact enabled inventory match; ambiguous classification fails closed.



**2026-12-26 P1 optional EventSub partial recovery — implemented, untested:** optional subscription setup now consumes the reconciliation outcome ledger per exact type/version/condition. Confirmed contracts are retained and never resubmitted; only an explicitly `missing` contract receives one bounded retry. Permanent failures remain isolated to that event type, while authentication, transient and shutdown failures still abort session setup. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 EventSub reconnect handoff reconciliation — implemented, untested:** after a replacement WebSocket receives its welcome, the client now reconciles required and optional subscription contracts against the new session before retiring the old socket. Twitch-transferred subscriptions are confirmed from inventory; missing contracts are restored through existing bounded reconciliation, and optional failures retain per-type isolation. A failed required reconciliation does not publish the replacement as connected. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 chained EventSub reconnect recovery — implemented, untested:** reconnect URLs carried forward when a replacement requests another handoff before welcoming now enter the normal subscription-reconciliation phase after their eventual welcome. The worker no longer marks such a session connected merely because the URL was a reconnect URL; required chat and optional families are reconciled first. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 EventSub handoff diagnostics — implemented, untested:** diagnostics now expose bounded handoff failure counts and the last exception class (never provider text), plus current optional and broadcaster subscription capability status. A successful handoff clears the prior failure class; failed handoffs retain it while the worker falls back to a fresh session. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 live optional EventSub recovery — implemented, untested:** the WebSocket serve loop now periodically retries only optional event types recorded as unavailable, without restarting the transport or resubmitting successful siblings. Desired contracts are retained per family/session; per-event state is preserved in diagnostics and merged after repair. Retry cadence is bounded to 30 seconds. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 optional EventSub retry controls — implemented, untested:** live-session recovery now starts after 30 seconds, then uses exponential delays (60, 120, 240, 480 seconds) and stops after five failed repair attempts per event type. Successful recovery clears that event's retry state. A new EventSub session resets retry budgets and re-evaluates desired contracts. Retry status/attempt counts are included in diagnostics. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 operator-triggered optional EventSub retry — implemented, untested:** added `retry_optional_subscriptions(family=None, event_type=None)`. It validates the active session and optional family/event selectors, resets retry budget only for currently unavailable contracts, and wakes the WebSocket worker to perform provider reconciliation on its own thread. Revocations are now recorded per event type and enter the normal bounded retry schedule. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 dashboard-callable EventSub retry API — implemented, untested:** added authenticated `POST /api/v1/twitch/eventsub/retry` with optional `family` and `event_type` selectors. Request fields are strictly validated, calls flow through HeadlessRuntime and NativeTwitchProviderAdapter to the live WebSocket worker, and responses distinguish inactive sessions/unknown families/invalid selectors. Successful scheduling emits a bounded audit event. The API only schedules work; it does not perform provider calls on the request thread or restart Twitch. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 EventSub recovery dashboard — implemented, untested:** native Twitch EventSub diagnostics are now included in the runtime snapshot and adapter health response, including per-family/per-event availability, retry state, handoff failures and broadcaster subscription status. Added a Stream workspace panel showing unavailable event types with individual retry, family retry and retry-all controls backed by the authenticated retry API. App asset cache key updated. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 live EventSub dashboard freshness — implemented, untested:** confirmed the existing authenticated `/api/v1/events` SSE stream already publishes changed runtime snapshots and the browser applies them through `renderRuntime`, which updates the EventSub panel without waiting for the five-second dashboard polling cycle. Added an explicit last-snapshot-received timestamp and live-stream explanation beside the EventSub status, and refreshed the app asset cache key. No tests/builds/compilation/browser checks were run.


**2026-12-26 P1 EventSub revocation lifecycle isolation — implemented, untested:** revocation frames now update only the affected optional contract (or required chat contract), preserve the live socket for non-authentication revocations, and record a bounded 32-entry history with status/family metadata. Only `authorization_revoked` terminates the EventSub session. `beta_maintenance` optional contracts enter bounded automatic recovery; permission/configuration removals remain visible and manually retryable instead of causing repeated provider calls. New sessions reset revocation health. Adapter/runtime diagnostics and dashboard now expose required-chat health and recent revocations. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 required Twitch chat subscription recovery — implemented, untested:** the active EventSub worker now retains the exact required chat contract and supports a manual retry selector alongside optional-family retries. The retry is scheduled onto the WebSocket worker, reconciles the desired contract against the current session, confirms exactly one matching subscription, and publishes recovered/unavailable state. Failures use bounded exponential backoff (five attempts); auth/transient/shutdown conditions retain existing transport handling. Added authenticated API `required_chat: true`, runtime/adapter forwarding, audit metadata, and dashboard status/retry control. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 required-chat local recovery refinement — implemented, untested:** required chat subscription retry now treats transient provider/API failures as contract-local failures and schedules bounded backoff instead of propagating them into the WebSocket worker's transport reconnect loop. Required-chat `beta_maintenance` revocations now automatically schedule recovery; permission/configuration revocations remain manual. Authentication and shutdown errors retain terminal handling. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 coordinated EventSub retry scheduler — implemented, untested:** the live WebSocket worker now checks required-chat and optional-contract retry deadlines independently and dispatches one recovery unit per scheduler turn. When both queues are due, turns alternate; optional recovery processes one family per turn rather than sweeping every family in one blocking pass. This bounds queue monopolization while keeping all provider reconciliation serialized on the owning worker. Retry checks are scheduled at one-second intervals and manual wakeups remain supported. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 EventSub scheduler observability — implemented, untested:** runtime diagnostics now publish queued required/optional recovery counts, seconds until each queue's next retry, and bounded scheduler fairness counters (required runs, optional runs, both-queue alternations, last selected queue). The provider adapter preserves this bounded snapshot and the dashboard diagnostics render it alongside existing per-contract retry state. Updated the app cache key. No tests/builds/compilation/browser/live-provider checks were run.


**2026-12-26 P1 per-subscription EventSub retry controls — implemented, untested:** runtime diagnostics now expose bounded per-event retry state with family/type, attempts, status and seconds until retry. The provider adapter forwards the details. Dashboard event rows show live countdowns, retry attempt state and individual retry buttons, while disabling recovery actions when the EventSub session is not connected. Existing family-wide and retry-all controls remain. Dashboard asset cache key updated. No tests/builds/compilation/browser/live-provider checks were run.


- P1 Twitch EventSub: added a bounded per-session recovery history for optional subscription repairs; records event family/type, recovered/failed outcome, attempt and sanitized reason, retaining the latest 32 entries. Exposed through runtime diagnostics and dashboard.


- P1 Twitch EventSub: dashboard recovery history now supports all/recovered/failed filtering and each subscription row shows its latest recovery outcome.

**2026-12-26 P1 EventSub recovery history across reconnects — implemented, untested:** recovery outcomes now feed both the existing 32-entry session history and a separate 128-entry process-lifetime archive that survives fresh EventSub sessions. Records include a wall-clock `recorded_at` alongside the monotonic scheduler timestamp. Runtime diagnostics expose the archive separately; process restart naturally resets it. No tests/builds/compilation/browser/live-provider checks were run.

**2026-12-26 P1 EventSub recovery history dashboard scope — implemented, untested:** the recovery history panel can now switch between the active session's 32 entries and the process-lifetime archive of up to 128 entries across reconnects. Archive timestamps use wall-clock `recorded_at` where available; outcome filtering remains available in either scope. No tests/builds/browser checks run.

2026-12-26 P1 EventSub recovery session generations — implemented, untested: each successful session subscription setup advances a process-local generation; recovery records retain that generation across reconnects and dashboard history labels records with the originating session number. No tests/builds/browser checks run.

2026-12-26 P1 EventSub recovery duration metrics — implemented, untested: each optional recovery record now includes elapsed reconciliation duration in milliseconds, measured with the monotonic runtime clock; dashboard history formats it as milliseconds or seconds. No tests/builds/browser checks run.

- Native Twitch EventSub dashboard now summarizes selected-scope recovery attempts, recovered/failed totals, success rate, and average available recovery duration; outcome filtering affects the history list, not the summary.

- EventSub recovery history now compares the latest ten valid outcomes with the preceding ten, showing success-rate movement and average-duration change when comparable samples exist.


- EventSub dashboard now shows per-event recovery attempts, recovered/failed totals, success rate, average valid duration, and latest outcome/duration in the selected session or lifetime scope.

- EventSub dashboard family cards now include aggregate recovery attempts, outcomes, success rate, average valid duration, and latest result for the selected history scope.

- Native Twitch EventSub status row now surfaces selected-scope optional recovery attempts, success rate, and average valid duration alongside connection and required-chat status.

- EventSub overall recovery indicator now includes the latest consecutive recovered/failed outcome streak for the selected history scope.


**2026-12-26 EventSub family recovery streak — implemented, untested:** each subscription-family card now reports its latest consecutive recovered/failed streak, calculated from valid records for that family in the selected session/lifetime scope. Other families' records do not interrupt the streak. Verification remains deferred.


**2026-12-26 EventSub per-event recovery streak — implemented, untested:** individual subscription rows now show the latest consecutive recovered/failed streak for that exact family and event type in the selected session/lifetime scope. Other event types do not interrupt the streak. Verification remains deferred.


**2026-12-26 EventSub recovery streak trends — implemented, untested:** family and per-event streak indicators now compare the current consecutive outcome run with the immediately preceding opposite-result run in the selected history scope, showing direction and run-length delta. A comparison is omitted when no prior run exists. Verification remains deferred.


**2026-12-26 Overall EventSub streak trend — implemented, untested:** the overall optional-recovery status summary now compares its current consecutive outcome streak with the immediately preceding opposite-result run, showing direction and run-length delta. The summary title includes the prior run details. Verification remains deferred.


**2026-12-26 EventSub history streak trend — implemented, untested:** the recovery history panel now displays the current consecutive outcome streak, its outcome, and the immediately preceding opposite-result run with direction and run-length delta where available. It follows the selected session/lifetime scope and is independent of the history outcome filter. Verification remains deferred.


**2026-12-26 EventSub grouped streak history — implemented, untested:** the recovery history panel now includes per-family and per-event streak summaries, showing attempts, current consecutive outcome run, and the preceding opposite-result run with movement indicator. The breakdowns use the selected session/lifetime scope, are independent of the visible outcome filter, and are capped at twelve groups each. Verification remains deferred.


**2026-12-26 EventSub grouped history controls — implemented, untested:** family and event streak breakdowns now have independent text search, outcome filters, sorting by attempts/streak/name, and Top 12/Top 24/Show all limits. Counts update as controls change. Verification remains deferred.


**2026-12-26 EventSub recovery date-range filtering — implemented, untested:** the history panel now supports All available, Last 24 hours, Last 7 days, and Last 30 days. The selected range filters summary metrics, streak trends, grouped family/event breakdowns, and individual history entries. Selection is retained across runtime rerenders; records without usable timestamps are excluded from bounded ranges. Verification remains deferred.


**2026-12-26 EventSub consecutive-period comparison — implemented, untested:** bounded date ranges now compare the selected current period with the immediately preceding equal-length period. The dashboard reports attempt counts, success-rate percentage-point movement, and average-duration movement where both periods have valid samples. All-history mode prompts users to select a bounded range. Verification remains deferred.


**2026-12-26 Grouped EventSub period comparisons — implemented, untested:** family and exact event streak rows now compare selected-period attempts, success-rate percentage-point movement, and average duration against the immediately preceding equal-length period. Comparisons are enabled for bounded date ranges and clearly report absent prior-period data. Verification remains deferred.


**2026-12-26 Individual EventSub history period context — implemented, untested:** each individual recovery record now includes exact event-type context for the selected period: attempt count and success-rate movement versus the preceding equal-length period, plus current-versus-previous average duration when samples exist. Missing previous event data is stated explicitly. Verification remains deferred.


**2026-12-26 EventSub recovery CSV export — implemented, untested:** the history panel now exports individual recovery records as UTF-8 CSV with BOM, using the active session/lifetime scope, date range, and outcome filter. Export includes recorded time, result, family, event type, attempt, session generation, duration, and reason. Empty result sets disable export; generated object URLs are revoked after download. Verification remains deferred.


**2026-12-26 EventSub recovery JSON backup/restore — implemented, untested:** history panel supports versioned JSON export and validated JSON import (1 MB/128-record limits). Imported records are sanitized and displayed as a browser-local overlay alongside live server history; import never mutates the server archive. CSV and JSON exports honor active scope/date/outcome filters. Verification remains deferred.
\n\n**2026-12-26 Persistent imported EventSub history — implemented, untested:** validated imported recovery records now persist in browser localStorage across page reloads. Re-import replaces the existing imported set; a dedicated clear control removes only browser-imported records after confirmation. Storage errors degrade to page-session-only behavior with a visible notice. Live server history remains untouched. Verification remains deferred.\n

**2026-12-26 EventSub recovery provenance — implemented, untested:** live server records and browser-imported records now carry explicit internal provenance. The history panel labels each row as Live server or Imported, reports available source counts, and filters the entire dashboard (metrics, trends, grouped streaks, period comparisons, and exports) by Live + imported, Live server, or Imported only. Provenance is attached in the dashboard view and does not alter server records or exported source payloads. Verification remains deferred.


**2026-12-26 EventSub import duplicate handling — implemented, untested:** JSON import now offers Merge and skip duplicates (default) or Replace imported history. Duplicate identity uses timestamp, outcome, family, event type, attempt, and session generation. Merge preserves existing imported records, skips matching incoming records, sorts chronologically, and enforces the 128-record cap with an import notice describing duplicates and trimmed records. Live server history remains unchanged. Verification remains deferred.


**2026-12-26 EventSub import preview — implemented, untested:** before applying an import, the dashboard now presents a confirmation preview with import mode, file record count, recovered/failed breakdown, earliest/latest timestamps, family list, duplicate estimate, new-record count, final retained count, and cap-truncation count. Cancelling leaves browser-local imported history unchanged. Verification remains deferred.


**2026-12-26 Selective EventSub recovery import — implemented, untested:** JSON import now prompts for comma-separated family, event-type, and outcome selections, with * selecting all available values. The import preview and duplicate/retention calculations operate on the selected subset; cancelling any selection or choosing a combination with no records aborts without changing imported history. Verification remains deferred.


**2026-12-26 EventSub import selection dialog — implemented, untested:** replaced sequential text prompts with a dashboard-native modal selection dialog. Families, event types, and outcomes are displayed as checkbox groups with Select all/Clear controls, all preselected. Users can review selected records or cancel; each group requires at least one selection. Existing preview, duplicate detection, merge/replace, and persistence continue after selection. Verification remains deferred.


**2026-12-26 EventSub import preview dialog — implemented, untested:** replaced the text-based confirmation with a dashboard-native modal preview. It presents file/mode context, selected record totals, recovered/failed counts, date range, families, event types, selected outcomes, duplicate count, additions, final retained count, and truncation count. Explicit Import/Cancel actions gate persistence; live server history remains unchanged. Verification remains deferred.


**2026-12-26 EventSub import dialog UX:** Native import scope/preview dialogs use labelled/described dialog semantics, explicit cancel handling, predictable initial focus, responsive layouts, scroll-safe sizing, readable preview metrics and visible keyboard focus. Mobile actions stack for touch use.


**2026-12-26 EventSub import scope dialog UX:** Selective family/event/outcome chooser uses accessible labelled dialog semantics, grouped fieldsets, live validation, predictable focus, Escape cancellation, responsive checkbox grids and touch-friendly bulk-selection controls.


- EventSub recovery JSON import now reports validation failures, successful merge/replace counts, duplicate skips, retention trimming and browser-storage fallback through an accessible dashboard-native status notice instead of a browser alert.


- Clearing browser-imported EventSub recovery history now reports the number of records cleared and warns if browser storage cannot be removed (including that records may reappear after reload); live server history remains untouched.


**2026-12-26 EventSub recovery export usability:** CSV and JSON exports share the exact active scope, provenance source, date-range and outcome-filtered record set. Filenames encode those filters and export date; JSON metadata records provenance. The dashboard displays the selected record count and announces successful export preparation accessibly.


**2026-12-26 EventSub recovery-history search:** Added a persistent-in-view search across family, event type, reason, outcome and provenance. Search composes with existing scope, date, source and outcome filters; empty states, export counts and JSON metadata reflect the matching set.
- EventSub recovery history now filters by subscription family and event type; event choices follow the selected family, and CSV/JSON exports retain the exact filtered records and identify both selections.
- EventSub recovery history can be sorted newest/oldest, by longest/shortest recovery duration, or highest/lowest attempt; sort order is included in JSON export metadata.

**2026-12-26 EventSub recovery-history pagination:** Added configurable 10/25/50/100-record pages with previous/next navigation, bounded page state, and a visible range/count indicator. Pagination affects the dashboard list only; CSV and JSON continue to export every filtered record, and JSON metadata records the selected page size.

**2026-12-26 Grouped EventSub streak pagination:** Family and family/event streak breakdowns now paginate independently with 10/25/50/show-all page sizes, previous/next controls, range indicators and per-breakdown page state. Search, outcome and sort changes reset the relevant page; shrinking results clamp the page.

- Grouped EventSub recovery streak breakdowns support filtered CSV and JSON exports across all matching groups, independent of pagination.

- Grouped recovery streaks show recovered/failed totals, success rate, and average/median/minimum/maximum recovery durations; CSV/JSON exports include the expanded metrics.

- EventSub recovery history includes an accessible SVG trend chart showing success rate over time alongside relative attempt volume, respecting the active date range and source filters.

- EventSub recovery trend chart now switches between success rate, failure rate and average valid recovery duration; attempt-volume bars remain visible and metric selection survives dashboard refreshes.

- EventSub recovery trend now supports hourly, daily and weekly bucket granularity. The selection persists across dashboard rerenders; bucket spacing and bar widths adapt to the selected interval and active date range.

- EventSub recovery trend bars and data points now expose keyboard-focusable, hover/click tooltips with exact bucket boundaries, attempts, recovered/failed counts and rates, average duration and sample count. A live status line mirrors the selected bucket details.

- Added CSV and JSON exports for the currently filtered EventSub recovery trend. Exports include every displayed time bucket, exact interval boundaries, attempts, recovered/failed counts and rates, average valid duration and sample count; JSON records active date/source/family/event/outcome/search/metric/granularity filters.

- Added EventSub recovery period comparison: fixed 24h/7d/30d views compare the active window with the immediately preceding equal-length window, showing attempts, recovered/failed totals, success/failure rates, average valid duration and percentage-point/millisecond changes. All existing source/family/event/outcome/search filters apply to both periods; all-history mode explains how to enable comparison.

- Added custom EventSub recovery-history date filtering with inclusive local start/end dates. Custom windows compare against the immediately preceding equal-length period, and the trend chart uses the exact selected boundaries; invalid or incomplete dates show guidance instead of misleading results.

- Added independent custom comparison dates for EventSub recovery history. Operators can select a second inclusive date window separately from the primary range; the dashboard reports its attempt/outcome totals, success/failure rates, average valid duration and deltas against the primary period. Selection persists across rerenders.

- Added CSV/JSON export for primary-versus-independent-custom EventSub recovery period comparisons. Exports include both period boundaries, attempt/recovered/failed totals, success/failure percentages, average valid duration and sample count; JSON records active history filters and comparison dates. Export remains disabled until comparison dates are valid.

- Added an accessible paired-bar comparison chart for primary and independently selected EventSub recovery periods. It visualizes success rate, failure rate and average recovery duration with independent per-metric scales, labels, and a text explanation; invalid comparison dates show a clear placeholder.

- Replaced static period bars with a selectable historical trend comparison. Operators can switch success rate, failure rate or average recovery duration; the chart overlays primary and comparison periods across 12 normalized intervals, with keyboard-focusable points and exact interval tooltips. Selection persists across rerenders.

- Added trend anomaly detection for primary and comparison EventSub periods. Failure spikes (at least 50% and 20 percentage points above the period median), success drops (at most 50% and 20 points below median), and duration spikes (at least 2× median and 1,000ms higher) are marked and listed. Detection requires at least three attempts; duration additionally requires three valid duration samples. Thresholds are calculated independently per period.


**2026-12-26 P1 bulk-start shutdown rejection visibility — implemented, untested:** `connect_all()` previously returned an empty mapping when registry-wide shutdown was already active, making a deliberately fenced startup indistinguishable from an empty provider registry. It now returns `failed:RegistryShuttingDown` for every provider in the captured registry snapshot and does not invoke adapters. Added a regression covering multiple registered providers and unchanged lifecycle health. Focused test not run in this remote-edit session.


- [x] Bind native Twitch redemption sync and fulfil/cancel responses to the currently selected reward, preventing late requests from overwriting another reward's UI state.

- [x] Bind native Twitch reward-event connection status polling to the newest request so late success/error responses cannot replace fresher connection state.

- [x] Corrected the native reward connection poll ownership token declaration; strict-mode polling now has initialized request state, covered by the existing focused contract test.

- Native Twitch redemption list selection invalidation hardened.

- Hardened native raid source-channel trigger filter validation.

- Bounded native action trigger filter lengths.

 
**2026-12-26 Native chat role filters — implemented, untested:** chat-message triggers can require one or more authoritative Twitch roles (broadcaster, moderator, VIP, subscriber or founder). All configured roles must be present; missing/malformed role evidence and invalid/duplicate selections fail closed. Trigger catalogue exposes a multi-choice field. Focused test added; not executed in this remote-edit session.

- Native chat-command triggers now share the authoritative multi-role filter supported by chat-message triggers; added a focused command-role regression test (not executed).


**2026-12-26 Native chat role exclusions — implemented, untested:** chat-message and chat-command triggers can exclude users carrying any selected Twitch role, independently or alongside required-role filters. Missing/malformed role evidence and invalid/duplicate selections fail closed. Trigger catalogue exposes exclusion multi-choice fields. Focused regression added; not executed.


**2026-12-26 Native chat message sizing filters — implemented, untested:** `chat.message` triggers support inclusive minimum/maximum character and whitespace-delimited word counts. Bounds are validated (0–4096 characters, 0–2048 words), reversed ranges and malformed/missing authoritative message text fail closed. Trigger catalogue exposes all four integer fields; focused boundary/validation regression added. Tests not executed in this remote-edit session.


**2026-12-26 Native chat prefix/suffix matching — implemented, untested:** chat-message triggers now support case-insensitive `message_starts_with` and `message_ends_with` filters, composable with contains/length/word filters. Invalid, empty or oversized selectors fail closed; catalogue fields and focused regression added. Tests not executed.


**2026-12-26 Native chat exact/exclusion filters — implemented, untested:** chat-message triggers now support case-insensitive exact-message matching and negative substring matching. Both compose with existing positive text selectors and message-size constraints; empty, malformed and oversized selectors fail closed. Catalogue and focused regression coverage added. Tests not executed in this remote-edit session.

**2026-12-26 Native chat-command argument filter — implemented, untested:** command triggers can require a case-insensitive substring in the text following the command token. Argument matching composes with exact command and role filters; invalid/empty/oversized selectors fail closed. Trigger catalogue and focused regression added. Tests not executed.

**2026-12-26 Native chat-command argument structure — implemented, untested:** command triggers support inclusive minimum/maximum argument counts and zero-based positional argument equality. Position filters require both index and expected value; invalid ranges, indices and values fail closed. Catalogue fields and focused regression coverage added. Tests not executed in this remote-edit session.


**2026-12-26 Native chat-command aliases — implemented, untested:** command triggers now accept up to 25 unique command names through a new `commands` list while preserving the legacy singular `command` field. Alias matching respects case sensitivity and composes with argument-count and positional filters; ambiguous singular+plural configuration, malformed names, duplicates and oversized lists fail closed. Trigger catalogue and focused regression tests updated; tests not executed in this remote-edit session.


**2026-12-26 Native chat-command argument text selectors — implemented, untested:** command triggers now support exact, prefix and suffix matching of the complete argument string, alongside the existing substring selector. Selectors are case-insensitive, composable with aliases and positional/count filters, and reject empty, non-string or oversized values. Trigger catalogue and focused positive/negative/validation tests updated; tests not executed in this remote-edit session.


**2026-12-26 P1 Twitch reward broadcaster identity canonicalization — implemented, untested:** native reward admission now enforces ASCII decimal broadcaster IDs at the service boundary, matching chat-command admission. Unicode decimal lookalikes can no longer enter reward profile identity resolution. Added a regression for a Unicode-numeric channel ID; tests not run.


**2026-12-26 P1 Streamer.bot command identity truncation — implemented, untested:** catalog normalization now rejects provider IDs longer than the 160-character identity budget instead of silently slicing a single oversized ID into a different canonical identity. Added a focused regression for a lone oversized ID (the existing collision test only covered pairs). Tests not run in this remote-edit session.

**2026-12-26 Native Twitch identity test alignment — implemented, untested:** successful native Twitch chat/reward fixtures now use numeric Twitch user IDs, matching the service boundary's documented identity validation. Opaque IDs remain covered by generic Streamer.bot command tests. Tests not run in this remote-edit session.


**2026-12-26 Streamer.bot name-fallback identity alignment — implemented, untested:** GetCommands catalog normalization now uses the same `streamerbot_command_profile_id` builder as profile creation when a provider command ID is unavailable. This prevents catalog resolution and saved profile creation from deriving incompatible IDs; legacy display-name matching remains as migration fallback. Focused catalog regression updated. Tests not run in this remote-edit session.

**2026-12-26 Native command/redeem output outcome reporting — implemented, untested:** the dispatch handler contract now distinguishes an explicit output block (`False`) from a normally completed handler, preserving legacy `None` handlers. Native Twitch command/redeem execution returns explicit success only after every response chunk is confirmed sent, and returns a blocked outcome for safety, inference, rendering or transport failures. Dispatch diagnostics/history now record `output_blocked` rather than falsely reporting successful delivery. Added a focused service regression; tests not run in this remote-edit session.


**2026-12-26 Commands & Redeems blocked-output dashboard visibility — implemented, untested:** native dispatch diagnostics now expose a dedicated per-profile `output_blocked` counter, and the dashboard displays blocked totals in runtime health plus per-profile dispatched/blocked/suppressed/failed breakdowns. Older snapshots without the field remain readable. No browser/build/test verification was run in this remote-edit session.


**2026-12-26 P1 command/redeem delivery recovery guidance — implemented, untested:** per-profile runtime diagnostics now include a bounded, static recovery hint for the latest outcome. Guidance distinguishes unconfirmed output delivery, ambiguous handler side effects, persistent RNG failures, lost reservations and durable dedupe release failures. The command/redeem list exposes the hint as an accessible native tooltip; no exception text, prompts or event identifiers are included. Added focused service regressions. Tests not run.


**2026-12-26 Native Twitch reward editor draft protection — implemented, untested:** the reward manager now tracks unsaved field edits and asks before discarding them when switching selected command/reward profiles. Cancel keeps the current editor and selection intact; successful create/update clears dirty state before refreshing discovery. Browser tests not run.


**2026-12-26 Native Twitch reward deletion — implemented, untested:** added explicit deletion for app-managed Channel Points rewards. The adapter refreshes Twitch's manageable-reward catalogue and refuses deletion unless the selected reward is owned by this application, then requires the broadcaster manage scope and a confirmed HTTP 204. Added a dedicated API action, audit event and confirmed dashboard delete control. Focused adapter tests cover ownership refusal and confirmed deletion; tests not run.


**2026-12-26 Native Twitch redemption queue status views — implemented, untested:** the dashboard redemption panel now switches between Unfulfilled, Fulfilled and Canceled records using the existing bounded Twitch API status filter and cursor pagination. Fulfil/cancel actions are only offered for unfulfilled entries, preventing misleading mutation controls on completed records. Changing status resets pagination and loads the first page. Browser tests not run.


**2026-12-26 Native Twitch redemption queue search and bulk actions — implemented, untested:** added current-page search across username, login, redemption input and timestamp, visible-row selection, and sequential bulk fulfil/cancel for selected unfulfilled redemptions. Each mutation is independently confirmed by the API; failures are counted without automatic retries, and the UI instructs operators to refresh and inspect uncertain items before retrying. Completed statuses remain read-only. Browser tests not run.


**2026-12-26 Twitch redemption queue freshness controls — implemented, untested:** added an explicit queue refresh control with an accessible last-updated timestamp. Returning to the browser tab or window refreshes the active unfulfilled queue when its last successful list fetch is at least 30 seconds old; hidden tabs and active mutations are not interrupted. Existing EventSub reconciliation remains in place. Browser tests not run.


**2026-12-26 EventSub-targeted redemption queue reconciliation — implemented, untested:** redemption revision polling now inspects the privacy-minimized last event and schedules a coalesced queue refresh only when the event belongs to the reward currently open. Bursts are collapsed into one refresh after a short debounce; reconnect and periodic authoritative reconciliation remain as fallbacks. Hidden tabs and active mutations are not interrupted, and switching reward clears pending refresh work. Browser tests not run.


**2026-12-26 Bounded Twitch redemption EventSub journal — implemented, untested:** runtime sync snapshots now retain the latest 64 privacy-minimized redemption lifecycle markers, each tagged with its revision. The dashboard can detect a missed-event gap and reconcile from Helix rather than waiting for the periodic fallback; relevant reward events still use coalesced targeted refresh. Added a focused runtime test for bounded retention, monotonic revisions and exclusion of redemption IDs/reward titles. Tests not run.


**2026-12-26 Incremental Twitch redemption EventSub sync — implemented, untested:** the runtime snapshot now accepts a validated caller revision and returns only newer retained markers plus an explicit history-gap flag. The API validates the revision and the dashboard advances its cursor on each poll, avoiding retransmission of the full 64-event journal every ten seconds while retaining safe Helix reconciliation when the journal has rolled over. Added focused runtime tests for incremental reads, gap detection, current cursors and boolean rejection. Tests not run.


**2026-12-26 Redemption reconciliation polling scope — implemented, untested:** the 10-second incremental EventSub sync poll now skips work while the browser tab is hidden or the operator is viewing fulfilled/canceled history. Existing focus/visibility refresh and periodic Helix reconciliation resume when the unfulfilled queue is active. This reduces unnecessary API traffic without weakening the authoritative refresh path. Browser tests not run.


**2026-12-26 Bulk redemption operation progress — implemented, untested:** sequential fulfil/cancel operations now report live progress after every attempted redemption, including processed, confirmed and unconfirmed counts. This makes long batches observable while retaining per-item confirmation and no automatic retries. Browser tests not run.


**2026-12-26 Twitch redemption mutation acknowledgement binding — implemented, untested:** a fulfil/cancel operation now requires Twitch's response to confirm the exact requested redemption ID, reward ID and target status. A response for a different reward can no longer be surfaced as a successful mutation. Added a focused adapter regression that verifies mismatched reward acknowledgements fail closed and the response stream is closed. Tests not run.


**2026-12-26 Twitch redemption pagination integrity — implemented, untested:** Helix redemption pages now reject a continuation cursor that repeats the caller's cursor, preventing infinite pagination loops, and reject records whose lifecycle status does not match the requested status. Added focused adapter regression coverage for both malformed provider responses and response closure. Tests not run.


**2026-12-26 Twitch redemption record field validation — implemented, untested:** Helix redemption mapping now validates display name, login, user input, redemption ID and timestamp types/lengths before exposing them to the dashboard. It no longer coerces unexpected provider objects into strings, and rejects control characters in identifiers and unsafe user-input controls. Added a malformed user-field regression test and response-close assertion. Tests not run.


**2026-12-26 Twitch redemption mutation input validation — implemented, untested:** fulfil/cancel requests now reject control characters in reward and redemption identifiers before making a provider request. This complements the response identity checks and prevents malformed opaque identifiers from reaching Helix. Added a focused no-network regression test. Tests not run.


**2026-12-26 Twitch redemption query identifier validation — implemented, untested:** the Helix redemption list operation now rejects control characters in reward IDs as well as malformed continuation cursors before network access. This closes the remaining query-side gap alongside mutation-side identifier checks. Added a focused no-network adapter regression. Tests not run.


**2026-12-26 Twitch redemption timestamp validation — implemented, untested:** redemption records now require a parseable ISO-8601 timestamp with an explicit timezone offset. Invalid calendar dates and timezone-naive timestamps are rejected before reaching the dashboard. Added regression coverage for malformed, impossible-date and timezone-naive values. Tests not run.


**2026-12-26 Twitch redemption OAuth grant snapshot validation — implemented, untested:** redemption listing and fulfil/cancel now fail closed when the broadcaster OAuth status is missing, malformed, or exposes scopes as anything other than a list of strings. This prevents malformed grant snapshots from causing attribute errors or substring-based scope acceptance. Added no-network regression coverage for malformed read and management grants. Tests not run.


**2026-12-26 Twitch EventSub redelivery deduplication — implemented, untested:** the WebSocket client now suppresses duplicate provider delivery IDs across reconnects using a bounded 4,096-entry LRU cache. Only callbacks accepted by the runtime are recorded, so locally rejected/failed deliveries can be retried with the same Twitch message ID. Duplicate deliveries are counted separately. Added focused tests for duplicate suppression, retry after rejection and cache bounds. Tests not run.


**2026-12-26 EventSub delivery diagnostics — implemented, untested:** the native Twitch EventSub diagnostics snapshot now exposes admitted, rejected, callback-error and duplicate-suppression counters plus bounded deduplication cache occupancy/limit. The snapshot contains no delivery IDs or event payloads. Added a focused diagnostics regression. Tests not run.


**2026-12-26 Twitch EventSub dashboard delivery health — implemented, untested:** the native Twitch dashboard now shows admitted and duplicate-suppressed notification totals in the live EventSub status line, and exposes admitted, rejected, callback errors, duplicate suppression and deduplication-cache occupancy in the detailed diagnostics panel. Missing or malformed metrics from older runtime snapshots safely render as zero. Added a focused UI contract regression. Tests not run.


**2026-12-26 Runtime EventSub delivery metrics contract — implemented, untested:** added runtime snapshot regressions proving the native adapter's bounded notification counters, including duplicate suppression and cache capacity, flow through to dashboard consumers. A broken diagnostics reader remains non-fatal and exposes only the exception class, never its message or provider payload. Tests not run.


**2026-12-26 Twitch connection health and recovery guidance — implemented, untested:** EventSub diagnostics now classify connection health as healthy, degraded, recovering, attention, offline or unknown, with a bounded issue code, operator action and optional retry countdown. Classification covers authorization loss, stopped runtime, missing worker, required-chat subscription failure and optional-subscription recovery. The dashboard surfaces health and the recommended action alongside live state. Added focused diagnostics and UI contract regressions. Tests not run.


**2026-12-26 Twitch connection recovery history — implemented, untested:** EventSub now records the last 64 state transitions with UTC timestamps and stable failure categories (authorization, connection, recovered, lifecycle, transport, or generic state change). Diagnostics expose the transition count and most recent 32 entries without retaining callback detail, OAuth responses, socket URLs, tokens or event payloads. The Twitch dashboard displays the latest eight transitions and category labels. Added bounded-history, sanitization and UI contract regressions. Tests not run.


**2026-12-26 Persistent Twitch connection recovery history — implemented, untested:** native Twitch provider now stores bounded, sanitized EventSub connection transitions in `twitch_eventsub_connection_history.json` under its data directory. Writes use owner-only temporary files and atomic replacement; startup validates schema, record fields and size before loading. Corrupt or unavailable history degrades diagnostics without preventing EventSub startup, and a later transition can recover storage. Added restart/reload and corrupt-file recovery regressions. Tests not run.


**2026-12-26 Persistent EventSub notification metrics — implemented, untested:** upgraded the shared durable EventSub diagnostics document to schema v2 while retaining schema-v1 compatibility. Admitted, rejected, callback-error and duplicate-suppression counters now persist atomically alongside connection history and reload across adapter restarts. Metric values are strictly validated and bounded; no delivery IDs or event payloads are written to disk. Added a restart regression covering admitted, duplicate and rejected deliveries. Tests not run.


**2026-12-26 Persistent EventSub duplicate suppression — implemented, untested:** upgraded durable diagnostics storage to schema v3 (v1/v2 remain readable). Successfully admitted notification delivery keys are SHA-256 fingerprinted and retained in a bounded 512-entry persistent window. Redeliveries after restart are suppressed before reaching the runtime callback. Raw Twitch message IDs and event payloads are never persisted; fingerprints are validated on load. Added restart redelivery regression coverage. Tests not run.


**2026-12-26 EventSub persistence failure diagnostics — implemented, untested:** corrected schema-v3 serialization so the persisted fingerprint count is a runtime diagnostic rather than an invalid extra field inside the notification metric schema. Exposes fingerprint count and durable-storage status/error/failure count in notification diagnostics. Atomic-write failures now increment a bounded counter and a later successful write clears the active error while retaining historical failure count. Added failure-and-recovery regression coverage. Tests not run.


**2026-12-26 EventSub persistence dashboard health — implemented, untested:** Twitch EventSub diagnostics now display persisted delivery fingerprint count, durable notification storage status/error and cumulative write-failure count alongside admitted/rejected/duplicate metrics. Missing fields remain backward-compatible with older runtime snapshots. Added a dashboard UI contract regression. Tests not run.


**2026-12-26 EventSub deduplication cache reconciliation — implemented, untested:** when a delivery matches a fingerprint restored from durable storage, its delivery key is now promoted into the current-process bounded LRU. This avoids a missing-key `move_to_end` failure and makes subsequent redeliveries use the live cache while preserving the persistent fingerprint window. Extended the restart regression to send the same delivery twice after restart and assert both suppressions plus live-cache occupancy. Tests not run.

 
**2026-12-26 EventSub persistence outage visibility — implemented, untested:** durable-history writes now expose an explicit pending/dirty flag in notification diagnostics. A failed atomic write marks storage pending; successful retry or valid initialization clears it. Live in-memory deduplication remains active during storage outages, preventing repeated deliveries within the running process from invoking callbacks twice. Added regression coverage for outage-time duplicate suppression and recovery. Tests not run.

**2026-12-26 EventSub crash-durable history writes — implemented, tests not run:** after atomically replacing the state file, POSIX systems now fsync the containing directory so the rename is durable across sudden crashes. Directory-sync failures remain visible as degraded/pending storage and can recover on the next persistence attempt. Added focused regression coverage.

**2026-12-26 EventSub shutdown persistence retry — implemented, tests not run:** shutdown now performs a final persistence attempt when the history snapshot remains dirty, including when the lifecycle state was already stopped and no transition would otherwise trigger a write. Added a regression test covering recovery from a prior write outage during shutdown.


**2026-12-26 EventSub live persistence recovery — implemented, tests not run:** the live socket loop now retries dirty connection-history snapshots every five seconds, so transient storage failures recover without requiring another notification, lifecycle transition or shutdown. Added cadence and successful-recovery regression tests.


**2026-12-26 EventSub callback exception boundary — implemented, tests not run:** callback isolation now catches ordinary application exceptions without swallowing process-control exceptions such as KeyboardInterrupt/SystemExit. Added a regression proving KeyboardInterrupt propagates and is not misreported as a rejected notification.


**2026-12-26 EventSub identity-less delivery safety — implemented, tests not run:** notifications without an authoritative provider-scoped delivery key are no longer treated as sharing the same `None` identity. They are admitted independently and excluded from the deduplication cache; events with real delivery IDs retain bounded in-memory and persisted duplicate suppression. Added regression coverage.

 
### Twitch outbound delivery ambiguity correction
- Native chat and moderation transports now classify post-send HTTP 5xx responses as `unknown`, not retryable: Twitch may have committed the side effect before returning a server error, and automatic retries could duplicate public chat or moderation actions. Explicit HTTP 429 remains retryable; moderation HTTP 409 is a rejected conflict.
- Added regression coverage for chat, timeout, permanent ban, and unban outcomes.


## 2026-12-26 — Canonical command/redeem queue delivery identity
- Aligned the bounded queue's public admission and release boundaries with the dispatch service's provider-delivery identity contract: only plain, bounded, canonical strings without controls or unpaired surrogates are accepted. IDs are preserved exactly rather than silently trimmed, preventing normalization collisions and mismatched release keys. Added focused queue regression coverage. Tests not run.


## 2026-12-26 — Canonical Twitch redemption identity
- Native reward dispatch now applies the same strict provider-identity validation to the Twitch redemption ID as to the EventSub delivery ID. Whitespace-padded, control-character, invalid-Unicode and oversized IDs are rejected instead of being silently trimmed into a different identity; valid opaque IDs are preserved byte-for-byte in dispatch context. Added focused admission and preservation regressions. Tests not run.

## 2026-12-26 — Twitch redemption creation/status separation
- The EventSub add normalizer now accepts only the initial unfulfilled state. Fulfilled and canceled states remain valid only through the distinct update normalizer, preventing a status-change notification from being admitted as a fresh command/redeem invocation. Added focused regression coverage. Tests not run.

## 2026-12-26 — Redemption status update normalization
- Corrected the shared reward payload validation boundary so add notifications remain restricted to unfulfilled creation events while update notifications explicitly accept fulfilled/canceled status transitions. Added regression coverage for both terminal update states. Runtime routing still needs integration; tests not run.

## 2026-12-26 — Durable Twitch redemption status synchronization
- Added a bounded durable status store keyed by broadcaster and redemption identity, with provider-delivery deduplication and persisted fulfilled/canceled transitions.
- Added a service boundary that records status updates separately from new redemption dispatch, so updates cannot invoke redeem handlers. Added restart, duplicate, validation and no-dispatch regressions. Tests not run; EventSub runtime wiring and cross-process storage locking remain follow-up integration work.

## 2026-12-26 — Live EventSub redemption status synchronization
- Wired the native Twitch adapter to persist each redemption update before forwarding it to downstream event consumers. Repeated update delivery IDs are suppressed at ingress; persistence failure propagates to the EventSub callback boundary rather than silently reporting success.
- Added adapter integration coverage and cross-process lock-file serialization for redemption status read/modify/write operations. Tests not run.

## 2026-12-26 — Redemption update event-time accuracy
- Status updates now use the validated EventSub message timestamp rather than the original redemption creation timestamp, so persisted status transitions record when Twitch emitted the change. Added a focused normalizer regression. Tests not run.

## 2026-12-26 — Helix redemption reconciliation
- Added on-demand reconciliation for locally tracked Twitch reward redemptions using Helix redemption-ID batches (up to 50), broadcaster authorization, strict response identity checks, and bounded response parsing. Local status is updated only for already tracked redemption IDs; unknown records are ignored and counted.
- Added store and adapter regression coverage for recovering a missed fulfillment transition. Tests not run. Automatic scheduling and dashboard controls remain follow-up work.

## 2026-12-26 — Scheduled redemption recovery
- Newly received redemption EventSub events are now durably indexed before downstream dispatch, including initial unfulfilled state and delivery deduplication.
- The provider starts a lifecycle-bound background Helix reconciliation worker on connect and stops it during disconnect. Each pass makes at most one Helix request (up to 50 IDs), rotating across reward IDs to keep shutdown responsive, with configurable 30-second to 24-hour interval, degraded/healthy status callbacks, and a health snapshot exposed through provider capability reporting.
- Added store and adapter regression coverage. Tests not run. Dashboard presentation beyond provider capability/status reporting remains follow-up work.

## 2026-12-26 — Native Twitch reward discovery
- Added broadcaster-authorized Helix custom reward catalog discovery with bounded pagination, strict broadcaster/grant checks, response validation, minimized reward fields, a short-lived cache and defensive copies.
- Added focused tests for pagination, field minimization, cache isolation, missing authorization and malformed reward records. Tests not run.

## 2026-12-26 — Native Twitch redemption administration
- Added broadcaster-authorized fulfillment/cancellation through Helix with strict tracked redemption/reward identity checks, manage-scope enforcement, response identity validation and persistence only after Twitch confirms the requested state.
- Added focused tests for successful status persistence and missing management permission. Tests not run.

## 2026-12-26 — Twitch reward workflow hardening
- Corrected the new Helix reward test response fixture to provide the streamed JSON interface used by the production bounded reader, and hardened redemption status type validation against non-string/unhashable inputs.
- Existing dashboard reward CRUD and paginated redemption queue already route through the established adapter methods; the new adapter helpers remain additional provider-level operations. Tests not run.
- Added regression coverage for non-string and unhashable redemption status values; tests remain unexecuted in this connector-only session.

## 2026-12-26 — Twitch reward discovery authorization hardening
- Consolidated reward discovery on the existing dashboard-integrated `list_custom_rewards` adapter path instead of retaining duplicate, unconnected Helix helpers.
- Revalidate broadcaster identity and read/manage scopes before serving cached reward catalogs; return deep copies so nested reward settings cannot be mutated by callers.
- Added regression coverage for revoked grants, nested cache isolation, and the actual paginated Helix query parameters. Tests not run.

## 2026-12-26 — Confirmed Twitch redemption administration recovery
- After Helix confirms a fulfillment/cancellation response with matching redemption and reward IDs, persist the terminal status into the local redemption ledger. Existing records retain reward identity; confirmed historical records can be recovered into the ledger.
- Validate broadcaster scope snapshots strictly and translate HTTP timeout/transport failures into the API's safe connection-error path, explicitly warning that mutation outcomes may be unknown.
- Added focused store and adapter regression tests for persistence, duplicate confirmations, reward reassignment, malformed scopes and transport timeouts. Tests not run.
- Extended the redemption mutation failure path to handle interrupted streamed acknowledgements and added a regression test; the API explicitly treats the result as potentially unknown rather than retrying the mutation.

## 2026-12-26 — Twitch redemption queue pagination reliability
- Hardened paginated Helix redemption reads against authorization failures, rate limits, server errors, request timeouts and interrupted response streams, with bounded response parsing and safe errors.
- Dashboard queue now validates page response shape and stops on a repeated opaque cursor instead of allowing an endless pagination loop.
- Added focused adapter regression tests and refreshed the dashboard asset cache version. Tests not run.

## 2026-12-26 — Targeted Twitch redemption mutation recovery
- Added a dashboard recovery action that checks the exact redemption ID against Twitch's unfulfilled, fulfilled and canceled states after an ambiguous mutation response. Each query is bounded to one record and uses the exact ID filter.
- A confirmed terminal state is persisted into the local ledger; an unresolved result remains explicitly unknown and is never automatically retried.
- Exposed the recovery action through the existing commands/redeems API, added a per-redemption Verify status control, and permit either read or manage redemption scope for status lookup.
- Added adapter regression tests for terminal recovery, unknown state preservation and reward identity mismatch. Tests not run.

## 2026-12-26 — Automatic redemption mutation recovery
- Single-item fulfil/cancel now automatically queries Twitch's authoritative redemption state when the mutation acknowledgement is missing or ambiguous; it synchronizes confirmed state and explicitly blocks blind retries when unresolved.
- Bulk fulfil/cancel now performs targeted recovery for each unacknowledged item and reports acknowledged, recovered and unresolved counts separately.
- Added dashboard UI contract coverage for single and bulk recovery, and refreshed the asset cache version. Tests not run.
- Bulk recovery reporting now distinguishes a confirmed state that conflicts with the requested action from genuinely unresolved state, avoiding misleading operator guidance.

## 2026-12-26 — Twitch redemption reconciliation Helix compatibility
- Added the required Helix `status` query parameter to the bounded reconciliation request and rotate through FULFILLED, CANCELED and UNFULFILLED so missed terminal transitions are discovered without exceeding one request per scheduled pass.
- Validate returned enum values against the requested status and normalize uppercase Helix states only when writing the local lowercase ledger.
- Added regression coverage for required status filters and rotation across multiple pending records. Tests not run.

## 2026-12-26 — Twitch redemption scheduler operational health
- Reconciliation health now reports its next scheduled attempt, completed run count and consecutive failure streak. Each attempt transitions through a visible syncing state; successful runs reset the failure streak while failures preserve the last successful timestamp.
- Provider diagnostics validates and exposes the new bounded health fields; dashboard lifecycle diagnostics renders next attempt and failure streak.
- Worker start/stop publishes and clears the next-run timestamp. Added focused adapter and registry regression assertions. Tests not run.

## 2026-12-26 — Explicit Twitch reward catalog refresh
- The Commands & Redeems refresh control now requests a forced Helix reward catalog refresh rather than silently reusing the 60-second cache.
- The authenticated discovery endpoint accepts only the bounded `refresh_rewards=0|1` query flag and passes it through to the adapter; ordinary page loads retain the short cache.
- Added a UI contract regression assertion and refreshed the JavaScript cache version. Tests not run.
- Reward-discovery guidance now lists both accepted broadcaster OAuth scopes, avoiding unnecessary reconnects when the account already has the manage grant.

## 2026-12-26 — Twitch reward mutation verification
- Reward create/update/delete success paths now force a fresh Helix catalog read instead of relying on the short-lived discovery cache.
- When update/delete acknowledgements are ambiguous, the dashboard refreshes Twitch's authoritative reward catalog and distinguishes confirmed update, still-existing reward and confirmed deletion; unresolved outcomes warn against blind retries.
- Corrected the delete-success broadcaster identity guard so local editor state is reset only when the same broadcaster remains active.
- Added UI contract assertions and refreshed the reward-manager asset version. Tests not run.
- Ambiguous reward creation now compares the refreshed catalog against the pre-request reward IDs and recognizes only a single newly discovered reward matching the requested title, cost and prompt; multiple matches remain unresolved for operator review.

## 2026-12-26 — Twitch redemption page export
- Added a one-click CSV export for the currently loaded, validated Helix redemption page, including reward/redemption IDs, state, viewer identity, viewer input and redemption timestamp.
- Export is explicitly page-bounded, uses UTF-8 BOM and RFC-style CSV quoting, neutralizes spreadsheet formula prefixes after leading whitespace, and revokes temporary download URLs.
- Added dashboard contract coverage and refreshed the JavaScript asset version. Tests not run.


## 2026-12-26 — Required Twitch chat recovery dashboard visibility
- Runtime dashboard details now surface the latest validated required-chat recovery outcome, attempt number and safe failure category from EventSub diagnostics.
- The display is bounded to the newest valid recovery record and remains empty when diagnostics are unavailable. Tests not run.


## 2026-12-26 — Required Twitch chat recovery operator diagnostics
- Added the latest bounded required-chat recovery outcomes to the dedicated EventSub diagnostics panel, including attempt, safe failure category and local timestamp.
- Added static dashboard contract coverage for both the runtime summary and detailed diagnostics panel. Tests not run.


## 2026-12-26 — Immediate Twitch redemption recovery on startup
- The reconciliation worker now performs its first bounded Helix sync immediately after provider startup, recovering missed redemption status changes without waiting for the normal polling interval.
- Subsequent runs retain the configured interval; added a focused worker lifecycle regression test. Tests not run.


## 2026-12-26 — Twitch EventSub retry API outcomes
- Manual required-chat recovery now returns HTTP 409 when chat is not currently unavailable, and HTTP 503 when the active provider cannot schedule recovery, rather than reporting these states as a successful request.
- Added a focused API contract regression test. Tests not run.


## 2026-12-26 — Blocked command output does not consume dispatch limits
- Corrected native command/redeem dispatch so a handler returning `False` records `output_blocked` but releases its cooldown/rate-limit reservation. Only confirmed handler completion commits the reservation. Added a regression proving a subsequent event can dispatch immediately after blocked output. Tests not run.


## 2026-12-26 — Twitch reward permission role separation
- Corrected native Twitch reward authorization so moderator membership no longer implicitly grants subscriber or VIP permission. Each configured role now requires evidence from its corresponding Helix endpoint and grant. Added regression coverage for non-subscriber/non-VIP moderators. Tests not run.


## 2026-12-26 — Redemption reconciliation filter-miss semantics
- Reconciliation now reports records absent from the currently queried Helix status as `not_in_status_filter`, avoiding the false implication that Twitch has deleted them; the old `missing` counter remains temporarily as a deprecated compatibility alias.
- Added regression coverage proving a filtered-out redemption remains tracked and unchanged. Tests not run.


## 2026-12-26 — Native Twitch chat command context isolation
- Twitch chat command admission now projects only channel, verified actor, display name, allowlisted badge roles and runtime generation into dispatch context; arbitrary provider metadata is discarded before templates, AI prompts, history or handlers can receive it.
- Added strict actor metadata validation and regression coverage for secret-field stripping, duplicate-role normalization and malformed metadata rejection. Tests not run.


## 2026-12-26 — Native Twitch reward context isolation
- Redemption dispatch now constructs a fresh allowlisted context containing only verified broadcaster/redeemer identity, reward metadata, redemption identity/time, viewer input and bounded runtime generation. Arbitrary provider payloads, tokens and diagnostics are discarded before templates, AI prompts, history or handlers.
- Added strict validation for display metadata, viewer input, timestamp and runtime generation, with regression coverage for secret-field stripping and malformed values. Tests not run.


## 2026-12-26 — Native action event context sanitization
- Added a shared event-to-action boundary that recursively removes credential-bearing and provider-diagnostic fields (tokens, secrets, passwords, authorization, cookies, credentials, raw payloads, debug fields and headers) before normalized provider data enters action execution contexts.
- Added regression coverage for nested secret stripping while preserving ordinary event metadata. Tests not run.


## 2026-12-26 — Native action credential-key coverage
- Expanded recursive event-context filtering to remove generic auth/bearer fields, API/private/signing keys and signatures in addition to tokens, secrets, cookies and provider diagnostics.
- Extended the action-router regression fixture to verify both sensitive keys and their values are excluded. Tests not run.


## 2026-12-26 — Canonical Twitch identities in native Action contexts
- Replaced Unicode-aware digit checks with a shared strict ASCII-decimal Twitch identity validator across chat, follow, subscription, raid and related identity projections.
- Malformed or non-canonical IDs no longer populate trusted Twitch user/broadcaster variables; added a regression for Unicode decimal lookalikes. Tests not run.


## 2026-12-26 — Typed OBS native Action event filters
- OBS event-property filters now accept bounded JSON scalar values (strings, booleans, integers, finite floats and null) instead of strings only.
- Comparisons require exact scalar types, preventing Python's `True == 1` coercion from triggering the wrong action. Added focused regression coverage for type mismatches and invalid compound values. Tests not run.


## 2026-12-26 — OBS event filter identifier validation
- Native OBS event filters now require bounded, control-free event names and ASCII-only property path segments, avoiding Unicode lookalikes and malformed identifiers.
- Added regression cases for Unicode path characters, empty/oversized segments, control characters, oversized names and surrogate code points. Tests not run.


## 2026-12-26 — OBS vendor-event identity validation
- Vendor-event triggers now require both a valid vendor name and event type in the incoming OBS event, even when the trigger has no optional identity filters.
- Configured OBS identity fields reject blank, oversized, control-character and surrogate-containing values. Added positive, malformed-payload and mismatch regression cases. Tests not run.


## 2026-12-26 — OBS scene-change context validation
- Native scene-change triggers now require a valid current scene name and reject malformed optional previous-scene names before dispatch.
- Scene filters continue to match the current scene exactly. Added regression coverage for missing, blank, control-character, surrogate and oversized scene context. Tests not run.


## 2026-12-26 — Bounded OBS scene and Action identity context
- Scene-change dispatch now rejects missing or malformed current-scene names and malformed previous-scene context.
- OBS Action identity projection now bounds string identifiers and accepts event-intent values only as exact, bounded integers. Added regression tests for invalid scene payloads and projection of malformed identity fields. Tests not run.


## 2026-12-26 — Bounded OBS event-property Action projection
- Flattened `obsEvent.*` variables now accept only bounded ASCII property names and JSON scalar values, with a 128-property cap.
- Nested objects and arrays remain available in the structured `obsEventData` map but are no longer expanded into individual template variables. Added regression coverage for malformed keys, structured values and property-count limits. Tests not run.


## 2026-12-26 — Bounded OBS vendor-data Action projection
- OBS nested event and vendor maps now pass through a shared bounded projector: ASCII property names, a maximum of 128 entries per map, depth limited to four, bounded scalar lists, and finite/type-safe scalar values.
- Vendor Action context no longer copies arbitrary provider structures directly. Added focused regression coverage for malformed keys, excessive nesting, compound list entries and oversized maps. Tests not run.


## 2026-12-26 — OBS event-name compatibility in native Actions
- OBS event triggers now resolve the canonical `event_name` field with a validated fallback to `obs_event_name`, matching the existing Action-context projection contract.
- Invalid fallback names are rejected rather than dispatched. Added coverage for both supported payload shapes and malformed legacy values. Tests not run.


## 2026-12-26 — Strict OBS property-path segments
- Tightened OBS property validation: dotted paths now require non-empty ASCII segments, each limited to 64 characters, with a 128-character total cap. This prevents ambiguous empty path components and oversized nested names in both event and vendor Action data.
- Added regression cases for leading/trailing dots, repeated dots and oversized segments. Tests not run.


## 2026-12-26 — Bounded OBS property projection work
- OBS event and vendor mapping projection now examines at most 512 source entries per map, in addition to the 128 accepted-property cap. This bounds CPU work even when provider payloads contain very large numbers of invalid keys.
- Added regression coverage confirming properties beyond the scan budget are not projected. Tests not run.


## 2026-12-26 — Bounded OBS normalizer traversal
- OBS event flattening now caps total source properties at 512 across all nested maps and caps generated dotted paths at 256 characters. This avoids eagerly materializing arbitrarily large nested mappings before the existing flattened-field limit is applied.
- Added dedicated normalizer regression tests for root/nested scan limits, path bounds and normal nested-field behavior. Tests not run.


## 2026-12-26 — Strict OBS transport event identifiers
- The OBS WebSocket reader now accepts only bounded ASCII alphanumeric event type names beginning with a letter, exact integer event-intent bitmasks, and exact dictionary payloads. Malformed envelopes are rejected before callback delivery.
- Added regression coverage for whitespace/control/unicode/punctuation event names and boolean/float/string/out-of-range intent values. Tests not run.

## 2026-12-26 — Bounded OBS transport event properties
- OBS WebSocket event envelopes now reject root event-data maps exceeding 512 properties and malformed property names (non-ASCII, control characters, empty or oversized keys) before callback delivery.
- Added transport regression coverage for oversized maps and invalid property identifiers. Tests not run.

## 2026-12-26 — OBS endpoint and callback validation
- OBS transport construction now rejects URL-injection characters, control/whitespace and oversized host values before building the WebSocket endpoint. Required event callbacks and optional state callbacks must be callable.
- Added focused constructor regression tests. Tests not run.

## 2026-12-26 — OBS reconnect backoff stability
- Exponential reconnect backoff is no longer reset immediately after the handshake. Short-lived sessions continue increasing the delay; only a session healthy for at least 30 seconds resets backoff to its minimum.
- Added focused tests for unstable and sustained-session reconnect sequences. Tests not run.

## 2026-12-26 — OBS connection identity validation
- Centralized OBS connection ID validation across the client and connection manager. IDs are now bounded printable ASCII, preventing control characters and Unicode lookalikes from entering event envelopes or connection state.
- Added constructor and manager reconciliation regression coverage. Tests not run.

## 2026-12-26 — OBS event envelope container validation
- The native OBS event reader now rejects non-object WebSocket messages, missing/non-object event payloads, and missing eventData before field access or callback dispatch. Malformed protocol frames now fail through a deliberate validation error rather than incidental attribute/key errors.
- Added malformed-container regression coverage. Tests not run.

## 2026-12-26 — Bounded nested OBS event payloads
- Native OBS ingress now validates nested dictionaries/lists iteratively with depth, node-count, per-container, key, string, integer and finite-float bounds before callback delivery.
- Added malformed nested payload regression cases. Tests not run.

## 2026-12-26 — OBS payload traversal work bound
- Tightened iterative nested payload validation so pending traversal entries are bounded before enqueueing, preventing wide nested arrays/maps from creating a large temporary work queue.
- Added a positive-path test proving valid nested JSON payloads still reach the callback with their generation metadata. Tests not run.

- Native OBS runtime callbacks now verify the active manager connection ID and transport generation before normalization/Action dispatch, with regression coverage for stale identities, stale generations, and the valid delivery path.

- Runtime health snapshots now expose bounded native OBS transport state, connection identity, generation and safe error class; diagnostics failures degrade to an unavailable summary without leaking exception messages.

## 2026-12-26 — OBS dashboard status integration
- Extended the authenticated OBS status API with the live runtime transport snapshot, including connection state and generation already projected by runtime diagnostics. Saved endpoint configuration remains separate from live transport health; unavailable runtime diagnostics degrade to a safe unavailable state. No password or endpoint secret is included in the runtime projection.
- Added endpoint contract regression tests. Tests not run.

## 2026-12-26 — Live OBS dashboard transport state
- Runtime polling and the authenticated event stream now update the dashboard OBS detail with native transport state, generation, and connection identity. The UI distinguishes connected, reconnecting, stopped, and unavailable without treating transport connectivity as proof of stream-live state.
- Added a focused dashboard rendering contract test. Tests not run.


## 2026-12-26 — Optional Twitch subscription recovery ownership
- Optional EventSub recovery now claims per-event `running` state before provider reconciliation, preventing manual retries from replacing an in-flight attempt. Recovery records and status updates are committed only while the captured session ID and generation still own the active session.
- The optional subscription projection itself now checks the expected generation before publishing provider results, closing the stale-worker write path. Added regression tests for in-flight manual retry and replacement-session fencing. Tests not run.

## 2026-12-26 — Optional Twitch recovery exception handling
- Optional subscription recovery now converts provider exceptions into bounded per-event failure outcomes and continues through normal retry/backoff bookkeeping, ensuring claimed events cannot remain stuck in `running`. Diagnostics retain only the exception class, not provider error text.
- Added regression coverage for retry scheduling, status publication, recovery history and secret-free error reporting. Tests not run.

## 2026-12-26 — Optional Twitch retry scheduler wakeup reliability
- Optional retry due checks now include ready `manual_pending` work, not only timed retries, and read retry/capability state under the status lock. A consumed or missed wakeup signal can no longer strand a manual request until another event arrives.
- Added regression coverage for manual-pending readiness and future scheduled backoff. Tests not run.

## 2026-12-26 — Atomic and deduplicated manual Twitch retries
- Manual required-chat and optional subscription retry requests now validate active session state and update retry state under the shared status lock. Repeated requests no longer reset an already queued manual retry or replace in-flight work.
- Added regression coverage for duplicate optional retry requests. Tests not run.

## 2026-12-26 — Consistent Twitch EventSub history snapshots
- Durable history persistence now holds the shared status lock while constructing and atomically writing its bounded snapshot. Concurrent lifecycle, notification, and recovery updates cannot produce mixed-generation documents or have their dirty-state marker cleared by an older write. Persistence remains serialized by its dedicated lock.
- Tests not run.

## 2026-12-26 — Twitch EventSub persistence lock ordering
- Standardized persistence lock acquisition as status lock followed by persistence lock. Lifecycle and notification callbacks already persist while holding the reentrant status lock; the previous inverse order could deadlock against those callbacks. Added a focused two-writer lock-order regression test alongside the existing serialized-write test.
- Tests not run.

## 2026-12-26 — Single-flight Twitch history persistence retries
- Dirty-history retry eligibility and its five-second next-retry claim now run under the shared status lock. Concurrent worker ticks cannot schedule duplicate writes or race retry state with successful persistence. Added a six-thread regression test proving only one retry is claimed per interval.
- Tests not run.

## 2026-12-26 — Persistence retry recovery semantics
- A successful dirty-history retry now clears its retry deadline. This prevents a stale deadline from shortening the retry window for a later independent storage failure. Added focused success-reset and failure-throttling regression tests.
- Tests not run.

## 2026-12-26 — Consistent retry reset on all persistence success paths
- Successful atomic history writes now clear the retry deadline centrally, including writes triggered by normal lifecycle/notification updates (not only the background retry worker). Added a direct-write regression test.
- Tests not run.

## 2026-12-26 — Throttled durable-history write failures
- Persistence now enforces the retry deadline for every dirty-state write, not just worker retries. A failed direct lifecycle/notification write establishes the five-second backoff, preventing repeated events from hammering a failing disk; the worker retries when due. Updated concurrency/backoff tests for the centralized deadline behavior.
- Tests not run.

- Follow-up: moved backoff ownership into the persistence writer itself. Both direct writes and worker retries now share the same deadline check; a failed write schedules the next attempt, while any successful atomic write clears it. Updated legacy cadence coverage to model real failed writes.

## 2026-12-26 — Direct-write backoff regression
- Added focused coverage proving repeated direct Twitch EventSub history writes are suppressed during the five-second failure window and resume at the deadline, with failure counters advancing only on actual attempts.
- Tests not run.

## 2026-12-26 — Redemption mutation identity validation
- Fulfil/cancel requests now apply the same printable-ASCII identity boundary as redemption listing and ambiguous-outcome recovery. Whitespace, control characters, and DEL are rejected before network access; removed an unused recovery accumulator.
- Added focused pre-network regression cases. Tests not run.

## 2026-12-26 — Unfulfilled redemption recovery correction
- Fixed ambiguous redemption recovery when Helix confirms the redemption is still UNFULFILLED. The durable status store now accepts all three authoritative Helix states, rather than rejecting the nonterminal state after a successful lookup.
- Added regression coverage proving recovery stops after the first matching state and persists unfulfilled status. Tests not run.

## 2026-12-26 — Redemption recovery identity fencing
- Ambiguous redemption recovery now rejects malformed lookup pages and any returned redemption whose identity differs from the requested redemption, rather than silently treating an inconsistent Helix response as an unresolved state.
- Added a focused mismatched-identity regression test. Tests not run.

## 2026-12-26 — Redemption response identity validation
- Tightened Helix redemption-list response validation to require printable ASCII redemption IDs, matching the boundary already applied to lookup and mutation inputs and the durable status store.
- Added regression coverage for whitespace, non-ASCII and DEL characters in response identities. Tests not run.


## 2026-12-26 — Redemption recovery reward/state fencing
- Ambiguous redemption recovery now verifies the returned reward ID and status as well as the redemption ID before persisting a confirmed state. Added a regression test ensuring a cross-reward response cannot poison the durable status cache. Tests not run.


## 2026-12-26 — Unique IDs in bounded redemption reconciliation batches
- Fixed small tracked redemption sets being repeated to fill the configured batch size. Each Helix reconciliation request now contains each selected redemption ID exactly once while retaining rotating fairness. Added regression coverage for a one-record set with a maximum-size batch. Tests not run.


## 2026-12-26 — Concurrent redemption reconciliation cursor safety
- Serialized reward, redemption-batch, and Helix status-filter cursor reservations under the adapter reconciliation lock. Background reconciliation and manual API-triggered passes can no longer race cursor state. Added a focused lock-boundary regression test. Tests not run.


## 2026-12-26 — Dispatch gate inspection/admission consistency
- Aligned read-only rate-limit inspection with reservation behavior when the supplied monotonic/test clock moves backwards. Future-dated retained events remain conservatively counted, so UI eligibility checks cannot report eligible while dispatch admission rejects. Added regression coverage. Tests not run.


## 2026-12-26 — Native command subscription discovery bounds
- Hardened Streamer.bot event-catalog planning against case-variant duplicate categories and oversized category/descriptor collections. Configured subscriptions now have explicit category/event count and string bounds before planning. Added focused regression tests. Tests not run.


## 2026-12-26 — Canonical configured subscription uniqueness
- Native command subscription planning now rejects case-insensitive duplicate category names and duplicate event names instead of preserving ambiguous or redundant subscriptions. Added focused regression tests. Tests not run.


## 2026-12-26 — Canonical provider subscription identifiers
- Subscription category/event names now require bounded printable ASCII and reject surrounding whitespace/control characters at both discovery and configured-plan boundaries. This prevents malformed provider identifiers from being silently normalized into unintended subscriptions. Added regression tests. Tests not run.


## 2026-12-26 - Twitch reward delivery idempotency
- Native reward dispatch now claims a broadcaster-scoped redemption identity rather than the EventSub transport delivery ID. Twitch redelivery with a new transport ID therefore cannot execute the same channel-point redemption twice; the original transport ID remains in event context. Added a durable-dedupe regression test. Tests not run.

## 2026-12-26 — Twitch EventSub redemption ordering
- Durable redemption status synchronization now ignores older timestamped terminal updates while still recording their delivery IDs, preventing out-of-order EventSub notifications from regressing the latest known state. Untimestamped or unparsable legacy timestamps retain prior behavior.
- Added regression coverage for stale update suppression and durable delivery deduplication. Tests not run.

## 2026-12-26 — Twitch redemption reconciliation race protection
- Helix reconciliation now compares its observation timestamp against the persisted redemption timestamp before applying a status. A response that was already stale when a concurrent EventSub update arrived is ignored instead of regressing the durable state.
- Adapter reconciliation reports stale ignored outcomes separately; added regression coverage. Tests not run.


## 2026-12-26 — Confirmed redemption recovery ordering
- Authoritative Helix recovery writes now apply the same timestamp ordering fence as EventSub updates and periodic reconciliation. A delayed recovery response cannot regress a newer terminal state; stale outcomes are explicitly reported. Added a focused regression test. Tests not run.


## 2026-12-26 — Helix reconciliation observation timing
- Moved the Helix observation timestamp to immediately before the network request. This makes the existing stale-result fence effective when EventSub delivers a newer update while the Helix request is in flight; timestamps generated after the response incorrectly made stale data appear newer. Tests not run.


## 2026-12-26 — EventSub/Helix in-flight race regression
- Added an adapter-level regression that injects a newer EventSub redemption update from inside the mocked Helix request, then verifies the older in-flight Helix observation is ignored and the terminal EventSub state remains persisted. Tests not run.


## 2026-12-26 — Redemption mutation/recovery ordering
- Captured observation timestamps before Helix recovery and PATCH operations, rather than after their responses. Delayed confirmations therefore cannot outrank newer EventSub updates merely because network processing took longer. Tests not run.


## 2026-12-26 — Redemption confirmation race coverage
- Added a regression proving a newer EventSub state survives an in-flight redemption PATCH acknowledgement.
- Recovery now reports the newer locally persisted status as stale/unconfirmed when an older Helix lookup returns after a newer EventSub update; it no longer reports the obsolete lookup as current truth.
- Added focused recovery race coverage. Tests not run.


## 2026-12-26 — Stable redemption reconciliation outcomes
- Made `stale_ignored` an always-present reconciliation counter (zero when no stale observations occur), keeping the result contract stable for callers and diagnostics.
- Updated the adapter contract regression to assert the complete stable result shape. Tests not run.


## 2026-12-26 — Redemption reconciliation diagnostics end-to-end
- Projected the new stale-observation counter through the provider health snapshot with bounded validation, added a regression for the safe projection, and surfaced the count in the dashboard's Twitch reconciliation status line.
- Tests not run.


## 2026-12-26 — Accurate redemption reconciliation diagnostics
- Exposed the explicit `not_in_status_filter` count through the provider health projection and dashboard. Operators now see that a redemption was absent from the currently queried Helix status, rather than being told it was missing/deleted. The legacy `missing` counter remains internal compatibility only.
- Updated provider projection regression coverage. Tests not run.


## 2026-12-26 — Quiet Twitch reconciliation shutdown
- Prevented background redemption reconciliation from emitting success/degraded status callbacks once provider shutdown has been requested. In-flight bounded work may finish and be joined cleanly, but it no longer publishes new status notifications during teardown.
- Added a focused worker shutdown regression test. Tests not run.


## 2026-12-26 — Reconciliation stopping-state accuracy
- Redemption reconciliation health now transitions to `stopping` as soon as shutdown begins, clears its next-run timestamp, and remains `stopping` while an in-flight reconciliation completes or fails. The worker no longer briefly reports healthy/degraded after teardown has started; final join transitions health to `stopped`.
- Added a threaded regression test covering the in-flight shutdown window. Tests not run.


## 2026-12-26 — EventSub close failure result accuracy
- Socket retirement now distinguishes a terminated close worker from a successfully closed socket. A `close()` exception retains ownership and correctly returns failure, allowing shutdown to retry instead of reporting false success.
- Added a regression covering failed close, safe diagnostics, and successful retry. Tests not run.


## 2026-12-26 — Native dispatch worker construction rollback
- Command/redeem worker startup now handles `Thread` construction failure separately from `Thread.start()` failure. It restores the stopped signal/state, clears handler references and worker inventory, and remains restartable.
- Added regression coverage for rollback and a successful subsequent start. Tests not run.


## 2026-12-26 — Partial native dispatch worker startup rollback coverage
- Added a regression for failure on the second `Thread.start()` after the first consumer has launched. It verifies the launched consumer is joined, service state and handler references are cleared, and a fresh worker can start immediately afterward.
- Tests added; not executed.


## 2026-12-26 — Accurate native dispatch shutdown diagnostics
- Worker diagnostics now report `stopping` for the entire owned drain/cleanup phase, including after a join timeout when the worker has exited but shutdown has not yet been finalized. This aligns health reporting with the admission fence and permits an explicit cleanup retry.
- Added regression coverage for timed-out shutdown, eventual worker exit, continued admission fencing, and final cleanup. Tests added; not executed.


## 2026-12-26 — Native dispatch restart fencing during shutdown
- Prevented a new worker generation from starting after a timed-out shutdown merely because the old worker thread has since exited. The draining lifecycle remains owned until `stop_workers()` finalizes cleanup, avoiding premature reset of stop/admission state.
- Added regression coverage for delayed worker exit, rejected premature restart, explicit cleanup finalization, and subsequent successful restart. Tests added; not executed.

## 2026-12-26 — Unexpected native dispatch processor failures
- Unexpected exceptions escaping the Commands & Redeems dispatch state machine are now surfaced as a distinct failed outcome instead of being silently converted into a generic suppression by the queue boundary.
- Bounded worker diagnostics record the internal failure class without exception text; ambiguous deliveries remain durably deduplicated and are not automatically replayed.
- Added a focused regression for processor failure reporting, privacy-safe diagnostics, and duplicate suppression. Tests added; not executed.
