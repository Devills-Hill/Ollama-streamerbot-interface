# Twitch native parity implementation priority plan

**Date:** 2026-12-24  
**Branch:** `develop`  
**Parent plan:** `ROADMAP_V2.0.md` — Phase 0 baseline consolidation, then Phases 1–3 implementation and Phase 7 acceptance.  
**Evidence rule:** this is a sequencing plan based on the historical reference audits and current source inspection. It does not claim API support, completed implementation, passing tests or live acceptance.

## 1. Decisions that shape the order

1. **Finish the Phase 0 verification gate before broad feature expansion.** The current repository has substantial test coverage recorded, but tests are marked present/not executed; clean compilation, full regression, clean container build/startup and live-provider acceptance remain open.
2. **Prove the existing runtime vertical slice first.** Current source does more than define action schemas: `NativeActionService` registers chat send/reply and timeout/ban/unban executors; `HeadlessChatbotRuntime` injects provider callbacks; native Twitch adapter exposes chat and moderation transports; normalized native chat/follow/raid/subscription/reward/lifecycle events are dispatched through runtime paths. The actual supported event/action combinations and edge cases still need exact-HEAD regression and controlled acceptance.
3. **Implement application-owned features independently of Twitch APIs.** User membership groups and sub-counter policy/state are application-domain concerns. They should not be blocked on speculative provider endpoints, nor confused with action-definition groups.
4. **Prefer read-only, well-specified operations before side effects.** Resolve current official API contract, authorization and identity first; then add typed query models and finally mutations with explicit unknown outcomes/reconciliation.
5. **Do not implement every historical operation just to reach a count.** Historical WIP, deprecated, unsupported, duplicate or unsafe contracts must be marked not applicable/unsupported with evidence. Compatibility is not permission to invent semantics.
6. **Capability means executable and authorized.** A schema, helper transport or EventSub subscription alone is not full feature support. A capability is supported only when its required runtime path, grant/role, tests and documented failure behavior are in place.



**P1 replay safety coverage update:** the deterministic HeadlessRuntime fixture suite now has a committed emergency-stop regression for native chat output. This is source/test coverage only; it does not establish passing execution or live Twitch acceptance. Exact-HEAD test execution remains part of P0/P1 exit evidence.



**P1 replay safety coverage update:** deterministic HeadlessRuntime replay now has committed regressions for emergency stop, offline mode and the global native-action execution disable switch. These are source/test coverage only; execution and live-provider acceptance remain unverified.

## 2. Ranked work packages
**P1 corrupt-journal startup evidence coverage:** extended the invalid-startup integration test to verify fail-closed scheduler behavior, checksum-verifiable forensic evidence preservation, and unchanged original bytes. Test committed, not executed; no new native Twitch parity is claimed.

**P1 batch shutdown recovery integration:** added a real-journal restart test for terminal persistence failures across three queued invocations and one running invocation. Fresh-process-style reconciliation must classify all unresolved records as interrupted; it must not replay them. Test committed, not executed.

**P1 scheduler batch-shutdown durability coverage:** added a regression where each queued cancellation journal write fails. The shutdown loop must continue through the full batch, preserve in-memory cancellation for every queued invocation, and expose restart-required journal degradation. Test committed, not executed.

**P1 scheduler shutdown durability follow-up:** added a regression for a failed durable write while shutdown cancels queued work. The scheduler marks recovery degraded/restart-required and the queued runner remains unexecuted. Source/test coverage only; execution remains pending.

**P1 scheduler durability coverage:** added a regression for terminal invocation-journal write failure. Runtime job state remains inspectable, scheduler health becomes degraded/restart-required, and new action admission is blocked. This is committed source/test coverage, not execution evidence.

**P1 shutdown/cancellation coverage:** added a deterministic durable-journal regression for scheduler shutdown while a native action is running. It verifies shutdown cancellation survives a later successful runner return in both scheduler state and persisted invocation state. Committed coverage is not execution evidence.

**P1 scheduler lifecycle coverage:** added a durable-journal regression for cancellation accepted while a native action is running but before its runner returns. A late successful runner result must not overwrite cancellation in either scheduler state or the journal. This is committed test coverage, not executed evidence.


