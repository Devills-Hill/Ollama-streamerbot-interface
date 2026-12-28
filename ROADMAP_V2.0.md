## 2026-12-28 — Fix action definitions startup syntax error

- Corrected the accidentally concatenated `points.user_multiplier.get` validation and `points.user_multiplier.set` branch in `action_definitions.py`. The malformed statement prevented Python from importing the action-definition module, so the backend exited before startup. Remote GitHub edit only; Python compilation and runtime tests have not yet been executed.

## 2026-12-28 — Fix membership conflict startup import

- Defined the dedicated `MembershipConflict` exception as a `ValueError` subclass and raised it for optimistic revision conflicts, matching the web API's existing HTTP 409 handler. Added a focused regression test asserting the exception type and that a rejected update leaves persisted membership state unchanged. Remote GitHub edit only; tests not executed in this session.

## 2026-12-28 — Add dedicated Twitch Gift Subscription and Gift Bomb triggers

- Added a Gift Subscription trigger for the recipient-side `channel.subscribe` event, requiring Twitch's `is_gift=true` and allowing recipient/tier filters. Added a separate Gift Bomb trigger for the gifter-side `channel.subscription.gift` batch event, requiring `total >= 2` and supporting gifter/tier/count filters. This keeps individual recipient alerts separate from the batch gifter event and does not invent a new EventSub subscription type. Added focused definition and routing tests; not yet executed.

## 2026-12-28 — Persist Twitch subscription notice participant filters

- Closed the same config/editor gap for Chat Notification triggers: tier, gift/upgrade flags, upgrade type, subscriber identity and gifter identity can now be saved and validated. Runtime matching already resolves subscriber and gifter from Twitch's structured notice payload; the editor now exposes the corresponding ID/login controls. Added validation and role-separation tests; not yet executed.

## 2026-12-28 — Complete Twitch subscription recipient and gifter filters

- Made the Subscription trigger's recipient/subscriber/gifter identity filters persistable and validated, rather than only being recognized by the runtime router. Added editor fields for recipient and gifter ID/login, and ensured explicit normalized gifter identity takes precedence over generic user identity on gift-batch events. Gift-batch counts remain sourced from `channel.subscription.gift.total`; recipients are matched only when the event actually carries their identity. Focused tests added; not yet executed.

## 2026-12-28 — Enforce selected Twitch subscription event types

- Fixed a routing gap: Subscription trigger event-type selections were validated and displayed but did not constrain runtime matching. The router now rejects events outside the configured selection; added positive and mismatch coverage for each supported subscription variant.

## 2026-12-28 — Expose all native Twitch subscription event variants

- Expanded the Subscription trigger's validated event-type selector to include community gift batches (Gift Bomb), gifted-subscription upgrades, and Prime upgrades. These were already normalized and routed but were missing from persisted-config validation and the editor, making them inaccessible through the normal workflow. Added focused validation coverage; tests not yet executed.

## 2026-12-28 — Add Twitch subscription notice subtype filters

- Added validated multi-select notice filters to the native Chat Notification trigger for standard/community gifts, paid and Prime upgrades, Pay It Forward, and Shared Chat equivalents. Filters use Twitch's actual `notice_type` values and remain channel-notification events rather than inventing unsupported EventSub subscription types. Focused routing tests added; not yet executed.

## 2026-12-28 — Correct Twitch gifted-sub routing and add gift-batch filters

- Treats the `is_gift` flag on `channel.subscribe` as the authoritative distinction between self-subscribed and gifted recipient events. Adds bounded minimum/maximum gift-batch filters using EventSub's `total` field, with fail-closed behavior on non-gift events. Exposes both filters in the native Subscription trigger editor. Focused tests added; not yet executed.

## 2026-12-28 — Add keyboard sub-action reordering

- Reorderable sub-action headings now support Arrow Up and Arrow Down, announce the move in the status area, and restore focus to the moved step after rerender. Existing pointer drag and move controls remain available. Static source verification only; browser keyboard interaction was not run.

## 2026-12-28 — Keep latest-subscriber parity gated on a reliable ordering contract

- Deferred the legacy latest-subscriber action: Twitch's current Get Broadcaster Subscriptions reference documents pagination and totals but does not promise chronological ordering. The Helix response cannot safely identify the latest subscriber, so no misleading action is exposed. Also corrected the recent-subscriber page-size validation message. No tests were run in this remote editing session.

## 2026-12-28 — Improve sub-action workflow hierarchy and keyboard focus

- Added semantic workflow-row and reorder-handle classes, clearer handle presentation, visible focus-within treatment, and a keyboard-visible focus outline while preserving drag/drop and move-button behavior. No browser interaction tests were run in this remote editing session.

## 2026-12-28 — Add focused sub-action configuration panels

- Moved each sub-action's type-specific settings into a collapsible Configure panel while keeping ordering, enablement, selection, duplication and delete controls visible in the workflow row. Nested group/condition branches remain in the workflow and existing configuration Apply handlers are retained. Added compact responsive field styling. Browser interaction and regression tests have not been run in this remote GitHub editing session.

## 2026-12-28 — Align native Actions workbench with Streamer.bot layout

- Reworked the Actions editor into the familiar two-pane arrangement: grouped Actions list on the left, with Triggers above Sub-Actions in the right work area. Existing control IDs and event wiring are preserved; the sub-action catalogue remains in the Sub-Actions pane. This is a layout milestone only; browser rendering and responsive behavior have not yet been exercised.

## 2026-12-28 — Enforce replay fixture account boundaries

- Added a regression proving the offline HeadlessRuntime replay rejects a normalized event whose account identity differs from the fake adapter's verified Twitch account. This guards the production account-scope intake check as well as the harness repair. Tests remain unexecuted pending an exact-HEAD local environment.

## 2026-12-28 — Repair native runtime replay identity setup