| Rank | Work package | Classification | Why this order | Exit evidence |
|---|---|---|---|---|
| P0 | Baseline verification and audit correction | Cross-cutting Phase 0 gate | Avoid adding features on an unverified branch; correct source-backed inventory first | Exact-HEAD compile/focused/full tests, container build/startup, corrected runtime wiring map, recorded SHA and command |
| P1 | Native event-to-action vertical slice | Shared runtime / provider integration | Existing paths already span EventSub, normalized events, trigger router, action service, queue and provider transports | Deterministic replay and tests for chat, follow, raid, subscription, redemption and stream lifecycle; dedupe, cancellation, safety and forbidden-side-effect assertions; controlled Twitch acceptance |
| P2 | Application-owned user membership groups | Provider-neutral domain feature | No Twitch API dependency; useful reusable domain primitive; distinct from action groups | Versioned durable group/member model, stable provider-qualified identity, atomic/revision-checked mutations, query API, migration/import/export, action integration and restart/concurrency tests |
| P3 | Twitch read-only identity and audience queries | Provider-dependent read feature | Reuses existing Helix identity/token foundations; lower side-effect risk than writes | Official contract/scope review; bounded pagination/cache/freshness; typed outputs; privacy tests; actions for verified user/profile, follower and subscriber queries only where supported |
| P4 | Subscription/follow/reward event semantics | Provider-dependent event feature | Existing EventSub ingestion exists but legacy classification/aggregation and full event semantics are incomplete | Exact event type/version and scope mapping, normalized event model, delivery dedupe, gift/upgrade/pay-it-forward semantics where documented, subscriber/reward trigger fixtures and live acceptance |
| P5 | Application-owned sub-counter and reward organization | Provider-neutral domain feature | Counter rollover and reward groups/counters must not be inferred from Twitch event totals or imagined provider endpoints | Explicit ownership/migration policy, durable atomic counters, rollover rules, reset semantics, reward grouping/metadata model and deterministic persistence/recovery tests |
| P6 | Verified Twitch channel and community read/write APIs | Provider-dependent mixed feature | Viewer count, channel metadata/tags, clips, markers and moderator/VIP queries require current endpoint/scope/role verification | Official endpoint contract matrix; least-privilege scopes; typed actions; bounded requests; mutation reconciliation; capability states and live acceptance |
| P7 | Polls, predictions, outgoing raids and advertising | Provider-dependent side effects | Broad side-effect surface, lifecycle complexity, account permissions and ambiguous mutation outcomes | Verified API support; typed create/update/terminate/resolve contracts; EventSub lifecycle normalization; unknown-outcome reconciliation; per-operation acceptance |
| P8 | Charity and Guest Star | Provider-dependent / contract-gated | Guest Star reference read schemas are partly WIP; endpoint/scope details need current verification; high integration surface | Complete current provider contract and reference schema before implementation; otherwise explicitly unsupported, not approximated |

## 3. Application-owned work: implementation detail

### User membership groups (P2)

Historical Add User To Group, Remove User From Group and User In Group are Streamer.bot-managed membership operations. They are not Twitch platform user groups. Native action-definition groups organize automation definitions; nested `group` steps control execution. Neither is a viewer membership store.

Implement a provider-neutral membership service with:
- Stable group IDs and normalized display names.
- Member keys based on provider + platform + immutable account/user ID; login/display name are mutable labels.
- Optional unresolved/imported legacy member records that cannot trigger provider actions until identity is verified.
- Atomic add/remove/check semantics and explicit not-found/duplicate behavior.
- Revision-checked updates, bounded member/group counts and safe concurrent writes.
- Versioned persistence, backup/restore and migration preview.
- No collection of email or unrelated profile data.

### Subscriber counter (P5)

Do not derive an authoritative legacy counter by merely summing observed EventSub notifications. Define:
- Whether count is application-owned or imported from a trusted baseline.
- How subscriptions, gift bundles, resubs, upgrades and pay-it-forward are counted.
- Rollover threshold, rollover count and reset behavior.
- Idempotency key and replay policy per provider delivery.
- Atomic persistence and recovery across restart.
- Exact legacy output mapping.

### Reward groups/counters (P5)

Treat grouping, pause state, counters and user counters as application-owned metadata unless a current documented provider operation proves otherwise. Keep provider reward ID separate from local grouping/counter IDs.

## 4. Provider-dependent implementation gates

Before any provider-dependent package is promoted into implementation, add an official-contract record with:
- Current endpoint/event type and version.
- Required scopes and account roles.
- Request/response schema and provider limits.
- Pagination, freshness and rate-limit behavior.
- Error taxonomy and retryability.
- Whether a mutation is idempotent or requires reconciliation after timeout.
- Test fixture provenance and live-acceptance procedure.

Specific guardrails:
- Do not infer present viewers from recent chatters.
- Do not infer current concurrent viewer count from raid viewer count.
- Do not infer team membership from deprecated endpoints.
- Do not treat subscription event counts as authoritative subscriber totals.
- Do not assume historical channel-tag limits/enums are current.
- Do not expose private subscription/moderator/VIP fields without the correct authorization.
- Do not automatically retry uncertain side effects such as raids, commercials, poll/prediction changes, reward mutations or Guest Star session/slot changes.
- Preserve integer minor-unit values for charity amounts.

## 5. Existing runtime slice: verify, do not overstate

Current source inspection confirms these wiring points:
- `NativeActionService` registers `chat.send`, `chat.reply`, `moderation.timeout`, `moderation.ban` and `moderation.unban` executors.
- `HeadlessChatbotRuntime` injects chat and moderation callbacks into the service.
- Runtime callbacks select the active provider adapter, enforce shared safety/emergency-stop boundaries and map unconfirmed provider results to failure/unknown outcomes.
- The Twitch adapter exposes chat send/reply capability and dedicated timeout/ban/unban transport when the separate moderator grant is connected.
- Native Twitch chat, follow, raid, subscription, reward-redemption and stream lifecycle events have normalized dispatch paths in the runtime.

This is meaningful implementation, not release acceptance. The offline replay harness now covers mapper-supported chat, follow, raid, subscription, reward-redemption and stream-lifecycle fixture paths, including offline lifecycle handling and unsupported-event rejection. It still does not cover every provider/event family, real provider transport, moderation callbacks or inference. The new regression cases are committed but not executed; exact-head test execution, browser checks and controlled live acceptance remain outstanding. The action execution engine is a generic executor runner; runtime wiring is supplied by the service and HeadlessRuntime layers, so assessments must inspect all three rather than infer from `action_execution.py` alone.

## 6. Required implementation loop for each package

1. Read the current V2.0 roadmap and feature inventory.
2. Verify current source and official provider contract (where applicable).
3. Define typed models and explicit unsupported/error states before editor controls.
4. Implement one vertical slice through validation → service → executor → runtime/provider → capability/diagnostics.
5. Add deterministic tests for valid, invalid, unauthorized, duplicate, timeout, cancellation, stale identity and restart/recovery paths.
6. Run focused tests and relevant regression locally; record exact commit SHA and command. No GitHub Actions.
7. Perform browser and controlled live-provider acceptance where applicable.
8. Update `ROADMAP_V2.0.md`, `docs/V2.0_FEATURE_STATUS.md` and the relevant parity audit with evidence. Never convert “tests present” into “tests passed” without execution.

## 7. Immediate next steps

1. Execute the current `develop` compile and test suite locally; specifically include the repaired subscription gift classification and confirm the restored trigger-router test methods are discovered. If the development environment cannot run them, record the blocker and keep acceptance open.
2. Run clean container build/startup and record reproducible commands.
3. Correct the earlier Twitch chat/moderation audit wording to reflect the service/runtime provider wiring now confirmed in source.
4. Extend the deterministic HeadlessRuntime replay harness across mapper-supported native Twitch event families. The current slice admits chat, follow, raid, all four mapper-supported subscription event types (subscribe, gift, message/resub and end), reward-redemption and stream lifecycle fixtures, with regression cases for action identity, offline lifecycle handling and unsupported-event rejection. These tests are committed but not executed; this does not close P0.
5. Start P2 user membership groups only after the baseline and runtime safety tests are green.

## Trigger filter validation follow-up — 2026-12-24

A focused router review found malformed numeric range filters could raise during comparisons rather than fail closed. Raid viewer-count and reward-cost bounds now require non-negative integer values (excluding booleans), reject inverted ranges and reject invalid event values when filtering. Regression coverage includes malformed types, booleans, negatives, inverted ranges and preservation of the delivery claim for a later valid definition. The source and test commits are present, but tests remain unexecuted. P0 exact-HEAD execution is still the next verification gate.

## Regression test source correction — 2026-12-24

A follow-up review of the numeric trigger-filter test found a missing closing parenthesis in its final positive-match assertion. Corrected it in `tests/test_action_trigger_router.py`. This confirms P0 cannot be considered complete from source inspection alone. Exact-HEAD Python compilation, focused tests and full regression still require a local checkout/runtime; no GitHub Actions were used.

## Chat-command filter validation — 2026-12-24

A source review found malformed `case_sensitive` values were treated as false and malformed command strings could be accepted as configurations. The router now rejects non-boolean flags and requires a single non-empty command token without surrounding whitespace. Regression coverage includes malformed values and delivery-claim preservation. Tests remain unexecuted; P0 exact-HEAD compilation and regression remain the priority.

## Malformed trigger-type validation — 2026-12-24

Source review found unhashable list/mapping values in persisted trigger `type` fields could raise during supported-type set membership. The router now validates string type before membership; regressions verify fail-closed behavior and delivery-claim preservation. Tests remain unexecuted. P0 exact-HEAD compilation and regression remain outstanding.

## Runtime replay scope update — 2026-12-24

The current HeadlessRuntime replay harness and fixtures cover mapper-supported chat, follow, incoming raid, all four mapped subscription notification subtypes, reward redemption, and stream online/offline lifecycle. This is source/test coverage through normalized intake, queue/consumer, trigger routing and execution with fake/no provider transports; it is not proof of live Twitch behavior. Exact-HEAD test execution remains part of P0, and controlled provider acceptance remains part of P1.

## Subscription gift-filter validation — 2026-12-24