- The HeadlessRuntime replay harness installed a fake adapter with only a connected flag, while production normalized-event intake requires a verified `ProviderIdentity`. The harness now supplies an explicit Twitch account identity, and replay fixtures declare the matching account scope rather than relying on channel inference. The unsupported-event fixture also carries valid account scope so it reaches the intended unsupported-type rejection path. This repairs the P1 replay harness; tests have not been executed in this remote editing session.

## 2026-12-28 — Preserve author metadata in normalized action contexts

- Narrowed credential-key filtering so the generic `auth` substring no longer removes legitimate `author_id` and `author_name` event fields. Explicit authentication/authorization key forms remain filtered. Added regression assertions to the recursive event-sanitization test; tests not executed in this remote GitHub editing session.

## 2026-12-28 — Open membership state without symlink-following races

- Membership startup and refresh now open the state file with `O_NOFOLLOW` where supported, validate the opened descriptor with `fstat`, and read a bounded payload from that same descriptor. This removes the prior separate path-check/stat/read window and rejects non-regular or overly permissive files. Existing symlink regression retained; tests not executed in this remote GitHub editing session.

## 2026-12-28 — Preserve membership commit state after directory fsync errors

- Once the atomic membership-file replacement succeeds, a later directory-fsync error is now reported as a durability warning rather than a false transaction failure. The in-memory revision is advanced to match the visible persisted state, avoiding a misleading rollback and subsequent overwrite. Added a regression for the post-replace failure boundary. Test added, not executed in this remote GitHub editing session.

## 2026-12-28 — Serialize membership updates across processes

- Membership mutations now acquire a private OS-level lock file and reload the latest persisted state before checking revisions or applying changes. Independent runtime instances can no longer silently overwrite each other's updates; stale expected revisions fail against the on-disk revision. Added a two-instance regression. Test added, not executed in this remote GitHub editing session.

## 2026-12-28 — Close membership temporary-file descriptor leaks

- Membership persistence now retains ownership of the temporary descriptor until `os.fdopen` succeeds, closing it on permission-setting or file-object setup failures before unlinking the temporary file. Added a regression for permission-setting failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate persisted membership group names

- Membership-store loading now enforces the same bounded, normalized group-name contract as writes and rejects case-insensitive duplicate names in persisted state. Added a corrupt-store regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Reject boolean membership schema versions

- Tightened membership-store startup validation to require an exact integer schema version; JSON `true` no longer passes as version `1` through Python's boolean/integer equality. Added a corrupt-store regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce membership revisions on no-op mutations

- Membership add/remove/rename/delete/clear operations now validate the caller's expected revision before returning a no-op result. Stale clients can no longer mistake an unchanged duplicate/not-found/already-named/empty result for a successful check against the current state. Added focused regression coverage. Tests added, not executed in this remote editing session.

## 2026-12-28 — Correct JSON Pointer root replacement semantics

- Fixed root replacement to accept any existing JSON value, including scalars, while continuing to require object/array values for non-root traversal. Root deletion remains explicitly rejected. Added scalar-root regression coverage.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Support the JSON Pointer document root

- Native JSON path operations now recognize the RFC 6901 empty pointer as the document root: Get Path reads the whole source and Set Path replaces the target value without mutating the source. Delete Path rejects root deletion explicitly. Added focused regression coverage.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Numeric-leading execution interpolation names

- Aligned template token parsing with the execution scope's accepted variable/argument names: tokens such as `${123viewer}` and `${7score}` now resolve instead of being silently left uninterpolated. Added a focused regression test.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Enforce canonical array indexes in dotted event paths

- Shared execution-value resolution now rejects leading-zero and signed array indexes (for example `01` and `+1`), matching the native Core object-path contract and avoiding multiple textual paths resolving to the same array element. Added focused regression coverage for valid and invalid forms.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Keep Core reference discovery retryable

- Corrected the documentation browser's first-open failure path: a failed category discovery or initial search now clears its lazy-load marker, so closing and reopening the panel retries instead of leaving the browser permanently stuck in an error state.
- Added a focused dashboard source-contract regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Add category filtering to the Core reference browser

- The Native Actions documentation browser now discovers the bounded Core catalogue's available categories on first open, exposes an accessible category selector, and combines category filtering with text search through the existing validated API. Entries remain explicitly reference-only and cannot be inserted into workflows.
- Extended the dashboard contract test for the category selector, API parameter and change handling. Test added, not executed in this remote editing session.

## 2026-12-28 — Fail closed on malformed Guest Star layout values

- Native Twitch Guest Star settings mapping now validates `group_layout` as an exact plain string before set membership. JSON arrays/objects previously raised an uncaught `TypeError` instead of the mapper's documented validation `ValueError`; malformed layouts now fail closed consistently.
- Added regression coverage for list, mapping and list-containing layout values. Test added, not executed in this remote editing session.

## 2026-12-28 — Align EventSub persistence concurrency regression with schema v8

- The concurrent history-write test was still asserting schema v4 even though the persisted document now writes schema v8 and the loader validates v8-only recovery sections. Updated the assertion to verify the current durable format, preventing a guaranteed stale expectation from obscuring the concurrency test.
- Test updated, not executed in this remote editing session.

## 2026-12-28 — Close EventSub temporary-file descriptor leaks

- Persistence now explicitly retains ownership of the `mkstemp` descriptor until `os.fdopen` succeeds. If permission-setting or file-object creation fails, the descriptor is closed in the cleanup path before the temporary file is unlinked; successful handoff transfers ownership exactly once.
- Added a regression simulating `fchmod` failure and verifying the descriptor is closed and storage remains dirty. Test added, not executed in this remote editing session.

## 2026-12-28 — Correct bounded-read race regression

- Adjusted the history-file bounded-read test to simulate a file growing after its initial `fstat` size check. The test now reaches and verifies the 65,537-byte read cap despite the early oversized-file rejection path, covering the intended time-of-check/time-of-use race.
- Test updated, not executed in this remote editing session.