A source review found `channel.subscription` trigger definitions did not explicitly validate the type of a present `is_gift` filter. The router now requires a boolean and regression coverage checks malformed substitutes plus delivery-claim preservation. Tests remain unexecuted; P0 exact-HEAD compilation and regression remain outstanding.


### Subscription envelope validation follow-up

Reject unrecognized subtype strings whenever a generic `channel.subscription` envelope supplies `data.event_type`. Keep absent subtype metadata compatible with an explicit boolean gift flag, and retain the normalized envelope as authoritative for specific subtypes. Focused regression is committed but not executed; validate through the P0 exact-HEAD suite before live acceptance.


## Offline replay consumer-error visibility — 2026-12-24

The P0 replay harness now checks the runtime's recorded event-consumer error after queue drainage. This closes a false-success gap because the consumer acknowledges queue tasks in a `finally` block even after an event handler exception. A focused regression injects that exception. The source and test are committed, but neither this regression nor the wider suite has been executed. This does not close P0 or establish live-provider acceptance.


## Queue pause declaration syntax repair — 2026-12-24

Current `develop` source inspection found a missing colon on `ActionQueueScheduler.pause`, making the scheduler module syntactically invalid. Corrected in commit `5b551d70774aa6dacf0cb0c8a935e16d87acd37e`. No compilation or tests were executed; P0 exact-HEAD validation remains the next gate.


## Queue worker-limit diagnostic correction — 2026-12-24

The shared queue scheduler now reports its actual maximum worker count (8) in invalid-configuration errors; a regression test covers the diagnostic. This is a minor scheduler correctness fix and does not change the P0 exact-HEAD validation gate. Tests remain unexecuted.


## Per-action worker-share minimum correction — 2026-12-24

Corrected a shared scheduler policy edge case: per-action concurrency now has a minimum of one worker rather than an unconditional minimum of two, so low configured percentages are respected. Added a regression for a 1% share on an eight-worker queue. Tests remain unexecuted; this does not change the P0 exact-HEAD validation requirement.


## Queue shutdown retry diagnostic reset — 2026-12-24

Corrected stale lifecycle telemetry after a timed-out shutdown: a subsequent successful blocking shutdown retry now clears the timeout flag, while non-blocking calls preserve the last blocking-wait result. Regression coverage is committed but unexecuted. P0 exact-HEAD validation remains outstanding.



## Worker-initiated shutdown timeout telemetry — 2026-12-24

The scheduler already avoided joining the calling worker during worker-initiated shutdown, but the subsequent liveness check still counted that thread and incorrectly marked the wait as timed out. The liveness check now excludes the caller; a regression asserts the diagnostic remains clear when no other worker remains alive. This is a scheduler correctness repair, not a change to Twitch parity scope. Tests remain unexecuted; P0 exact-HEAD compilation and regression remain outstanding.


## Worker shutdown diagnostic boundary coverage — 2026-12-24

Added complementary coverage for the shutdown telemetry fix: while the calling worker is excluded from timeout detection, a distinct blocked worker must still cause a timeout result. The test also checks that a later successful shutdown clears the flag. This strengthens scheduler lifecycle regression coverage only; P0 exact-HEAD compile and test execution remain outstanding.


## Queue cancellation completion linearization — 2026-12-24

Terminal job status is now committed under the same condition lock as cancel(), closing a race where cancellation could be accepted after the worker's cancellation check but before its terminal status write. A deterministic regression blocks result-status extraction while a cancellation request is accepted, then verifies the worker observes that request at the terminal-state boundary and records the job as cancelled. This is scheduler correctness hardening; P0 executable validation remains outstanding.


## Queue cancellation on exceptional runner exit — 2026-12-24

The worker exception handler now selects cancelled versus failed under the same scheduler condition lock used by cancel(), closing the exceptional-exit counterpart to the normal-return cancellation race. Regression coverage accepts cancellation while a runner is held, then releases a controlled exception and checks that the terminal state is cancelled. P0 executable validation remains outstanding.


## Runner result status single-read and cancellation assertion — 2026-12-24

The committed result-status/cancellation regression had an incorrect `completed` expectation despite asserting cancellation was accepted. It now expects `cancelled`. The same review found nested `getattr` defaults eagerly accessed a property-backed result status twice; the worker now reads it once, and the regression asserts one access. P0 executable validation remains outstanding.


## Cancellation diagnostic consistency — 2026-12-24

When cancellation wins an exceptional runner exit, the job is now marked cancelled without retaining the generic execution-failed error. Genuine uncancelled runner exceptions still report failure. The deterministic regression checks the cancelled status and empty error field. P0 executable validation remains outstanding.


## Scheduler progress timestamp validation — 2026-12-24

Progress timestamps are now converted once and checked for float representability and finiteness before being stored. Invalid NaN/infinite values and oversized integers fail closed instead of contaminating snapshots or raising during conversion. Regression coverage also verifies boolean rejection and preservation of valid timestamps. P0 executable validation remains outstanding.


## Scheduler retry job-identifier validation — 2026-12-24

The `retry_failed()` API now validates caller-supplied job identifiers before dictionary lookup and rejects malformed values with `ValueError`. This complements the cancellation/progress input guards; explicit retry confirmation remains mandatory. Tests are committed but exact-HEAD execution remains part of the P0 gate.

## Scheduler cancellation job-identifier validation — 2026-12-24

`cancel()` now validates the job identifier before dictionary lookup and returns `False` for malformed values, including unhashable values that previously could raise `TypeError`. Focused regression coverage was added; exact-HEAD execution remains outstanding under P0.

## Scheduler progress job-identifier validation — 2026-12-24

`update_progress()` now validates the job identifier before using it as a scheduler dictionary key, returning `False` for non-string, empty or overlength values instead of raising on unhashable input. Regression coverage has been added; exact-HEAD execution remains outstanding under P0.

## Scheduler progress identity truncation guard — 2026-12-24

Progress ownership checks now compare the complete supplied action ID before truncating any display fields. This closes a prefix-collision case where a 129-character value could be mistaken for a 128-character job identity. A focused regression test was added; execution remains part of the outstanding P0 exact-HEAD validation gate.

## Scheduler progress/action identity consistency — 2026-12-24

Queue progress now must identify the same action as its running job. Mismatches fail closed under the scheduler lock, preventing progress snapshots from attributing one action's execution details to another. Regression coverage confirms rejection leaves progress unset. P0 executable validation remains outstanding.


## Scheduler progress clock ordering — 2026-12-24

Finite progress timestamps that lie in the future relative to the scheduler's monotonic clock now fail closed. The clock is sampled under the scheduler lock and reused as the progress update time, preventing future-dated step starts from being accepted and appearing to have zero elapsed duration. Regression coverage includes a future timestamp. P0 executable validation remains outstanding.

### P0 follow-up — durable journal parser integrity

The invocation journal active-read and recovery evidence preview/restore paths now use strict JSON object-key and numeric-constant handling. Duplicate keys and NaN/Infinity are rejected instead of being normalized silently by Python's default decoder. Regression tests are present for active journal and evidence-preview inputs. These tests are not executed yet; this does not close the P0 exact-HEAD verification gate.

A follow-up parser-boundary review found that deeply nested but byte-bounded JSON could escape as RecursionError. Active journal and recovery evidence parsing now normalize that condition to a bounded validation failure; 1,500-level nesting fixtures cover both paths. Tests remain unexecuted and the P0 exact-HEAD gate remains open.


## P1 follow-up — runtime replay must account for every admitted event

The HeadlessRuntime replay harness previously could return success when an admitted event was silently ignored without raising. It now distinguishes intentional duplicate suppression from handled events and rejects any fixture where those outcomes do not account for every admitted event. A no-op-handler regression is committed. Focused and full test execution remain outstanding under P0; this is not live Twitch acceptance.


**P1 forensic recovery diagnostics follow-up:** evidence preservation now reports destination permission/storage failures as `preservation_failed` rather than incorrectly labelling the source journal unsafe. A regression verifies failed destination preparation leaves the original bytes untouched and explicitly reports that evidence was not preserved. Source/test commits are present; tests remain unexecuted. This does not close the P0 exact-HEAD verification gate.


**P1 recovery diagnostics:** startup now inventories bounded sets of ordinary forensic evidence files that may remain after interrupted writes or failed cleanup. These are reported as unverified and are never opened, trusted or promoted by the inventory. Pre-restore backup checksum checks remain separate. Regression coverage is committed but not executed; P0 validation remains open.


**P1 recovery-diagnostics boundary follow-up:** the unavailable-journal sentinel referenced an unverified-evidence inventory value without accepting it in its constructor. The constructor contract is now consistent, and tests cover sentinel snapshot propagation, symlink-safe entry/directory handling and the 16-item inventory bound. Tests remain unexecuted; P0 validation remains open.


**P1 forensic inventory validation follow-up:** added explicit regressions distinguishing a missing recovery directory (`clear`) from a present but permissive directory (`unavailable`), including proof that unsafe directory contents are not enumerated. Tests are committed but unexecuted; P0 validation remains open.


P1 recovery-diagnostics wiring correction: the sentinel accepted and exposed evidence_artifacts, but webapp.py startup exception handlers did not supply it. Both storage-unavailable and invalid-document paths now share a builder that captures all bounded recovery inventories, including unverified evidence files. New webapp tests cover both paths. Tests remain unexecuted; P0 validation remains open.


**P1 recovery-diagnostics startup isolation:** an unexpected exception from one recovery inventory inspector can no longer prevent the unavailable invocation-journal sentinel from being constructed. Each bounded inventory degrades independently to an explicit unavailable status; the journal stays fail-closed. A regression is committed but not executed. No new Twitch capability is claimed.