## 2026-12-28 — Harden EventSub history file opening

- Replaced the check-then-open history read with descriptor-based opening using `O_NOFOLLOW` where supported, non-blocking mode, and `fstat` regular-file validation. This closes the final-component symlink race and prevents a FIFO/device path from hanging the provider during startup. The 64 KiB cap is checked before and during the bounded read.
- Updated the bounded-read regression and added a named-pipe rejection test. Tests added/updated, not executed in this remote editing session.

## 2026-12-28 — Bound EventSub history reads and serialization failures

- Durable history loading now reads at most 65,537 bytes before rejecting files above the 64 KiB limit, avoiding full allocation of oversized files before validation.
- Persistence now catches recursion exhaustion from deeply nested in-memory event data and records a degraded storage state rather than allowing a serialization exception to escape the EventSub worker.
- Added a regression proving the loader requests only the bounded read size. Test added, not executed in this remote editing session.

## 2026-12-28 — Align EventSub persistence retry clocks

- Fixed a clock-domain mismatch: persistence failures schedule retry deadlines using `time.monotonic()`, but the live retry loop previously compared them with the injectable host clock. Retry checks now sample the same monotonic clock as deadline creation, so arbitrary host clock epochs cannot suppress retries or trigger them early.
- Updated success/failure retry tests to control the monotonic clock and deliberately use unrelated host-clock values. Tests updated, not executed in this remote editing session.

## 2026-12-28 — Report EventSub checkpoint durability accurately

- The redemption recovery checkpoint setter now distinguishes an accepted in-memory checkpoint from a durable write. It returns `False` when a configured history store remains dirty after persistence (while retaining the valid in-memory checkpoint for runtime continuity); memory-only operation without a configured path still returns `True`.
- Added a persistence-failure regression that simulates atomic replace failure and verifies degraded storage while preserving the in-memory checkpoint. Test added, not executed in this remote editing session.

## 2026-12-28 — Harden live EventSub redemption checkpoint writes

- Applied the same exact-type and safe-integer bounds to the public checkpoint setter as startup restoration. Reward IDs and cursors must be plain strings, progress must be a plain dictionary, and first/last timestamps must be plain bounded integers with a valid ordered window. This prevents invalid state from being written only to fail on the next restart.
- Added setter regressions for custom subclasses, booleans, and oversized integer timestamps. Tests added, not executed in this remote editing session.

## 2026-12-28 — Validate EventSub overflow telemetry window consistency

- Startup now requires first-seen and last-seen overflow maps to contain identical event-type keys and each first timestamp to be no later than its last timestamp. Runtime updates maintain these paired invariants (`setdefault` for first-seen, update for last-seen), so mismatches indicate a corrupt or torn persisted snapshot.
- Added tests for missing map counterparts and reversed time windows. Tests added, not executed in this remote editing session.

## 2026-12-28 — Normalize EventSub parser recursion diagnostics

- Deeply nested persisted JSON now reports the stable `invalid_document` storage error instead of exposing Python's `RecursionError` implementation detail. Startup remains fail-closed and the storage state remains degraded.
- Updated the nested-document regression to assert the stable public diagnostic. Test added/updated, not executed in this remote editing session.

## 2026-12-28 — Handle deeply nested EventSub history JSON safely

- The durable-history loader now treats JSON parser recursion exhaustion as a corrupt document instead of allowing `RecursionError` to escape startup. The existing 64 KiB file cap remains in place; recursion failures are surfaced as a degraded storage diagnostic.
- Added a deeply nested JSON regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Close remaining EventSub persisted-type gaps

- Completed exact-type checks for overflow first/last-seen map keys and timestamp counters, pending delivery records, and required recovery history containers. Boolean timestamps remain rejected explicitly as non-integer values.
- Added regression coverage for boolean overflow timestamps. Test added, not executed in this remote editing session.

## 2026-12-28 — Harden remaining persisted EventSub sections

- Tightened exact JSON record/container types across connection history, notification metrics, fingerprints, overflow maps, pending deliveries, and recovery checkpoints. Bounded transition counters and redemption recovery windows to safe persisted integer ranges; booleans and oversized JSON integers are rejected.
- Added regression coverage for oversized/boolean redemption recovery windows. Existing durable archive tests cover huge recovery timestamp/duration values. Test added, not executed in this remote editing session.

## 2026-12-28 — Bound optional EventSub recovery archive records

- Applied exact record/scalar type validation and bounded numeric checks to the optional recovery archive. Integer generation/timestamps are capped at the safe persisted range, durations are capped at one hour, and huge JSON integers are rejected before float conversion. This closes the same overflow path previously fixed in required-chat history.
- Added regression coverage for enormous archive timestamps and durations. Test added, not executed in this remote editing session.

## 2026-12-28 — Bound persisted EventSub recovery numbers before float checks

- Required-chat recovery history now bounds integer timestamps before float finiteness checks and checks the duration limit before calling `math.isfinite`. This avoids `OverflowError` from attacker/corruption-sized JSON integers escaping the loader's validation path; ordinary finite float values remain supported.
- Added regression coverage for enormous integer timestamps and durations. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce exact EventSub required-recovery history types

- Required chat recovery history restoration now accepts only exact dictionaries, exact plain-string outcomes, exact int/float timestamps and durations, and exact integer attempt counters. This rejects hostile container/scalar subclasses and boolean-as-number values consistently with the other durable EventSub sections.
- Added regression coverage for custom dictionary/string subclasses and bool numeric fields. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate durable EventSub transition timestamps

- Startup restoration now requires exact plain-string transition fields, nonempty state names, and parseable timezone-aware ISO-8601 timestamps. Previously malformed or timezone-naive timestamps could enter the dashboard's durable connection history as if they were valid records.
- Added regression coverage for malformed, missing, and timezone-naive timestamps. Test added, not executed in this remote editing session.