**P1 recovery inventory result validation:** isolated startup inspectors must now return a bounded, internally consistent inventory envelope. Malformed status/count/items/truncation values degrade to unavailable diagnostics; they cannot leak malformed state into the fail-closed sentinel. Regression committed, not executed. No new Twitch capability is claimed.


## Startup recovery inventory semantic validation — 2026-12-24

A follow-up review found that startup inventory validation checked envelope types and count/list consistency but still accepted contradictory status combinations (for example, `clear` with entries, `detected` with no entries, or a truncated inventory below its 16-item cap). The unavailable-journal builder now enforces the inspectors' actual status semantics: clear/unavailable results are empty and non-truncated; detected results contain at least one item; truncated results are capped at 16. Malformed results independently degrade to the canonical unavailable envelope. Regression coverage exercises each contradictory shape. Tests are committed but not executed; Phase 0 exact-HEAD validation remains open.


## Restore-temporary inventory directory pinning — 2026-12-24

A recovery-diagnostics review found that the restore-temporary inventory used path-based `os.scandir(directory)`, unlike the other recovery inventories that pin a no-follow directory descriptor. A symlinked journal parent could therefore redirect this read-only scan to an unintended directory. The inspector now opens the directory with `O_DIRECTORY`/`O_NOFOLLOW` where supported, validates the opened descriptor is a directory, scans through that descriptor, and closes it deterministically. Added a regression proving a symlinked parent is reported unavailable without exposing or modifying the target file. Tests remain committed but unexecuted; Phase 0 exact-HEAD validation remains open.


**P0 recovery-diagnostics cleanup containment:** restore-temp inventory descriptor-close errors are now contained so startup diagnostics cannot escape while building the unavailable-journal sentinel. A focused regression is committed but not executed; exact-HEAD validation remains outstanding. No Twitch capability is added or claimed.


**P0 recovery inventory cleanup follow-up:** directory descriptor cleanup errors are now contained across candidate-temp, unverified-evidence and pre-restore-backup inventories, preventing diagnostic cleanup failures from escaping startup recovery. Regression coverage is committed but not executed; exact-HEAD validation remains outstanding. No Twitch capability is added or claimed.


**P0 forensic inventory cleanup containment:** the pre-restore backup inspector now suppresses an individual descriptor-close `OSError` after checksum completion, preserving the verified diagnostic result and preventing cleanup noise from downgrading the inventory. Focused regression committed, not executed; this does not change Twitch capability or live-acceptance status.


**P0 recovery-directory cleanup regression:** added portable focused coverage for an `OSError` raised after the pinned forensic-inventory directory descriptor is closed. Verified backup metadata must remain available; test committed, not executed. No Twitch parity claims change.


**Forensic backup checksum-mismatch regression:** `tests/test_action_invocation_backup_inventory_cleanup.py` now verifies that a backup whose immutable filename digest does not match its bytes is reported as `checksum_mismatch` / `mismatch`, while preserving the computed digest and leaving the evidence bytes unchanged. Test committed, not executed; no restore or promotion behavior is implied.


**Evidence-preview descriptor cleanup regression:** `inspect_journal_evidence()` now closes an already-open evidence-file descriptor if closing the pinned recovery-directory descriptor raises `OSError`. This prevents a descriptor leak on the exceptional path while preserving fail-closed preview behavior. A focused regression injects the directory-close failure, verifies the evidence descriptor is closed, and confirms evidence bytes remain unchanged. Test committed, not executed.


## P0 recovery hardening update — 2026-12-24

A restore-path descriptor leak was found during Phase 0 review: if closing the pinned recovery directory failed after opening the repair candidate, the candidate descriptor could remain open. The restore path now closes that candidate descriptor best-effort before propagating the error. A regression checks descriptor closure and verifies active/candidate bytes remain unchanged. Test committed, not executed; P0 compile, regression and clean-container gates remain open.


## P0 restore durability boundary — 2026-12-24

A late cleanup error after journal replacement could previously escape as a plain `OSError`, obscuring that the restored journal may already be installed. The restore path now reports `JournalRestoreDurabilityUncertain` with the restored digest and durable pre-restore backup metadata when the final pinned-directory close fails after replacement. Regression committed but not executed; exact-HEAD validation and clean-container gates remain open.


## P0 pre-restore backup close boundary — 2026-12-24

The restore backup writer now distinguishes descriptor-close failure after complete backup publication from ordinary pre-publication write failure. It raises `JournalRestoreBackupDurabilityUncertain` with backup identity and digest, while aborting before active-journal replacement. Regression verifies preserved backup bytes and unchanged active journal. Test committed, not executed; exact-HEAD validation remains open.


## P0 recovery-directory close after backup publication — 2026-12-24

Restore now classifies a late close failure on the pinned recovery-directory descriptor after forensic backup publication as `JournalRestoreBackupDurabilityUncertain`, preserving backup identity and aborting replacement. Secondary cleanup failure cannot mask the primary backup uncertainty. Regression committed, not executed; exact-HEAD validation remains open.


## P0 owned recovery-directory close after backup publication — 2026-12-24

The backup helper now reports `JournalRestoreBackupDurabilityUncertain` with backup identity when its internally owned recovery-directory descriptor fails to close after publication. Earlier uncertainty is preserved; active-journal replacement is not part of this helper. Regression committed, not executed. Exact-HEAD validation remains open.


## P0 forensic backup sync uncertainty — 2026-12-24

File `fsync()` and post-publication recovery-directory `fsync()` failures now report `JournalRestoreBackupDurabilityUncertain` with preserved backup identity after complete payload publication. Restore is aborted before active-journal replacement. Separate regressions committed, not executed; exact-HEAD validation remains open.


## P0 candidate publication close uncertainty — 2026-12-24

Candidate creation now reports `JournalCandidateDurabilityUncertain` with filename and digest if the pinned recovery-directory descriptor close fails after successful rename. Pre-publication cleanup is not classified as published uncertainty. Regression committed, not executed; exact-HEAD validation remains open.


## P0 candidate publication tracking correction — 2026-12-24

Corrected digest initialization and the post-rename publication flag for candidate directory-close uncertainty reporting. Only successfully renamed candidates are reported as published uncertainty. Existing regression covers this path; committed, not executed.


## P0 candidate descriptor close no-retry — 2026-12-24

The candidate writer now avoids retrying a failed file-descriptor close, preventing a possible close of a reused descriptor. Publication aborts and temporary cleanup is attempted. Regression verifies exactly one close attempt and no candidate/temp artifact; committed, not executed.


## P0 candidate cleanup-error precedence — 2026-12-24

Candidate temporary cleanup diagnostics now survive a subsequent recovery-directory close failure: `JournalCandidateCleanupError` retains the temporary filename and error classifications, with the close failure chained. Combined-failure regression committed, not executed; exact-HEAD validation remains open.


## P0 candidate source-read error precedence — 2026-12-24

Candidate source read/validation errors are no longer masked by a subsequent source descriptor close failure. The original exception remains primary, with close failure chained; regression checks single close attempt and no candidate/temp publication. Committed, not executed; exact-HEAD validation remains open.


## P0 restore candidate source-read error precedence — 2026-12-24

Restore-time candidate read/validation errors remain primary when descriptor close also fails; close failure is chained and not retried. Regression checks candidate and active journal preservation and no restore temp artifact. Committed, not executed; exact-HEAD validation remains open.


## P0 active-journal preview error precedence — 2026-12-24

Preview read/validation errors for the active journal remain primary if descriptor close also fails; the close error is chained and the descriptor is closed once. Regression committed, not executed; exact-HEAD validation remains open.


## P0 pre-restore backup source-read error precedence — 2026-12-24

Pre-restore backup source read/validation errors remain primary when descriptor close also fails; close failure is chained and close is attempted once. Regression committed, not executed; exact-HEAD validation remains open.


### V2.0 P0 recovery follow-up — 2026-12-24

The restore path's initial active-journal confirmation read now checks descriptor stability and preserves read-error precedence over a simultaneous close failure. Regression committed but not executed. This does not change Twitch native parity or live-provider acceptance; P0 validation remains outstanding.


### V2.0 P0 recovery follow-up — pinned verification

Restore's pinned active-journal verification now validates stable descriptor metadata and preserves the primary read failure if close also fails. Regression committed but not executed; no Twitch live-provider acceptance is implied and P0 remains open.


## P0 evidence-preview close precedence — 2026-12-24

Evidence preview read/validation failures remain primary if descriptor close also fails; the close error is chained and the descriptor is closed once. Regression verifies unchanged evidence bytes. Committed, not executed; exact-HEAD P0 validation remains open.


## P0 evidence-preview directory-open precedence — 2026-12-24

Evidence preview directory validation/open failures remain primary if pinned recovery-directory descriptor close also fails. Any opened evidence descriptor is closed best-effort; the close error is chained. Regression verifies unchanged evidence bytes. Committed, not executed; exact-HEAD P0 validation remains open.


## P0 evidence-preview dual descriptor-close failure — 2026-12-24

Evidence preview now retains both recovery-directory and evidence-descriptor close failures in the exception chain while preserving any earlier validation/open failure as primary. Regression verifies each close is attempted once. Committed, not executed; no Twitch live-provider acceptance is implied and P0 validation remains open.


## P0 active journal parser stream-close precedence — 2026-12-24