## 2026-12-28 — Make EventSub history restoration fully transactional

- Moved all live-state assignments until after required chat recovery history has also been validated. A malformed late section can no longer leave connection transitions, notification counters, deduplication fingerprints, pending deliveries, or recovery checkpoints partially restored from a rejected document.
- Added a schema-v8 regression with otherwise valid early sections and an invalid required-chat history record, asserting all live state remains at defaults. Test added, not executed in this remote editing session.

## 2026-12-28 — Correct exception-safe EventSub retry persistence

- Corrected the retry refactor so there is exactly one history persistence call, in the outer `finally` after the notification lock is released. Partial queue removals now persist even when dedupe bookkeeping raises; the retry-active guard still clears in its inner `finally`.
- The regression added in the preceding change exercises this partial-mutation failure path. Runtime structure was inspected after correction; tests remain unexecuted.

## 2026-12-28 — Persist partial EventSub retry decisions on exceptions

- Retry persistence intent is now marked before removing a queued delivery. An outer `finally` persists history only after `_notification_lock` has been released, including when deduplication/accounting raises after the callback decision. The retry-active flag remains protected by its inner `finally`.
- Added a regression proving partial queue mutation is persisted outside the admission lock and the active guard is released when dedupe bookkeeping fails. Test added, not executed in this remote editing session.

## 2026-12-28 — Release EventSub retry guard on unexpected failures

- Wrapped the serialized retry critical section in `try/finally`, guaranteeing `_notification_retry_active` is cleared even if delivery bookkeeping unexpectedly raises. This prevents one internal accounting/storage defect from permanently disabling all future retry attempts with `retry_in_progress`.
- Added a regression that forces deduplication bookkeeping to raise and checks the active guard is released. Test added, not executed in this remote editing session.

## 2026-12-28 — Surface reentrant retry status in dashboard

- Added a fixed dashboard label for the EventSub `retry_in_progress` outcome so a nested/manual retry attempt is not shown as an unknown recovery reason.
- Extended the dashboard contract test. Test added, not executed in this remote editing session.

## 2026-12-28 — Prevent reentrant EventSub delivery retries

- Added an admission-lock-protected retry-active guard. If consumer callback code synchronously invokes manual retry while the current batch is still processing that same queued delivery, the nested attempt returns `retry_in_progress` instead of recursively invoking the callback or duplicating delivery.
- The active flag is cleared before releasing the queue lock, and the manual API reports the explicit reason. Added a reentrant-callback regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Snapshot EventSub retry queue results atomically

- Manual retry now receives its remaining-queue count together with its outcome from the same `_notification_lock` critical section. A concurrent socket/manual retry can no longer make the returned `pending` count describe a later queue state than the batch whose `retried` and `reason` values are reported. Legacy internal callers still receive an integer.
- Added a regression that inserts a new pending delivery immediately after the batch returns and verifies the manual response retains the batch-local zero-pending snapshot. Test added, not executed in this remote editing session.

## 2026-12-28 — Bind manual EventSub retry results to their own batch

- Manual retry now receives the outcome captured by its own serialized batch instead of rereading the shared last-outcome diagnostic after releasing the admission lock. Concurrent socket/manual retries can no longer overwrite the result reason between completion and response formatting. Existing internal callers retain the integer return contract.
- Added a regression simulating a competing retry updating shared diagnostics immediately after the manual batch returns. Test added, not executed in this remote editing session.

## 2026-12-28 — Avoid EventSub retry lock-order inversion

- Manual pending-delivery retry now snapshots session readiness under `_status_lock`, releases it, and only then reads the pending queue under `_notification_lock`. This removes an unsynchronized queue-length read and avoids introducing the reverse of the notification-to-status lock order used by retry admission.
- Added a regression confirming queued work is accurately reported while no session is ready. Test added, not executed in this remote editing session.

## 2026-12-28 — Preserve terminal EventSub callback-error outcomes

- Manual retry now reports `callback_error` even when the failed delivery was the final queued item. Previously the queue becoming empty incorrectly converted an ambiguous consumer failure into `completed`, hiding the failure from operators. Shutdown still takes precedence; backpressure remains prioritized when more work is queued.
- Added a regression for a callback error that drains the queue. Test added, not executed in this remote editing session.

## 2026-12-28 — Persist EventSub retry history outside admission lock

- Pending notification retry now records whether a callback outcome changed durable delivery/deduplication state, releases `_notification_lock`, and only then persists connection history. This removes storage/status-lock work from the admission critical section while keeping queue mutation and callback ordering serialized.
- Added a regression asserting the persistence hook runs without ownership of the notification admission lock. Test added, not executed in this remote editing session.

## 2026-12-28 — Preserve callback-error signal across mixed retry batches

- EventSub retry accounting now remembers whether any callback raised during the current batch. A later successful admission no longer overwrites that failure when more deliveries remain; backpressure remains the more actionable terminal outcome. History persistence also runs for callback-error-only batches so the dropped ambiguous delivery and dedupe marker are durable.
- Added a mixed batch regression covering one callback error, a later success, and a remaining queued delivery. Test added, not executed in this remote editing session.

## 2026-12-28 — Expose EventSub callback failures in retry outcomes

- Manual delivery retry now resets its last-outcome marker for each attempt, preventing stale backpressure/error status from a previous batch from leaking into the current result. When a callback raises and queued deliveries remain, the manual result reports `callback_error` distinctly instead of generic pending work.
- Dashboard maps this outcome to a fixed operator-facing label. Added runtime and dashboard contract regressions; tests added, not executed in this remote editing session.

## 2026-12-28 — Surface EventSub retry outcomes in dashboard

- The Commands & Redeems recovery summary now recognizes EventSub retry outcomes for shutdown interruption, consumer backpressure, bounded batch deferral, and remaining pending work. Labels are fixed local strings; unknown reason codes remain safely generalized.
- Expanded the dashboard contract regression for the new outcome labels. Test added, not executed in this remote editing session.