The active journal reader preserves the primary JSON/parser exception if closing its owned text stream also fails; deep-nesting error translation remains intact. Combined-failure regression committed, not executed; no Twitch live-provider acceptance is implied and P0 validation remains open.


## P0 active journal raw-descriptor cleanup precedence — 2026-12-24

Active journal setup/validation failures remain primary if closing the raw descriptor before stream ownership transfer also fails. Regression committed, not executed; exact-HEAD validation remains pending and no Twitch live-provider acceptance is implied.


**P0 journal-boundary update:** active invocation journal reads now enforce the byte cap during the read itself and verify descriptor stability afterward, closing a growth-after-fstat gap. Regression coverage is committed but not executed. This is baseline safety work only; P0 compile/test/container validation remains open.


**P0 bounded-read regression follow-up:** corrected the growth-test expected error and added a same-length journal rewrite case to cover metadata-based mutation detection beyond the byte-count check. Tests are committed but not executed; P0 validation remains open.


**P0 journal writer cleanup:** temporary journal descriptors now remain explicitly owned until fdopen succeeds and are closed on setup failure. Regressions cover fchmod/fdopen failure paths; tests are committed but not executed. Exact-HEAD P0 validation remains open.


P0 reliability follow-up: invocation-journal temporary-stream cleanup now preserves write/flush/fsync failures when close also fails and retains the close error as the chained cause. Regression coverage is committed but not executed; this does not change Twitch feature-parity or live-acceptance status.


P0 journal durability follow-up: parent-directory fsync failure is preserved when descriptor close also fails after replacement; cleanup failure remains chained. Regression committed but not executed. P0 compile, regression and clean-container validation remain open.


### Corrupt-journal evidence source stability
- Evidence preservation now compares device, inode, size, modification time, change time and permission mode on the already-open source descriptor before accepting the copied bytes.
- Added a POSIX regression that changes source mode during the copy and verifies preservation is rejected without changing source contents or publishing an evidence artifact.
- Test execution and exact-HEAD validation remain pending.


### P0 pinned forensic evidence directory
- Corrupt-journal evidence preservation now opens and validates the private recovery directory with `O_DIRECTORY`/`O_NOFOLLOW`, retains that directory descriptor, creates the evidence file relative to it, and fsyncs the same pinned directory.
- Cleanup is also descriptor-relative, so replacing the recovery pathname after validation cannot redirect evidence writes or cleanup into a different directory.
- Added a regression that swaps the recovery path for a symlink after the directory is pinned and verifies the copy stays in the original directory, not the redirected target.
- Test execution and exact-HEAD validation remain pending.


Pinned-directory cleanup follow-up: ownership is relinquished before closing the recovery-directory descriptor. A close error is not retried against a possibly reused descriptor; a regression verifies one close attempt and retains the evidence artifact for manual inspection when close outcome is uncertain. Tests remain unexecuted.


**P0 journal evidence cleanup follow-up:** source read/validation errors during corrupt-journal evidence preservation remain primary when source descriptor close also fails; the close error is chained and close is attempted once. Regression committed, not executed. This is baseline recovery reliability only; Twitch parity and P0 validation remain open.


**P0 journal evidence-copy cleanup follow-up:** destination write/fsync failures during corrupt-journal evidence preservation remain primary when destination descriptor close also fails; the close error is chained and close is attempted once. Regression committed, not executed. This is baseline recovery reliability only; Twitch parity and P0 validation remain open.


Cross-cutting P0 scheduler reliability: fatal runner exceptions are isolated at the invocation boundary; regression coverage now checks both worker survival and the durable pending → running → failed state sequence. This is shared runtime hardening, not Twitch parity progress; test execution remains pending.


Cross-cutting P0 scheduler reliability: fatal exceptions from terminal invocation-journal writes are contained during worker cleanup; health is marked degraded and worker bookkeeping proceeds. Regression checks worker-pool survival and subsequent-job completion. This is shared runtime hardening, not Twitch parity progress; test execution remains pending.


Cross-cutting P0 scheduler reliability: fatal exceptions from the durable `running` journal transition now fail closed before action side effects, mark journal health degraded and block new admission. Regression committed, not executed; no Twitch parity or live acceptance is implied.


Cross-cutting P0 scheduler reliability: fatal exceptions during durable pending-state admission now mark journal health degraded before propagation, preventing subsequent submissions after an ambiguous write. Regression committed, not executed; no Twitch parity or live acceptance is implied.


Cross-cutting P0 scheduler reliability: fatal journal exceptions during direct pending cancellation and shutdown cancellation are contained; cancellation remains effective in memory, journal health degrades under lock, and shutdown cleanup continues. Regression committed, not executed; no Twitch parity or live acceptance is implied.


Cross-cutting P0 scheduler reliability: added regression coverage proving startup with an unavailable invocation journal keeps admission fail-closed and exposes restart-required health. Test committed, not executed; no Twitch parity or live acceptance is implied.