## 2026-12-28 — Report pending-delivery retry outcomes accurately

- Manual EventSub delivery recovery now distinguishes `backpressured`, `batch_limit`, generic `pending`, and `completed`, while preserving `shutdown_requested` as the highest-priority interruption result. Operators can tell whether a queue remains because the consumer rejected work or because the bounded batch intentionally deferred it.
- Added regression tests for backpressure and batch-limit outcomes. Tests added, not executed in this remote editing session.

## 2026-12-28 — Interrupt pending EventSub delivery recovery on shutdown

- Pending notification recovery now rechecks stop/session ownership before each queued callback. If an admission callback requests shutdown or replaces the active session, the callback already in flight is accounted for, but no subsequent queued delivery is invoked. Remaining entries stay queued for the next valid session, and the public result reports `shutdown_requested` rather than `completed`.
- Added a regression test that requests shutdown from the first callback and verifies the second delivery remains pending. Test added, not executed in this remote editing session.

## 2026-12-28 — Stop overflow replay promptly during provider shutdown

- Overflow recovery now checks the reconciliation stop signal before each Helix page and before admitting each redemption. If shutdown begins mid-page, the scan stops immediately, reports `shutdown_requested`, and deliberately leaves the durable cursor unchanged so the partially processed page is replayed after reconnect (already admitted redemptions remain protected by the status store's dedupe).
- Added a regression test that requests shutdown from the first recovered event and verifies the second item is not admitted and the cursor is not advanced. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate nested reconciliation health records

- Dashboard health rendering now treats only non-array objects as reconciliation result/recovery records, requires state values to be strings, and filters partial-recovery codes to known strings before lookup. Malformed arrays and non-string values therefore cannot masquerade as structured recovery diagnostics.
- Added a UI contract regression covering malformed nested records and partial-reason types. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep reconciliation health indicators fail-closed

- Missing, malformed, or array-shaped reconciliation snapshots now explicitly mark the dashboard indicator degraded instead of leaving a previous healthy state visible. Unknown state values also map to degraded, and the rendered summary is reflected in the element's accessible label.
- Added a UI contract regression for fail-closed health rendering. Test added, not executed in this remote editing session.

## 2026-12-28 — Improve reconciliation health timestamps and state semantics

- Dashboard now formats valid last/next run timestamps in the viewer's locale, safely falling back for malformed values. It also distinguishes stopped, pending/waiting/syncing, and stopping health states rather than marking every non-healthy state as unknown.
- Added a UI contract regression for timestamp validation and state mapping. Test added, not executed in this remote editing session.

## 2026-12-28 — Explain partial overflow recovery causes

- The Commands & Redeems health panel now translates known partial-recovery reason codes into concise labels (history window, scan/page limits, time budget, API availability). Unknown codes are omitted, and provider-supplied free text is never inserted into the dashboard.
- Expanded the dashboard UI contract test for the partial-reason allowlist. Test added, not executed in this remote editing session.

## 2026-12-28 — Show recovery progress counts in dashboard

- Extended the Twitch reconciliation health panel to show recovered/checked overflow totals and retried/pending EventSub delivery totals, plus an explicit partial marker. Counts use the existing safe-integer formatter; recovery reason labels remain allowlisted and untrusted provider text is not rendered.
- Expanded the UI contract regression to cover both counter pairs and partial status. Test added, not executed in this remote editing session.

## 2026-12-28 — Surface Twitch recovery failures in the dashboard

- The Commands & Redeems reconciliation health panel now shows bounded, human-readable overflow and pending-delivery recovery outcomes and labels known degraded components. It uses fixed local labels and allowlists rather than rendering arbitrary callback text, making recovery diagnostics actionable without exposing untrusted strings.
- Added a UI contract regression for the recovery issue labels and summary rendering. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence reconciliation cycle startup against shutdown

- The worker now rechecks its stop signal while holding the reconciliation health lock immediately before publishing `syncing`. This closes the race where shutdown could publish `stopping` between the loop's initial stop check and the state transition, allowing a late `syncing` update or a new cycle attempt.
- Added a coordinated regression that pauses the worker at its wait boundary, requests shutdown, and verifies no run begins and health remains stopped. Test added, not executed in this remote editing session.

## 2026-12-28 — Make reconciliation shutdown and result accounting atomic

- Both successful and exceptional reconciliation publication now recheck the stop signal while holding the health lock. If disconnect wins the lock, late success or callback-cancellation exceptions are discarded without incrementing run counts, changing failure state, or notifying observers.
- Added a coordinated regression for a Helix callback that raises after shutdown begins. Test added, not executed in this remote editing session.

## 2026-12-28 — Discard in-flight reconciliation results after shutdown

- The worker now rechecks its stop signal after the authoritative Helix scan and before publishing completion. If disconnect begins while that request is in flight, its late result is discarded: no completed-run count, health snapshot, or status observer event is emitted after shutdown.
- Added a coordinated regression test that blocks the Helix callback, requests stop, then releases the callback and verifies the cycle is discarded and the worker exits cleanly. Test added, not executed in this remote editing session.

## 2026-12-28 — Require complete reconciliation summary counters

- Overflow recovery summaries must include valid `checked` and `recovered` counts; pending-delivery summaries must include `pending` and `retried`; Helix summaries must include `checked`. Missing counters can no longer be interpreted as a successful empty reconciliation.
- Added regression coverage for empty Helix results and omitted overflow counters. Tests added, not executed in this remote editing session.

## 2026-12-28 — Enforce consistency of partial-recovery metadata

- Overflow recovery summaries now reject non-empty `partial_reasons` unless `partial` is explicitly true. This prevents contradictory summaries from being accepted as complete merely because the top-level reason says completed.
- Added regression coverage for a completed result with `partial: false` and a non-empty partial-reason list. Test added, not executed in this remote editing session.

## 2026-12-28 — Degrade health for malformed Helix counters

- Helix reconciliation result validation now distinguishes a valid empty summary from malformed known counters. Boolean, negative, oversized, or non-integer counter values invalidate the summary and mark the reconciliation cycle degraded instead of silently omitting the field and reporting success.
- Added regression coverage for a boolean `checked` count. Test added, not executed in this remote editing session.

## 2026-12-28 — Degrade health for malformed overflow metadata

- Recovery summary normalization now records malformed known fields instead of silently dropping them. Invalid reason strings, counters, `partial` flags, and partial-reason arrays mark overflow recovery as invalid and degrade the reconciliation cycle, even if the top-level reason claims completion.
- Added regression coverage for a string-valued `partial` flag falsely accompanying a completed result. Test added, not executed in this remote editing session.

## 2026-12-28 — Cover reconciliation thread-start rollback

- Added focused regression coverage for operating-system/thread-runtime failure during reconciliation worker startup. The test verifies the adapter does not retain a phantom worker reference, leaves the stop signal set, and returns health to a terminal stopped state. Existing runtime rollback was already present; this milestone closes its missing test coverage. Test added, not executed in this remote editing session.

## 2026-12-28 — Isolate reconciliation observer payloads from health state

- Reconciliation health now stores a deep-copied result snapshot and status observers receive a separate deep copy. A callback can no longer mutate nested recovery summaries or issue lists retained in internal health state.
- Added a regression where an observer deliberately mutates nested payload fields and verifies the stored health snapshot remains intact. Test added, not executed in this remote editing session.

## 2026-12-28 — Whitelist reconciliation health summaries

- Recovery and Helix callbacks now publish only a bounded allowlist of exact primitive summary fields. Unknown keys and arbitrary object values are discarded before health snapshots or status observers receive them; counts are exact non-negative integers with a hard upper bound, and partial-reason arrays are bounded plain strings.
- Added a regression proving arbitrary objects in otherwise valid exact-dictionary results are not copied into health. Test added, not executed in this remote editing session.

## 2026-12-28 — Require plain recovery reason strings

- Redemption recovery classification now requires exact built-in strings before checking status reason allowlists. This prevents custom `str` subclasses from running attacker-controlled hashing or equality code during worker health accounting.
- Added a regression using hostile string subclasses in both recovery summaries. Test added, not executed in this remote editing session.

## 2026-12-28 — Treat malformed Helix reconciliation results as degraded

- A non-exact-dictionary result from the authoritative redemption reconciliation callback is now explicitly classified as a Helix reconciliation issue. The worker no longer reports a healthy cycle merely because the two independent repair callbacks succeeded; the invalid result remains visible and triggers the existing bounded exponential retry backoff.
- Strengthened the hostile-dictionary regression to assert degraded health and failure accounting. Test updated, not executed in this remote editing session.

## 2026-12-28 — Validate redemption reconciliation result records exactly

- Supervised redemption recovery and Helix reconciliation now accept only exact built-in dictionaries from result callbacks. Dict subclasses are normalized to invalid-result markers before any custom mapping methods can execute, avoiding untrusted `.get()`/iteration behavior in the worker's health and backoff path.
- Added a regression using hostile dict subclasses for both recovery and Helix results. Test added, not executed in this remote editing session.

## 2026-12-28 — Reject reconnect while the previous redemption worker is exiting

- Reconciliation startup now distinguishes an active worker from a worker whose stop signal is already set. It remains idempotent for a healthy active worker, but fails startup while an older worker is still unwinding rather than silently treating that worker as the new connection's scheduler.
- Added a regression test that holds a stopping worker alive and verifies restart fails closed without clearing its reference or stop signal. Test added, not executed in this remote editing session.

## 2026-12-28 — Publish reconciliation stopped state only on worker exit

- Self-initiated disconnect from a reconciliation status callback previously marked the worker stopped and cleared its thread reference before the current thread had actually exited. The worker now owns terminal-state publication in a `finally` block; self-stop leaves health at `stopping` until the thread exits, while external stop continues to join and publish completion.
- Strengthened the reentrant-disconnect regression to assert the intermediate stopping state and final stopped state after join. Test updated, not executed in this remote editing session.

## 2026-12-28 — Attempt both Twitch worker shutdowns on disconnect

- Provider disconnect now attempts redemption reconciliation and EventSub shutdown independently. A timeout or exception from one worker no longer prevents the other worker from receiving its stop request. Lifecycle reporting remains attached until both shutdowns succeed, preserving registry retry behavior.
- Added a regression test where reconciliation shutdown fails and verifies EventSub is still stopped and the lifecycle reporter is retained. Test added, not executed in this remote editing session.

## 2026-12-28 — Roll back both Twitch workers after partial startup failure

- Connection startup rollback now stops the redemption reconciliation worker as well as EventSub, collecting cleanup failures so one failed stop does not skip the other worker's cleanup. A partially launched reconciliation worker can no longer be left behind when startup raises.
- Added a regression test that launches a real worker thread and then simulates a startup exception, verifying both workers are stopped and scheduler state is cleared. Test added, not executed in this remote editing session.

## 2026-12-28 — Serialize Native Twitch adapter lifecycle transactions

- Added a dedicated reentrant adapter lifecycle lock around complete `connect()` and `disconnect()` operations. Concurrent disconnect can no longer stop workers halfway through an in-flight connect, and reconnect cannot race a prior disconnect's worker cleanup. Internal locked implementations preserve the public API and allow same-thread lifecycle callbacks to re-enter safely.
- Added a concurrency regression that blocks connect during OAuth status lookup, starts disconnect concurrently, then verifies connect completes before disconnect stops both workers. Test added, not executed in this remote editing session.

## 2026-12-28 — Cover reentrant redemption shutdown callbacks

- Added a concurrency regression for a reconciliation status observer that synchronously calls `disconnect()` from the worker thread. This exercises the reentrant callback-admission lock and the self-join avoidance path together, asserting the worker exits and health remains stopped without scheduling another run.
- Test added, not executed in this remote editing session.

## 2026-12-28 — Serialize redemption status callbacks with shutdown

- Redemption reconciliation status observers now share a reentrant admission lock with shutdown publication. A callback already admitted is allowed to finish before shutdown proceeds, while no new callback can begin after the stop signal is published. Reentrancy preserves observers that synchronously query health or disconnect the provider.
- Added a concurrency regression test proving shutdown waits for an in-flight observer and completes cleanly. Test added, not executed in this remote editing session.

## 2026-12-28 — Stop redemption reconciliation before the next Helix scan

- The supervised redemption worker now checks its stop signal after pending-delivery recovery and before starting the separate authoritative Helix scan. A disconnect arriving during repair no longer allows another outbound API workflow to begin.
- Updated lifecycle regressions to assert the Helix scan is skipped when pending recovery requests shutdown. Tests updated, not executed in this remote editing session.

## 2026-12-28 — Fence required-chat shutdown exceptions by claim

- Required-chat recovery now propagates a shutdown exception only while both the captured session generation and original opaque retry claim remain current. A late shutdown signal from a superseded provider attempt is discarded rather than escaping into the live socket worker; genuine owned shutdown still marks the retry stopped.
- Added a regression test for replacement of the retry claim before a late shutdown exception. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence optional recovery shutdown exceptions by claim

- Optional recovery now propagates a shutdown exception only while the current session still owns at least one original retry claim. A stale adapter exception after all claims have been superseded is discarded, so it cannot terminate the active worker or disturb replacement retry state. Owned claims are still marked stopped before a genuine shutdown exception propagates.
- Added a regression test for claim replacement followed by a late shutdown exception. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore superseded optional authorization failures

- Optional recovery authentication handling now requires ownership of at least one original opaque retry claim as well as the current session. A late authorization failure from a superseded batch can no longer terminate the live worker or alter newer retry state.
- Added a regression test replacing the event claim before raising an authorization failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore superseded required-chat authorization failures

- Required-chat recovery now treats a lost retry-claim token like a retired session when handling authentication failures. A provider response from a superseded attempt can no longer terminate the live socket worker even if the session itself remains current.
- Updated the regression test to assert the replacement retry claim remains intact and the stale auth exception is ignored. Test added/updated, not executed in this remote editing session.

## 2026-12-28 — Publish optional recovery outcomes only for owned claims

- Optional recovery now filters provider outcomes against opaque claim tokens immediately before publication. If a manual retry replaces a claim while the provider request is in flight, that event's stale result is excluded from family health aggregation and retry history; if every claim was replaced, the old batch publishes nothing.
- Added a regression test for a replaced claim during a normal provider return. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence stale optional transient failures before telemetry

- Optional recovery now checks session generation and outstanding claim ownership as soon as a generic provider exception is caught. Retired batches return before the completion clock or retry publication, avoiding unnecessary host callbacks and stale bookkeeping.
- Added a regression test that replaces the session during a transient provider failure and verifies only the initial scheduler clock runs. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore retired required-chat authorization failures

- Required-chat recovery now returns quietly when an authentication exception arrives after its session generation has been replaced. Previously, the stale exception could escape the recovery helper and terminate the replacement session's socket worker even though the old attempt no longer owned its retry claim.
- Added a regression covering session replacement during an in-flight provider authorization failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Discard stale required-chat failures before telemetry

- Required-chat recovery now fences session generation and claim ownership immediately on the generic provider-failure path, before invoking the injected completion clock. Late failures from retired sessions can no longer trigger host telemetry callbacks or influence retry publication.
- Added a regression test asserting a stale provider failure skips the clock and recovery history. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence optional recovery after provider return

- Optional subscription recovery now revalidates the captured session ID and generation immediately after the subscription adapter returns, before interpreting or publishing its result. A late normal return from a retired adapter is discarded just like a late exception.
- Added a regression test for replacement-session handoff during a normal provider return. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep required-chat recovery clock outside status lock

- Required-chat retry now snapshots session/spec/retry state under lock, samples the injected clock outside it, then revalidates the session and object identities before claiming the single-flight recovery slot. This avoids executing host callbacks inside the status critical section without weakening stale-claim fencing.
- Added a lock-ownership regression test. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence EventSub reader after notification retry callbacks

- The socket reader now rechecks its captured session generation immediately after pending-notification retry callbacks. If application admission synchronously replaces the session, the retired reader exits before socket I/O or later recovery scheduling.
- Added a regression that replaces the session from the retry hook and asserts no subsequent socket read. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep EventSub status observers outside state locks

- State/history publication remains atomic under the status lock, while optional status observers now run after releasing it. This prevents observer-triggered lifecycle calls from inverting EventSub admission and lifecycle lock ordering.
- Added a regression asserting status observers run without status-lock ownership. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep EventSub frame clock callbacks outside admission locks

- Notification and keepalive frame handling now samples the injected activity clock before acquiring notification/status locks, then applies the timestamp only after the existing stop and session-generation fence.
- Added a regression checking the clock callback owns neither lock for notification nor keepalive handling. Test added, not executed in this remote editing session.

## 2026-12-28 — Repair Native Action registry construction

- Removed a stale registration referencing an undefined `argument_to_variable` executor. Core registry construction now retains the implemented `argument_copy_to_variable` handler and registers variable deletion once.
- Added a focused regression that builds the complete Core executor registry and checks the expected argument/variable actions are available without duplicate types. Test added, not executed in this remote editing session.

## 2026-12-28 — Remove duplicate Native Action registration

- Removed the shadowed `core.json.object-values` registration so the single stricter implementation is consistently selected. The duplicate previously caused the earlier implementation to be silently overwritten during registry construction.

## 2026-12-28 — Strict profile records at Twitch reward resolution

- Reward profile lookup now accepts only plain dictionary records, avoiding execution of custom mapping overrides while resolving a provider redemption.
- Added a dispatch regression confirming subclassed profile records are rejected before queue admission. Test added, not executed in this remote editing session.

## 2026-12-28 — Sanitize Twitch reward titles

- Reward titles now pass through the same URL, domain and email redaction as other untrusted Twitch text before entering command context, prompts, history or action handlers.
- Added a dispatch-level regression for email-like reward titles. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce strict reward status identity types

- Twitch redemption status synchronization now rejects custom reward mappings, reward-ID string subclasses and broadcaster-ID string subclasses before storage access.
- Added regression coverage asserting malformed types never call the status store. Tests added, not executed in this remote editing session.

## 2026-12-28 — Tighten Twitch reward domain-boundary types

- Reward execution and status synchronization now require plain dictionaries and plain-string reward IDs, preventing custom mapping/string subclasses from crossing the native dispatch boundary.
- Added regression coverage for reward mapping, ID and title subclasses. Tests added, not executed in this remote editing session.

## 2026-12-28 — Redact contact details in Twitch reward redeemer names

- Native reward dispatch now redacts links, domains and email addresses in redeemer display names before those names reach templates, prompts, history or action handlers.
- Added a normalized EventSub regression asserting both user-facing display-name fields are sanitized. Tests added, not executed in this remote editing session.

## 2026-12-28 — Redact contact details in Twitch chat display names

- Native chat dispatch now applies the same link/domain/email redaction to the viewer display name that it already applies to command input, before the value reaches prompts, history or action handlers.
- Added a normalized EventSub regression confirming email-like display names are redacted. Tests added, not executed in this remote editing session.

## 2026-12-28 — Reject raw control characters in native command events

- Command event text validation now rejects control characters, DEL and unpaired Unicode surrogates before whitespace normalization, preventing malformed provider payloads from being silently rewritten into valid command labels or chat input.
- Corrected regression inputs to instantiate actual DEL/surrogate characters rather than literal backslash escape text.

## 2026-12-28 — Harden native command catalog text validation

- GetCommands discovery now rejects control characters, DEL and invalid Unicode surrogate code points in command labels before normalization or profile-ID derivation. Command names and provider IDs must be plain strings, preventing hostile string subclasses from entering identity resolution.
- Added focused catalog regressions for invalid Unicode/control text and string subclasses. Tests added; not executed in this remote editing session.

## 2026-12-28 — Add automated profile backup integrity tests

- Extracted canonical JSON serialization, SHA-256 digest generation and verification into a shared browser/CommonJS helper loaded before the Commands & Redeems editor.
- Added Node built-in tests for recursive key-order stability, array/type sensitivity, successful digest verification, changed-profile rejection and malformed/unsupported integrity metadata.
- Executed `node --test tests/test_profile_backup.js`: 4 tests passed.

## 2026-12-28 — Canonicalize profile backup integrity checks

- SHA-256 now covers a deterministic, recursively key-sorted JSON representation of the profile array, so harmless object-key reordering by editors or other JSON tools does not invalidate a backup.
- Schema-v2 integrity metadata identifies the canonicalization scope; imports reject unsupported or missing scopes rather than silently verifying a different representation.
- Schema-v1 imports remain compatible. Browser tests were not run in this remote editing session.

## 2026-12-28 — Add integrity verification to profile backups

- New dashboard exports use a SHA-256 digest over the exact serialized profile array and identify the backup as schema version 2.
- Import verifies the digest before profile validation or any server write; damaged or altered v2 backups are rejected. Existing schema-version-1 backups remain importable for compatibility.
- Verification uses the browser Web Crypto API. Focused manual/browser verification remains outstanding; tests were not run in this remote editing session.

## 2026-12-28 — Connect profile backup to the dashboard

- The Commands & Redeems export button now fetches a fresh, authoritative server-side profile snapshot before creating the downloadable backup, instead of exporting potentially stale browser state.
- The UI validates the export envelope, disables the control while exporting, reports failures, and still marks all exported profiles as disabled drafts for safe import.

## 2026-12-28 — Add command/redeem profile export API

- Added a portable, read-only profile backup endpoint (`GET /api/v1/commands-redeems/profiles/export`) with schema version and profile count. Export omits the optimistic-concurrency revision; imports continue to force drafts disabled.
- Added focused ProfileStore export coverage. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object reconstruction

- Added `core.json.object-from-entries` to rebuild an object from ordered `[key, value]` pairs. Invalid entries and duplicate keys fail before writing; source arrays remain unchanged and serialized output is capped at 16 KB.
- Added runtime and definition regressions, dashboard editor and palette entry. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object values

- Added `core.json.object-values` to extract property values into an ordered array without mutating the source. It validates JSON-compatible values and enforces the existing 16 KB output bound.
- Added runtime and definition regression coverage, dashboard editor and palette entry. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object key rename\n\n- Added `core.json.object-rename` to rename an existing property in a copied object, preserving property order and values. Missing keys and collisions fail without mutating the source; output is capped at 16 KB.\n- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests have not yet been executed.\n\n## 2026-12-28 — Add JSON object defaults

- Added `core.json.object-defaults` to fill only missing properties from a defaults object. Existing values win even when explicitly null, false, zero or empty string; inputs remain unchanged and output is capped at 16 KB.
- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Add JSON object property omission

- Added `core.json.object-omit` to copy a JSON object while excluding a selected array of property names. Unknown keys are ignored, source order is preserved, cancellation is checked during traversal, and output is capped at 16 KB.
- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Add bounded nested JSON array flattening

- Added `core.json.array-flatten` with configurable expansion depth (1–16), stable item ordering, cancellation checks, and 4,096-item/16 KB output limits. The operation copies into a destination variable without mutating its source.
- Added runtime and definition regressions, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Support escaped JSON property paths