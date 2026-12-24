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
- [x] Add a deterministic, side-effect-free Twitch EventSub reconciliation planner.\n- [x] Add bounded current-session EventSub reconciliation execution: refresh inventory, create only missing subscriptions, recover provider conflicts only when a fresh inventory confirms the exact subscription is enabled, and never delete stale or previous-session subscriptions. It matches exact enabled subscriptions for the current WebSocket session, reports missing desired subscriptions, classifies same-type/condition stale records, and leaves other sessions/unrelated types untouched. It rejects malformed/duplicate input and emits stable ordering. Creation/deletion automation remains deliberately separate.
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
- [x] Added explicit native viewer-lookup source selection and persisted setting; see the December 23 source-selection section below.\n- [ ] Next: document native Twitch user OAuth only after its exact required roles/scopes and callback/deployment model are established. No GitHub Actions were used.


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

- [x] Correct graceful shutdown (cancel_pending=false) so it stops new admission and drains pending work without signalling cancellation to already-running jobs.
- [x] Keep immediate shutdown (cancel_pending=true) semantics: cancel pending jobs durably and cooperatively signal running jobs.
- [x] Add a journal-backed scheduler regression test covering a running invocation plus queued work, repeated drain calls, cancellation-event state and durable completed outcomes.
- [ ] Execute scheduler/journal shutdown tests locally, including graceful drain, immediate cancellation, repeated shutdown and non-cooperative worker timeout. No GitHub Actions.

Shutdown distinction: graceful drain lets admitted work finish; immediate cancellation asks running work to stop cooperatively and prevents pending work from starting.


### Native Actions — sticky journal degradation admission gate — December 23, 2026

- [x] Reject new scheduler admissions whenever the durable invocation journal is degraded, including after a terminal-write failure that occurs after the runner has already executed.
- [x] Preserve the completed in-memory outcome for the invocation whose terminal write failed; block subsequent invocations rather than continuing with an uncertain durable history.
- [x] Add regression coverage proving a terminal journal write failure leaves the first runtime result visible, sets degraded health, and prevents a second runner from entering the queue.
- [ ] Execute scheduler/journal tests locally and verify operator recovery/restart behavior after terminal persistence failure. No GitHub Actions.

Safety invariant: once any journal write fails, the scheduler remains admission-closed for the lifetime of that scheduler instance. Restart must first reconcile durable pending/running records as interrupted; it must never replay them.


### Native Actions — distinguish journal recovery failure states — December 23, 2026

- [x] Classify startup I/O and permission failures as storage_unavailable, separately from malformed, unsafe or schema-invalid journal documents (unsafe_or_invalid_document).
- [x] Keep the authenticated invocation diagnostics endpoint available with a structured unavailable response, safe category, empty record set and explicit no-replay state.
- [x] Show distinct dashboard guidance for inaccessible storage versus a journal document that failed safety/integrity validation; disable acknowledgement controls in either state.
- [x] Add journal snapshot and authenticated API regression coverage for unavailable-state diagnostics.
- [ ] Execute journal, webapp and dashboard tests locally; verify recovery after fixing filesystem permissions and after replacing a corrupt journal with a verified backup. No GitHub Actions.

Recovery boundary: an unavailable journal is not evidence that there were no interrupted invocations. The dashboard must not display an empty journal as a clean recovery; new action admissions remain blocked until the journal can be safely opened and startup reconciliation completes.


### Native Actions — explicit restart boundary for journal recovery — December 23, 2026

- [x] Expose a dedicated scheduler lifecycle diagnostic when journal recovery requires a fresh scheduler/process instance.
- [x] Set the diagnostic for startup-unavailable journals and keep it sticky after any journal persistence failure.
- [x] Add regression coverage proving unavailable journals remain admission-closed and recovery is not implied by an in-memory status change.
- [ ] Recovery remains restart-based: repair or restore the durable journal, restart the application, and allow journal initialization to validate and reconcile pending/running records as interrupted before creating a healthy scheduler.
- [ ] Execute scheduler/journal/API tests locally and verify the full repair-and-restart procedure. No GitHub Actions.

Safety boundary: the running scheduler never hot-swaps an unavailable or degraded journal. A repaired file alone does not reopen admissions; only a new process startup can establish a fresh validated journal and scheduler pair. No interrupted invocation is replayed.


### Native Actions — dashboard restart-required journal recovery warning — December 23, 2026

- [x] Carry the scheduler's explicit journal-recovery restart requirement into the native Actions service health snapshot.
- [x] Include the restart requirement in scheduler degraded reasons so health consumers cannot mistake journal recovery for a generic warning.
- [x] Show a prominent accessible Runtime Health warning explaining that file repair alone does not reopen admissions and that application restart is required.
- [x] State the safety behavior in the warning: new actions remain blocked and interrupted invocations are reconciled without replay.
- [x] Add service health regression coverage for unavailable journal state and restart-required diagnostics.
- [ ] Execute action-service and browser/dashboard tests locally; verify warning clears only after a fresh process starts with a valid journal. No GitHub Actions.

Operator procedure: stop the application, verify/repair or restore the durable invocation journal, then restart. Do not remove the journal merely to clear the warning; doing so could discard evidence of unknown external outcomes.


### Native Actions — observable journal startup reconciliation — December 23, 2026

- [x] Record that journal initialization and startup reconciliation completed successfully.
- [x] Include the UTC initialization timestamp in the bounded journal recovery metadata.
- [x] Distinguish a clean startup from a startup that converted prior pending/running invocations to interrupted.
- [x] Expose healthy journal status and recovery metadata through the existing authenticated invocation diagnostics API.
- [x] Display the verified startup outcome and timestamp in Actions → Queues → Interrupted invocation recovery.
- [x] Add regression coverage for clean startup and recovered startup, including the no-replay invariant.
- [ ] Execute journal/API tests locally and verify the dashboard against a fresh application restart with both clean and interrupted journal fixtures. No GitHub Actions.

The startup indicator reports only completed local journal initialization and reconciliation. It does not claim that external side effects from interrupted invocations succeeded or failed.


### Native Actions — preserve invalid invocation-journal evidence — December 23, 2026

- [x] On startup schema/integrity failure, attempt a bounded evidence copy into a dedicated private `journal-recovery` directory.
- [x] Preserve source bytes without renaming, truncating, replacing or deleting the original journal.
- [x] Use no-follow regular-file reads, private directory/file permissions, exclusive destination creation, file and directory fsync, and a SHA-256 fingerprint.
- [x] Reject symlinks, non-regular sources, oversized files and sources that change during copying; never follow or copy their targets.
- [x] Remove incomplete evidence copies when a preservation write fails, while leaving the source untouched.
- [x] Expose only bounded evidence metadata (status, generated filename, size, hash and safe failure category) through authenticated diagnostics; never return journal contents.
- [x] Show operators whether evidence was preserved and explain that both the original and evidence copy should be backed up before manual repair.
- [x] Add regression coverage for exact-byte preservation, source immutability, restrictive permissions, oversized files, symlinks and API metadata.
- [ ] Execute journal and webapp tests locally; exercise startup with malformed, oversized, symlink and permission-restricted journal files. No GitHub Actions.

Recovery boundary: evidence preservation is not repair. The application remains fail-closed and requires operator-led inspection and a fresh process restart with a valid journal. No evidence copy or original journal is automatically promoted, overwritten or deleted.


### Native Actions — operator-controlled invocation-journal restoration — December 23, 2026

- [x] Add a separate private candidate copy operation sourced only from the preserved evidence file; the evidence copy and original journal are never edited.
- [x] Provide a dashboard control to create a repair candidate and display its exact filename/location for operator-led repair.
- [x] Validate candidate JSON, schema version, exact top-level fields, bounded record count, required metadata, supported statuses, allowed record fields and unique job IDs.
- [x] Reject symlinks, non-regular/oversized files, broad file permissions and evidence that changes during validation or installation.
- [x] Add authenticated read-only restore preview with revision, status counts, retained count, size and SHA-256; do not expose journal record contents in the preview.
- [x] Bind preview confirmation to both candidate bytes and the current active journal bytes; stale candidate or active-file changes return conflict.
- [x] Require exact operator confirmation before atomic installation; write with mode 0600, fsync file and parent directory.
- [x] Convert every restored pending/running invocation to interrupted before installation; never replay, resume or queue recovered work.
- [x] Keep the preserved evidence copy unchanged and require the application runtime to be stopped before installation.
- [x] Keep the current process fail-closed after installation; a fresh application restart is required to initialize a new validated journal and scheduler.
- [x] Add module and API regression coverage for candidate creation, validation, preview-bound restoration, stale preview rejection, source immutability and no-replay behavior.
- [ ] Execute journal and webapp tests locally; perform a full operator workflow with malformed source, manually repaired candidate, stale candidate, stale active journal and restart verification. No GitHub Actions.

Operator workflow: create a separate candidate, repair it manually while retaining the original evidence, preview its validated metadata, explicitly confirm installation, then restart the application. The original evidence is not promoted or modified. A successful disk installation does not clear the current process's restart-required state.

- [x] Anchor candidate/evidence reads to a verified private recovery-directory descriptor and re-check candidate bytes immediately before atomic installation.
- [x] Return the exact relative candidate path and assert the dashboard exposes candidate creation, validation and restore controls.
- [x] Support a distinct operator-editable candidate file so a malformed preserved evidence copy can be repaired without touching the original evidence; preview and restore accept only bounded, private, validated evidence/candidate files.
- [x] Exercise the candidate-create → preview → confirmed install API sequence in regression coverage and assert the current in-memory unavailable journal remains unchanged until restart.

- [x] Make the restore confirmation explicitly warn that the application runtime must be stopped before installation.


### Native Actions — verify journal restoration across a real application-process boundary — December 23, 2026

- [x] Enforce one strict journal-document validator for both normal startup and restore candidates: exact top-level/record fields, bounded revision and record count, unique job IDs, supported states, UTC timestamps and ordered lifecycle timestamps.
- [x] Reject acknowledgement metadata unless the record is interrupted and its acknowledgement timestamp follows the last state update.
- [x] Reject revision overflow before restoration can install a journal that would fail on the next startup.
- [x] Require restoration to use a distinct `.candidate` copy; preserved `.evidence` files cannot be previewed or installed directly.
- [x] Recheck the active journal fingerprint after the replacement file is durable and immediately before atomic replacement.
- [x] Inject the durable invocation journal into `NativeActionService`, the runtime-owned scheduler and `HeadlessChatbotRuntime`. The previous runtime-created scheduler had been constructed without the journal; this wiring gap is now closed.
- [x] Add fresh-subprocess integration tests that import the application against a restored journal, verify pending/running become interrupted before scheduler creation, verify the runtime scheduler uses the exact recovered journal instance, and verify only a newly submitted invocation executes.
- [x] Add a fresh-subprocess fail-closed test proving an invalid startup journal remains attached to the runtime scheduler and rejects new work.
- [x] Add service-level regression tests for explicit journal injection and rejection of ambiguous scheduler-plus-journal construction.
- [ ] Execute the journal, action-service, scheduler and webapp suites locally; run the subprocess restart tests on the supported deployment filesystem and confirm the dashboard restart warning clears only after successful fresh-process initialization. No GitHub Actions.

**Critical integration finding:** the dashboard restore flow already left the current in-memory journal unavailable and required restart, but the runtime-owned `NativeActionService` previously created its own scheduler without receiving the durable journal. The runtime now receives the startup-validated journal and passes it into the service, ensuring admission is durably journaled after restart as well as before it.

- [x] Remove the unused duplicate global scheduler so the application has no orphan scheduler competing for journal ownership; the runtime-owned scheduler is the single execution scheduler.

- [x] Make confirmed restore stop the live runtime and its scheduler, verify that all workers and pending/running jobs have drained, and revalidate the preview after shutdown before installing. The UI explains that confirmation performs this shutdown and a process restart is still required.
- [x] Remove the unused duplicate global scheduler; only the runtime-owned scheduler participates in native action execution and durable journal admission.

- [x] Preserve the startup-validated journal when NativeActionService recreates its owned scheduler after Stop/Start; an unavailable sentinel remains attached and admission-closed instead of silently creating an unjournaled scheduler.
- [x] Add regression coverage for both healthy and unavailable journal identity across in-process scheduler recreation, including rejection of work after restart with an unavailable journal.

- [x] Before restoration, verify the live runtime scheduler references the exact unavailable journal sentinel; reject restoration if the runtime is attached to any other journal.

- [x] Convert runtime-stop, drain, and restoration exceptions into a bounded fail-closed conflict response without exposing exception details.

- [x] Make the subprocess acceptance fixture inspect retained terminal scheduler records so completion is asserted after the worker exits, not only while the job is active.

- [x] Isolate dashboard token configuration in the subprocess restart fixtures so process-boundary tests do not depend on test discovery/import order.

- [x] Add an API regression test proving an incomplete scheduler drain returns conflict and leaves the active journal bytes untouched.

- [x] Resolve subprocess test working directories from the test file location rather than assuming the test runner starts in the repository root.


### Native Actions — preserve the exact active journal during operator restoration — December 23, 2026

- [x] Before replacing the active journal, create a second private, exclusive, fsynced evidence copy of the exact active bytes observed by the preview.
- [x] Verify the active-file SHA-256 against the confirmed preview while making that backup; abort installation if the active file changed or is unsafe.
- [x] Recheck the active-file fingerprint after the backup is durable and immediately before atomic replacement.
- [x] Return bounded backup metadata (filename, size and SHA-256) from the restore operation; never return journal contents.
- [x] Add storage and API regression assertions that the exact replaced active bytes survive in a mode-0600 recovery evidence file.
- [x] Serialize the full runtime drain, final preview validation and installation under the runtime lifecycle lock, preventing a concurrent runtime start from admitting new journal writes after the drain check.
- [ ] Execute journal and webapp tests locally; exercise concurrent runtime start/stop attempts during restore and verify backup recovery on the deployment filesystem. No GitHub Actions.

**Safety invariant:** a successful restore now preserves both the original startup evidence and a second snapshot of the exact active file that was replaced. The restore remains restart-only and never replays recovered invocations.

- [x] Display the exact pre-restore active-journal backup filename, size and SHA-256 in the recovery dashboard after successful installation, so operators can locate and verify both forensic copies.

- [x] Add a dashboard regression check for the displayed active-backup filename, byte size and SHA-256 after restoration.


- [x] Make active-journal forensic backup creation failure-safe: remove an incomplete file when a write fails before all bytes are written, while retaining a fully written file if fsync reports uncertain durability.
- [x] Add fault-injection regression coverage proving a partial backup is cleaned up and the active journal plus original evidence remain unchanged.
- [x] Add fault-injection regression tests for file-fsync and directory-fsync failures, proving complete but durability-uncertain backups are retained for operator inspection.
- [ ] Execute journal restore fault-injection tests locally; verify uncertain fully-written backups and directory metadata on the deployment filesystem. No GitHub Actions.


- [x] Bound forensic active-journal backup reads to the journal maximum even if the source grows after its initial fstat; reject growth before allocating an unbounded copy.
- [x] Apply the same bounded-read rule to restore-candidate reads and both final active-journal fingerprint checks, so concurrent file growth cannot cause unbounded memory consumption during recovery.
- [x] Add a fault-injection regression test simulating an active journal that grows beyond the configured maximum while its forensic backup is being read.
- [ ] Execute journal restore tests locally and exercise concurrent file-growth cases on the deployment filesystem. No GitHub Actions.


- [x] Distinguish failures before atomic replacement from failures after replacement becomes visible; never report a post-replacement directory-sync failure as though installation definitely did not occur.
- [x] Preserve the exact active-journal backup metadata in a dedicated durability-uncertain exception when atomic replacement succeeded but parent-directory durability could not be confirmed.
- [x] Return an explicit fail-closed operator response for the post-replacement uncertain state, including visible replacement, unconfirmed durability, restart requirement, and forensic backup metadata.
- [x] Add fault-injection coverage for parent-directory fsync failure after atomic replacement, asserting the restored file is visible and the exact prior active bytes remain preserved.
- [ ] Execute restore crash-consistency and API tests locally; validate atomic replacement and directory-fsync behavior on the deployment filesystem. No GitHub Actions.


### Native Actions — journal restore checksum accuracy — December 23, 2026

- [x] Report the SHA-256 of the exact normalized journal bytes installed on disk, rather than the pre-normalization candidate bytes.
- [x] Add regression coverage proving the successful restore response checksum matches the installed file and differs from the original candidate checksum when recovery normalization changes the document.
- [ ] Execute journal and webapp regression tests locally and verify restore behavior on the deployment filesystem. No GitHub Actions.



### Native Actions — interrupted journal-restore temporary-file diagnostics — December 23, 2026

- [x] Detect orphaned restore temporary files left by process termination before atomic replacement.
- [x] Report only a bounded inventory of generated filenames, sizes and safe file categories during journal startup diagnostics.
- [x] Never open, promote, delete or modify orphaned temporary files automatically; they are unverified recovery artifacts, not valid journals.
- [x] Add regression coverage for artifact preservation and the 16-entry diagnostic bound.
- [ ] Execute journal and webapp tests locally; verify crash behavior on the deployment filesystem. No GitHub Actions.



### Native Actions — operator visibility for interrupted journal-restore artifacts — December 23, 2026

- [x] Surface the bounded startup inventory of orphaned restore temporary files in Actions → Queues → Interrupted invocation recovery.
- [x] Explain that these are unverified artifacts, not active journals, and that no automatic open, promotion, deletion or modification occurs.
- [x] Display generated filename, bounded size and safe category using text-only DOM rendering.
- [x] Add dashboard regression assertions for the warning and safe handling guidance.
- [ ] Execute journal, API and dashboard tests locally; inspect behavior on the deployment filesystem. No GitHub Actions.



### Native Actions — preserve restore-artifact visibility during journal failure — December 23, 2026

- [x] Make the bounded restore-temporary inventory callable independently of successful journal initialization.
- [x] Include the inventory in the fail-closed unavailable-journal sentinel for both storage failures and invalid/corrupt journal documents.
- [x] Keep operator visibility available when the primary journal cannot be read; distinguish detected artifacts from an unavailable directory scan.
- [x] Display the same safe artifact inventory and non-interference warning in the dashboard's unavailable-journal state.
- [x] Add regression coverage for symlink classification without following targets, oversized-file classification from metadata, unavailable-sentinel retention, and startup wiring.
- [ ] Execute journal and dashboard tests locally and verify diagnostics on deployment storage. No GitHub Actions.



### Native Actions — bounded restore-artifact inventory accuracy — December 23, 2026

- [x] Correct the orphan inventory's previous ambiguity: reaching the 16-entry display limit now triggers an explicit `truncated` indicator after checking for one additional matching entry.
- [x] Expose the truncation warning in both healthy-journal and unavailable-journal dashboard states; operators are told additional files may exist.
- [x] Keep scan failures distinct from a clear directory and retain a consistent inventory response shape.
- [x] Add regression coverage for symlink classification, oversized metadata-only classification, unrelated invocation-temp exclusion, scan failure, bounded/truncated inventories and unavailable-journal retention.
- [ ] Execute journal and dashboard tests locally and verify on deployment storage. No GitHub Actions.



### Native Actions — restore temporary-file failure handling — December 23, 2026

- [x] Track ownership of the restore temporary-file descriptor explicitly; close it if permission hardening fails before a file object takes ownership.
- [x] Remove incomplete restore temporary files on pre-installation failures where cleanup succeeds.
- [x] Distinguish cleanup failure from ordinary restore failure and report the retained generated filename plus safe exception categories; confirm installation was not attempted and replay did not occur.
- [x] Add fault-injection regression tests for initial temporary-file fsync failure, permission-hardening failure, and cleanup failure; verify the active journal remains unchanged.
- [x] Add API regression coverage for the retained temporary-file cleanup failure response.
- [ ] Execute journal and webapp tests locally; verify descriptor and crash behavior on deployment storage. No GitHub Actions.



### Native Actions — atomic repair-candidate publication — December 23, 2026

- [x] Copy preserved evidence into an exclusively created hidden .tmp file in the private recovery directory; bound source reads and validate source identity/size while copying.
- [x] Publish the final .candidate name only after the complete temporary has been written and file-fsynced, using same-directory atomic rename.
- [x] Remove incomplete hidden temporaries after pre-publication write, fsync, or rename failures; report a dedicated safe diagnostic if cleanup itself fails. Never leave a partial file with a valid .candidate suffix.
- [x] Distinguish a complete, visible candidate whose directory fsync failed from a failed unpublished candidate; expose filename/hash and unconfirmed durability to the operator.
- [x] Add deterministic regression tests for partial writes, file fsync failure, cleanup failure, rename failure and post-rename directory-fsync uncertainty.
- [x] Add API regression tests for both candidate cleanup failure and visible-candidate durability uncertainty.
- [ ] Execute journal and webapp tests locally; verify same-directory rename and directory-fsync behavior on deployment storage. No GitHub Actions.



### Native Actions — abandoned repair-candidate temporary startup diagnostics — December 23, 2026

- [x] Add a metadata-only startup scanner for the exact hidden candidate temporary prefix/suffix inside the private journal-recovery directory.
- [x] Bound inventory to 16 entries and signal truncation; classify symlinks/non-regular entries without following them, and oversized files using metadata only.
- [x] Exclude published .candidate files and unrelated temporary files; never open, promote, delete or modify discovered artifacts.
- [x] Include candidate-temp inventory in healthy journal startup and unavailable-journal diagnostics, including storage and integrity failure states.
- [x] Display abandoned candidate temporaries in both healthy and unavailable dashboard states, explicitly warning that they are not valid candidates and must not be renamed to .candidate.
- [x] Add regression coverage for preservation, exact filename filtering, symlinks, bounded/truncated inventory, startup wiring and dashboard diagnostics.
- [ ] Execute journal, webapp and dashboard tests locally; inspect startup behavior on deployment storage. No GitHub Actions.


- [x] Treat a not-yet-created recovery directory as a clear candidate-temp inventory on fresh installations; reserve unavailable status for actual scan failures.
- [x] Add regression coverage for the missing-directory startup case.


### Native Actions — recovery-directory and candidate-inspection hardening — December 23, 2026

- [x] Scan abandoned candidate temporaries through an opened directory descriptor with `O_DIRECTORY` and `O_NOFOLLOW`; verify the descriptor is a private directory before enumerating it.
- [x] Treat a symlinked, non-directory or overly permissive recovery directory as unavailable rather than following it or exposing its contents.
- [x] Keep the directory descriptor open during enumeration so path replacement cannot redirect the scan to another directory.
- [x] Bound candidate/evidence and active-journal preview reads to the journal maximum while reading, not only after EOF; reject concurrent growth and metadata changes.
- [x] Add regression coverage for symlinked and overly permissive recovery directories and bounded reads during candidate inspection and preview.
- [ ] Execute journal and webapp tests locally; verify descriptor-relative scanning, no-follow behavior and filesystem race handling on deployment storage. No GitHub Actions.


### Native Actions — pinned-directory journal restoration — December 23, 2026

- [x] Open and pin the active journal parent directory with `O_DIRECTORY | O_NOFOLLOW` before preparing the replacement; reject a symlinked/non-directory parent.
- [x] Create the restore temporary exclusively relative to the pinned directory descriptor, with restrictive permissions and a unique generated name.
- [x] Perform final active-journal fingerprint checks, forensic backup reads, atomic replacement, cleanup and directory fsync relative to the pinned directory descriptor.
- [x] Use same-directory descriptor-relative `os.replace` so swapping the parent pathname during installation cannot redirect the replacement into an attacker-controlled directory.
- [x] Add deterministic regression coverage that swaps the parent path immediately before rename and verifies the attacker-controlled directory remains untouched; cover symlinked parent rejection.
- [ ] Execute journal and webapp tests locally; verify descriptor-relative replace and fsync behavior on deployment storage. No GitHub Actions.

- [x] Pin the private recovery directory separately while writing the pre-install forensic backup; create and sync the backup relative to that descriptor rather than resolving the recovery path again.
- [x] Add a deterministic recovery-directory pathname-swap test proving the forensic backup remains in the originally opened private directory and is not redirected to an attacker-controlled replacement.


### Native Actions — journal restore backup/replacement crash boundary — December 23, 2026

- [x] Verify that the exact active journal backup is fully written and file-synced, then the private recovery directory is synced before atomic replacement is attempted.
- [x] Add fault-injection coverage proving a recovery-directory fsync failure aborts installation, leaves the active journal unchanged, retains the complete backup as uncertain evidence, and cleans the owned restore temporary.
- [x] Add fault-injection coverage proving a final atomic-replace failure leaves the active journal and validated candidate unchanged, retains the complete pre-install backup, and removes the owned restore temporary.
- [x] Preserve the existing post-replacement directory-fsync behavior: once replacement has happened, report visible replacement with durability unconfirmed and include the pre-install backup metadata.
- [ ] Execute journal and webapp regression suites locally and validate crash/power-loss semantics on the deployment filesystem. No GitHub Actions.


### Native Actions — startup inventory of pre-restore forensic backups — December 23, 2026

- [x] Add a metadata-only scanner for exact pre-restore evidence artifacts in the private recovery directory.
- [x] Pin and validate the recovery directory descriptor; reject symlinked, non-directory and overly permissive locations.
- [x] Bound inventory to 16 entries, report truncation, classify symlink/non-regular and oversized entries without opening backup contents.
- [x] Include retained-backup inventory in healthy startup and unavailable-journal diagnostics for both storage and integrity failures.
- [x] Display retained pre-install backups in the dashboard and explicitly state they are preserved, unverified, never automatically promoted or deleted.
- [x] Add regression coverage for startup discovery, no-follow handling, filtering, bounded inventory and unsafe recovery directories.
- [ ] Execute journal, webapp and dashboard tests locally; verify inventory behavior on deployment storage. No GitHub Actions.


### Native Actions — forensic pre-restore backup checksum verification — December 23, 2026

- [x] New pre-install forensic backup filenames embed the SHA-256 digest of the exact bytes copied, creating a durable checksum reference without a separate sidecar file.
- [x] Startup inventory opens matching backups read-only through a pinned private recovery-directory descriptor, rejects symlinks/non-regular/unsafe files, and hashes content with a strict size bound.
- [x] Verify embedded digests and distinguish matching, mismatching, legacy-unanchored, oversized and unreadable evidence; detect concurrent file changes during hashing.
- [x] Legacy backups without embedded digests are hashed and labelled computed-but-unanchored, never falsely reported as verified.
- [x] Dashboard displays checksum status and computed SHA-256 while preserving all evidence without modification or automatic cleanup.
- [x] Add regression coverage for matching digests, tampering, legacy evidence, and read-only preservation.
- [ ] Execute journal, webapp and dashboard test suites locally and validate behavior on deployment storage. No GitHub Actions.


### Native Actions — fail-closed handling for checksum-mismatched forensic backups — December 23, 2026

- [x] Add an explicit checksum-mismatch error when a filename-bound pre-restore backup is considered for candidate promotion.
- [x] Recompute the digest from the exact bounded bytes read for candidate creation and compare it with the immutable filename digest before publishing any candidate.
- [x] Refuse promotion on mismatch; do not modify, rename, delete or overwrite the original forensic backup, and do not publish a candidate.
- [x] Return a safe operator-facing conflict response and bounded audit event for checksum mismatch.
- [x] Dashboard guidance distinguishes verified, mismatched and legacy-unanchored backups; mismatched evidence must be preserved for investigation and not used for restoration.
- [x] Add regression tests proving mismatched evidence cannot be promoted and verified evidence can be copied without modifying the source.
- [ ] Execute journal, webapp and dashboard test suites locally; validate recovery behavior on deployment storage. No GitHub Actions.

- [x] Operator guidance does not imply an automatic alternate-backup selector: mismatched pre-restore backups remain quarantined as evidence and require a separately verified, operator-controlled recovery process.


### Native Actions — operator-selected recovery from verified pre-restore backups — December 23, 2026

- [x] Expose an authenticated, origin-checked candidate-creation endpoint for selecting an independently retained pre-restore backup.
- [x] Require the startup journal to be in the preserved invalid-document recovery state; require an exact filename and SHA-256 confirmation.
- [x] Re-scan the private recovery directory and accept only an entry currently marked checksum-verified with the same digest; reject legacy-unanchored, mismatched, unreadable, truncated-out and stale selections.
- [x] Re-hash the selected file during bounded candidate copy and refuse publication if it changes or no longer matches its filename-bound checksum.
- [x] Add dashboard controls only for verified backups in the invalid-journal recovery state; create a separate candidate, then route through existing schema preview, explicit confirmation, runtime drain, final fingerprint checks, forensic active backup and non-replaying installation.
- [x] Keep source forensic backup unchanged; pending/running records in restored journal are normalized to interrupted, never replayed.
- [x] Add API regression tests for verified selection, source preservation and mismatched checksum rejection; add dashboard wiring assertions.
- [ ] Execute journal/webapp/dashboard suites locally and validate full recovery on deployment storage. No GitHub Actions.


### Native Actions — journal recovery snapshot race hardening — December 23, 2026

- [x] Strengthen forensic backup inventory hashing to compare device/inode, size, modification time, change time and permission mode before and after the read.
- [x] Strengthen candidate creation and candidate/evidence preview reads with the same metadata-stability checks in addition to the filename-bound SHA-256 comparison.
- [x] Strengthen final restore source reads so metadata changes during the bounded snapshot abort before installation; candidate bytes are independently re-hashed against the preview-bound digest.
- [x] Keep the recovery directory pinned and reject source replacement, symlink substitution, permission changes, concurrent writes and digest mismatches.
- [x] Add deterministic fault-injection tests for ctime changes during backup inventory and candidate creation; assert source evidence remains unchanged and no candidate is published on race detection.
- [ ] Execute journal/webapp/dashboard tests locally and exercise concurrent replacement/write races on deployment storage. No GitHub Actions.


### Native Actions — invocation journal recovery transaction audit — December 23, 2026

- [x] Add a strict audit metadata allowlist for recovery transaction filenames, SHA-256 fingerprints, preview IDs, outcomes, bounded error categories and the explicit non-replay marker; reject unknown keys, unsafe filenames and malformed digests.
- [x] Record verified source backup and generated candidate fingerprints when a candidate is created; record candidate/active journal fingerprints and preview ID when an operator confirms restoration.
- [x] Record terminal installation outcome, exact installed candidate digest, and the forensic backup filename/digest created from the previous active journal; distinguish confirmed durability from visible-but-uncertain replacement and aborted/failed attempts.
- [x] Expose only native invocation recovery events through an authenticated, bounded read API; ordinary audit events remain metadata-free and recovery metadata is filtered again on read.
- [x] Add an Actions → History recovery audit panel showing timestamps, selected source, candidate fingerprint, preview and active fingerprints, outcome and retained active-backup fingerprint.
- [x] Add tests for metadata allowlisting, secret exclusion, audit writer validation, recovery-only API filtering and bounded limits.
- [ ] Execute webapp and dashboard tests locally and verify audit rotation/retention behavior on deployment storage. No GitHub Actions.


### Native Actions — independent integrity-protected recovery audit — December 23, 2026

- [x] Add a dedicated recovery audit file separate from the ordinary activity log; every native invocation recovery event is written to the independent store first.
- [x] Implement canonical JSON SHA-256 hash chaining with monotonic sequence numbers, previous-record hashes and a verifiable chain head.
- [x] Verify the entire bounded chain on every read and before every append; reject tampering, reordering, truncation, partial final records, malformed metadata, symlinks, non-regular files, permissive permissions and oversized stores.
- [x] Fail closed on damaged evidence; never silently truncate, repair, rotate or overwrite the recovery audit. Capacity is bounded at 5,000 records / 4 MiB; exhaustion refuses additional recovery-audit writes rather than discarding history.
- [x] Keep recovery API independent of ordinary `audit.jsonl`; it reports verified chain status/head or HTTP 503 with integrity failure while preserving the evidence file.
- [x] Display verified integrity state and a shortened chain-head fingerprint in Actions → History.
- [x] Add tests for append/chain verification, tampering, incomplete tail, symlink/permissions, metadata allowlisting, oversized file, append uncertainty and continued recovery audit visibility when the ordinary log is damaged.
- [x] Package the new module in the application image.
- [ ] Execute the recovery audit and webapp test suites locally; validate crash/power-loss and capacity-exhaustion behavior on deployment storage. No GitHub Actions.
- [ ] For stronger protection against complete suffix truncation or full-disk compromise, operators should retain the displayed chain-head fingerprint outside the application data directory; the local hash chain alone is not an external trust anchor.

- [x] Make audit append persistence fail-closed for the lifetime of the process after any write/fsync uncertainty; keep verified reads available, expose `write_state=degraded`, and reject subsequent recovery-audit writes rather than extending a possibly uncertain chain.
- [x] Strictly validate sequence integer types and event-name syntax; fsync the parent directory when the independent audit file is first created, and keep the writer degraded if file or directory synchronization fails.


### Native Actions — external recovery-audit checkpoints — December 23, 2026

- [x] Add portable, versioned checkpoint documents containing the verified chain sequence, chain-head SHA-256 and timezone-aware creation timestamp.
- [x] Bind checkpoint fields with a canonical SHA-256 fingerprint and strictly validate schema, exact fields, sequence bounds, digest encoding and timestamp timezone on import.
- [x] Add an authenticated export API that only emits a checkpoint after the full local recovery audit chain validates.
- [x] Add an authenticated, read-only verification API that compares an externally retained checkpoint against the local chain at its recorded sequence; distinguish a matching current head from a matching historical prefix and report truncation/mismatch.
- [x] Add dashboard export as a JSON file and a paste/verify workflow for previously retained checkpoints.
- [x] Explain the trust boundary: the checkpoint fingerprint is an unkeyed checksum, not a digital signature; protection depends on storing the exported checkpoint outside the application's control.
- [x] Add tests for current-head and prefix verification, truncation/tampering, malformed schema/timestamps, genesis checkpoint, API export/verification, and dashboard controls.
- [x] Bind appends to the file identity observed during verified chain reading; use exclusive creation when the chain file is initially absent and synchronize the parent directory after first creation.
- [ ] Execute the recovery audit and webapp test suites locally; validate export/download behavior in supported browsers and perform crash/power-loss testing on deployment storage. No GitHub Actions.
- [x] Define the remote append-only checkpoint receiver contract: HMAC-authenticated requests, durable idempotency, monotonic `(sequence, head)` acceptance, and independently retained external head fingerprints.
- [ ] Add independently managed asymmetric checkpoint signing only if public verifiability/non-repudiation is a product requirement; document key custody, rotation, revocation and recovery before implementation. Current HMAC is shared-secret request authentication, not a public-key signature.


### Native Actions — automated external recovery-checkpoint delivery — December 23, 2026

- [x] Add an optional operator-configured HTTPS webhook publisher for recovery-audit chain-head checkpoints.
- [x] Require URL and HMAC secret together; require HTTPS, reject URL user-info/fragments, enforce a minimum 32-byte secret, and never expose endpoint or secret through status APIs.
- [x] Sign the exact canonical request body with HMAC-SHA256 and send schema/signature headers for independent receiver verification.
- [x] Bound connect/read timeouts, reject redirects, avoid buffering receiver response bodies, and classify HTTP/network/timeout failures without logging sensitive endpoint data.
- [x] Automatically attempt delivery after each locally durable recovery-audit append; local evidence remains authoritative and delivery failure does not roll back or block the local audit.
- [x] Retry the latest verified chain head asynchronously at process startup, on subsequent recovery events, or by explicit operator request.
- [x] Add authenticated delivery-status and operator-confirmed retry APIs, plus dashboard status and retry controls.
- [x] Add deployment configuration in the private environment file and Compose environment, package the delivery module, and document receiver HMAC verification requirements and trust boundaries.
- [x] Add tests for URL/secret validation, canonical HMAC, redirects, response handling, network/timeout failures, local audit isolation, API confirmation and deployment/dashboard wiring.
- [ ] Execute webhook, recovery-audit and webapp test suites locally; validate a real receiver's HMAC verification, append-only retention and outage/restart recovery. No GitHub Actions.
- [ ] Consider a durable delivery outbox with persistent attempt history and scheduled backoff if operators require guaranteed delivery across repeated receiver outages; current retry state is process-local and startup re-sends the latest chain head.

- [x] Refresh delivery status whenever the Actions history workspace is opened; display only bounded operational state and safe error categories, never the configured endpoint or HMAC secret.


### Native Actions — durable external recovery-checkpoint delivery outbox — December 23, 2026

- [x] Add a separate, bounded, atomically persisted checkpoint outbox under the application data directory; it stores only validated checkpoint metadata and safe delivery state.
- [x] Persist the newest pending chain-head checkpoint before attempting external delivery; a process crash or receiver outage leaves it queued for restart.
- [x] Add a background retry worker with bounded exponential backoff, a configurable-in-code attempt ceiling, and no unbounded retry loop for one item.
- [x] Coalesce superseded pending checkpoints to the newest verified chain head while preserving bounded completed/exhausted delivery history.
- [x] Keep local recovery-audit persistence authoritative; remote delivery remains asynchronous and cannot roll back a local audit append.
- [x] Route operator retry through the durable outbox and expose pending attempt count, next retry time, in-flight state and bounded delivery history in the dashboard.
- [x] Validate outbox schema, checkpoint fingerprints, timestamps, state transitions, file type, permissions and size; use atomic replacement, file fsync and directory fsync.
- [x] Add unit tests for restart persistence, successful completion, exponential backoff, superseding pending checkpoints, attempt exhaustion, symlink rejection and corrupt documents.
- [ ] Execute outbox, webhook, recovery-audit and webapp tests locally; test power-loss boundaries and receiver outage/restart recovery on deployment storage. No GitHub Actions.
- [ ] Consider operator-configurable retry ceiling/retention and an explicit dead-letter requeue workflow after observing deployment behavior.


### Native Actions — recovery checkpoint outbox dead-letter and integrity recovery — December 23, 2026

- [x] Keep the application dashboard available when the external checkpoint outbox is corrupt, unsafe or unavailable; use a fail-closed diagnostic sentinel and never overwrite damaged state automatically.
- [x] Surface outbox integrity/storage unavailability in the dashboard and disable external delivery/requeue controls while unavailable.
- [x] Preserve bounded exhausted-delivery history and expose an explicit operator-confirmed requeue operation for a selected checkpoint.
- [x] Require exact confirmation and checkpoint fingerprint for dead-letter requeue; refuse when another checkpoint is pending.
- [x] Keep the original checkpoint immutable; a requeue starts a fresh bounded delivery cycle and never modifies the recovery audit chain.
- [x] Fix the supersession race where an older in-flight delivery could otherwise overwrite a newer pending checkpoint; retain the newer item and record the older terminal outcome separately.
- [x] Enforce persisted outbox state invariants: only pending state may occupy the active slot and terminal entries only appear in history.
- [x] Add unit/API regression coverage for in-flight supersession, operator-confirmed requeue, unavailable sentinel behavior and the requeue endpoint.
- [ ] Execute outbox, webhook, recovery-audit and webapp tests locally; inject corrupt/partial outbox files and exercise deployment filesystem failure/restart boundaries. No GitHub Actions.
- [x] Add a documented operator backup/restore procedure for outbox evidence and evaluate whether exhausted history should support export before bounded eviction.


### Native Actions — independent checkpoint-outbox backup and restore — December 23, 2026

- [x] Export the complete validated outbox document, including pending checkpoint and bounded delivered/exhausted history, as a portable JSON backup.
- [x] Bind the backup to a canonical SHA-256 document checksum and backup identifier; strictly validate envelope, schema, timestamps, state invariants and size on import.
- [x] Add authenticated backup export, restore-preview and restore APIs with bounded request bodies; no arbitrary filesystem path is accepted.
- [x] Bind restore preview to both the imported backup and the exact active outbox fingerprint/revision; reject stale previews and malformed/tampered backups.
- [x] Preserve the exact pre-restore active outbox bytes in a private mode-0600 evidence file and synchronize the evidence file/directory before atomic replacement.
- [x] Require exact operator confirmation; expose the restore summary, active evidence filename and SHA-256 to the dashboard.
- [x] Keep restored pending delivery dormant until a fresh application process starts; restore itself never performs a network delivery or action replay.
- [x] Refuse restore while an external delivery is in flight, preventing an old network attempt from racing the restored outbox.
- [x] Add dashboard export/download, backup JSON import, validation preview and explicit restore confirmation.
- [x] Add unit/API regression coverage for backup checksum tampering, stale previews, explicit confirmation, in-flight rejection, evidence preservation, packaging and no-replay semantics.
- [ ] Execute outbox, webhook, recovery-audit and webapp tests locally; fault-inject evidence-write, file-fsync, atomic-replace and directory-fsync failures. No GitHub Actions.
- [x] Add read-only startup inventory for pre-restore outbox evidence and a documented operator restore/restart/verification runbook.


**Additional outbox restore hardening**
- [x] Preserve the exact bytes of the active outbox (not a re-serialized approximation), verifying the active file identity, size, permissions and contents against the in-memory validated snapshot.
- [x] Recheck the active file after evidence synchronization and immediately before replacement; reject if it changed.
- [x] If replacement durability is uncertain after an I/O/fsync failure, mark the live outbox degraded, block delivery and further mutations, and require a fresh process to validate the on-disk state.
- [x] Hold restored pending delivery until a fresh process starts; dashboard retry is disabled while restart is required.
- [x] Reject restore while a network delivery is in flight.


### Native Actions — checkpoint outbox evidence inventory — December 23, 2026
- [x] Runbook follow-up: corrected the abandoned restore-temp inventory description to match live per-request scanning, 32-hex names and the effective scan bound; documented that exported backups contain only the currently retained 100 terminal entries and cannot recover entries already evicted.


- [x] Add a startup-only, read-only inventory of pre-restore outbox evidence in the dedicated private recovery directory.
- [x] Pin and validate the recovery directory with no-follow directory opening; reject symlinked, non-directory or overly permissive roots.
- [x] Inspect only exact generated evidence filenames and no-follow file metadata; never open, hash, promote, rename, delete or modify evidence contents.
- [x] Bound inventory to 16 displayed files, report total count/truncation, size and modification time, and distinguish unverified evidence from active outbox state.
- [x] Expose inventory through checkpoint delivery diagnostics and the Actions dashboard; refresh it after a successful restore.
- [x] Keep startup/dashboard available when inventory is unavailable and report a safe diagnostic category.
- [x] Add unit coverage for missing/unsafe directories, bounded inventory and preservation of evidence bytes, plus API response coverage.
- [ ] Execute focused outbox and webapp tests locally; perform filesystem race/fault-injection checks and container restart verification. No GitHub Actions.
- [x] Write the operator runbook for exporting a backup, preserving evidence, previewing/restoring, restarting, verifying delivery and retaining external checkpoint fingerprints.


**Evidence inventory review**
- [x] Keep the pinned recovery-directory descriptor separate from the descriptor owned by os.scandir, so the no-follow metadata checks continue using a live directory handle throughout enumeration.
- [x] Add dashboard regression assertions for the evidence inventory panel and its unverified-evidence warning.


- [x] Refresh the read-only evidence inventory after both successful restores and failed restore attempts, because a failed atomic installation may still leave a fully synchronized forensic backup.


### Native Actions — checkpoint outbox operator recovery runbook — December 23, 2026

- [x] Document the complete supported healthy-outbox workflow: status review, backup export, independent checksum retention, preview-bound restore, evidence fingerprint capture, backend restart and receiver verification.
- [x] Document the distinction between the outbox, invocation journal and independent recovery-audit chain; explicitly state that outbox restore does not restore audit records or replay actions.
- [x] Document fail-closed behavior and the evidence-preserving dashboard restore path for a corrupt/unavailable active outbox, including preservation of the data volume, active file, recovery evidence and audit chain.
- [x] Document webhook HMAC verification, receiver durability expectations and at-least-once delivery/idempotency requirements using checkpoint_id.
- [x] Link the runbook from the README and include routine retention, external checkpoint custody and secret-handling guidance.
- [x] Fix dashboard success reporting when restoring into an installation where no active outbox file existed; add regression assertions for the null-evidence case and runbook linkage.
- [ ] Execute focused outbox/webapp tests locally; perform non-production restore/restart acceptance and verify receiver idempotency and durable acknowledgement. No GitHub Actions.
- [x] Implement the evidence-preserving dashboard recovery path for an unavailable/corrupt active outbox so operators can restore a verified external backup without hand-editing application data.


### Native Actions — evidence-preserving recovery of an unavailable checkpoint outbox — December 23, 2026

- [x] Bind the fail-closed unavailable-outbox sentinel to the exact application data path while keeping all normal enqueue/delivery/requeue operations disabled.
- [x] Allow a previously exported backup to pass the same strict schema, size, canonical checksum and backup-ID validation used by healthy-outbox restore.
- [x] Add an unavailable-state preview bound to the exact active file existence, byte length and SHA-256 fingerprint, plus the backup ID; expose no raw corrupt contents.
- [x] Before replacement, re-read and compare the active file; reject symlinks, non-regular files, oversized files, permissive files/directories and changed sources.
- [x] Preserve exact bounded active bytes in a private mode-0600 pre-restore evidence file and synchronize the evidence file and directory before installation.
- [x] Atomically install the validated normalized document; on uncertain replacement/directory-sync failure, keep the current process degraded and require fresh-process validation.
- [x] Keep the unavailable sentinel non-delivering after installation; report restored/restart-required state and require backend restart before the normal outbox loader/worker can resume.
- [x] Keep restore non-replaying: it never sends the pending checkpoint or replays user actions.
- [x] Add unit tests for corrupt-file evidence preservation, installed JSON parseability, stale active-file rejection and symlink non-following; add API-level preview/restore coverage.
- [x] Update dashboard guidance and the operator runbook for recovery from unavailable/corrupt outbox state.
- [ ] Execute outbox/webapp tests locally; inject evidence-write, file-fsync, directory-fsync, replacement and concurrent-filesystem failures; verify backend restart and receiver idempotency on deployment storage. No GitHub Actions.
- [x] Pin the parent-directory descriptor throughout evidence publication and atomic replacement; detect pathname substitution before/after installation and fail closed.


**Unavailable-outbox restore race and failure-boundary hardening**
- [x] Open the active outbox parent directory with no-follow directory flags and retain the descriptor for the complete restore transaction.
- [x] Read and fingerprint the active file relative to the pinned parent descriptor; reject a symlinked parent leaf, symlinked active file, non-regular file, oversized file, broad permissions and identity/size/mtime changes.
- [x] Create/open the private evidence directory relative to the pinned parent descriptor; retain its own no-follow descriptor while publishing evidence.
- [x] Write the evidence and restore temporary files using exclusive descriptor-relative creation, complete-write loops, file fsync and directory fsync.
- [x] Perform the final active-file fingerprint check and atomic replacement relative to the same pinned parent descriptor; synchronize that directory after replacement.
- [x] Track ownership of the temporary filename only after successful O_EXCL creation, so a pre-existing collision is never deleted during cleanup.
- [x] Add regression coverage for symlinked parent rejection, unowned temporary-file collision, replacement failure preserving original/evidence, and post-replacement directory-fsync uncertainty requiring restart.
- [x] Update operator runbook with descriptor-pinning and failure-boundary behavior.
- [ ] Execute focused outbox/webapp tests locally and verify filesystem-specific dir_fd, O_NOFOLLOW, atomic replace and fsync behavior on supported deployment filesystems. No GitHub Actions.
- [x] Enforce single-process outbox ownership with a lifetime advisory lock file, reject a second process, expose lock conflicts as fail-closed diagnostics, and disable unavailable-outbox restore when another process owns the data directory.


- [x] Recheck the pathname identity against the pinned parent directory before and after atomic installation; a detected directory substitution fails closed and requires a fresh process.
- [x] Add a fault-injection regression that swaps the parent pathname during replacement and verifies installation remains confined to the pinned directory while the live sentinel becomes degraded.


**Unavailable-outbox evidence and install failure boundaries**
- [x] Inject evidence-write failure and verify the active source remains byte-for-byte unchanged.
- [x] Inject evidence-file fsync failure and verify the original remains intact while any partial/full evidence is retained for inspection.
- [x] Inject evidence-directory fsync failure and verify replacement is aborted and original bytes remain unchanged.
- [x] Inject restore-temporary-file fsync failure and verify original bytes remain unchanged and only the owned temporary file is cleaned up.
- [x] Distinguish post-replacement directory durability uncertainty in the restore API (replacement_visible, durability_confirmed, restart_required, replayed:false) rather than reporting it as an ordinary pre-install failure.
- [x] Add API regression coverage for post-replacement durability uncertainty and verify the installed document is visible but the live sentinel remains degraded.
- [ ] Execute focused outbox/webapp tests locally; inspect evidence outcomes on supported deployment filesystems and validate restart recovery. No GitHub Actions.


**Checkpoint outbox single-process ownership**
- [x] Add a lifetime advisory lock on a dedicated, no-follow lock file; keep its descriptor open for the process lifetime and never unlink the lock file.
- [x] Reject a second process attempting to own the same outbox data path, preventing independent in-memory writers from racing atomic replacements.
- [x] Reject a second outbox instance in the same process as well, while allowing fail-closed startup recovery to reuse the held process lock after an invalid outbox load.
- [x] Keep the dashboard available when another process owns the lock, expose the safe process_lock_unavailable category, and refuse unavailable-outbox restore while ownership cannot be acquired.
- [x] Validate lock-file regular-file type, current-user ownership, single hard link and restrictive POSIX permissions; reject symlinked and permissive lock files.
- [x] Add subprocess regression coverage for second-writer rejection, lock-file symlink rejection and sentinel behavior when another process holds the lock.
- [x] Add regression coverage for duplicate same-process instances, a competing process, lock-file symlink/permission rejection and sentinel behavior while another process owns the lock.
- [x] Document the single-writer deployment contract and safe lock-conflict recovery in the operator runbook.
- [ ] Execute focused outbox/webapp tests locally and verify advisory-lock behavior on supported deployment filesystems and process supervisors. No GitHub Actions.


### Native Actions — checkpoint outbox persistence-failure fail-closed boundary — December 23, 2026

- [x] Make any outbox save failure sticky for the lifetime of the process because in-memory state may no longer match the durable document.
- [x] Block subsequent enqueue, claim/delivery and requeue mutations after a persistence failure; expose a distinct storage-degraded diagnostic.
- [x] Add deterministic fsync-failure regression coverage proving the worker cannot claim or deliver after failed persistence.
- [ ] Execute focused outbox/webhook/webapp suites and deployment-filesystem crash tests locally. No GitHub Actions.


### Native Actions — checkpoint outbox degraded-state consistency audit — December 23, 2026

- [x] Apply sticky storage-degraded checks consistently to backup export, restore preview and restore installation; degraded in-memory state cannot be exported as a trusted backup or used to authorize replacement.
- [x] Initialize storage-health state in the isolated restore writer so the shared durable-save routine remains compatible with atomic restore.
- [x] Add regression coverage for degraded-state backup/preview/restore rejection and successful healthy restore through the shared writer.
- [ ] Execute focused outbox, webhook and webapp suites locally; verify restore and fsync failure boundaries on deployment storage. No GitHub Actions.


### Native Actions — checkpoint outbox operator diagnostics consistency — December 23, 2026

- [x] Include safe outbox health, storage-degraded and restart-required fields in backup-export and restore-preview 503 responses.
- [x] Distinguish storage persistence failure from restore durability uncertainty in the dashboard.
- [x] Disable export, preview and restore controls when the live outbox is degraded, restored-but-restart-required, or ownership is unavailable; retain the unavailable-sentinel backup restore path.
- [x] Add API regression tests for degraded backup and preview responses.
- [ ] Execute focused webapp/outbox tests and browser validation locally. No GitHub Actions.


### Native Actions — remote checkpoint acceptance / local acknowledgement failure boundary — December 23, 2026

- [x] Record a sticky `delivery_outcome_uncertain` diagnostic when persisting a completed remote attempt fails; the receiver may have accepted the checkpoint while the durable outbox still contains the prior pending state.
- [x] Surface the uncertainty in dashboard recovery status and explicitly explain at-least-once retry / receiver-side `checkpoint_id` deduplication.
- [x] Add deterministic fsync-failure regression coverage proving degraded state blocks another claim and exposes uncertain remote outcome.
- [x] Document the remote-acceptance/local-acknowledgement crash boundary in the operator runbook.
- [ ] Execute focused outbox/webhook/webapp suites and verify receiver idempotency and restart behavior on deployment storage. No GitHub Actions.


### Native Actions — explicit external checkpoint acknowledgement contract — December 23, 2026

- [x] Send immutable `checkpoint_id` as the HTTP `Idempotency-Key` on every checkpoint delivery attempt.
- [x] Require a matching `X-Invocation-Checkpoint-Ack` response header before treating any 2xx response as delivered.
- [x] Treat missing and mismatched acknowledgements as retryable failed attempts; preserve bounded retry/exhaustion behavior.
- [x] Validate checkpoint identifiers before network transmission and compare acknowledgement values using constant-time digest comparison.
- [x] Add sender regression tests for matching, missing, mismatched and invalid identifiers.
- [x] Persist distinct missing/mismatched acknowledgement categories in the durable outbox retry state and cover restart persistence.
- [x] Document the receiver's durable deduplication and acknowledgement obligations.
- [ ] Execute focused webhook/outbox/webapp tests and validate against a real idempotent receiver before enabling this stricter contract in production. No GitHub Actions.


### Native Actions — checkpoint sequence ordering and stale requeue protection — December 23, 2026

- [x] Refuse to enqueue checkpoints older than the highest durably delivered sequence.
- [x] Treat a conflicting checkpoint ID at the same pending or latest-delivered sequence as an integrity conflict.
- [x] Prevent operator requeue of an exhausted checkpoint at or behind the delivered sequence.
- [x] Validate restored/imported outbox documents so pending work cannot trail delivered history.
- [x] Add regression coverage for stale enqueue, same-sequence conflict, stale dead-letter requeue and invalid restore state.
- [ ] Execute focused outbox/webhook/webapp suites and validate receiver-side monotonic sequence enforcement. No GitHub Actions.


### Native Actions — external checkpoint receiver monotonicity contract — December 23, 2026

- [x] Specify durable receiver tracking of the latest accepted sequence and chain head.
- [x] Require lower-sequence deliveries to be rejected without rolling back receiver state.
- [x] Require equal-sequence/equal-head deliveries to be treated as the same logical checkpoint, while equal-sequence/different-head deliveries are integrity conflicts.
- [x] Permit sequence gaps because the sender intentionally coalesces pending checkpoints.
- [x] Clarify that matching checkpoint acknowledgements do not prove receiver monotonicity; receiver conformance must be independently tested.
- [x] Fix sender handling of regenerated checkpoints: `created_at` changes the checkpoint ID, but an unchanged sequence/head is still the same logical checkpoint and must not be re-enqueued or treated as a fork.
- [x] Add regression coverage for regenerated same-head checkpoints and same-sequence fork rejection.
- [ ] Implement/validate a real receiver conformance test outside this repository's scope; run focused sender/outbox suites and verify receiver state survives restart. No GitHub Actions.


### Native Actions — preserve checkpoint ordering watermark through bounded history — December 23, 2026

- [x] Keep the highest durably delivered checkpoint entry when pruning bounded outbox history.
- [x] Prevent history churn from exhausted attempts from erasing the sender's only delivered-sequence watermark.
- [x] Add regression coverage that churns more than the history limit and then verifies stale enqueue remains blocked.
- [ ] Execute focused outbox tests and verify migration/restore behavior against deployed outbox backups. No GitHub Actions.


### Native Actions — checkpoint fingerprint integrity validation — December 23, 2026

- [x] Recompute checkpoint identifiers from canonical schema version, sequence, chain head and timestamp during outbox admission and document/backup validation.
- [x] Use constant-time digest comparison when validating the content-bound checkpoint identifier.
- [x] Validate webhook checkpoint fields, types, timezone-aware timestamp and content fingerprint before any network request.
- [x] Update deterministic test fixtures to use correctly computed checkpoint identifiers.
- [x] Add regression coverage proving tampered checkpoint content is rejected before persistence or network delivery.
- [ ] Execute focused outbox, webhook and webapp test suites; verify compatibility with any deployed outbox backups containing older non-content-bound test/experimental records. No GitHub Actions.


- [x] Bound externally supplied checkpoint sequence numbers to the recovery audit's maximum retained record sequence (5,000) at both outbox admission and webhook publishing.
- [x] Add outbox and webhook regression tests for sequence values beyond the audit retention bound.

- [x] Align webapp restore tests with content-bound checkpoint fingerprints so real backup/restore paths exercise the stricter validator.


### Native Actions — restored checkpoint startup chain validation — December 23, 2026

- [x] Verify every retained pending, delivered and exhausted checkpoint against the active local recovery-audit hash chain before external delivery starts.
- [x] Fail closed with a distinct checkpoint-integrity-degraded state when any retained checkpoint is not a valid local chain prefix.
- [x] Queue the latest local audit checkpoint before starting the background delivery worker, eliminating the startup race that could publish restored stale state first.
- [x] Add regression tests for pending mismatch, retained delivered checkpoint verification, startup ordering and worker suppression on mismatch.
- [x] Document the operator response to a restored outbox/audit-chain mismatch.
- [ ] Execute focused outbox, audit, webhook and webapp test suites; validate restart behavior on the deployment filesystem. No GitHub Actions.

- [x] Surface checkpoint-integrity degradation distinctly in the Actions dashboard and disable unsafe outbox mutations while it is active.
- [x] Add dashboard regression coverage for the chain-mismatch warning and evidence-preservation guidance.

- [x] Keep the explicit, preview-bound operator backup-restore path available when only checkpoint-to-audit integrity validation is degraded; delivery and ordinary mutations remain blocked until a fresh process verifies the restored state.
- [x] Preserve dashboard restore controls for this narrowly scoped recovery case and add regression coverage.

- [x] Keep read-only outbox backup export available during checkpoint-integrity-only recovery so operators can preserve the suspect state before restoring.


### Native Actions — independent recovery audit checkpoint anchor — December 23, 2026

- [x] Add a separate, restrictive-permission checkpoint anchor store independent of the audit JSONL and delivery outbox files.
- [x] Validate anchor schema, content-bound checkpoint fingerprint, timestamps, file identity, permissions and bounded size on read.
- [x] Enforce monotonic pinning: reject sequence rollback and same-sequence chain forks; allow idempotent same-head pinning.
- [x] Verify the pinned anchor against the active audit chain before starting external delivery.
- [x] Advance the local anchor only after the external receiver returns its validated checkpoint acknowledgement.
- [x] Block delivery and mark outbox integrity-degraded when the independent anchor no longer matches the local chain.
- [x] Add authenticated, origin-checked, exact-confirmation API and dashboard control for pinning an operator-held external checkpoint.
- [x] Expose anchor health in delivery diagnostics and document that the checkpoint must also be retained outside the application data directory.
- [x] Add regression coverage for restart verification, rollback rejection, stale-chain detection, symlink rejection, API pinning and acknowledgement ordering.
- [ ] Execute focused recovery audit, outbox, webhook and webapp test suites; validate atomic anchor replacement and directory fsync on deployment storage. No GitHub Actions.

- [x] Harden anchor reads against short reads and concurrent file replacement; use a real newline-delimited canonical JSON document.
- [x] Make anchor persistence failures sticky for the process and report anchor storage/integrity unavailability without allowing delivery to proceed.
- [x] Keep operator pinning and delivery diagnostics usable without exposing anchor contents beyond bounded checkpoint metadata.
- [x] Cover anchor dashboard control wiring and API status reporting.

- [x] Add a regression test proving a randomly generated temporary-name collision never causes cleanup of an unowned file.

- [x] Exclude the independent trusted checkpoint anchor from ordinary application-data backup exports and preserve the currently installed anchor across application backup restores, preventing a routine backup rollback from silently rolling back the trust watermark.
- [x] Add backup/export and restore-preservation regression tests for the trusted anchor.

- [x] Add an explicit same-sequence/different-chain-head fork regression for the independent anchor.

- [x] Run trusted-anchor startup validation even when the external webhook is not configured, so temporarily disabling delivery cannot bypass rollback detection.
- [x] Add regression coverage for anchor mismatch with webhook delivery disabled.

- [x] Distinguish an unavailable/corrupt anchor store from an externally supplied checkpoint that simply does not match the active chain at the pin API boundary.


## Native Actions — evidence-preserving recovery of the trusted audit anchor — December 23, 2026

- [x] Add bounded evidence preservation for a damaged or unavailable local recovery-chain anchor.
- [x] Copy only a regular, private, bounded anchor file without following symlinks or modifying the source.
- [x] Publish evidence with exclusive creation, owner-only permissions, file synchronization and directory synchronization.
- [x] Expose only safe evidence metadata (filename, size and SHA-256) in recovery diagnostics.
- [x] Explain that preserved bytes are unverified forensic evidence, not a trusted anchor or an automatically usable repair candidate.
- [x] Keep checkpoint delivery blocked when the anchor is unavailable; never silently reset or replace it.
- [x] Add regression coverage for successful preservation, source immutability, symlink/oversize rejection and missing-file handling.
- [x] Add an operator-controlled anchor restore workflow requiring an independently retained external checkpoint, exact preview binding, evidence backup and restart (details in the December 23, 2026 restoration section).
- [ ] Execute focused tests and validate filesystem durability in the deployment environment.

- [x] Document damaged-anchor evidence handling and the distinction between forensic preservation and trusted-anchor restoration in the recovery runbook.


### Native Actions — operator-controlled trusted anchor restoration — December 23, 2026

- [x] Add a restore preview that accepts only a schema-valid, content-fingerprinted checkpoint matching the current local audit-chain head.
- [x] Bind the preview identifier to the external checkpoint and the exact active-anchor existence, size and SHA-256 fingerprint.
- [x] Restrict restoration to an unavailable/corrupt anchor; healthy anchors cannot be replaced through this recovery path.
- [x] Require exact operator confirmation and reject stale previews or checkpoints that match only an older chain prefix.
- [x] Preserve the exact damaged anchor as private evidence before replacement; never overwrite it silently.
- [x] Install through an exclusive temporary file, fsync, pinned parent-directory descriptor, descriptor-relative atomic replacement and directory fsync.
- [x] Require a backend restart after installation; restoration itself does not send checkpoints, execute actions or replay invocations.
- [x] Add authenticated/origin-checked preview and restore APIs, dashboard controls and operator runbook.
- [x] Add unit and API regression coverage for successful restore, evidence retention, explicit confirmation, stale preview and non-current checkpoint rejection.
- [ ] Execute focused recovery-audit and webapp tests; validate atomic replacement and directory durability on deployment storage. No GitHub Actions.

- [x] Revalidate the pinned parent-directory identity after descriptor-relative replacement so a concurrent parent-path substitution is surfaced as durability uncertainty.


## Native Actions — evidence-preserving recovery audit-chain archive — December 23, 2026

- [x] Add complete verified audit-chain archive export; checkpoint-only exports remain explicitly insufficient to reconstruct records.
- [x] Validate archive schema, content digest, record count, per-record sequence, timestamps, allowlisted metadata, previous hashes and record hashes.
- [x] Require a healthy independently pinned anchor and the exact externally retained checkpoint matching that anchor.
- [x] Require candidate archive to end exactly at the independently trusted sequence/head; reject unanchored tail records, forks, truncated prefixes and different checkpoints.
- [x] Add preview binding to archive digest, trusted checkpoint ID and active audit file existence/hash/size.
- [x] Preserve the exact damaged active audit file as private forensic evidence before replacement; never silently truncate or repair it.
- [x] Restore through an exclusive temporary file, file fsync, pinned parent directory, descriptor-relative atomic replacement and directory fsync.
- [x] Require explicit confirmation and backend restart; no action invocation or checkpoint delivery is replayed by restore.
- [x] Add bounded archive restore request handling, authenticated/origin-checked APIs, dashboard export/import/preview/restore controls and evidence diagnostics.
- [x] Add unit and API regression coverage for archive integrity, trusted-prefix match, evidence preservation, stale preview and wrong-checkpoint rejection.
- [x] Document archive retention and restoration requirements, including the fact that a checkpoint alone cannot reconstruct missing audit records.
- [ ] Execute focused recovery audit and webapp test suites; validate crash/durability boundaries on deployment storage. No GitHub Actions.


- [x] Export recovery archives through the independently pinned checkpoint so records after the trusted watermark are not mistakenly included as authenticated recovery data.
- [x] Refuse archive replacement when the current healthy chain already contains the trusted checkpoint; recovery is limited to damaged, missing, rolled-back or forked active state.
- [x] Require the candidate archive to end exactly at the trusted checkpoint; unanchored tail records are preserved only in the old-file evidence and are not silently reintroduced.
- [x] Block further recovery-audit appends in the current process after chain installation until a fresh backend process reloads and validates the restored file.
- [x] Add regression coverage for trusted-boundary export, unanchored-tail rejection, healthy-chain refusal and restart-only write boundary.


## Native Actions — coordinated audit, trusted anchor and checkpoint outbox recovery — December 23, 2026

- [x] Treat the append-only audit chain, independent trusted checkpoint anchor and durable delivery outbox as one coordinated recovery boundary.
- [x] Validate every retained pending/delivered/exhausted outbox checkpoint against the active audit chain before delivery startup.
- [x] Cross-check delivered outbox history against the independent anchor; a delivered checkpoint ahead of the anchor blocks delivery.
- [x] Reject a pending checkpoint behind or forked from the trusted anchor rather than silently retrying or discarding it.
- [x] Reconcile the exact pending checkpoint matching the trusted anchor to delivered history after a crash between anchor persistence and outbox completion; persist reconciliation without another network send.
- [x] Preserve normal delivery only for pending checkpoints newer than the trusted anchor after all three stores validate.
- [x] Document coordinated backup, restore order, mismatch handling and no-manual-edit/no-replay requirements.
- [x] Add regression coverage for matching-anchor reconciliation, pending-behind-anchor rejection and delivered-ahead-of-anchor rejection.
- [ ] Execute focused outbox, recovery-audit and webapp test suites; validate crash recovery and filesystem durability in deployment. No GitHub Actions.

- [x] Fail closed when delivered outbox history exists but the independent trusted anchor is absent.


## Native Actions — coordinated recovery preview across audit, anchor and outbox — December 23, 2026

- [x] Add a dedicated read-only coordinated recovery validator for the complete audit archive, independently pinned checkpoint and outbox backup.
- [x] Require the archive to end exactly at the checkpoint stored in the trusted anchor.
- [x] Validate every pending and retained outbox checkpoint against the proposed archive; reject checkpoints beyond the trusted archive, malformed IDs, forks and inconsistent pending state.
- [x] Identify whether the active audit chain can be retained or requires archive restoration.
- [x] Identify whether the active outbox can be retained or requires backup restoration.
- [x] Keep the trusted anchor unchanged and report exact pending-at-anchor reconciliation as delivered-without-resend.
- [x] Bind preview ID to all three proposed inputs and active audit/outbox fingerprints; reject in-flight outbox delivery.
- [x] Add authenticated, origin-checked preview API with bounded request size.
- [x] Add dashboard controls to combine archive, checkpoint and outbox backup into one read-only plan.
- [x] Add unit and API regression coverage for valid plans, anchor mismatch, outbox fork/newer checkpoint, tampered archive and in-flight delivery.
- [x] Document the preview workflow and explicitly state that it does not authorize separate manual restores.
- [ ] Implement coordinated apply with fresh revalidation, serialized store locks, evidence preservation and explicit operator confirmation before any replacement.
- [ ] Execute focused coordinated-recovery, audit, outbox and webapp test suites; validate crash boundaries and filesystem durability. No GitHub Actions.

- [x] Serialize coordinated previews under the shared recovery lock order so audit, anchor and outbox fingerprints describe one consistent point-in-time state.


## Native Actions — coordinated recovery apply and interrupted-transaction gate — December 23, 2026

- [x] Add an explicit operator-confirmed apply endpoint bound to the exact read-only coordinated preview identifier.
- [x] Recompute the complete preview under the shared archive-recovery, anchor, outbox and audit lock order immediately before mutation.
- [x] Keep the independently trusted anchor immutable; never replace a healthy active outbox with an older backup.
- [x] Write a durable, restrictive-permission transaction marker before the first component replacement.
- [x] Freeze audit appends for the current process as soon as the transaction intent is durable.
- [x] Reuse each component's evidence-preserving restore routine and record component progress.
- [x] Treat the multi-file operation honestly as sequential and not globally atomic.
- [x] Leave an incomplete marker after any component failure/crash; block checkpoint delivery in-process and at startup until operator resolution.
- [x] Bind successful completion to a process boot identifier and require a backend restart before normal audit append or checkpoint delivery resumes.
- [x] Expose transaction status in delivery diagnostics and the dashboard; show exact apply confirmation and non-atomic warning.
- [x] Add unit and API regression coverage for successful apply, stale preview rejection, incomplete transaction refusal and restart boundary.
- [x] Document preservation, partial-failure handling and no-blind-retry requirements in the recovery runbook.
- [ ] Execute focused coordinated-recovery, recovery-audit, outbox and webapp test suites; validate injected crashes at every component boundary and filesystem durability. No GitHub Actions.

- [x] Require the runtime stopped and native action queues idle before coordinated apply; block application writes, audit appends, runtime start and checkpoint delivery across the restart boundary.

- [x] Permit newer pending/exhausted outbox checkpoints only when a healthy active audit chain verifies them; reject delivered checkpoints newer than the independent anchor and reject unprovable newer items when the audit chain is damaged.


## Native Actions — interrupted coordinated recovery inspection — December 23, 2026

- [x] Add a read-only transaction inspection function that reports marker disposition, recorded per-component progress, current audit-chain verification against the pinned anchor, anchor health, and bounded outbox ownership/health metadata.
- [x] Distinguish recorded progress from current component verification; a not_started marker is not proof that no replacement occurred.
- [x] Expose inspection through the checkpoint delivery diagnostics API and dashboard.
- [x] Explicitly report that automatic resume, automatic repair and replay are disabled.
- [x] Document preservation and investigation steps for operator_review_required and marker_unavailable states.
- [ ] Implement a separate preview-bound operator resolution workflow that proves each component's current state before advancing an interrupted transaction; no marker editing or blind retry.
- [ ] Execute focused inspection, coordinated recovery and webapp tests; inject crashes between each component replacement and marker update. No GitHub Actions.


## Native Actions — preview-bound interrupted transaction finalization — December 23, 2026

- [x] Version coordinated transaction markers to schema 2 and persist immutable target fingerprints before any component replacement.
- [x] Record exact audit archive digest, trusted checkpoint ID, audit action and retained audit-file fingerprint where applicable, plus original and intended outbox document digests.
- [x] Retain read compatibility for schema-1 markers while refusing automated resolution when immutable target fingerprints are absent.
- [x] Add a read-only resolution preview that requires the original recovery inputs and a fresh process, and verifies the trusted anchor plus exact current audit/outbox target states.
- [x] Add explicit finalization bound to the resolution preview ID and exact confirmation phrase; it only advances the marker when both components already match and performs no replacement.
- [x] Keep runtime stopped and queues idle; retain restart boundary after finalization; no delivery or action replay.
- [x] Expose authenticated, origin-checked preview/finalize APIs and dashboard controls.
- [x] Add unit and API regression coverage for successful finalization and component mismatch refusal.
- [x] Document the workflow and explicitly block automated finalization for legacy markers or components that do not match.
- [ ] Design a separately preview-bound component-specific continuation workflow for a genuinely missing component; preserve the no-blind-retry rule.
- [ ] Execute focused coordinated-recovery and webapp tests and inject crashes before/after each replacement and marker update. No GitHub Actions.

- [x] Make the retained audit-file fingerprint unambiguous when the valid empty-chain file is absent, so interrupted resolution remains safe at the genesis checkpoint.


## Native Actions — preview-bound single-component coordinated recovery continuation — December 23, 2026

- [x] Add a read-only continuation preview bound to the interrupted schema-2 transaction, original archive/checkpoint/outbox backup and immutable target fingerprints.
- [x] Verify the trusted anchor and exclusive idle outbox ownership before considering continuation.
- [x] Permit audit-chain restoration only when the original transaction explicitly targeted the exact supplied archive and the outbox already matches its intended target.
- [x] Permit outbox restoration only when the original transaction explicitly targeted the exact supplied backup and the audit chain already matches its intended target.
- [x] Refuse continuation when both components differ, the retained audit component differs from its keep-existing fingerprint, the original backup is not the intended outbox target, or evidence/ownership cannot be verified.
- [x] Recheck the preview under recovery component locks and replace only the single proven-incomplete component; preserve the applying marker and require a fresh process before finalization.
- [x] Expose authenticated, origin-checked preview/continue APIs and dashboard controls with exact operator confirmation.
- [x] Add unit coverage for single-outbox continuation and refusal when both components need repair; assert dashboard controls.
- [ ] Add end-to-end API tests and crash/fault-injection tests at each continuation boundary, including replacement success with marker-write failure.
- [ ] Execute focused coordinated-recovery, audit, outbox and webapp tests. No GitHub Actions.


- [x] Add an audit-only continuation regression proving the exact original archive is restored while the already-verified outbox remains unchanged.
- [x] Reject retained-audit fingerprint mismatches and unanchored audit tails rather than treating a trusted prefix as an exact component match.
- [x] Add authenticated API execution coverage for continuation preview and confirmation, including stopped-runtime enforcement and the single-component-only result.

- [x] Add a webapp regression exercising the preview and confirmed outbox-only continuation end to end; test execution remains pending.


- [x] Inject a component-restore failure before replacement and verify the component and transaction progress marker remain unchanged.
- [x] Inject marker publication failure after the outbox replacement and verify a fresh-process preview recognizes the already-installed target without proposing a second replacement.
- [x] Inject marker publication followed by a reported directory-sync uncertainty and verify restart-time component inspection independently confirms the installed target.
- [x] Document the distinct crash boundaries and operator response; deployment-level power-loss behavior remains unverified.
- [x] Add audit-chain replacement/marker failure injection and verify a fresh-process preview recognizes the restored archive without proposing a second replacement.
- [ ] Add API-level 503 assertions for uncertain continuation outcomes.


## Native Actions — continuation API durability failure contract — December 23, 2026

- [x] Add an API regression for a component restore failure before replacement; assert HTTP 503, restart-required and no-replay indicators, and unchanged transaction progress.
- [x] Add an API regression for successful outbox replacement followed by transaction-marker publication failure; assert HTTP 503 and preserve the original marker progress rather than assuming the replacement did not happen.
- [x] Reopen the outbox and audit store after the post-replacement failure and verify the read-only continuation preview recognizes the already-installed target without proposing a second replacement.
- [x] Assert the API's uncertainty response does not imply rollback or safe blind retry.
- [ ] Execute the coordinated-recovery unit and API suites, plus focused audit/outbox regression suites, in a local environment; record exact results. No GitHub Actions.
- [ ] Extend fault injection to evidence-file write/fsync, component directory-fsync, temporary-file cleanup and parent-directory substitution failures through the HTTP boundary.
- [ ] Validate crash and power-loss behavior on the actual deployment filesystem before treating recovery continuation as operationally accepted.


## Native Actions — continuation evidence-preservation API fault coverage — December 23, 2026

- [x] Inject evidence-file fsync failure through the confirmed continuation API; assert HTTP 503, restart-required/no-replay, unchanged active component and unchanged transaction progress.
- [x] Inject evidence-directory fsync failure through the confirmed continuation API; assert HTTP 503, unchanged active component/progress and preservation of the complete evidence copy.
- [x] Document that these injected errors validate application-level fail-closed handling but do not establish power-loss durability.
- [ ] Add API-boundary injection for temporary-file cleanup failures and parent-directory substitution during continuation; verify actual installed component state after a fresh process.
- [ ] Run focused coordinated recovery, outbox, audit and webapp tests locally and record exact results. No GitHub Actions.
- [ ] Validate crash/power-loss semantics on the deployment filesystem before operational acceptance.


## Native Actions — pinned outbox restore parent and substitution rejection — December 23, 2026

- [x] Install restored outbox JSON through an exclusive temporary file created relative to a pinned parent-directory descriptor.
- [x] Verify the parent pathname still identifies the pinned directory before and after descriptor-relative atomic replacement; sync the pinned directory.
- [x] Reject a parent-path symlink substitution before replacement, clean up only the owned temporary file, and preserve the original active outbox.
- [x] Add a regression test that swaps the parent directory pathname for a symlink after staged-file fsync and verifies unchanged original bytes.
- [x] Document the fail-closed and restart-required behavior.
- [ ] Add the same parent-substitution fault at the coordinated-continuation HTTP API boundary, including fresh-process inspection.
- [ ] Add temporary-file cleanup failure injection through the API.
- [ ] Execute focused tests locally and validate behavior on the deployment filesystem. No GitHub Actions.


## Native Actions — coordinated continuation parent-substitution API fault — December 23, 2026

- [x] Inject a parent-directory pathname replacement with a symlink after staged outbox-file fsync and before descriptor-relative replacement, through the confirmed coordinated-continuation HTTP API.
- [x] Assert HTTP 503, restart-required/no-replay, unchanged original outbox bytes, preserved evidence, and unchanged transaction component marker.
- [ ] Add temporary-file cleanup failure injection through the API and verify no unrelated files are removed.
- [ ] Run focused tests locally and validate behavior on the deployment filesystem. No GitHub Actions.


## Native Actions — continuation temporary-file cleanup API fault — December 23, 2026

- [x] Inject failure while removing the exact restore temporary file through the coordinated-continuation API.
- [x] Assert HTTP 503, restart-required/no-replay, unchanged active outbox and transaction progress, and preservation of an unrelated operator evidence file.
- [x] Assert only the owned temporary artifact remains for manual inspection; no broad cleanup is attempted.
- [ ] Execute focused tests locally and validate cleanup semantics on the deployment filesystem. No GitHub Actions.


- [x] Strengthen both coordinated-continuation API fault tests to compare preserved evidence-file bytes against the exact pre-restore active outbox, not merely assert that an evidence filename exists.


- [x] Add fresh-process-style inspection after coordinated-continuation parent substitution: release the simulated process-owned outbox lock, reopen the preserved original directory, and verify the durable outbox and incomplete transaction marker remain intact.
- [x] Correct restart-test lock bookkeeping by removing the closed descriptor from the process-local lock registry before reopening.


## Native Actions — continuation cleanup-failure restart inspection — December 23, 2026

- [x] Add a fresh-process-style API fault test for failure to remove the exact owned restore temporary file.
- [x] Reopen the preserved original data directory after releasing the simulated process lock and verify the active outbox remains healthy and byte-identical.
- [x] Verify the incomplete transaction marker remains `not_started`, preserved evidence and unrelated operator data remain intact, and the abandoned temporary artifact is neither promoted nor deleted.
- [x] Document that this deterministic process-level test does not establish power-loss durability.
- [ ] Execute focused tests locally and validate behavior on the deployment filesystem. No GitHub Actions.


## Native Actions — pinned restore descriptor cleanup — December 23, 2026

- [x] Ensure the pinned outbox parent-directory descriptor is closed in a `finally` path even when cleanup of the owned restore temporary file raises.
- [x] Add fault-injection coverage combining replacement failure and owned-temp unlink failure; verify directory descriptors are closed and the abandoned temp remains for inspection.
- [x] Document the resource-cleanup boundary in the recovery runbook.
- [ ] Execute focused tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

- [x] Close simulated fresh-process outbox ownership descriptors after restart assertions in both API restart-boundary tests, avoiding process-local lock registry and file-descriptor leakage across the test suite.

## Native Actions — abandoned outbox restore temporary-file inventory — December 23, 2026

- [x] Add bounded, read-only startup inventory for exact generated outbox restore temporary filenames.
- [x] Pin the data-directory descriptor without following symlinks; report only regular-file metadata and never open, promote, rename, delete or modify artifacts.
- [x] Expose the inventory through checkpoint delivery diagnostics and the Actions dashboard.
- [x] Add tests for exact-name matching, bounded results, read-only behavior, missing directories and symlink rejection.
- [x] Extend inventory tests to prove matching-name symlinks and directories are ignored rather than followed or reported as regular artifacts.
- [x] Document that this is a startup snapshot and artifacts require operator inspection, not automatic recovery.
- [ ] Execute focused tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore temporary inventory token-length correction — December 23, 2026

- [x] Align the read-only abandoned restore-temp inventory matcher with the actual 128-bit random token generated by secrets.token_hex(16) (32 hexadecimal characters).
- [x] Correct bounded inventory, symlink and directory fixtures to use the real generated filename length, preventing false-negative diagnostics for genuine abandoned temporary files.
- [ ] Execute focused outbox inventory and API tests locally and validate inventory behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — unify restore temporary filename generation — December 23, 2026

- [x] Align the healthy-outbox restore writer with the unavailable-outbox restore writer at 128-bit random tokens (32 hexadecimal characters).
- [x] Extend the cleanup-failure regression to inventory the exact abandoned filename generated by the real restore writer, proving startup diagnostics detect an actual artifact rather than only synthetic fixtures.
- [x] Keep the bounded read-only inventory exact-match behavior and document the unified filename contract.
- [ ] Execute focused outbox inventory and restore tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — live abandoned restore-temp diagnostics — December 23, 2026

- [x] Refresh the bounded, read-only restore-temp inventory when checkpoint delivery diagnostics are requested, rather than serving only the process-start snapshot.
- [x] Update API coverage to verify the current data directory is scanned for each diagnostics response.
- [ ] Execute focused API and inventory tests locally and validate repeated scans on the deployment filesystem. No GitHub Actions.

## Native Actions — bounded live restore-temp inventory scan — December 23, 2026

- [x] Bound directory-entry scanning independently of the 16-item display limit, preventing a diagnostics request from traversing an arbitrarily large data directory.
- [x] Report the number of scanned entries and mark partial inventories as truncated.
- [x] Recheck the data-directory pathname identity after scanning; discard results if the directory was substituted during the scan.
- [x] Add a regression test for the scan-work limit.
- [ ] Execute focused inventory/API tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

- [x] Follow-up review corrected the regex escaping in the bounded restore-temp inventory matcher; verified the source now matches generated filenames using literal dots.

## Native Actions — restore-temp inventory race and partial-result clarity — December 23, 2026

- [x] Add regression coverage proving a data-directory substitution during inventory traversal is rejected and reported unavailable.
- [x] Reject boolean scan limits explicitly.
- [x] Update the dashboard to distinguish a complete clear result from a truncated scan, including the number of entries examined and both independent truncation limits.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.
- [x] Add dashboard-source regression coverage for scanned-entry counts and truncated-but-clear inventory messaging.
- [x] Add an API integration regression proving a newly created abandoned restore temp is detected by the next diagnostics request without restarting the application, while file bytes remain unchanged.

## Native Actions — expose effective restore-temp inventory limits — December 23, 2026

- [x] Include the actual display and scan-work limits in inventory responses, including clear and unavailable states.
- [x] Render limit values from the API rather than duplicating hard-coded values in the dashboard.
- [x] Add regression coverage for non-default limits.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.
- [x] Follow-up review ensured effective limit metadata is also returned for directory-open failures and post-scan directory substitutions.

## Native Actions — restore-temp inventory descriptor cleanup — December 23, 2026

- [x] Close the duplicated directory descriptor if `os.scandir()` fails before taking ownership of it.
- [x] Add fault-injection coverage asserting the descriptor is closed and the inventory fails safely.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp inventory inspection errors — December 23, 2026

- [x] Treat a candidate that disappears during enumeration as a benign concurrent removal.
- [x] Report other candidate-stat failures as an unavailable inventory instead of silently skipping a potentially matching file.
- [x] Add fault-injection coverage proving permission errors do not produce a false clean result and leave evidence untouched.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp inventory failure boundaries — December 23, 2026

- [x] Recheck candidate metadata failures: only concurrent `FileNotFoundError` is ignored; permission and other filesystem errors make the inventory unavailable.
- [x] Explicitly close the duplicated scan descriptor if `os.scandir()` fails before returning an iterator.
- [x] Add regression coverage for candidate-stat failure and scan-iterator initialization failure.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp inventory API failure visibility — December 23, 2026

- [x] Verify the diagnostics API preserves an unavailable inventory and its safe failure category rather than presenting it as clear.
- [x] Add an API regression for scan failure propagation.
- [x] Add explicit coverage for the benign concurrent-removal race.
- [x] Consolidate duplicate runbook wording while retaining the documented failure semantics.
- [ ] Execute focused inventory/API/UI tests locally and validate behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp scan descriptor ownership — December 23, 2026

- [x] Explicitly close the duplicated directory descriptor after a successful os.scandir(fd) traversal; closing the iterator alone does not close the supplied descriptor.
- [x] Retain failure-path cleanup when iterator initialization raises.
- [x] Add regression coverage proving both successful and failed scans close the duplicated descriptor.
- [ ] Execute focused inventory/API tests locally and validate descriptor behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp scanner integration correction — December 23, 2026

- [x] Reconstruct the complete bounded inventory function with correctly nested error handling and descriptor cleanup on both success and failure.
- [x] Preserve literal-dot filename matching for the generated 32-hex restore-temp names.
- [x] Retain regression coverage for successful and failed scan descriptor closure.
- [ ] Execute focused inventory/API tests locally and validate descriptor behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp nested descriptor cleanup — December 23, 2026

- [x] Ensure the pinned directory descriptor is closed even if closing the duplicated scan descriptor itself raises.
- [x] Add fault-injection coverage for scan-descriptor close failure and verify the directory descriptor is still released.
- [x] Keep scan and directory descriptor ownership explicit across normal and exceptional exits.
- [ ] Execute focused inventory/API tests locally and validate descriptor cleanup on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp descriptor fault-test cleanup — December 23, 2026

- [x] Correct the fault-injection test's Python line continuation so the test module remains syntactically valid.
- [x] Explicitly release the intentionally retained duplicate descriptor after asserting the injected close failure, avoiding a test-process descriptor leak.
- [ ] Execute focused inventory/API tests locally; inspect actual descriptor-close behavior on the deployment filesystem. No GitHub Actions.

## Native Actions — restore-temp descriptor cleanup failure reporting — December 23, 2026

- [x] Attempt both scan and pinned-directory descriptor closes even if the first close reports an error.
- [x] Convert descriptor cleanup errors into an explicit `unavailable` inventory with category `descriptor_cleanup_failed`, avoiding an unhandled diagnostics exception or false-clear result.
- [x] Update fault-injection coverage to assert the safe unavailable response and release the intentionally retained test descriptor.
- [ ] Execute focused inventory/API tests locally and validate descriptor cleanup behavior on the deployment filesystem. No GitHub Actions.


## Native Actions — explicit optional-value conditions — December 23, 2026

- [x] Add `exists` and `not_exists` condition operators for variables and event arguments.
- [x] Distinguish an absent value from an explicitly present JSON `null`; false, zero and empty values still count as present.
- [x] Keep missing-value handling fail-closed for all other comparison operators.
- [x] Reject comparison operands for existence operators and expose the operators in the Actions editor.
- [x] Add schema and execution regression coverage for absent, null, false and present event-argument values.
- [ ] Execute focused definition/execution tests and browser-check condition editor behavior locally. No GitHub Actions.


## Native Actions — typed membership conditions — December 23, 2026

- [x] Add `one_of` and `not_one_of` operators for checking a variable or event argument against a bounded list of JSON scalar values.
- [x] Preserve strict JSON type equality so booleans are not conflated with numbers and explicit null remains distinguishable.
- [x] Limit membership lists to 100 scalar entries and reject nested arrays/objects.
- [x] Expose both operators in the Actions editor with JSON list configuration.
- [x] Add schema and execution regression coverage for matching, non-matching and mixed scalar types.
- [ ] Execute focused definition/execution tests and browser-check condition editor behavior locally. No GitHub Actions.


## Native Actions — existence-condition editor correction — December 23, 2026

- [x] Correct the condition editor so `exists` and `not_exists` never serialize a comparison operand, matching the strict definition schema.
- [x] Keep the comparison field hidden when switching into any operand-free operator, and restore it for operators that require a value.
- [ ] Browser-check switching between all operand-free operators and scalar/list comparison operators; execute focused definition/execution tests locally. No GitHub Actions.


## Native Actions — conditional else branches — December 23, 2026

- [x] Extend condition definitions with an optional, recursively validated `else_children` branch.
- [x] Execute the true branch only on a match and the else branch only on a non-match.
- [x] Record the unselected branch as skipped in execution history, including nested descendants.
- [x] Add editor controls to target true-branch or else-branch sub-actions and display the else branch distinctly.
- [x] Keep branch steps within the shared nesting and total-sub-action bounds.
- [x] Add schema and execution regression tests for both branch outcomes and invalid branch placement.
- [ ] Execute focused definition/execution tests and browser-check branch editing and history display locally. No GitHub Actions.


## Native Actions — recursive ELSE-branch integrity — December 23, 2026

- [x] Include ELSE-branch descendants in recursive editor selection and bulk operations.
- [x] Regenerate identifiers throughout both true and ELSE branches when duplicating or pasting nested sub-actions.
- [x] Apply permanent-ban trigger restrictions recursively to ELSE branches; a ban hidden in a false branch cannot bypass the chat-command-only policy.
- [x] Enforce sub-action ID uniqueness across true and ELSE branches.
- [x] Add regression coverage for ELSE-branch permanent-ban restrictions and cross-branch duplicate IDs.
- [ ] Execute focused definition tests and browser-check select-all, bulk edit, duplicate, copy/paste and branch ordering locally. No GitHub Actions.


## Native Actions — nested branch duplication audit — December 23, 2026

- [x] Audit the per-step Duplicate control separately from bulk duplication and clipboard copy/paste.
- [x] Fix the per-step Duplicate control to regenerate identifiers recursively through both `children` and `else_children`.
- [x] Reuse the same recursive identifier-regeneration helper as clipboard operations to prevent behavior drift.
- [ ] Browser-check duplicate actions containing multiple nested true/else levels; verify every resulting step ID is unique before save. No GitHub Actions.


## Native Actions — ELSE-branch editor traversal audit — December 23, 2026

- [x] Centralize nested-step lookup so insertion into a condition's ELSE branch or a nested group can find its parent at any depth, including when that parent itself sits inside another ELSE branch.
- [x] Apply the same branch-aware lookup to quick-add, standard add-step and add-group editor paths.
- [x] Extend reusable sub-action-set identifier regeneration through both TRUE and ELSE descendants.
- [x] Preserve selected nested condition structure when extracting reusable sets, including independently selected descendants from either branch.
- [ ] Browser-verify adding steps/groups beneath deeply nested ELSE branches and saving/reinserting reusable sets containing selected TRUE/ELSE descendants. No GitHub Actions.


## Native Actions — reusable-set ELSE-branch integrity — December 23, 2026

- [x] Audit reusable-set backend validation independently from the editor's recursive ID generation.
- [x] Validate descendant step IDs through both conditional `children` and `else_children` branches.
- [x] Reject duplicate IDs shared across TRUE and ELSE branches, including nested groups.
- [x] Add regression coverage for cross-branch duplicate rejection and valid nested ELSE preservation.
- [ ] Execute focused reusable-set tests and browser-check insertion of deeply nested reusable sets. No GitHub Actions.

## Native Actions — ELSE-branch group insertion correction — December 23, 2026

- [x] Audit the dedicated Add Group control separately from Add Step and quick-add branch targeting.
- [x] Fix Add Group so a pending ELSE-branch target receives the new group instead of silently appending it to the action root.
- [x] Validate the target is still a condition before creating or using its ELSE branch; clear the one-shot target after the operation.
- [ ] Browser-check adding groups at root, inside TRUE branches, inside ELSE branches and inside nested ELSE branches; save and reopen the action to confirm placement. No GitHub Actions.

## Native Actions — shared nested insertion targeting — December 23, 2026

- [x] Replace separate branch-target resolution in quick-add, Add Step and Add Group with one shared insertion-target helper.
- [x] Resolve deeply nested TRUE/group and ELSE destinations consistently, with ELSE accepted only for condition nodes.
- [x] Consume and clear both one-shot target markers on every insertion attempt, including stale-target fallback to the action root.
- [ ] Browser-check all three insertion controls at root and multiple nested TRUE/ELSE levels, including stale targets after deleting a parent. No GitHub Actions.

## Native Actions — reusable-set nested insertion correction — December 24, 2026

- [x] Audit reusable-set insertion against the shared nested insertion-target resolver.
- [x] Insert copied reusable steps into the currently selected root, group/TRUE, or condition ELSE destination rather than always appending at action root.
- [x] Preserve fresh recursive IDs across copied TRUE and ELSE descendants before insertion.
- [ ] Browser-check reusable-set insertion at root and nested TRUE/ELSE levels; save/reload and verify branch placement and ID uniqueness. No GitHub Actions.

## Native Actions — insertion-target lifecycle hardening — December 24, 2026

- [x] Audit nested insertion marker lifecycle across action selection, creation, duplication and initial reload.
- [x] Centralize clearing of pending TRUE/group and ELSE insertion targets when the active action changes, preventing a stale branch selection from affecting a different action draft.
- [x] Keep one-shot destination resolution and safe root fallback for invalid or deleted target nodes.
- [ ] Browser-check switching actions after selecting a nested insertion destination, then verify subsequent insertion stays in the newly selected action. No GitHub Actions.

## Native Actions — recursive selection integrity — December 24, 2026

- [x] Audit recursive selection state after deleting, cutting and bulk-removing nested sub-actions.
- [x] Prune both bulk-action selections and reusable-set selections against the surviving recursive TRUE/ELSE/group tree after structural removal, including when a selected parent contains selected descendants.
- [x] Keep the reusable-set save control synchronized with the surviving selection.
- [ ] Browser-check nested parent removal, cut/paste, bulk delete and reusable-set selection across TRUE/ELSE branches. No GitHub Actions.

## Native Actions — ancestor-aware recursive duplication — December 24, 2026

- [x] Audit bulk duplication when both a nested parent and one or more descendants are selected.
- [x] Duplicate a selected group/condition as one complete recursive subtree and skip separately duplicating its selected descendants; descendants remain independently duplicable when their ancestors are not selected.
- [x] Preserve fresh IDs throughout copied TRUE and ELSE descendants.
- [ ] Browser-check bulk duplication for parent-only, descendant-only and parent-plus-descendant selections, then save/reload and verify structure and ID uniqueness. No GitHub Actions.

## Native Actions — editor selection lifecycle consistency — December 24, 2026

- [x] Audit bulk-selection and reusable-set selection state across action transitions.
- [x] Clear trigger, sub-action and reusable-set selections when selecting, creating, duplicating, deleting or reloading an action, preventing stale bulk controls from targeting a different draft.
- [x] Preserve the current editor selection and insertion destination when the operator cancels the unsaved-draft confirmation for New Action.
- [ ] Browser-check action switching, cancelled creation, creation, duplication, deletion and reload with nested selections active. No GitHub Actions.

## Native Actions — nested drag-and-drop source validation — December 24, 2026

- [x] Audit drag-and-drop handlers for nested TRUE, ELSE and group sibling collections.
- [x] Require a live drag initiated in the destination sibling collection and verify the transferred index matches that collection's drag source before reordering.
- [x] Ignore external and cross-branch drops rather than interpreting a source-branch index against the destination branch.
- [ ] Browser-check same-branch reorder, cross-branch rejection, nested TRUE/ELSE isolation and keyboard move controls. No GitHub Actions.

## Native Actions — condition operand editor transitions — December 24, 2026

- [x] Fix condition editor controls so the comparison operand remains mounted while operators change.
- [x] Hide both operand label and input for operand-free operators, and restore both when switching back to value-based or membership operators.
- [ ] Browser-check transitions between exists/not-exists, truthy/falsy, empty checks and value/membership operators; verify draft save and reload. No GitHub Actions.

## Native Actions — stale nested insertion destination protection — December 24, 2026

- [x] Audit insertion targets retained while editing nested groups and condition ELSE branches.
- [x] Reject a deleted or type-changed target explicitly instead of silently inserting into the action root.
- [x] Apply the guard consistently to regular add, quick-add, group creation and reusable-set insertion; valid root insertion remains unchanged.
- [ ] Browser-check deleting or changing a targeted group/condition before adding a step, plus valid TRUE/ELSE/group/root insertion and reusable-set insertion. No GitHub Actions.


## Native Actions — toolbar paste nested-destination correction — December 24, 2026

- [x] Audit the global Paste Sub-action control separately from row-level paste and the add/quick-add/reusable-set insertion paths.
- [x] Route toolbar paste through the shared one-shot insertion-target resolver so a selected group/TRUE or condition ELSE destination receives the pasted subtree.
- [x] Preserve root paste when no nested target is selected and retain recursive fresh-ID regeneration through TRUE/ELSE descendants.
- [ ] Browser-check toolbar paste at root and nested TRUE/ELSE/group destinations; save/reload and verify placement and ID uniqueness. No GitHub Actions.


## Native Actions — clipboard paste target lifecycle — December 24, 2026

- [x] Audit row-level clipboard paste independently from toolbar paste, including pending nested insertion destinations.
- [x] Clear any one-shot TRUE/group or ELSE insertion marker when a row-level paste explicitly chooses its own sibling destination, preventing the next unrelated add operation from unexpectedly using the stale branch.
- [x] Preserve toolbar paste behavior: it resolves and consumes the selected nested destination before calling the shared paste helper.
- [ ] Browser-check row paste with a pending nested target, then add another step and verify it goes to the intended root/branch; verify toolbar paste remains nested. No GitHub Actions.


## Native Actions — undo/redo editor-state reconciliation — December 24, 2026

- [x] Audit undo/redo snapshot restoration against recursive sub-action selections, trigger selections and one-shot nested insertion destinations.
- [x] After restoring a snapshot, prune trigger and sub-action/reusable-set selections whose IDs no longer exist in the restored draft.
- [x] Clear pending ELSE or group insertion destinations when their target node was removed or no longer supports that destination in the restored snapshot.
- [x] Refresh bulk controls after reconciliation while preserving still-valid selections and insertion targets.
- [ ] Browser-check undo/redo across nested TRUE/ELSE/group edits, including deleting and restoring selected targets; verify no stale bulk selection or insertion destination affects subsequent edits. Execute focused editor tests locally. No GitHub Actions.


## Native Actions — undo/redo metadata and selection regression coverage — December 24, 2026

- [x] Verify action metadata and execution options are part of the JSON draft snapshot and are restored through the same snapshot path as triggers and sub-actions.
- [x] Verify metadata input handlers synchronize draft values before recording undo history, so undo/redo covers name, group, queue, enabled state and execution options.
- [x] Add focused source-contract regression coverage for metadata snapshots, recursive reusable-set selection pruning, trigger selection pruning and invalid nested insertion targets.
- [ ] Execute the focused undo/redo regression test and browser-check metadata edits followed by undo/redo, including nested reusable-set selections. No GitHub Actions.


## Native Actions — undo/redo draft lifecycle boundaries — December 24, 2026

- [x] Audit undo/redo behavior when creating a new unsaved action, switching between actions, saving a definition and deleting a persisted definition.
- [x] Confirm each boundary resets the per-action draft history so snapshots from one action cannot be applied to another action or across a persisted server revision.
- [x] Add regression coverage for new-draft initialization, action selection, successful save and confirmed deletion history resets.
- [ ] Execute focused undo/redo tests and browser-check create/edit/undo/redo/save, action switching, and deletion. Current behavior intentionally treats new-action creation and persisted deletion as history boundaries rather than pretending server-side deletion is locally undoable. No GitHub Actions.


## Native Actions — partial-save undo/redo consistency — December 24, 2026

- [x] Audit the multi-action save flow when one or more definitions persist successfully before a later request fails.
- [x] Preserve server-confirmed versions for successfully saved definitions and retain unsaved local drafts after a partial failure.
- [x] Reset the selected action's undo/redo history only when that selected action crossed the persistence boundary; retain its history when it remains an unsaved draft.
- [x] Add source-contract regression coverage for partial-save reconciliation and conditional history reset.
- [ ] Execute focused tests and browser-check partial save failures with both the selected action saved and a different action saved, verifying undo/redo never crosses a persisted revision. No GitHub Actions.


## Native Actions — concurrent edits during Save All — December 24, 2026

- [x] Audit editor mutations and action selection while the sequential multi-definition Save All requests are in flight.
- [x] Reconcile each server-confirmed store snapshot with the latest local editor state instead of replacing it with the initial Save All snapshot.
- [x] Preserve edits made to existing actions and newly created drafts during both full and partial Save All completion; keep the operator's current selection.
- [x] Reset undo/redo history only when the currently selected action was saved and remains unchanged since the save began.
- [x] Add source-contract regression coverage for concurrent draft preservation, current selection retention and partial failure reconciliation.
- [ ] Execute focused tests and browser-check editing metadata/sub-actions, creating an action, switching selection and undoing while Save All is pending; verify persisted and unsaved revisions remain distinct. No GitHub Actions.


## Native Actions — deletion and duplication during Save All — December 24, 2026

- [x] Audit server-side delete and duplicate operations while sequential Save All requests hold a revision that is changing after each successful save.
- [x] Serialize delete and duplicate against Save All using an explicit in-flight state, disabled controls and handler-level guards.
- [x] Keep ordinary local draft editing and selection available during Save All; existing reconciliation preserves those local changes without allowing concurrent store mutations to invalidate the save revision or resurrect deleted definitions.
- [x] Add source-contract regression coverage for in-flight guards, control state and both operation handlers.
- [x] Restore delete/duplicate control state through the existing dashboard-session gate after Save All completes, including access expiry during the request sequence.
- [ ] Execute focused tests and browser-check delete/duplicate immediately before, during and after Save All, including partial failure. No GitHub Actions.


## Native Actions — complete definition-write serialization during Save All — December 24, 2026

- [x] Audit the remaining definition-store mutation paths: single-action save, reviewed group import and reviewed full-store backup restoration.
- [x] Add handler-level in-flight guards to each mutation path so a stale expected revision cannot race the sequential Save All requests.
- [x] Reject duplicate Save All invocation while the first save sequence is active.
- [x] Preserve review/preview workflows; apply operations are rechecked at the actual mutation boundary.
- [x] Add regression coverage for single save, group import, backup restore and duplicate Save All invocation.
- [ ] Execute focused tests and browser-check all mutation controls across full and partial Save All outcomes. No GitHub Actions.


## Native Actions — reusable sub-action set concurrency — December 24, 2026

- [x] Audit reusable template save, selected-step save, update, delete and import for overlapping requests sharing one template-store revision.
- [x] Serialize reusable-set mutations through one in-flight guard, covering both UI listeners and handler invocation.
- [x] Disable conflicting template editing/insertion controls while a mutation is active and restore them after success or failure.
- [x] Preserve dashboard-session authorization gating when controls are refreshed after a reusable-set operation.
- [x] Add regression coverage for all five mutation paths, lock release and access-aware control state.
- [ ] Execute focused tests and browser-check concurrent template save/update/delete/import, including revision conflicts and session expiry. No GitHub Actions.


## Native Actions — reusable-set refresh race protection — December 24, 2026

- [x] Audit reusable-set catalogue loading alongside repeated dashboard initialization and in-flight library writes.
- [x] Add generation-based response ordering so an older GET response cannot overwrite a newer refresh or a mutation result.
- [x] Invalidate pending refreshes when a reusable-set write begins and ends; skip refreshes while a write is active.
- [x] Validate the returned revision and collection shape before replacing the current in-memory library.
- [x] Keep the last known-good library intact when a stale or failed refresh completes.
- [x] Add source-contract regression coverage for stale responses, overlapping writes and malformed read responses.
- [ ] Execute focused tests and browser-check repeated Actions-tab loads while saving, updating, importing and deleting reusable sets. No GitHub Actions.


## Native Actions — reusable-set editor selection isolation — December 24, 2026

- [x] Audit reusable-set save/update completion handlers for editor selection changes while network requests are pending.
- [x] Capture the source action identity before saving selected steps or updating a set from the current workflow.
- [x] Clear selected-step state and rerender action details only when the operator is still editing the source action.
- [x] Keep reusable-library revision/data updates independent of the currently selected action.
- [x] Add regression coverage for switching actions while selected-step save or set update is in flight.
- [ ] Execute focused tests and browser-check action switching during reusable-set save/update, then verify the new selection and its selected-step state remain intact. No GitHub Actions.


## Native Actions — action-bound nested insertion targets — December 24, 2026

- [x] Audit reusable-set insertion and shared nested insertion-target state across action selection changes.
- [x] Bind group and condition true/ELSE branch targets to the action that exposed the target.
- [x] Clear the bound identity whenever insertion targets are cleared or consumed.
- [x] Reject a nested insertion target if it is consumed against a different action; require the operator to choose the destination branch again.
- [x] Add regression coverage for group/condition target identity, stale cross-action targets and cleanup.
- [ ] Execute focused tests and browser-check reusable-set insertion into root, nested groups, condition branches and ELSE branches while switching actions. No GitHub Actions.


## Native Actions — nested insertion-target edit reconciliation — December 24, 2026

- [x] Revalidate action-bound group and condition branch targets after undo/redo restores a draft snapshot.
- [x] Clear a nested insertion target when its owning ancestor is removed or cut, including targets nested deeper in either true or ELSE branches.
- [x] Preserve a valid target when an unrelated sibling is removed.
- [x] Keep ELSE insertion intent valid for an existing condition even when its else_children array has not yet been created.
- [x] Add regression coverage for undo/redo reconciliation, ancestor removal/cut and unrelated sibling removal.
- [ ] Execute focused tests and browser-check undo/redo, cut, delete and insertion across nested groups and both condition branches. No GitHub Actions.


## Native Actions — drag-and-drop and bulk-operation target integrity — December 24, 2026

- [x] Audit recursive sub-action drag-and-drop and bulk-operation paths against the active nested insertion target.
- [x] Preserve targets by stable step identity during same-parent drag reorder and bulk move-up/move-down; these operations do not remove or change the target's parent branch.
- [x] Clear the active insertion target when bulk deletion removes the target node or any ancestor containing it.
- [x] Keep bulk duplicate behavior isolated from the active target; duplicated nodes receive fresh recursive IDs and do not replace the original insertion destination.
- [x] Add regression coverage for bulk ancestor deletion and same-parent drag/bulk reorder behavior.
- [ ] Execute focused tests and browser-check nested insertion during drag reorder, bulk move, duplicate and delete operations. No GitHub Actions.


## Native Actions — deeply nested reusable sub-action composition — December 24, 2026

- [x] Audit recursive selected-step extraction through nested groups, conditions, true branches and ELSE branches.
- [x] Verify reusable-set schema delegates to the canonical action sub-action validator, enforcing the same 12-level nesting and 500-step bounds.
- [x] Add deep round-trip coverage for nested groups inside both condition branches, including export/import preservation.
- [x] Add rejection coverage beyond the shared action nesting limit.
- [x] Add editor regression coverage for recursive destination resolution and fresh ID regeneration throughout true/ELSE descendants on insertion.
- [ ] Execute focused reusable-set and editor tests; browser-check insertion into root, deeply nested groups, true branches and ELSE branches, including a template whose IDs overlap existing action IDs. No GitHub Actions.


## Native Actions — overlapping reusable sub-action selections — December 24, 2026

- [x] Audit selected-step extraction when both an ancestor and one or more descendants are selected.
- [x] Make the selected-ID set an explicit recursive input to extraction, preserving identical selection semantics across nested groups and condition branches.
- [x] Ensure a selected ancestor is emitted once with its complete subtree; traversal stops below that ancestor so selected descendants cannot be duplicated.
- [x] Preserve partial branch shells when only selected descendants of a group or either condition branch are included.
- [x] Add editor regression coverage for overlapping ancestor/descendant selection and partial true/ELSE branch preservation; both selection-based save and reusable-set update use the same extraction path.
- [ ] Execute focused editor and reusable-set tests; browser-check parent+child, sibling, nested true/ELSE and mixed-branch selections, then inspect the resulting template for unique IDs and exact structure. No GitHub Actions.


## Native Actions — reusable-set ID collision and insertion integrity — December 24, 2026

- [x] Audit reusable template validation: every step ID is unique case-insensitively across the complete template tree, including nested groups and both condition branches.
- [x] Add regression coverage for case-insensitive collisions spanning a nested true-branch group and ELSE branch.
- [x] During insertion, reserve every existing action-tree step ID before generating IDs for copied template nodes.
- [x] Generate fresh IDs recursively through both `children` and `else_children`, adding each generated ID to the same reserved set before processing the next node.
- [x] Bound collision retries; if unique IDs cannot be allocated, abort insertion before mutating the action draft and report the failure.
- [x] Add editor contract coverage for whole-tree reservation, recursive branch traversal, collision checks and fail-closed exhaustion.
- [ ] Execute focused reusable-set and editor tests; browser-check insertion into root, nested groups, true/ELSE branches and deliberately colliding existing IDs. Confirm no partial insertion on failure. No GitHub Actions.


## Native Actions — reusable-set import identity, conflict disclosure and atomicity — December 24, 2026

- [x] Audit the reusable-set import path: validate every incoming template and reject duplicate incoming IDs before acquiring the store lock or writing.
- [x] Preserve the existing case-insensitive library ID (including its original spelling) when an explicitly selected `replace` import updates that template's content.
- [x] Keep `skip` conflicts as a true no-op for existing content and revision when no new templates are added.
- [x] Keep merge publication atomic through the store's temporary-file write and replace path; injected write failures leave the previous library file and revision unchanged.
- [x] Add regression coverage for identity preservation, skip semantics, invalid-late-item all-or-nothing validation and failed-write preservation.
- [x] Improve browser confirmation: disclose the number and names of existing templates that `replace` will overwrite, explain that IDs remain stable, and state that `skip` preserves conflicting content.
- [x] Add dashboard contract coverage for conflict disclosure before import confirmation.
- [ ] Execute focused store/API/editor tests and browser-check skip, replace, mixed add/replace, stale revision, invalid package and disk-write failure behavior. No GitHub Actions.


## Native Actions — reusable-set export integrity and round-trip bounds — December 24, 2026

- [x] Audit export snapshot consistency: the store lock protects a single validated library read, and export returns only the template package (not store revision or runtime state).
- [x] Keep output ordering deterministic for an unchanged persisted library; return a fresh validated snapshot so caller mutation cannot alter stored state.
- [x] Define one explicit maximum portable package size from the 200-template and 256 KiB-per-template limits, with bounded envelope overhead.
- [x] Enforce the package bound in both export and import.
- [x] Raise the import API body limit only for the reusable-template import endpoint, aligned with the package bound; retain the normal small request limit elsewhere.
- [x] Align the browser file-size guard with the package bound so valid complete exports can be re-imported.
- [x] Keep the downloaded Blob URL alive briefly after initiating download rather than revoking it synchronously.
- [x] Add regression coverage for deterministic output, snapshot isolation, export/import size rejection, API request bounds and browser download handling.
- [ ] Execute focused store/API/editor tests and browser round-trip checks with small and maximum-size libraries; verify interrupted downloads and large imports in the target deployment. No GitHub Actions.


## Native Actions — reusable-set corruption diagnosis and safe storage boundaries — December 24, 2026

- [x] Bound the persisted library file size before parsing and reject non-regular files and symlinks.
- [x] Reject overly broad POSIX file permissions rather than silently reading a potentially exposed template library.
- [x] Add a read-only health inspection that distinguishes missing, healthy, corrupt, oversized, unsafe-file-type, unsafe-permissions and unreadable states without returning template content.
- [x] Expose the bounded storage health report through an authenticated dashboard API route; existing library reads and writes continue to fail closed when storage is damaged.
- [x] Add regression coverage proving corruption inspection does not modify the damaged file, and covering symlink, permission and size rejection.
- [ ] Add a durable last-known-good library backup and an explicit, revision/confirmation-bound recovery workflow; never auto-overwrite damaged evidence or silently discard templates.
- [ ] Execute focused store/API tests and browser-check health diagnostics and operator recovery behavior. No GitHub Actions.


## Native Actions — reusable-set last-known-good recovery — December 24, 2026

- [x] Preserve the previous validated library as a separate .last-good file before publishing each subsequent store update.
- [x] Write both active and backup files through bounded temporary-file, fsync and atomic-replace operations with restrictive permissions.
- [x] Keep recovery preview metadata-only: active health/fingerprint, backup health, retained template count and revision; never return template content.
- [x] Require an exact operator confirmation and the previewed active-file fingerprint before restoring.
- [x] Reject stale fingerprints, refuse restoration over a healthy active library, and validate the backup through the normal store schema before use.
- [x] Restore without rotating corrupt active bytes over the last-good backup; emit a coarse audit event for successful recovery.
- [x] Add regression coverage for backup rotation, explicit recovery, invalid confirmation, stale fingerprints and healthy-store protection.
- [ ] Execute focused store/API tests and browser-check preview/restore against corrupt, missing, stale and valid storage. Consider preserving corrupt active bytes separately before restoration and adding an operator-visible recovery panel. No GitHub Actions.


- [x] Extend the recovery path to support a missing active library as well as a corrupt one, while still requiring the exact preview fingerprint and operator confirmation.
- [x] Distinguish an absent backup from an empty valid backup; missing backup is never reported as recoverable.


## Native Actions — reusable-set forensic preservation and operator recovery UI — December 24, 2026

- [x] Before restoring a corrupt active library, preserve its exact bytes in a separate fingerprint-addressed evidence file with restrictive permissions.
- [x] Verify preserved evidence bytes before replacing the active library; abort recovery if evidence preservation or verification fails.
- [x] Return evidence filename and fingerprint in the successful recovery result; missing active libraries correctly produce no evidence file.
- [x] Add an Actions editor recovery panel with read-only inspection, metadata-only preview, explicit confirmation phrase and a separate restore action.
- [x] Refresh library state and recovery diagnostics after a successful restore; stale preview conflicts require a fresh inspection.
- [x] Add regression coverage for exact evidence preservation and dashboard recovery controls.
- [ ] Execute focused store/API/editor tests and browser-check evidence retention, corrupt/missing recovery, stale preview and no-backup behavior. No GitHub Actions.


## Native Actions — reusable-set write interruption and concurrency hardening — December 24, 2026

- [x] Remove the duplicate legacy active-file write so each publication uses one bounded atomic write path with directory synchronization.
- [x] Add exclusive-create evidence publication; existing evidence is never replaced, and collisions are accepted only after exact regular-file byte verification.
- [x] Bound active-library reads before allocation and pin reads to the inspected regular-file identity with no-follow opens.
- [x] Serialize store reads and mutations across POSIX worker processes using a restrictive advisory lock file, in addition to the in-process lock.
- [x] Preserve the active library when backup publication fails; if active publication fails after backup succeeds, the previous active version and valid backup remain available.
- [x] Abort recovery without replacing damaged active bytes when forensic evidence cannot be created or verified.
- [x] Add regression coverage for backup/active write failures, evidence write failure, evidence symlink collision and independent concurrent writers.
- [ ] Execute focused store/API tests and browser-check storage recovery under concurrent requests and interrupted filesystem writes. No GitHub Actions.


## Native Actions — recovery API outage and interrupted-write semantics — December 24, 2026

- [x] Make backup rotation read the active file through a bounded, no-follow descriptor and verify the opened inode matches the inspected regular file.
- [x] Remove fallible permission changes after atomic replacement, avoiding a false failure response after publication has already committed.
- [x] Keep directory fsync best-effort where unsupported; file contents are fsynced before atomic replacement.
- [x] Convert recovery health and preview lock/storage failures into sanitized HTTP 503 responses rather than uncaught request-handler errors.
- [x] Validate the exact confirmation and lowercase SHA-256 preview fingerprint at the API boundary; distinguish invalid requests, stale previews, healthy active stores and storage faults.
- [x] Add regression coverage for bounded backup-copy failure behavior and API outage/error contracts.
- [ ] Execute focused store/API tests and browser acceptance for lock contention, disk-full injection, interrupted active publication, corrupt backup and recovery retry. No GitHub Actions.


## Native Actions — backup integrity classification and retryable recovery — December 24, 2026

- [x] Inspect the last-known-good backup with lstat before opening; distinguish missing, unsafe file type, unsafe permissions, oversized, unreadable and corrupt states.
- [x] Never follow a backup symlink during preview; unsafe backup metadata is reported without exposing file contents.
- [x] Make evidence cleanup inode-aware so a failed evidence write cannot unlink a different file that raced into its pathname.
- [x] Close an evidence descriptor if setup fails before ownership transfers to the file object.
- [x] Preserve an existing verified evidence file and the damaged active file when recovery publication fails; allow a subsequent preview-confirmed retry.
- [x] Add regression coverage for symlink and oversized backups, and recovery retry after simulated active-file publication failure.
- [ ] Execute focused store/API tests and browser acceptance for backup corruption, evidence write interruption, failed restore retry and concurrent recovery. No GitHub Actions.


## Native Actions — bounded recovery locking and forensic evidence verification — December 24, 2026

- [x] Bound POSIX cross-process lock acquisition; lock contention now fails closed with a timeout instead of indefinitely occupying an API worker.
- [x] Return evidence verification through bounded, no-follow reads pinned to the inspected regular-file identity; avoid unbounded path-based reads after evidence creation.
- [x] Apply the same bounded identity-checked verification when an evidence file already exists; mismatched or unsafe evidence aborts recovery.
- [x] Add regression coverage for bounded lock acquisition timeout.
- [ ] Execute focused store/API tests and browser acceptance for lock contention, evidence path races, concurrent restore attempts and process interruption. No GitHub Actions.


## Native Actions — concurrent restore serialization and diagnostic consistency — December 24, 2026

- [x] Add a competing-restore regression test using independent store instances: the first confirmed restore commits under the process lock and the second stale fingerprint is rejected with a conflict.
- [x] Ensure regular-file classification in storage reads and health inspection is based on the already captured lstat metadata rather than additional path-following type checks.
- [x] Preserve preview/restore serialization through the shared active-store lock and retain fingerprint revalidation immediately before recovery.
- [ ] Execute focused store/API tests and browser acceptance for competing restore requests, external filesystem races, process interruption and recovery diagnostics. No GitHub Actions.


## Native Actions — reusable-set recovery diagnostic consistency — December 24, 2026

- [x] Classify active-store permission violations explicitly in recovery preview, matching the storage health inspection result; do not mark unsafe-permission stores recoverable.
- [x] Return HTTP 503 for reusable-set list and export reads when storage is unavailable or a bounded process lock cannot be acquired, rather than misreporting a server fault.
- [x] Add regression coverage for active-store permission classification and API read-outage response contracts.
- [ ] Execute focused store/API tests and browser acceptance for permission changes, lock contention across all read endpoints, interrupted writes and recovery retry. No GitHub Actions.


## Native Actions — interrupted atomic writes and restore permission enforcement — December 24, 2026

- [x] Close the temporary-file descriptor if secure-mode setup or file-object handoff fails before atomic publication.
- [x] Preserve temporary-file cleanup on pre-publication failures; keep atomic replacement and best-effort directory durability semantics unchanged.
- [x] Enforce the same POSIX active-store permission policy during restore as recovery preview and health inspection; direct restore calls cannot bypass an unsafe-permission diagnosis.
- [x] Add regression coverage for descriptor closure/temp cleanup after mode-setup failure and rejection of unsafe-permission restore attempts.
- [ ] Execute focused store/API tests and browser acceptance for fsync/replace interruption, descriptor cleanup, direct restore permission bypass and recovery retry. No GitHub Actions.

## Native Actions — reusable-set write contention responses — December 24, 2026

- [x] Map bounded process-lock timeouts and storage-level OS errors from reusable-set import, save and delete mutations to sanitized HTTP 503 responses.
- [x] Preserve revision conflicts as HTTP 409 and schema/request validation as client errors; do not report a storage-busy condition as an unhandled server exception.
- [x] Add focused route-contract regression coverage proving import/save/delete storage OS errors map to HTTP 503 while save/delete revision conflicts remain HTTP 409.
- [ ] Execute focused store/API tests and browser-check lock contention and retry behaviour. No GitHub Actions.

## Native Actions — reusable-set post-commit audit failure semantics — December 24, 2026

- [x] Prevent audit-log failure after a successful reusable-set import/save/delete from turning a committed mutation into an ambiguous HTTP 500 that could prompt an unsafe client retry.
- [x] Return the committed revision and data with an explicit `audit_recorded` boolean; emit a server-side diagnostic when the audit append fails.
- [x] Add regression coverage for post-commit audit failure semantics across import, save and delete.
- [ ] Execute focused store/API tests and verify dashboard clients surface audit-recording warnings without retrying committed mutations. No GitHub Actions.

## Native Actions — reusable-set audit warning presentation — December 24, 2026

- [x] Surface `audit_recorded: false` after import, update and delete with explicit messaging that the mutation committed and must not be retried.
- [x] Apply returned library revision and contents before displaying the audit warning, keeping the dashboard state aligned with the committed store.
- [x] Add dashboard regression coverage for all three post-commit warning paths and state-update ordering.
- [ ] Execute focused API/dashboard tests and browser acceptance for audit success and failure cases. No GitHub Actions.

## Native Actions — reusable-set ambiguous mutation response reconciliation — December 24, 2026

- [x] Make reusable-set library refresh report whether reconciliation succeeded.
- [x] After import/update/delete network failures or server errors, refresh the authoritative library before giving retry guidance; explicitly warn that the write outcome is uncertain.
- [x] Preserve revision-conflict guidance and distinguish definite client rejections from ambiguous transport/server failures.
- [x] Add regression coverage for all three mutation paths and refresh-before-retry messaging.
- [ ] Execute focused API/dashboard tests and browser acceptance with dropped responses, server errors, revision conflicts and failed refreshes. No GitHub Actions.

## Native Actions — reusable-set save outcome reconciliation — December 24, 2026

- [x] Permit an authoritative library refresh while the mutation wrapper still holds its write guard, fixing a deadlock-by-policy that prevented ambiguous-outcome reconciliation from running.
- [x] Apply the same ambiguous-response refresh-before-retry handling to both save-as-template entry points.
- [x] Surface post-commit audit-log warnings for both save entry points, explicitly advising against retry.
- [x] Add regression coverage for in-flight guarded refresh and both save paths.
- [ ] Execute focused API/dashboard tests and browser acceptance for dropped save responses, audit failures and lock lifecycle. No GitHub Actions.
 
## Native Actions — reusable-set revision-conflict reconciliation — December 24, 2026

- [x] On HTTP 409, refresh the authoritative reusable-set library while the mutation guard remains held.
- [x] Distinguish a definite stale-revision rejection from ambiguous transport/server outcomes and guide the user to review refreshed state before retrying.
- [x] Add regression coverage for refresh-before-guidance and stale-revision rejection messaging.
- [ ] Execute focused API/dashboard tests and browser acceptance for stale concurrent edits and failed conflict refreshes. No GitHub Actions.

## Native Actions — reusable-set recovery serialization — December 24, 2026

- [x] Serialize last-good reusable-set restore through the same dashboard write guard as save/import/update/delete operations.
- [x] Refresh the committed library while the guard is held, then inspect recovery state after the guard is released.
- [x] Disable recovery inspection and restore controls during competing library mutations.
- [x] Add regression coverage for recovery guard usage, in-guard refresh and control disabling.
- [ ] Execute focused API/dashboard tests and browser acceptance for recovery racing with import/save/update/delete. No GitHub Actions.

## Native Actions — reusable-set recovery inspection race protection — December 24, 2026

- [x] Give recovery inspections a monotonically increasing generation so older concurrent health/preview responses cannot overwrite newer results.
- [x] Invalidate in-flight recovery inspections when a library mutation begins.
- [x] Disable restore while a new inspection is pending and ignore stale success/failure responses.
- [x] Add regression coverage for concurrent inspection responses and mutation invalidation.
- [ ] Execute focused API/dashboard tests and browser acceptance for overlapping inspections and mutation-start races. No GitHub Actions.

## Native Actions — reusable-set write-guard cleanup — December 24, 2026

- [x] Move the initial dashboard render inside the write guard's protected try/finally lifecycle.
- [x] Isolate initial and completion render failures so they cannot strand the mutation lock or mask the operation result.
- [x] Add regression coverage for guard release when rendering throws.
- [ ] Execute focused API/dashboard tests and browser acceptance for render failures at both guard boundaries. No GitHub Actions.


## Native Actions — busy recovery request guard semantics — December 24, 2026

- [x] Make the shared reusable-set write guard return an explicit `false` when another mutation already owns it.
- [x] Prevent the recovery-restore click handler from launching a follow-up storage inspection when its restore request never acquired the guard.
- [x] Add regression coverage for the busy-guard result and guarded recovery event handler.
- [ ] Execute focused dashboard/API tests and browser acceptance for rapid repeated restore clicks and overlapping mutations. No GitHub Actions.


## Native Actions — coherent reusable-set recovery inspection — December 24, 2026

- [x] Use the single recovery-preview response as the authoritative dashboard inspection snapshot instead of combining separate health and preview requests that could observe different filesystem states between their independent locks.
- [x] Retain active/backup status, fingerprint and recoverability details from the same serialized preview operation.
- [x] Add regression coverage proving dashboard inspection uses one recovery snapshot and does not issue the separate health request.
- [ ] Execute focused API/dashboard tests and browser acceptance while another process changes reusable-set storage during inspection. No GitHub Actions.


## Native Actions — reusable-set process-lock file integrity — December 24, 2026

- [x] Reject POSIX process-lock files with multiple hard links before changing their permissions, preventing lock acquisition from chmod-ing an unrelated hard-linked file.
- [x] Verify the lock file is owned by the current effective user before applying restrictive permissions.
- [x] Add regression coverage proving a hard-linked lock target is rejected and its original permissions/content remain unchanged.
- [ ] Execute focused storage tests and validate lock-file ownership/link behavior on supported deployment filesystems. No GitHub Actions.


## Native Actions — read-only reusable-set recovery diagnostics — December 24, 2026

- [x] Read the validated last-good backup directly while holding the active library's process lock, avoiding a second store lock that created a persistent `.last-good.lock` file during inspection.
- [x] Apply the same serialized direct read during explicit restore so recovery does not create an unnecessary secondary lock file.
- [x] Add regression coverage proving preview and restore leave no backup lock-file side effect.
- [ ] Execute focused storage/recovery tests and inspect filesystem changes on supported deployment platforms. No GitHub Actions.


## Native Actions — offline-safe conditional ELSE traversal — December 24, 2026

- [x] Include condition ELSE descendants when validating that an opt-in stream-offline action contains only local, side-effect-free sub-actions.
- [x] Keep the offline allowlist deny-by-default and reject a condition if either executable branch contains an external operation.
- [x] Add regression coverage for local ELSE branches and an external chat-send ELSE branch.
- [ ] Execute focused action-service tests and verify offline event dispatch cannot queue a branch containing external effects. No GitHub Actions.


## Native Actions — trigger definition snapshot consistency — December 24, 2026

- [x] Queue event-triggered executions from the exact definition snapshot used for trigger matching and offline-safety validation.
- [x] Avoid re-reading an action by ID between safety filtering and scheduler admission, which could otherwise substitute a concurrently edited definition.
- [x] Add a regression test that replaces a safe offline action with a chat-send definition after matching and verifies the queued execution remains the validated local-only snapshot.
- [ ] Execute focused action-service tests and verify concurrent definition edits cannot change the event's already-validated execution payload. No GitHub Actions.


## Native Actions — concurrent provider-event deduplication — December 24, 2026

- [x] Protect the delivery-ID seen set with a dedicated lock so concurrent provider callbacks cannot both pass the duplicate check before either records the delivery.
- [x] Keep duplicate detection, insertion, and bounded-retention pruning in one critical section.
- [x] Add a concurrent 12-callback regression test asserting exactly one route is produced for one delivery identity.
- [ ] Execute focused trigger-router tests and stress the deduplication path with concurrent provider callback threads. No GitHub Actions.


## Provider contracts — normalized event payload ownership — December 24, 2026

- [x] Deep-copy normalized event payloads through the validated JSON representation so nested provider-owned dictionaries and lists cannot mutate an event after construction.
- [x] Add a regression test that mutates nested source containers after event creation and verifies the normalized event retains its original payload.
- [ ] Execute provider-contract, adapter and trigger-router tests; verify all adapters continue to consume the detached JSON payload shape. No GitHub Actions.


## Provider contracts — immutable normalized event reads — December 24, 2026

- [x] Store normalized event payloads as validated canonical JSON rather than exposing a mutable dictionary on a frozen event object.
- [x] Return a detached payload mapping on every `data` access so callers cannot mutate the event through either original provider references or values previously read from the event.
- [x] Extend the regression test to mutate both the original nested payload and a retrieved event payload, then verify subsequent reads remain unchanged.
- [ ] Execute provider-contract, adapter and trigger-router tests and check dataclass serialization/introspection compatibility for normalized events. No GitHub Actions.


## Provider contracts — normalized event dataclass compatibility — December 24, 2026

- [x] Keep canonical serialized payload storage as a private implementation attribute rather than a declared dataclass field.
- [x] Preserve the public `data` field in `dataclasses.asdict()`, dataclass field introspection and `dataclasses.replace()`, while continuing to return detached payload copies.
- [x] Add regression coverage proving serialization returns the event payload, does not expose the private storage attribute and cannot mutate the event.
- [ ] Execute provider-contract, adapter and trigger-router tests and verify serialization compatibility in downstream diagnostics. No GitHub Actions.


## Provider contracts — collision-free delivery identity — December 24, 2026

- [x] Encode provider, platform and verified delivery ID as an unambiguous structured tuple instead of delimiter-concatenated text.
- [x] Prevent distinct provider/platform identity tuples containing delimiter characters from colliding in the trigger router's deduplication cache.
- [x] Add regression coverage for identities that previously produced the same concatenated key.
- [ ] Execute provider-contract and trigger-router tests, including concurrent duplicate delivery and cross-provider identity cases. No GitHub Actions.


## Native Actions — unmatched delivery deduplication — December 24, 2026

- [x] Compute trigger matches before claiming a provider delivery identity in the bounded deduplication cache.
- [x] Leave unmatched, disabled-only and malformed-definition deliveries unclaimed so a later valid retry can route them.
- [x] Preserve atomic duplicate claims for concurrent callbacks when at least one action matches.
- [x] Add regression tests for unmatched and malformed snapshots followed by a valid matching retry.
- [ ] Execute trigger-router and action-service tests; review retry behavior when queue admission fails after routing. No GitHub Actions.


## Native Actions — queue admission and delivery claims — December 24, 2026

- [x] Track provider delivery claims per matched action so one rejected queue admission does not suppress other actions already admitted for the same event.
- [x] Release the failed and not-yet-attempted action claims when queue admission raises; preserve claims for actions already accepted.
- [x] Apply stream-offline local-only policy before creating delivery claims.
- [x] Add router and service regression coverage for per-action claim release, partial admission retry and offline-policy rejection.
- [ ] Execute focused trigger-router and action-service tests, including concurrent callbacks during partial admission. No GitHub Actions.


## Provider contracts — channel-scoped delivery identity — December 24, 2026

- [x] Include normalized channel/resource identity in the structured provider delivery deduplication tuple.
- [x] Prevent identical provider/platform delivery IDs from colliding across separate channels handled by one adapter.
- [x] Preserve deterministic identity for the same provider, platform, channel and delivery ID; missing delivery IDs remain non-deduplicable.
- [x] Add regression coverage for same-channel stability and cross-channel isolation.
- [ ] Execute provider-contract, trigger-router and multi-account adapter tests; verify provider-specific delivery-ID uniqueness assumptions. No GitHub Actions.


## Provider contract verification — channel-scoped identity compatibility — December 24, 2026

- [x] Update the original normalized-event contract assertion to expect the structured provider/platform/channel/delivery tuple after channel scoping.
- [x] Confirm native Twitch EventSub normalization supplies the broadcaster channel ID for normalized follow and other channel events.
- [x] Confirm the compatibility adapter does not invent delivery IDs when its upstream event envelope has no verified delivery identity.
- [ ] Execute provider-contract, EventSub normalization and trigger-router suites together to catch remaining cross-module contract drift. No GitHub Actions.


## Native Actions — concurrent provider-delivery retry coordination — December 24, 2026

- [x] Serialize dispatch attempts sharing the same verified provider delivery identity so a concurrent duplicate cannot observe temporary per-action claims and disappear before the original attempt releases failed admissions.
- [x] Keep unrelated delivery identities concurrent; callbacks without a verified delivery ID retain the existing non-deduplicated behavior.
- [x] Bound active keyed coordination entries to 256 and remove entries when the final waiting/active callback exits.
- [x] Reject excess distinct concurrent delivery keys with a retryable scheduler admission error rather than silently dropping work.
- [x] Add a controlled two-callback regression test: first dispatch admits one action then fails the next; the waiting duplicate routes only the released action, with no duplicate first action.
- [ ] Execute action-service and trigger-router concurrency suites under the project's supported runtime. No GitHub Actions.


## Native Actions — bounded same-delivery coordination waits — December 24, 2026

- [x] Bound waiting for another callback dispatching the same provider delivery identity to five seconds.
- [x] Return a retryable scheduler admission error when the wait expires; do not silently discard the callback.
- [x] Release the timed-out waiter reference and remove the keyed registry entry when no callback remains.
- [x] Add regression coverage for bounded wait expiry and registry cleanup.
- [ ] Execute action-service concurrency tests and verify provider callback retry behavior under a saturated dispatch workload. No GitHub Actions.


## Native Actions — interrupted delivery-lock acquisition cleanup — December 24, 2026

- [x] Release the pre-registered keyed-lock reference if lock acquisition itself raises or is interrupted.
- [x] Preserve bounded timeout behavior and remove the registry entry when no active or waiting dispatch remains.
- [x] Add regression coverage simulating an interrupted lock acquisition and asserting registry cleanup.
- [x] Move the action-service test module's unittest entry point after all test classes so direct execution discovers the added concurrency tests.
- [ ] Execute action-service concurrency tests and verify no lock-registry leaks under interruption. No GitHub Actions.


## Native Twitch EventSub — bounded runtime queue admission — December 24, 2026

- [x] Make the bounded runtime event queue report whether a normalized provider event was admitted.
- [x] Reject stale-generation and queue-full events explicitly rather than reporting successful admission.
- [x] Count and safely log native queue saturation; preserve the bounded non-blocking callback path.
- [x] Make EventSub treat an explicit callback rejection as a transient transport failure instead of silently accepting a notification the runtime discarded.
- [x] Add runtime queue-saturation and EventSub callback-rejection regression tests.
- [ ] Execute runtime and EventSub suites; validate operational recovery behavior during sustained queue saturation. No GitHub Actions.

## Native Twitch EventSub — runtime queue pressure visibility — December 24, 2026

- [x] Expose current bounded event-queue depth and configured capacity in the runtime snapshot alongside cumulative rejected-event diagnostics.
- [x] Add regression coverage for empty and occupied queue snapshots.
- [ ] Execute runtime diagnostics and EventSub saturation tests; validate dashboard presentation and alert thresholds under sustained load. No GitHub Actions.
## Native Twitch EventSub — stale callback rejection diagnostics — December 24, 2026

- [x] Count callbacks rejected because they belong to a superseded provider connection generation, separately from bounded-queue saturation.
- [x] Expose the stale-connection rejection count in runtime snapshots.
- [x] Add regression coverage proving stale callbacks do not enter the queue and are not misreported as queue-full drops.
- [ ] Execute runtime lifecycle and EventSub reconnect tests; verify operational metrics across repeated reconnects. No GitHub Actions.
## Native Twitch EventSub — dashboard queue and stale-callback diagnostics — December 24, 2026

- [x] Display current event queue depth and configured capacity in runtime status.
- [x] Display cumulative stale-connection callback rejections separately from queue-full drops.
- [x] Add dashboard asset regression coverage for both diagnostic fields.
- [ ] Execute dashboard/runtime tests and verify readability during sustained event load. No GitHub Actions.

## Native Twitch EventSub — bounded backpressure on local queue admission — December 24, 2026

- [x] Give native provider notifications a bounded 500 ms opportunity for the runtime consumer to free queue capacity before rejecting an event.
- [x] Keep compatibility-provider admission non-blocking and preserve the one-second maximum admission-timeout validation.
- [x] Retain explicit rejection and dropped-event accounting when the queue remains full; do not claim reconnect guarantees delivery of an already-received notification.
- [x] Add regression coverage for native bounded waiting and compatibility non-blocking behavior.
- [ ] Execute runtime/EventSub tests and stress-test queue saturation, callback latency and shutdown interaction. No GitHub Actions.

- [x] Add a controlled regression for a full native event queue racing with runtime Stop; assert bounded producer completion, rejected admission and queue drain.

## Native Twitch EventSub — stale native connection callback fencing — December 24, 2026

- [x] Bind each native Twitch EventSub callback to the connection generation that created its adapter.
- [x] Reject late callbacks from superseded native connections before they enter the current runtime session queue.
- [x] Count stale native callbacks separately from queue saturation.
- [x] Add regression coverage proving a superseded native callback is rejected and leaves the queue unchanged.
- [ ] Execute runtime lifecycle and EventSub reconnect tests, including stop/restart races. No GitHub Actions.
- [x] Strengthen the stale-callback regression to exercise the actual runtime Stop lifecycle rather than manually changing the generation counter.

- [x] Reject native callbacks immediately after the runtime stop signal, even before the connection-generation counter is advanced; add a transition-window regression.

- [x] Recheck the stop signal after bounded queue admission so a callback racing with Stop is not acknowledged as accepted when shutdown will discard it; add a deterministic race regression.

- [x] Classify a queue wait that expires after Stop/supersession as a stale callback rather than ordinary queue saturation; retain separate dropped-event accounting for active connections.


## Native Twitch EventSub — queue backpressure lock isolation — December 24, 2026

- [x] Separate event-queue admission/drain serialization from the runtime state lock.
- [x] Keep generation/stop validation under the state lock while performing bounded queue waits without holding it.
- [x] Preserve lifecycle drain ordering so a callback racing with Stop/supersession is rejected and its queued item is drained before the lifecycle boundary completes.
- [x] Add regression coverage proving runtime state-lock acquisition remains responsive while a producer waits on a full queue.
- [ ] Execute runtime queue, shutdown and EventSub tests; stress-test lock ordering under simultaneous consumer, Stop and reconnect activity. No GitHub Actions.


### Queue admission lock-order follow-up — December 24, 2026

- [x] Move native connection-status queue draining outside the runtime state-lock critical section to preserve the admission-lock → state-lock order.
- [x] Add a regression proving reconnect status can wait for queue draining without blocking independent runtime state access.
- [ ] Execute both admission lock-order regressions plus runtime stop/reconnect tests; no execution evidence is available yet. No GitHub Actions.


## Native Twitch EventSub — runtime admission rejection reconnect path — December 24, 2026

- [x] Verify an explicit runtime queue rejection propagates as a transient EventSub failure.
- [x] Add a worker-loop regression proving the WebSocket client transitions to reconnecting and attempts a fresh connection after local admission rejection.
- [x] Keep delivery guarantees conservative: reconnect is transport recovery, not proof that Twitch replays the rejected notification; no local durable spool or exactly-once claim is implemented.
- [ ] Execute EventSub/runtime tests and controlled live saturation tests; establish provider redelivery behavior from documented contracts before making stronger recovery claims. No GitHub Actions.

---

# Historical archive: V1.3 focused execution checkpoint — 2026-12-24

> Consolidated from the final standalone `ROADMAP_V1.3.md` before that file was removed. The active V2.0 sections and the “V1.3 consolidation” checkpoint above are authoritative; this snapshot is retained for traceability only.

# V1.3 Development Roadmap

Status: active development on `develop`. V1.2.0 remains the stable release on `main`. This roadmap is an implementation/acceptance tracker; a source change or added test is not considered verified until the relevant test or operator acceptance evidence is recorded.

## Current direction

V1.3 focuses on complete Streamer.bot event coverage and identity correctness, with careful expansion of native command/redeem handling. Preserve fail-closed behaviour: no public output, inference, random result, queue admission or action should occur until event identity, profile mapping, permissions and delivery/idempotency semantics are verified.

## Progress checkpoint — 2026-12-24

### Implemented foundations (source exists; current-head test execution not independently verified here)

- Added a bounded asynchronous command-dispatch handoff and a dedicated queue/deduplication test module.
- Added a command-subscription planner and opt-in subscription-planning tests.
- Added a safe native command-event observer and tests. It validates/correlates command events to configured profiles but deliberately performs no inference, queue admission, random roll, action or public output. Delivery identity remains explicitly unverified.
- Added Twitch moderation target/actor identity hardening and regression coverage.
- Documented the native Twitch Get Users lookup contract, including OAuth token/client pairing, expiry, failure classification and privacy constraints. The contract explicitly states that the native OAuth client, credential storage, token lifecycle and API request are not implemented yet.

### Acceptance status

- [ ] Run the focused command queue, subscription planner and observer tests against the current `develop` HEAD.
- [ ] Run the complete local offline verification suite (`bash run-tests.sh --all`) and retain the report with tested commit SHA, Python version, test count, coverage report and clean/dirty worktree state.
- [ ] Verify native command event schemas and subscription behaviour against a live Streamer.bot instance without enabling public output.
- [ ] Establish a trustworthy provider delivery/idempotency identity before enabling command dispatch; prove duplicate/replayed events cannot produce duplicate output.
- [ ] Complete the native Twitch viewer lookup adapter: secure client credentials, app-token acquisition/expiry handling, bounded HTTP requests, 401/403/429/transient error handling, redaction and tests. Do not request or persist email.
- [ ] Integrate validated command events with permission checks, bounded queue admission, inference/template execution and the existing outbound sink only after the above safety gates pass.
- [ ] Run end-to-end replay tests through event parsing, identity resolution, policy, context, inference/fake sink and outbound acknowledgement; assert prohibited side effects as well as expected output.
- [ ] Perform live operator acceptance for reconnects, event bursts, duplicate delivery, cancellation, queue saturation, model failure and Streamer.bot acknowledgement failure.

## Response-quality and unexpected-output investigation

Treat unexpected or malformed chat responses as a tracked reliability workstream, not as isolated prompt tweaks.

- [ ] Collect reproducible, sanitized examples with the model identifier/revision, relevant generation settings, prompt/context boundaries and runtime state; never include secrets or unnecessary viewer data.
- [ ] Classify each failure as prompt/personality, context assembly, event-to-user attribution, model behaviour, generation parameters, queue/concurrency, response parsing or outbound delivery.
- [ ] Build deterministic offline replay fixtures for each confirmed failure and assert both the expected response contract and prohibited side effects.
- [ ] Add regression tests before changing production behaviour; distinguish a model-quality limitation from a code defect.
- [ ] Verify fixes across representative models and normal/edge-case messages, then perform live Twitch acceptance.

## Cross-cutting remaining work

- Improve application-only coverage reporting; do not treat repository-wide coverage (which includes tests/tooling) as application coverage or chase a percentage.
- Continue scenario-focused coverage of high-risk runtime and web/API branches.
- Maintain browser/accessibility and live integration acceptance as explicit evidence-based gates.
- Keep secrets, raw viewer messages and provider payloads out of logs and diagnostics.
- Update this roadmap when implementation or acceptance evidence changes.

## Scope constraints

- Active inference is llama.cpp with GGUF models.
- Stable release and development branch are separate: do not present `develop` as production-ready.
- Verification is local/manual; do not use GitHub Actions.



### EventSub stop-during-backoff regression — December 24, 2026

- [x] Add a deterministic worker-loop regression that requests Stop during reconnect backoff.
- [x] Verify the worker exits in the stopped state without attempting another WebSocket connection.
- [ ] Execute EventSub worker lifecycle tests, including repeated stop/start and real socket shutdown timing. No GitHub Actions.


## Native Twitch EventSub — reconnect handoff failure recovery — December 24, 2026

- [x] Contain failures while connecting to or welcoming a Twitch-provided reconnect URL so they cannot escape and terminate the EventSub worker thread.
- [x] Fall back to a fresh EventSub session URL with bounded exponential backoff when a handoff fails; stop cleanly when shutdown is already requested.
- [x] Add a worker-loop regression proving failed handoff attempts fall back to a fresh session and the worker remains operational.
- [ ] Execute EventSub protocol/worker tests and exercise reconnect handoff failure against controlled socket fixtures. Recovery is transport-only and does not imply replay of notifications already received. No GitHub Actions.


## Native Twitch EventSub — truthful shutdown timeout state — December 24, 2026

- [x] Do not report the EventSub worker as stopped merely because the bounded join timeout elapsed.
- [x] Report the stopping state while the worker remains alive; allow the worker's exit path to publish the final stopped state.
- [x] Add regression coverage for a blocked worker, bounded Stop wait, and eventual worker exit.
- [x] Update worker-thread Stop expectations to distinguish a stop request from completed shutdown.
- [ ] Execute EventSub shutdown, reconnect and repeated start/stop lifecycle tests; verify adapter/runtime diagnostics handle the stopping state accurately. No GitHub Actions.


## Native Twitch EventSub — runtime and dashboard shutdown-state propagation — December 24, 2026

- [x] Retain the native Twitch transport state in runtime snapshots after the provider adapter is unregistered during Stop.
- [x] Capture the adapter's final state after bounded disconnect, including `stopping` when its worker has not exited.
- [x] Accept only the old worker's terminal `stopped` notification after Stop has advanced the connection generation; reject stale nonterminal notifications and notifications while a replacement adapter is active.
- [x] Expose the transport state in the dashboard runtime details.
- [x] Add runtime, adapter and dashboard regression coverage for stopping-versus-connected semantics and eventual terminal-state propagation.
- [ ] Execute EventSub, provider-adapter, runtime and dashboard tests; verify repeated Stop/Start and a genuinely blocked WebSocket worker on the supported deployment. No GitHub Actions.


## Native Twitch EventSub — serialized lifecycle and blocked-connect restart safety — December 24, 2026

- [x] Serialize public Start/Stop transitions with a dedicated re-entrant lifecycle lock so Stop cannot race a concurrent Start and publish a stale stopped state over a new session.
- [x] Keep Start rejected while a previous worker remains alive after a bounded Stop timeout; do not clear its stop signal or create a second worker.
- [x] Treat Stop invoked from the worker thread as a stop request (`stopping`), with the worker's exit path publishing `stopped` only after it returns.
- [x] Add a real worker-thread regression with a deliberately blocked connection attempt: Stop times out, Start is rejected while the old worker is alive, then a later Start succeeds after exit.
- [x] Keep the adapter test runner after all test classes so direct unittest execution discovers the full module.
- [ ] Execute EventSub and provider-adapter lifecycle tests, plus the complete offline suite, against the current commit. Validate actual websocket-client close behaviour in the supported deployment. No GitHub Actions.


### Stopping-state safety interlock follow-up — December 24, 2026

- [x] Treat the native EventSub `stopping` notification as a session-invalidating transition, clearing connected/live state and advancing the session generation just like reconnecting or stopped.
- [x] Add a runtime regression proving a stopping notification prevents the runtime from continuing to treat the stream session as live.
- [ ] Execute runtime lifecycle and safety-interlock tests. No GitHub Actions.

## V2.0 Phase 0 — implementation and acceptance inventory — December 24, 2026

- [x] Add `docs/V2.0_FEATURE_STATUS.md` to distinguish source implementation, automated-test presence/execution, browser verification, live-provider verification and acceptance for each major workstream.
- [x] Explicitly mark the current test, browser, container, Streamer.bot-free and live-provider evidence gaps; do not infer acceptance from committed source or tests.
- [x] Record an evidence-based order for clean checkout verification, full offline tests, container startup, deterministic offline replay and controlled provider acceptance.
- [ ] Execute the listed verification gates on the current `develop` HEAD and update the inventory with exact evidence.

## V2.0 Phase 1 — deterministic offline normalized-event replay foundation — December 24, 2026

- [x] Add a bounded version-1 JSON fixture parser that validates each event through the provider-neutral `NormalizedEvent` contract; reject unknown fields, duplicate JSON keys, unsupported versions, malformed or excessively nested payloads, invalid UTF-8 and fixtures larger than 1 MiB or 500 events.
- [x] Replay fixture events deterministically through native trigger matching with a fresh deduplication scope per replay; preserve verified delivery-ID deduplication and do not invent IDs when absent.
- [x] Keep replay matching-only: it has no provider adapters, queue, executor, inference client or outbound sink, and returns only event/match metadata.
- [x] Add regression coverage for deterministic output, duplicate delivery suppression, missing delivery IDs, strict fixture validation and the no-execution result contract.
- [ ] Execute the offline replay and trigger-router tests on current `develop`.
- [x] Extend replay through `HeadlessRuntime` normalized-event admission, its bounded event queue/consumer, native action dispatch and final output authorization using an injected fake adapter; verify offline mode blocks action delivery and emergency stop blocks at the final output boundary.

**Scope boundary:** matching-only replay remains available for pure routing checks. The execution path covers `NativeActionService` queueing, execution/history and fake chat delivery. A second path now exercises `HeadlessRuntime` normalized intake, event queue/consumer, native trigger dispatch and the final fake transport; provider transports, inference and real moderation remain unreachable.

## V2.0 Phase 1 — native action queue/execution replay extension — December 24, 2026

- [x] Add an opt-in execution replay path that validates and persists fixture action definitions in temporary storage, then dispatches normalized fixture events through `NativeActionService`.
- [x] Exercise the real bounded native action queue, execution engine, history writer and action-level delivery handling.
- [x] Inject an in-memory chat sink that records outbound messages and returns synthetic acknowledgements; no provider adapter, network transport or inference client is constructed.
- [x] Reject random-number and weighted-random sub-actions in execution replay so a replay's action results remain reproducible; matching-only replay can still inspect those definitions.
- [x] Convert deeply nested JSON decoder/normalizer recursion failures into bounded fixture-validation errors.
- [x] Leave moderation callbacks absent and verify moderation sub-actions fail closed; verify offline-unsafe chat output is filtered before queue admission.
- [x] Cover duplicate delivery suppression and missing delivery IDs through the actual action-service dispatch path.
- [ ] Execute `tests/test_offline_event_replay.py`, `tests/test_action_service.py`, `tests/test_action_queue.py` and the complete offline suite on current `develop`.
- [x] Extend replay through `HeadlessRuntime` normalized-event admission, bounded queue/consumer, native action dispatch and fake output transport; separately test emergency-stop denial at the final output boundary.

**Scope boundary:** this action-service harness reaches the native action queue and execution engine. A separate, later HeadlessRuntime harness now covers normalized chat intake, the runtime event queue/consumer, native trigger dispatch and the final fake chat transport. Neither harness exercises model/inference, real provider transports or real moderation.

## V2.0 Phase 1 — HeadlessRuntime replay and final output interlocks — December 24, 2026

- [x] Correct `HeadlessChatbotRuntime` to import the existing normalized Twitch-to-runtime mapper from the native Twitch provider adapter (rather than the compatibility adapter); the mapper supports chat messages, stream lifecycle, follows, raids, subscriptions and reward redemptions, and rejects unknown event types.
- [x] Extend offline execution replay through the actual `HeadlessChatbotRuntime` normalized-event intake, bounded queue, consumer thread, native action trigger dispatch and runtime chat-output gate.
- [x] Inject only an in-memory connected adapter at the final transport boundary; the harness does not construct provider sockets/SDKs, inference clients or moderation callbacks.
- [x] Verify an enabled chat-message action completes and is captured by the fake adapter; verify runtime Offline mode prevents action delivery.
- [x] Add a runtime regression proving emergency stop blocks output even when the caller-supplied safety callback returns true.
- [ ] Execute the expanded offline replay, runtime, action-service, queue and complete offline test suites on the current `develop` SHA.

**Scope boundary:** runtime replay covers the Twitch chat-message route end-to-end through fake output, plus the mapper's supported event families. It does not establish live Twitch contract acceptance, real provider transport, inference behaviour or real moderation.



## V2.0 Phase 1 — native moderation final-boundary regression coverage — December 24, 2026

- [x] Add direct runtime-boundary tests for timeout, permanent ban and unban using an injected fake adapter.
- [x] Prove the persistent global emergency stop blocks all three moderation operations even when the supplied runtime safety callback returns true; assert no adapter method is invoked.
- [x] Prove a failed runtime authorization callback blocks all three moderation operations; assert no adapter method is invoked.
- [x] Prove authorized operations invoke only their corresponding fake transport methods and return the expected delivery result.
- [ ] Execute the focused moderation-boundary tests and the complete HeadlessRuntime/action-service suites on current `develop`.
- [ ] Verify equivalent final-boundary tests for any future provider side-effect family before exposing it as executable.

**Scope boundary:** these tests exercise the final native moderation boundary with a fake adapter. They do not prove live Twitch moderation scopes, provider acceptance, browser behaviour or full-suite success.


## V2.0 Phase 1 — queued-action authorization revocation regression — December 24, 2026

- [x] Add deterministic queue-paused tests that admit native chat and moderation actions while authorization is true, revoke authorization before worker execution, then resume the queue.
- [x] Verify the worker-side authorization recheck fails the queued invocation before either fake chat or moderation transport is called.
- [ ] Execute the focused queued-authorization tests and the complete action-service/runtime suites on current `develop`.
- [ ] Add equivalent coverage for future side-effect executors and verify authorization is re-evaluated at each final provider boundary.

**Scope boundary:** this covers revocation before a queued job begins. It does not cancel a provider request already in flight; the shared outbound-effect lock serializes emergency-stop state changes with final transport calls, but cannot retract an external request after it has started.


## V2.0 Phase 1 — shared outbound-effect serialization and emergency-stop concurrency — December 24, 2026

- [x] Add a deterministic fake-adapter test proving native chat and moderation provider calls share the same outbound-effect lock and do not overlap.
- [x] Add a deterministic blocked-chat test proving emergency-stop persistence waits for an already-started transport call to release the lock.
- [x] Verify that the in-flight call may complete, but a subsequent moderation attempt is denied after emergency stop becomes active.
- [ ] Execute the focused concurrency tests, existing chat/moderation boundary tests and full HeadlessRuntime suite on current `develop`.
- [ ] Extend this lock discipline and regression coverage to any newly introduced provider side-effect boundary.

**Scope boundary:** the lock serializes the start/finish window of local provider calls against emergency-stop updates. It cannot cancel or retract a remote request already accepted or in progress; the stop becomes durable after the current locked operation exits, and blocks later operations.


## V2.0 Phase 1 — outbound-effect interlock symmetry — December 24, 2026

- [x] Extend concurrency coverage so both permanent ban and unban hold the shared outbound-effect lock against concurrent chat output.
- [x] Add the reverse emergency-stop scenario: activation waits for an in-flight moderation call, then a later chat output is denied.
- [x] Preserve the documented limitation that the operation already inside the provider call may complete; emergency stop is not remote cancellation.
- [ ] Execute the expanded focused concurrency tests and complete HeadlessRuntime suite on current `develop`.
- [ ] Retain this cross-operation regression matrix whenever new outbound provider operations are introduced.


## V2.0 Native Actions — manual-trigger definition snapshot consistency — December 24, 2026

- [x] Close a time-of-check/time-of-use gap in guarded manual trigger invocation: validate the trigger and parent action from one definition-store snapshot, then queue that exact action snapshot rather than reloading the action by ID.
- [x] Add a service regression proving snapshot submission does not perform a second definition-store read after the guarded caller has selected the validated revision.
- [x] Update the manual-trigger API source-contract regression to require the snapshot-preserving runtime entry point.
- [ ] Execute the focused service and webapp tests and browser-check manual trigger invocation while another editor session changes or disables the saved action.
- [ ] Preserve the rule that synthetic trigger-match tests never queue or execute actions.


## V2.0 Native Actions — nested-action authorization recheck — December 24, 2026

- [x] Recheck the inherited runtime safety callback immediately before entering a referenced nested action.
- [x] Add a deterministic service regression that revokes authorization after the parent worker starts and proves the nested child never enters the execution engine.
- [ ] Execute the focused nested-action authorization test and the complete action-service/runtime suites on current `develop`.
- [ ] Continue auditing nested-action definition revision semantics and browser acceptance.

**Scope boundary:** this closes the nested-entry authorization gap. Existing final chat/moderation transport checks remain necessary because authorization can still change while a nested action is running.


## V2.0 Native Actions — nested-definition snapshot consistency — December 24, 2026

- [x] Add a deterministic regression proving a nested action executes the exact detached definition snapshot it validated, even if a concurrent edit commits immediately after that snapshot is read.
- [ ] Execute the nested authorization and snapshot-consistency tests plus focused action-service/runtime suites on current `develop`.
- [ ] Decide and document the product-level binding policy for nested references (latest committed definition at nested-entry time versus invocation-wide graph snapshot) before claiming full composition parity.

**Scope boundary:** nested references currently resolve the latest stored child definition when the parent reaches the nested step. Once resolved, that detached snapshot is used for the entire child invocation; edits committed afterward do not rewrite the in-flight child.


## V2.0 Native Actions — nested snapshot regression harness correction — December 24, 2026

- [x] Make the nested-definition snapshot regression self-contained rather than relying on a polling helper defined on a different test class.
- [ ] Execute the nested snapshot and authorization regressions and the focused service/runtime suites on current `develop`.

**Evidence boundary:** this repairs a test-harness dependency found during source review; it is not a test-pass claim.


## V2.0 Native Actions — nested-reference revision policy — December 24, 2026

- [x] Adopt latest-at-entry binding for each `action.run` reference: when a parent reaches a nested step, resolve the latest committed enabled child definition, capture its detached snapshot and execute that exact snapshot.
- [x] Explicitly reject invocation-wide graph pinning for the current contract. Different nested edges in one root invocation may therefore observe different committed revisions if edits occur between their respective entry points.
- [x] Add a deterministic three-level regression: edit the grandchild immediately after the child snapshot is captured, then prove the grandchild reference resolves and executes the newer revision when that nested step is reached.
- [ ] Execute nested snapshot, authorization, cycle, depth, shared-step-budget and cancellation regressions plus focused action-service/runtime suites on current `develop`.
- [ ] Browser-accept the documented edit-during-execution behavior before claiming full composition parity.

**Contract:** nested references are late-bound per edge, not frozen as one invocation-wide action graph. Once a given child snapshot is captured, edits after that capture do not mutate that child invocation. Subsequent nested references resolve independently when reached.


### Nested execution wall-clock budget regression — 2026-12-24

- Added a regression proving a nested action inherits the root invocation's monotonic deadline rather than receiving a fresh time allowance at child entry.
- The scenario uses a 50 ms root budget and an 80 ms child delay; the nested call must time out against the original deadline.
- The engine checks the deadline after an executor returns. This is cooperative/boundary enforcement: a synchronous executor that does not observe cancellation/deadline can overrun before the engine regains control. Do not describe the deadline as preemptive.
- Regression is committed but not executed; acceptance remains open until the focused suite runs from a current checkout.


## V2.0 Native Actions — cooperative delay deadline enforcement — December 24, 2026

- [x] Make the built-in delay executor cap its wait at the shared root `ExecutionBudget.deadline`, rather than waiting for its independently configured duration after the invocation deadline has expired.
- [x] Preserve cancellation responsiveness and distinguish the root deadline from a normally completed delay.
- [x] Strengthen the nested deadline regression: an 80 ms child delay under a 50 ms root budget must return `timed_out` promptly (under a bounded 75 ms test threshold), rather than merely eventually failing after the child delay.
- [ ] Execute the focused delay/nested-action tests and complete action-service suite on current `develop`.

**Scope boundary:** this makes the built-in delay executor cooperative with the root deadline. It does not preempt arbitrary synchronous executors or provider calls; those require their own bounded timeouts and final-boundary safety checks.


## V2.0 Native Actions — root-deadline final side-effect guard — December 24, 2026

- [x] Wrap the runtime authorization callback passed to native chat and moderation transports with a final check for cancellation and the shared root execution deadline.
- [x] Recheck the combined guard after template interpolation and immediately before invoking the injected transport callback, so local preparation that crosses the deadline cannot initiate a new side effect.
- [x] Add a deterministic regression invoking the registered chat and timeout executors with an already-expired root budget; neither fake transport may be called.
- [ ] Execute the focused regression and complete action-service/runtime suites on current `develop`.
- [ ] Continue auditing provider callbacks and other synchronous work for bounded transport timeouts and final-boundary checks.

**Scope boundary:** this prevents a not-yet-started native chat/moderation effect when the root budget has expired at the final callback check. It cannot preempt a transport already in progress, and transport implementations must retain finite network timeouts. The check is cooperative; a deadline may naturally expire immediately after the final check.


### Final side-effect deadline regression matrix expansion — 2026-12-24

- [x] Expand the expired-root-budget regression from chat and timeout to all four registered provider-effect families: chat send, timeout, ban and unban.
- [x] Assert all four executors reject the operation without entering any injected fake transport.
- [ ] Execute this matrix and the complete focused action-service/runtime suites on current `develop`.

**Verification boundary:** this regression covers an already-expired budget at executor entry. Existing final callback checks still cover the interval after local interpolation and after waiting to enter the runtime's serialized outbound-effect boundary. It does not claim preemption of an in-flight provider request.


## V2.0 Native Twitch moderation — bounded acknowledgement parsing — December 24, 2026

- [x] Confirm timeout, ban and unban HTTP requests use finite connect/read timeouts; user-token refresh/validation calls also use finite request timeouts.
- [x] Bound successful timeout and permanent-ban acknowledgement parsing to 16 KiB before JSON decoding.
- [x] Treat oversized success acknowledgements as an unknown outcome rather than parsing or claiming success.
- [x] Add regressions proving oversized timeout and ban acknowledgement bodies are not passed to JSON parsing.
- [ ] Execute the moderation transport tests and broader Twitch OAuth/provider suites on current `develop`.

**Transport boundary:** Requests calls use a finite `(5, 15)` connect/read timeout. The acknowledgement size check bounds parsing, but Requests' default non-streaming response handling may already have buffered the response before this check; this is not a hard cap on bytes received. In-flight moderation requests remain non-preemptible and ambiguous timeouts must not be automatically retried.


### Native Twitch moderation streaming response bound — 2026-12-24

- [x] Timeout and permanent-ban requests now opt into Requests streaming; successful acknowledgement parsing consumes chunks only up to the 16 KiB limit plus one detection byte, then rejects oversized bodies as unknown.
- [x] Acknowledgements are decoded from the bounded byte buffer and validated against broadcaster, moderator and target identities; the unban 204 contract remains body-free.
- [x] All returned moderation responses are closed in a `finally` boundary, including non-success statuses and malformed/interrupted acknowledgement streams.
- [x] Regression coverage added for split oversized chunks, interrupted streams, valid streamed ban acknowledgements, streaming request flags and response closure.
- [ ] Execute the focused moderation tests and full regression suite; source/test commits alone are not test execution.
- [ ] Validate against a controlled Twitch account and record real transport behavior. Requests streaming bounds application-consumed bytes; it does not prove a strict socket-level byte cap or interrupt an already-running read beyond the configured finite timeout.


### Native Twitch application-token response bounds — 2026-12-24

- [x] Add a shared bounded JSON stream reader for native Twitch HTTP responses; it retains at most the configured limit plus one overflow byte before JSON decoding.
- [x] Apply streaming and a 32 KiB response bound to the Twitch application client-credentials token exchange.
- [x] Close token responses on both accepted and rejected status paths, including oversized, malformed and interrupted bodies.
- [x] Add focused regressions for oversized and interrupted token streams, sanitized failures, response closure and streaming request configuration.
- [x] Apply bounded streaming JSON parsing to native user OAuth code exchange, token validation and refresh; stream revocation requests without parsing a body and close every response.
- [ ] Apply the same bounded-stream policy to native Twitch Helix user and stream lookups.
- [ ] Execute focused token/Helix/OAuth tests and the full suite; live provider acceptance remains separate.


### Native Twitch user OAuth response bounds — 2026-12-24

- [x] Authorization-code exchange, user-token validation and refresh now use Requests streaming and the shared bounded JSON reader with a 32 KiB parsing limit.
- [x] Revocation uses streaming without consuming an unnecessary response body; all OAuth responses close in a finally boundary on success, rejected status and parsing/transport failure.
- [x] Preserve existing sanitized OAuth errors, scope/client/account validation, refresh-token rotation and clear-only-after-success revocation behavior.
- [x] Add regressions for oversized exchange bodies, interrupted validation streams, response closure, non-success closure and streaming request configuration.
- [ ] Apply bounded streaming JSON parsing to Helix user and stream lookups.
- [ ] Execute focused OAuth/app-token/Helix tests and the full suite. Source and committed tests are not evidence of execution; browser and live-provider acceptance remain open.

Transport boundary: the parser retains no more than 32 KiB plus one overflow byte before JSON decoding. Requests streaming bounds application-consumed bytes; finite (5, 15) timeouts remain separate and this is not a strict socket-level receive cap.


### Native Twitch Helix response bounds — 2026-12-24

- [x] Helix Get Users and Get Streams now request streamed responses and decode through the shared bounded JSON reader with the existing 1 MiB parsing limit.
- [x] Close responses for successful results, authorization/rate-limit/server/client errors, malformed or oversized JSON, and interrupted streams.
- [x] Preserve existing status mapping, application-token invalidation on 401, record-count checks and identity/field validation.
- [x] Add regressions for streamed oversized bodies, interrupted streams, non-success response closure, stream request configuration and successful response cleanup.
- [ ] Execute focused Helix/OAuth/app-token tests and the complete suite; browser and controlled live-provider acceptance remain open.

Transport boundary: the parser retains no more than 1 MiB plus one overflow byte before JSON decoding. Requests streaming bounds application-consumed bytes, not a strict socket-level receive cap; finite connect/read timeouts remain configured separately.


### Native Twitch chat acknowledgement bounds — 2026-12-24

- [x] Native Helix chat sends now request streamed responses and parse successful delivery acknowledgements through the shared bounded JSON reader with a 64 KiB limit.
- [x] Close every returned response, including success, rejected HTTP status, malformed/oversized acknowledgement and interrupted body.
- [x] Preserve delivery semantics: a valid positive acknowledgement is sent, explicit provider rejection remains rejected, and malformed/oversized/interrupted acknowledgement is unknown to prevent unsafe automatic retry.
- [x] Add regressions for oversized and interrupted acknowledgement streams, sanitized unknown outcomes, response closure, stream=True and non-success closure without body parsing.
- [ ] Execute focused chat/OAuth/Helix/app-token tests and the complete suite; live Twitch delivery acceptance remains open.

Transport boundary: the parser retains no more than 64 KiB plus one overflow byte before JSON decoding. A request timeout or acknowledgement interruption can occur after Twitch accepted the message; outcome remains unknown and must not be automatically retried. Requests streaming bounds application-consumed bytes, not a strict socket-level receive cap.


## Native Twitch provider — broadcaster grant refresh on restart — December 24, 2026

- [x] Re-evaluate the optional broadcaster OAuth grant on every native provider start rather than retaining the previously composed subscription client.
- [x] Replace the reused EventSub worker's broadcaster subscription client before restart, including clearing it when the broadcaster grant is disconnected, belongs to another account, or lacks required scopes.
- [x] Add regressions proving a revoked grant is removed and a replacement grant is used after disconnect/reconnect.
- [ ] Execute the focused provider-adapter reauthorization tests, EventSub/provider lifecycle suites and full regression suite against current `develop`.
- [ ] Verify broadcaster OAuth revocation and reauthorization with controlled Twitch accounts. No GitHub Actions.

**Safety boundary:** bot chat/follow/raid authorization remains independently validated. This change only refreshes the optional broadcaster-owned subscription path; it does not claim delivery replay or live authorization acceptance.


## Native Twitch EventSub reconnect URL validation — 2026-12-24

A lifecycle/security review found that reconnect URLs were restricted to Twitch's EventSub hostname and secure WebSocket scheme, but could still specify a nonstandard port or a different path on that host. The connection boundary now accepts only the EventSub `/ws` endpoint on the default secure port (or explicit 443), rejects malformed ports, and continues to allow Twitch reconnect query parameters. Added regressions for unexpected ports, paths, malformed ports and the documented reconnect endpoint. Tests are committed but **not executed**; live reconnect acceptance and full regression remain open.


## Native Twitch EventSub partial-subscription isolation — 2026-12-24

A provider lifecycle audit found that optional EventSub subscription families were attempted sequentially without independent failure handling. A missing scope or unsupported optional subscription could abort the sequence, preventing later unrelated event families from being subscribed. Optional stream lifecycle, follow, raid, reward-redemption and channel-subscription attempts are now isolated and expose sanitized per-family enabled/unavailable status. Broadcaster-only event status distinguishes partial availability from full availability; required chat subscription failure still aborts startup. Added regressions for a mixed partial-failure scenario and required-chat failure propagation. Tests are committed but **not executed**; live scope/recovery behavior and full regression remain open.


## Native Twitch subscription capability accuracy — 2026-12-24

A follow-up to optional EventSub failure isolation found that provider capability reporting still advertised stream lifecycle, follow and raid as supported unconditionally, even when the latest subscription attempt had failed or had not yet run. These capability states now derive from the worker's per-family subscription status: enabled maps to supported, a recorded failure maps to unsupported, and no attempt maps to unknown. Broadcaster subscription capability also distinguishes unavailable from not-yet-known. Added regressions for mixed success/failure and pre-subscription unknown states. Tests are committed but **not executed**; live provider and full acceptance remain open.


## Native Twitch broadcaster capability independence — 2026-12-24

A capability audit found that Channel Points redemption and channel-subscription capabilities were both derived from one aggregate broadcaster status. If one optional subscription succeeded and the other failed, the aggregate was unavailable and incorrectly marked both capabilities unsupported. Each capability now derives from its own per-family EventSub result: supported on success, unsupported on a recorded failure, and unknown before an attempt. Added partial-success and pre-attempt regressions. Tests are committed but **not executed**; live provider acceptance remains open.


## Native action delivery deduplication retention — 2026-12-24

A bounded-LRU audit found that duplicate observations were suppressed but did not refresh the existing delivery/action claim's recency. Under sustained unrelated event traffic, a frequently redelivered event could therefore be evicted earlier than a less recently observed claim and later be admitted again. Duplicate observations now refresh claim recency without changing the claim or dispatching the action. Added a bounded-retention regression proving the active duplicate remains claimed while the least-recently-observed unrelated claim is evicted. Tests are committed but **not executed**; this does not provide durable or cross-process exactly-once delivery.


## Native EventSub reconnect capability-state invalidation — 2026-12-24

A reconnect audit found that optional subscription capability observations were cleared only after the required chat subscription succeeded. If required chat subscription failed on a replacement session, capability queries could continue reporting optional families as enabled based on the previous session. The subscription attempt now invalidates previous per-family observations and broadcaster aggregate state before attempting required chat. A regression seeds prior enabled states, simulates required-chat failure, and verifies that no stale optional capability remains. Tests are committed but **not executed**; live reconnect and provider acceptance remain open.


## Native Twitch subscription-family partial recovery — 2026-12-24

- Channel subscription notifications comprise four independent EventSub subscription types. A failure creating one no longer aborts attempts for the remaining types.
- Per-type results retain enabled/unavailable state and only the sanitized exception class. The family is reported enabled only when every type succeeds, partial when at least one succeeds, and unavailable when none succeed.
- Added a regression where one subscription response is malformed while all sibling types are still attempted and successful results are retained.
- This improves fresh-session subscription setup visibility and isolation; it does not reconcile existing provider subscriptions, replay missed events, or guarantee recovery of consumed deliveries. Tests are committed but **not executed**.


## EventSub transient subscription failure propagation — 2026-12-24

A follow-up review of partial subscription isolation found that authentication and transient service failures were being converted into ordinary per-family unavailability. This could leave the WebSocket worker reporting connected while required optional subscription setup had failed for a recoverable/session-level reason. Authentication and transient errors now propagate through both the individual channel-subscription loop and the optional-family wrapper: authentication follows the existing authorization-error stop path, while transient failures reach the worker reconnect/backoff path. Permanent per-type EventSub rejections remain isolated so sibling subscriptions are still attempted. Added regressions for both propagation boundaries. Tests are committed but **not executed**.


## EventSub authorization revocation state retention — 2026-12-24

A lifecycle audit found that the worker's unconditional final transition to stopped overwrote the more useful authorization_revoked/authorization_error terminal state. Revocation of an optional event type also left its family capability reported as enabled. The worker now preserves terminal authorization states after exit, and a revocation marks the affected optional family unavailable while leaving unrelated families unchanged. Added regressions for family degradation and terminal-state retention through worker exit. Tests are committed but **not executed**.


## EventSub broadcaster aggregate partial-state accuracy — 2026-12-24

A follow-up to revocation handling found the aggregate broadcaster subscription diagnostic still reported unavailable when one of its two independent families remained enabled. The aggregate now reports partial on mixed success, both after fresh-session setup and after revocation of one family; it reports enabled only when both are enabled and unavailable when neither is enabled. Added regression coverage for setup and revocation transitions. Tests are committed but **not executed**.


## EventSub terminal authorization state survives explicit stop — 2026-12-24

A lifecycle review found that the worker's finalizer preserved `authorization_revoked` and `authorization_error`, but a later call to the public `stop()` method unconditionally replaced either terminal state with `stopped` when the worker had already exited. The stop path now preserves those authorization states while retaining normal `stopping`/ `stopped` behavior for ordinary shutdown. Added regressions for both authorization terminal states. Tests are committed but not executed. This is diagnostic-state correctness; provider-side subscription reconciliation and live recovery remain open.


## Read-only Twitch EventSub inventory — 2026-12-24

- Added `TwitchEventSubSubscriptionClient.list_subscriptions()` for authenticated Helix EventSub inventory retrieval, including optional status filtering and bounded pagination (maximum 20 pages of up to 100 records).
- Validates subscription identifiers, type/version/status, condition and transport metadata; rejects malformed records, repeated cursors and pagination beyond the configured bound. Returns only selected non-secret metadata.
- Authentication and transient HTTP failures retain their distinct worker-facing error semantics. This is a read-only inventory primitive; no subscription deletion, duplicate creation avoidance, or automatic reconciliation is claimed yet.
- Added pagination, metadata and invalid-bound/cursor regressions. Tests are committed but not executed; live Twitch and full-suite acceptance remain open.


#### EventSub lifecycle reconciliation integration — 2026-12-24

The production WebSocket worker reconciles required chat after a fresh session welcome, using the exact session ID and distinct broadcaster/bot identities. It requires one confirmed enabled match or successful create and fails closed if chat remains missing. Optional stream-lifecycle, follow and raid families now reconcile independently through the bot-authorized subscription client. Reward redemption and each of the four channel-subscription event types reconcile independently through the broadcaster-authorized client. Each optional type is checked separately, so a permanent failure for one type is recorded as unavailable without suppressing siblings; authentication and transient failures still propagate to the existing authorization/reconnect handling. Existing enabled matches are reused, missing entries are created, and no old-session or stale subscriptions are deleted. Fake-client compatibility remains for protocol-focused tests. Regression coverage verifies current-session targeting, existing-match reuse, create confirmation, broadcaster-client selection and per-type failure isolation. Tests are committed but not executed; reconnect, OAuth role/scope and live Twitch acceptance remain open.


#### Optional EventSub family reconciliation — 2026-12-24

Optional Twitch EventSub setup now uses bounded inventory reconciliation independently for each event type. Bot-authorized stream lifecycle, follow and raid subscriptions use the bot subscription client; reward redemption and channel-subscription notifications use the separate broadcaster-authorized client. Each event type is reconciled as its own operation to preserve per-type failure isolation, partial capability reporting and current-session targeting. Exact enabled matches are reused, missing subscriptions are created, and stale/previous-session subscriptions are never deleted. Authentication and transient errors retain the worker's existing terminal/reconnect behavior. Focused tests cover session IDs, match reuse, create confirmation, broadcaster role separation and permanent per-type failure isolation. Tests are committed but **not executed**; live Twitch and full-suite acceptance remain open.


#### EventSub reconnect reconciliation acceptance coverage — 2026-12-24

Reconnect regression coverage now exercises the real worker reconciliation path. When a Twitch reconnect handoff fails, the worker falls back to a fresh WebSocket session and reconciles required chat plus every optional bot- and broadcaster-authorized event type against the replacement session ID. A successful Twitch handoff retains the carried subscriptions and does not issue duplicate reconciliation/create calls. A related status audit corrected the broadcaster aggregate to remain partial when one family itself is partial and the other is unavailable. Focused tests cover both handoff branches, per-role client calls, session identity and partial aggregate state. Tests are committed but **not executed**; live Twitch reconnect, OAuth scope and full-suite acceptance remain open.


### EventSub inventory response lifecycle — 2026-12-24

- [x] Close every HTTP inventory response after status handling and JSON/schema validation, including successful pagination, provider errors and malformed payloads. This releases pooled HTTP connections deterministically rather than relying on garbage collection.
- [x] Add a pagination regression that records both response objects and asserts each is closed after the inventory read.
- [ ] Execute the focused EventSub suite and full regression locally; live Twitch connection-pool and inventory behavior remain unverified.



### EventSub subscription-creation response lifecycle — 2026-12-24

- [x] Close each HTTP response from a subscription-create request after status handling and acknowledgement validation. This includes success, authorization rejection, conflict, transient provider errors and malformed acknowledgements.
- [x] Extend the focused subscription-client regressions to assert response closure for both a valid acknowledgement and an invalid acknowledgement.
- [ ] Execute the focused EventSub suite and full regression locally; live Twitch connection-pool behavior remains unverified.



### EventSub provider-error response cleanup regression — 2026-12-24

- [x] Extend subscription-creation response lifecycle coverage to provider error statuses: ordinary rejection (400), authorization failure (401), subscription conflict (409), rate limiting (429) and service failure (503).
- [x] Assert the HTTP response is closed for every status while preserving the existing sanitized error hierarchy.
- [ ] Execute the focused EventSub suite and full regression locally; live Twitch behavior remains unverified.


### Reproducible local development test instructions — 2026-12-24

- [x] Add a repository-local development/testing guide covering Python 3.12, isolated environment creation, installation from `requirements-dev.txt`, unittest discovery, pytest execution, coverage reporting and compile checks.
- [x] Update the README's development and roadmap references to point at the V2.0 master roadmap and feature status.
- [ ] Execute the documented commands from a clean checkout and record interpreter/test counts; documentation alone is not test evidence.
- [ ] Complete clean container, browser, migration/restore and controlled live-provider acceptance.


### Bounded Twitch HTTP reader input validation — 2026-12-24

- [x] Reject invalid `chunk_size` values (booleans, non-integers, zero and negative values) before invoking the response iterator.
- [x] Add focused helper tests for exact-limit split JSON, overflow, invalid byte limits, invalid chunk sizes and non-byte chunks.
- [ ] Execute the new helper tests and the wider Twitch transport suite on a clean current-head checkout; full Phase 0 validation remains open.


### Strict Twitch provider JSON parsing — 2026-12-24

- [x] Reject non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`) in the shared bounded response reader.
- [x] Reject duplicate object keys, including nested objects, to avoid ambiguous provider acknowledgement and metadata interpretation.
- [x] Add focused regression cases for each non-standard constant and duplicate-key behavior.
- [ ] Execute helper and dependent Twitch transport tests on a clean current-head checkout; broader Phase 0 validation remains open.


### Twitch provider JSON encoding and parser regression execution — 2026-12-24

- [x] Require strict UTF-8 decoding before JSON parsing; reject UTF-16/UTF-32 auto-detection.
- [x] Corrected a malformed escaped-newline sequence in the prior parser edit that made the module syntactically invalid; the corrected source was re-fetched and compiled.
- [x] Execute the isolated helper regression suite from the exact current `twitch_http.py` and `tests/test_twitch_http.py` contents fetched from `develop`: 8 tests passed.
- [x] Run `py_compile` against those two fetched files successfully.
- [ ] Execute the dependent Twitch transport tests and complete application regression from a clean checkout; Phase 0 exit remains open.


### Twitch chat acknowledgement encoding regression — 2026-12-24

- [x] Add a sender-boundary regression for a UTF-16 encoded provider acknowledgement.
- [x] Assert the transport reports an ambiguous `unknown` delivery outcome and closes the streamed response, rather than claiming success or retrying.
- [ ] Execute the dependent chat-sender test module and broader Twitch transport tests; committed integration coverage is not yet a passing test result.


### Twitch EventSub strict JSON frame parsing — 2026-12-24

- [x] Reject non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`) in inbound WebSocket frames.
- [x] Reject duplicate object keys at every nesting level before protocol metadata or event payload interpretation.
- [x] Add regressions for root metadata duplicates, nested payload duplicates and each non-standard constant.
- [ ] Execute the focused EventSub parser and lifecycle suites from a clean checkout; live-provider and full Phase 0 acceptance remain open.


### Twitch EventSub invalid Unicode frame handling — 2026-12-24

- [x] Convert unpaired Unicode surrogate failures in text WebSocket frames into the parser's sanitized `TwitchEventSubError` instead of leaking `UnicodeEncodeError`.
- [x] Add a regression using a JSON-escaped unpaired surrogate in the frame payload.
- [ ] Execute the focused EventSub parser/lifecycle tests and full regression from a clean checkout; live-provider acceptance remains open.


### Twitch EventSub decoded Unicode validation — 2026-12-24

- [x] Validate every decoded JSON string, including object keys and nested values, for UTF-8 encodability after parsing; escaped unpaired surrogates are rejected at the protocol boundary.
- [x] Extend regression coverage to escaped unpaired surrogates in both a payload value and an object key.
- [ ] Execute focused EventSub parser/lifecycle tests and full regression from a clean checkout; live-provider acceptance remains open.

### Twitch EventSub parser nesting limit — 2026-12-24

A size-bounded EventSub JSON frame could still exceed Python's JSON decoder recursion limit and leak `RecursionError` out of `parse_eventsub_frame`. The parser now converts that decoder failure into the same sanitized `TwitchEventSubError` used for malformed JSON, preventing deeply nested input from escaping the protocol boundary. A regression builds a nested payload below the existing frame-size limit and asserts rejection through the public parser error. Source and test are committed; execution remains pending because this session has no clean local checkout/test runner. Full EventSub, application and live-provider acceptance remain open.


### Twitch EventSub reconnect URL control-character validation — 2026-12-24

A reconnect URL is received from the provider and later passed to the WebSocket client. The host, scheme, port, path, credentials and fragment were already constrained, but raw control characters (including CR/LF and tabs) were not rejected before URL parsing and transport handoff. The connection boundary now rejects non-string/empty URLs and every ASCII control or whitespace character before parsing. Regression cases cover CR/LF header-like input and a tab suffix. Source and tests are committed; execution remains pending. Full EventSub, clean-checkout, container and live-provider acceptance remain open.


### Twitch EventSub reconnect URL length bound — 2026-12-24

The reconnect URL handler already rejected values longer than 4,096 characters, but the lower-level WebSocket connection boundary did not enforce the same bound independently. The connection boundary now applies the 4,096-character maximum itself, alongside type, empty-value and control-character checks, so direct callers cannot bypass the resource bound. Added an oversized URL regression. Source and test are committed; execution remains pending. Clean-checkout, lifecycle, full-suite, container and live-provider acceptance remain open.


### Twitch EventSub shutdown handoff guard — 2026-12-24

A shutdown request could arrive while the worker was blocked in a WebSocket connect call. When that call returned, the worker proceeded into welcome handling (and, in a narrow timing window, subscription setup) despite shutdown already being requested. The worker now checks the stop signal immediately after initial and replacement connections and again after welcome, exiting through socket cleanup before advancing the lifecycle. The blocked-connect lifecycle regression now asserts that neither welcome processing nor subscription setup occurs after stop. The regression is committed but not executed; clean-checkout, full-suite, container and live-provider acceptance remain open.


### Twitch EventSub reconnect socket ownership during shutdown — 2026-12-24

The reconnect replacement socket was held only in a worker-local variable until its welcome arrived. During that handoff window, stop() could close the old socket but could not interrupt the pending replacement welcome, leaving shutdown dependent on its timeout. The worker now publishes the replacement socket as the active socket immediately after connection, allowing stop() to close it. Failed or cancelled handoffs close and clear that published socket; successful handoff promotes it to the active candidate. Added a lifecycle regression that blocks replacement welcome, requests stop and verifies the replacement socket closes before the welcome is released. Test execution and live-provider acceptance remain open.


### EventSub socket publication versus shutdown — 2026-12-24

- A follow-up race audit found that publishing a newly connected socket and shutdown capturing the active socket were unsynchronized. If shutdown captured the old socket immediately before a worker published a late connection, the late socket could escape shutdown's close operation until the worker reached its next state check.
- Added a dedicated socket-ownership lock. Socket publication now fails once shutdown has begun; shutdown sets its stop flag and captures the active socket under the same lock. Identity-checked cleanup also uses the lock, and reconnect promotion retains the already-published replacement rather than republishing it.
- Added a deterministic regression proving a socket cannot be published after shutdown has captured the active socket.
- Source and regression are committed; tests remain unexecuted in this remote-only workflow. Full-suite, clean-container and live-provider acceptance remain open.


### EventSub shutdown state reporting guard — 2026-12-24

- Lifecycle review found a late worker callback could overwrite the visible stopping state with connected or another active state after stop() had set the shutdown event. The worker would eventually report stopped, but diagnostics could briefly advertise an active session during shutdown.
- _set_state now ignores non-terminal active-state updates after shutdown is requested while still allowing stopping, stopped and terminal authorization outcomes to be reported.
- Added regressions for suppressing a late connected update and preserving authorization-revoked diagnostics during shutdown.
- Source and tests are committed; tests remain unexecuted in this remote-only workflow. Full-suite, clean-container and live-provider acceptance remain open.


### EventSub shutdown state publication atomicity — 2026-12-24

- Follow-up review found the previous shutdown guard still had a check-before-lock race: a worker could observe the stop event as clear, pause, and publish an active state after shutdown began.
- State publication now checks the stop event while holding the state lock; stop() sets the event under that same lock, making the decision atomic.
- Status callbacks are serialized with state publication so a delayed older notification cannot be delivered after the shutdown notification.
- Added a concurrency regression that blocks the connected callback while shutdown overlaps it, then verifies notifications remain ordered and the final state is stopped.
- Source, regression and this roadmap update are committed. Execution remains pending; full-suite, clean-container and live-provider acceptance remain open.


### EventSub internal shutdown request synchronization — 2026-12-24

- A follow-up audit found authorization-revocation and authentication-failure paths set the shutdown event directly, outside the state lock used by normal stop(). That left the same state-publication race reachable through provider-initiated shutdown.
- Added one synchronized shutdown-request helper and routed user stop, authorization revocation and authentication failure through it. Startup clears the event under the same state lock.
- Added a lock-coordination regression proving an internal shutdown request cannot publish its event while a state transition owns the state lock.
- Source and regression are committed; execution remains pending. Full-suite, clean-container and live-provider acceptance remain open.


- [x] Make multi-spec optional EventSub reconciliation shutdown-aware: check the stop signal before each desired event type, skip all remaining specifications once shutdown is requested, and report the incomplete family as partial/unavailable rather than falsely enabled. Added a deterministic two-event stream-lifecycle regression; execution remains pending.


- [x] Propagate EventSub shutdown checks into native paginated inventory and multi-create conflict reconciliation. The client now checks before each inventory page, after streamed page consumption, between desired creates and before conflict-triggered refreshes. The currently active HTTP request is still allowed to finish and its response is closed; subsequent provider operations are abandoned. Added pagination and multi-create shutdown regressions; execution remains pending.


- [x] Add an aggregate monotonic deadline to native EventSub reconciliation. The 45-second default budget is bounded to 1–180 seconds when overridden; each inventory/create HTTP timeout is clamped to the remaining budget, and no new provider operation starts after expiry. Token acquisition itself remains synchronous and cannot be forcibly interrupted, but expiry is checked immediately after it returns. Added deterministic deadline regressions; execution remains pending.

- [x] Recalculate the native OAuth timeout budget independently before refresh and token-validation HTTP requests during EventSub reconciliation. EventSub now supplies a callback backed by the same monotonic deadline; providers implementing only the earlier bounded-timeout method or zero-argument method retain their compatibility paths. Added deterministic regressions for shrinking per-request timeouts and deadline callback use. Tests remain pending execution; synchronous requests already in flight remain non-preemptible.

- [x] Bound waiting for the native OAuth refresh lock by the active EventSub deadline. The deadline callback is sampled before lock acquisition; if another refresh owns the lock beyond the remaining budget, acquisition fails with a sanitized retryable OAuth error rather than blocking reconciliation indefinitely. Added a lock-contention regression; execution remains pending.


### Twitch OAuth finite timeout validation — 2026-12-24

- [x] Reject NaN and positive/negative infinity in both static OAuth timeout tuples and dynamic timeout-provider results. These values are not valid bounded deadlines and could otherwise reach lock acquisition or the HTTP client.
- [x] Add regressions for non-finite static and dynamic budgets.
- [ ] Execute the focused OAuth tests and dependent EventSub suites from a clean checkout; full Phase 0 acceptance remains open.


### Twitch OAuth platform timeout bounds — 2026-12-24

- [x] Reject timeout values above `threading.TIMEOUT_MAX` as well as non-finite, non-positive and invalid types. This prevents oversized finite values (including arbitrary-precision integers) from raising platform lock-acquisition overflow errors or escaping the intended sanitized validation boundary.
- [x] Reuse one validator for static timeout tuples and dynamic timeout-provider values; add oversized integer and float regressions.
- [ ] Execute focused OAuth tests and dependent EventSub suites from a clean checkout; Phase 0 acceptance remains open.


## Shared Twitch HTTP JSON nesting boundary — 2026-12-24

The shared bounded HTTP JSON reader now converts decoder `RecursionError` from deeply nested but byte-bounded provider responses into its documented `ValueError` parse-failure boundary. This prevents low-level recursion exceptions escaping OAuth and other consumers that classify malformed response data through `ValueError`; EventSub retains its existing defensive catch. Added a regression using a 2,000-level payload below the byte ceiling. Source and test are committed; execution, full regression, clean-container and live-provider acceptance remain open.


## Native Twitch chat OAuth retry classification — 2026-12-24

The native chat sender previously caught the transient OAuth subtype as its permanent base error, so a temporary token-refresh transport failure was surfaced as a permanent authorization failure. The sender now maps transient OAuth failures to `retryable_failure` and keeps permanent authorization rejection as `permanent_failure`. This is safe because token acquisition happens before the chat-send HTTP request, so no public message can have been ambiguously delivered at this boundary. Added regressions for both transient and permanent token failures and verified neither proceeds to the send endpoint. Tests are committed but not executed; chat transport, full-suite and live-provider acceptance remain open.

 
- [x] Bound native Twitch Helix lookup iterable consumption at the 100-item API limit. User-ID/login generators are now rejected as soon as the 101st value is observed, rather than being fully materialized before the limit check. Added regressions for both user and stream lookup paths, asserting no provider request occurs and generator consumption stops at 101 items. Tests are committed but not executed; compile, full-suite and live-provider acceptance remain open.

 
- [x] Reject scalar strings and byte strings at native Twitch Helix lookup collection boundaries. A single login or user ID string must not be interpreted as an iterable of individual characters/bytes; callers must provide a collection. Added regressions for user lookup by login/ID and stream lookup. Tests are committed but not executed; compile, full-suite and live-provider acceptance remain open.


### Native Twitch Helix collection type boundary — 2026-12-24

A follow-up input audit found that non-iterable scalar values (for example integers) escaped the Helix lookup validation boundary as raw TypeError. Mapping objects were also accepted as collections, causing their keys to be treated as login/user-ID values. The shared collection normalizer now rejects mappings and translates non-iterable inputs into its documented ValueError boundary before token acquisition or HTTP access. Added user and stream lookup regressions for numeric scalars and mappings, asserting no provider request occurs. Source and tests are committed; tests and compilation remain unexecuted, and full Phase 0 acceptance remains open.


### Native Twitch Helix stream response uniqueness — 2026-12-24

The stream lookup response validator bounded the number of records and verified every broadcaster belonged to the requested IDs, but it accepted multiple stream records for the same broadcaster. That ambiguous provider response could create duplicate live-state entries. The client now rejects duplicate broadcaster IDs and blank stream IDs/timestamps while retaining the existing bounded response contract. Added a regression for duplicate broadcaster records and response closure. Tests remain unexecuted; compilation, full regression, clean-container and live-provider acceptance remain open.


### Native Twitch Helix stream timestamp validation — 2026-12-24

The stream response boundary previously accepted any non-empty timestamp string up to 80 characters. A malformed or timezone-less value could therefore enter downstream live-state handling despite the response otherwise passing validation. Stream start times now require an RFC 3339-shaped date/time with an explicit UTC marker or numeric offset, and calendar/time values are parsed before acceptance. Added malformed syntax, impossible date and missing-timezone regressions, including response-close assertions. Tests remain unexecuted; compilation, full regression, clean-container and live-provider acceptance remain open.


### Native Twitch Helix user response consistency — 2026-12-24

The user lookup path previously accepted any structurally valid identity returned by Helix, even when it did not match a requested login or user ID. It also accepted duplicate user IDs and could admit records with omitted optional identity fields before later code assumed a login existed. The response boundary now caps result count to the number of requested identities, requires complete login/display-name values, verifies each record matches one of the requested IDs or case-insensitive logins, and rejects duplicate IDs. Added regressions for unrelated, duplicate and incomplete records, with response-closure assertions. Tests remain unexecuted; compilation, full regression, clean-container and live-provider acceptance remain open.


### Native Twitch Helix duplicate login rejection — 2026-12-24

A final consistency pass found that user lookup rejected duplicate provider user IDs but could still accept two records with distinct IDs and the same case-insensitive login. Twitch logins are unique identities, so accepting both would make downstream login-based correlation ambiguous. The response validator now tracks normalized logins as well as IDs and rejects duplicates. Added a regression containing distinct IDs with case-variant duplicate logins. Tests remain unexecuted; compilation, full regression, clean-container and live-provider acceptance remain open.


### Native Twitch Helix duplicate lookup input rejection — 2026-12-24

The shared Helix collection normalizer now rejects duplicate requested identities before token acquisition or network access. Login duplicates are compared case-insensitively; user IDs are compared exactly. This prevents redundant/conflicting query parameters and keeps caller input cardinality unambiguous. Added regressions for case-variant duplicate logins and duplicate IDs across user and stream lookup. Tests are committed but not executed; compilation, full regression, clean-container and live-provider acceptance remain open.


### Twitch application-token lifetime bound — 2026-12-24

The native application-token response validator now rejects expiry values above one year, in addition to booleans, non-integers and values too short to survive the expiry safety skew. This prevents unreasonable provider-supplied lifetimes and avoids overflow when converting untrusted arbitrary-precision JSON integers into the monotonic expiry timestamp. Regression coverage includes a just-over-bound value and a 1,001-digit integer. Tests are committed but not executed; compilation, full regression, clean-container and live OAuth acceptance remain open.


### Twitch application bearer-token character validation — 2026-12-24

The native application-token boundary now rejects non-ASCII and DEL characters in access tokens, in addition to existing empty/oversize and control/whitespace checks. Bearer credentials are subsequently placed in HTTP authorization headers; restricting accepted values to visible ASCII prevents invalid header characters from crossing that boundary. Regression cases cover DEL and a non-ASCII token. Tests are committed but not executed; compilation, full regression, clean-container and live OAuth acceptance remain open.


### Bearer-token DEL regression fixture correction — 2026-12-24

Reviewing the newly added token-character regression revealed its DEL case had been written as a literal backslash sequence rather than an actual DEL character. Corrected the fixture to use the DEL escape interpreted by Python, so the test now exercises the intended boundary. This is a test-fixture correction only; execution remains pending.


### Twitch application bearer-token grammar validation — 2026-12-24

The native application-token boundary now validates access tokens against the RFC 6750 bearer `b64token` character grammar rather than accepting every visible ASCII character. This rejects separators and misplaced padding that are not valid bearer-token syntax while preserving legal trailing padding. Regression cases cover comma, misplaced padding and valid trailing padding. Tests are committed but not executed; compilation, full regression, clean-container and live OAuth acceptance remain open.


### Native Twitch credential JSON duplicate-key rejection — 2026-12-24

The private native Twitch credential file was decoded with the standard JSON parser, which silently accepts duplicate object keys and keeps the last value. The file reader now rejects duplicate keys before validating the exact credential schema, preventing ambiguous credential documents from being interpreted differently by other tooling. Added a regression containing duplicate client_id fields. Test execution, compilation, full regression, clean-container and live OAuth acceptance remain outstanding.


### Native Twitch credential JSON nesting failure containment — 2026-12-24

A bounded credential file can still contain deeply nested JSON that causes Python's decoder to raise RecursionError before schema validation. The credential reader now translates that parser-depth failure into its sanitized unreadable-storage ValueError, consistent with the boundary's malformed-JSON contract. Added a 2,000-level nesting regression. Test execution, compilation, full regression, clean-container and live OAuth acceptance remain outstanding.


### Native Twitch credential Unicode control-character rejection — 2026-12-24

Credential validation previously rejected C0 controls but accepted DEL and C1 control characters. These are control code points too and should not be retained in application identifiers or secrets. Validation now rejects all Unicode characters in category Cc, with regressions for DEL and the C1 NEXT LINE control. Test execution, compilation, full regression, clean-container and live OAuth acceptance remain outstanding.


### Twitch credential atomic-save path race removal — 2026-12-24

The credential writer already sets mode 0600 on the newly created temporary file descriptor before atomically replacing the destination. A subsequent path-based chmod was redundant and could follow a destination swapped by another local actor between replace and chmod. Removed that path-based operation; the atomically installed inode retains its pre-set permissions. Added a regression proving no path-based chmod occurs while the saved file remains mode 0600. Test execution, compilation, full regression, clean-container and live OAuth acceptance remain outstanding.


### Twitch credential reads reject permissive file modes — 2026-12-24

Credential reads previously changed an existing file's mode through its open descriptor before parsing. If that inode had another hard link, this could unexpectedly change permissions on the linked path too. Reads now fail closed when group or other permission bits are present, without mutating the existing inode. Credential creation continues to set mode 0600 before atomic replacement. Added a regression proving a 0644 file is rejected and its permissions remain unchanged. Test execution, compilation, full regression, clean-container and live OAuth acceptance remain outstanding.


### Native Twitch credential API acceptance regressions — 2026-12-24

Added HTTP integration regressions for the dashboard credential lifecycle: authenticated status reports only configured/source/revision metadata; credential save never echoes secret material; stale editor revisions return 409 without overwriting the current secret; and clear removes dashboard credentials without exposing secret values. These tests are committed but not executed. Browser, full regression, clean-container and live OAuth acceptance remain open.


### Native Twitch credential API malformed-input regressions — 2026-12-24

The credential update endpoint now has explicit HTTP regression coverage for malformed payload shapes: missing revision, unexpected fields, incomplete credential pairs, non-boolean clear flags, and attempts to combine clear with secret fields. Each request must fail with HTTP 400 without creating a credential file or reflecting secret material. Tests are committed but not executed; focused suite execution, full regression, clean-container and live OAuth acceptance remain open.


### Native Twitch credential revision type regressions — 2026-12-24

The credential update endpoint requires a non-empty string revision token before entering its compare-and-save critical section. Expanded the malformed-payload integration matrix to cover null, integer, boolean and empty-string revisions in addition to the previously covered missing revision. Every case must return HTTP 400 without creating credential storage or exposing secret material. Tests are committed but not executed; focused suite execution, full regression, clean-container and live OAuth acceptance remain outstanding.


### Native Twitch credential status snapshot synchronization — 2026-12-24

The authenticated credential-status handler previously read the configured credential pair and its non-secret revision without the lock used by credential updates. A concurrent save or clear could interleave those two reads and return a contradictory dashboard snapshot (for example, configured=false with a dashboard revision, or configured=true with no stored revision). The handler now holds SETTINGS_LOCK across both reads and source derivation, matching the write-side synchronization. Added an HTTP integration regression asserting both reads occur while that lock is owned. Tests are committed but not executed; focused suite execution, full regression, clean-container and live OAuth acceptance remain outstanding.


### Twitch credential status lock regression portability — 2026-12-24

The credential status synchronization regression initially inspected the private CPython RLock ownership method. Replaced that implementation-specific assertion with a public-behavior probe: a separate thread attempts a non-blocking acquisition while each status read is in progress and must fail to acquire the lock. This preserves the concurrency assertion without relying on a private runtime API. Test is committed but not executed; focused suite, full regression, clean-container and live OAuth acceptance remain outstanding.


### Twitch HTTP response chunk-size ceiling — 2026-12-24

The shared bounded JSON reader accepted any positive integer as its requested stream chunk size. Although retained response bytes were capped, an accidentally oversized chunk-size argument could ask the underlying HTTP library to buffer an unnecessarily large chunk. The helper now caps requested chunks at 64 KiB and rejects larger values (including arbitrary-precision integers) before reading the response. Added regressions proving invalid chunk sizes do not invoke the response iterator. Tests are committed but not executed; focused transport suites, full regression, clean-container and live-provider acceptance remain outstanding.


### Twitch HTTP chunk-size regression coverage correction — 2026-12-24

A follow-up review of the previous chunk-size change found its regression fixture had accidentally added the oversized values to the response-byte-limit cases rather than the chunk-size cases. Corrected the chunk-size test to reject 65,537 and an arbitrary-precision integer before response iteration, and added a positive test for the exact 65,536-byte upper bound. This is a test-coverage correction; the implementation is unchanged. Tests are committed but not executed.


### Docker image includes shared Twitch HTTP transport module — 2026-12-24

A clean-image source audit found that `twitch_eventsub.py`, `twitch_app_token.py`, `twitch_helix.py` and `twitch_user_oauth.py` import the shared `twitch_http.py` module, but the Dockerfile uses an explicit Python source allowlist and did not copy that module into `/app`. Native Twitch provider imports could therefore fail in the built image even though the source files existed in the repository. Added `twitch_http.py` to the Dockerfile source copy list. This closes a concrete packaging omission; image build/startup remains unverified because no current local checkout/container runtime was available.


### Docker image runtime import audit — 2026-12-24

A follow-up audit of the actual web application and headless runtime import declarations found two more modules absent from the Dockerfile's explicit application source allowlist: `command_redeem_profiles.py` (imported by both `webapp.py` and `headless_runtime.py`) and `twitch_oauth_browser.py` (imported by `webapp.py`). Added both to the image copy list. The earlier `twitch_http.py` omission remains fixed. This is a static import/packaging correction; no Docker build or runtime test has been executed in this session.


### Docker build-context reference data exclusion — 2026-12-24

A clean-build context audit found `.dockerignore` excluded the entire `data/` directory while `Dockerfile` explicitly runs `COPY data/reference /app/data/reference`. The tracked `data/reference/sub_actions.core.index.json` therefore could not reach the Docker build context, making that COPY fail on a normal Docker build. Narrowed the ignore rule to exclude data children while explicitly retaining `data/reference/` and its contents. This resolves the static ignore/COPY contradiction; Docker build execution remains outstanding.


### README development-status alignment — 2026-12-24

A documentation consistency check found the README still described `develop` as V1.3 work and linked to the removed `ROADMAP_V1.3.md`, despite the consolidated V2.0 roadmap already being the active development plan. Updated the project-status notice and production-deployment warning to identify V2.0 development and link to the V2.0 roadmap and feature/acceptance inventory. The stable `main` release description remains unchanged. Documentation-only correction; no application behavior changed.


### Docker image command runtime dependencies — 2026-12-24

A transitive import audit starting from the actual `headless_runtime.py` and provider adapter imports found two additional command/redeem modules absent from the Dockerfile's explicit Python source allowlist: `command_redeem_observer.py` (imported by `headless_runtime.py`) and `command_redeem_subscriptions.py` (imported by both `headless_runtime.py` and `streamerbot_provider_adapter.py`). Added both to the image copy list. This closes two concrete runtime import omissions found by the expanded dependency walk; Docker build and startup remain unexecuted.


### Docker image command discovery dependencies — 2026-12-24

Continued tracing the newly included command/redeem runtime chain. `command_redeem_observer.py` imports `command_redeem_catalog.py`, which imports `command_redeem_dispatch.py`; neither transitive dependency was in the Dockerfile allowlist. Added both files to the image source copy list. The static dependency walk now covers this discovered observer → catalogue → dispatch chain. Docker build and startup remain unverified.


### Docker runtime direct-import allowlist cross-check — 2026-12-24

Compared the Dockerfile's explicit Python source-copy list against direct local-module imports in `webapp.py`, `headless_runtime.py`, `streamerbot_provider_adapter.py` and `twitch_provider_adapter.py`. The check found no missing local modules among those entry-point imports after the preceding dependency fixes. Also inspected the direct import sets for the action execution/service/queue/router/definition/history modules and the provider protocol plus Twitch chat, EventSub, moderation and user-OAuth modules; their identified first-level local dependencies are present in the image allowlist. This is a scoped static cross-check, not a complete recursive import-graph proof. Clean image build, container startup and tests remain outstanding.


### Docker liveness probe consistency — 2026-12-24

The image-level Docker HEALTHCHECK probed `/`, which serves the dashboard HTML and therefore coupled container liveness to successful web-asset availability. Docker Compose already probes the dedicated `/healthz` endpoint, whose handler returns a minimal liveness response without checking inference readiness or external providers. Aligned the Dockerfile probe with Compose by targeting `/healthz` and consuming the response body. This keeps both container health definitions on the same liveness contract; it does not assert application readiness. Docker build and runtime probe execution remain outstanding.


### Docker healthcheck startup grace alignment — 2026-12-24

After aligning the Dockerfile liveness path with Compose, compared the remaining probe timing. Compose allows a 30-second startup grace and a 5-second probe timeout, while the image-level HEALTHCHECK allowed only 10 seconds and 3 seconds. Aligned the Dockerfile values to Compose (30-second start period, 5-second timeout; 30-second interval and three retries were already consistent) to avoid the image reporting unhealthy earlier than the deployment's Compose health policy during slower cold starts. This is configuration consistency only; no Docker build or container startup was run.


### Docker source-manifest and build-context cross-check — 2026-12-24

A follow-up consistency pass compared every Python filename in the Dockerfile's explicit application COPY manifest against the current `develop` Git tree and confirmed all 79 listed source files exist. The referenced `data/reference/` build input also exists as `data/reference/sub_actions.core.index.json`, and the current `.dockerignore` explicitly re-includes that directory and its contents after excluding other data. This validates manifest path existence and the known reference-data inclusion rule only; it does not prove the full transitive runtime import graph or substitute for a clean Docker build. Runtime/container acceptance remains outstanding.


### Initial Core sub-action parity matrix — 2026-12-24

Created `reference-material/CORE_SUBACTION_PARITY.md` as the first bounded slice of the outstanding archive parity audit. It enumerates all 82 Core sub-action documentation keys and records conservative dispositions against the current native definition allowlist and built-in executor registry. Five entries are identified only as broad native analogues (`action.run`, `delay`, `random.number`, `condition`, `log.write`); none is claimed behaviorally or serialization-compatible. The other 77 remain explicitly unmapped/unsupported for compatibility claims. This is not the complete archive-wide matrix: individual page schemas, active-scope Twitch/OBS sub-actions and trigger catalogues remain to be audited; no tests or runtime acceptance were performed.


### Core sub-action contract gap extraction — 2026-12-24

Inspected the five original Core reference pages corresponding to the broad native analogues and compared their documented parameters, outputs and behavior with the current native validators/executors. Added `reference-material/CORE_SUBACTION_CONTRACT_GAPS.md` and linked it from the parity matrix. Findings: Run Action lacks the source immediate/independent queue mode and verified variable-return mapping; Delay lacks random range behavior; Get Random Number lacks float/percentage outputs; If/Else lacks regex captures, case-insensitive comparison and source interpolation/Auto Type semantics; Log targets a different logging destination and has a different level set. All five are partial conceptual analogues only; no compatibility claim is made. No runtime code changed and no tests were run.


### Core control-plane contract gap audit — 2026-12-24

Reviewed 15 additional Core reference pages covering action/group state, sub-action state/weight, argument assignment, queue controls and command discovery/state. Added `reference-material/CORE_CONTROL_PLANE_CONTRACT_GAPS.md` and linked it from the parity matrix. No exact native behavioral matches were identified. The scheduler's per-queue pause/resume methods are only a low-level partial capability; there is no verified All-queues or pause-and-clear sub-action. Native variable scope is not equivalent to the reference writable argument stack. Action/command/group mutations are control-plane operations and require explicit authorization, audit and concurrency-safe semantics before implementation. This extends documentation coverage but does not close the overall 82-entry Core audit or trigger/Twitch/OBS audit. No runtime code changed and no tests were run.


### Core file, global-variable and custom-code contract audit — 2026-12-24

Reviewed 13 additional Core reference pages covering arbitrary C# code/method execution, file/folder existence and read/write operations, file-tail state and global-variable get/set/clear. Added `reference-material/CORE_FILE_GLOBAL_CODE_CONTRACT_GAPS.md` and linked it from the Core parity matrix. No exact or partial native behavioral matches were identified in the inspected native action/variable boundaries: invocation-local variables and read-only argument frames are not persistent cross-invocation globals; no native file I/O or file-tail service was found; arbitrary C# execution is unsupported and must not be approximated with dynamic Python execution or subprocess shortcuts. Documented security, isolation, resource-bound and persistence requirements before any future implementation. This remains a historical archive review, not a complete Core audit. No runtime code changed and no tests were run.


### Core control-flow, interactive input and annotation audit — 2026-12-24

Reviewed seven additional Core reference pages: Break, Get Input, Loop Break, Loop Continue, Switch, While and Comment. Added `reference-material/CORE_CONTROL_FLOW_INPUT_CONTRACT_GAPS.md` and linked it from the parity matrix. The native engine has sequential/random groups and condition branches but no loop lifecycle or dedicated control-flow signals; Break must not be misrepresented as cancellation. No interactive input broker or non-executable comment annotation schema exists. Documented requirements for bounded loop frames, explicit flow outcomes, operator-facing input, cancellation/timeout behavior and editor-only annotation metadata. The 82-entry Core index is not yet fully audited page-by-page. No runtime code changed and no tests were run.


### Core MIDI and network I/O contract audit — 2026-12-24

Reviewed five additional Core reference pages: MIDI Control Change, Generic MIDI Event, Note On, Fetch URL and UDP Broadcast. Added `reference-material/CORE_MIDI_NETWORK_CONTRACT_GAPS.md` and linked it from the parity matrix. No MIDI device registry/output transport, generic HTTP-fetch action or generic UDP executor was identified in the inspected native action definitions/service registry. Twitch-specific HTTP clients are not generic URL-fetch equivalents. Documented MIDI device/lifecycle requirements and network SSRF, DNS rebinding, redirect, response-bound, authorization and UDP destination/acknowledgement requirements. The Core 82-page inventory is still not fully audited page-by-page. No runtime code changed and no tests were run.


### Core points and rewards contract audit — 2026-12-24

Reviewed all 17 reference pages in the Core points category: points administration, bulk awards, group awards/multipliers, leaderboard retrieval and user award/check/delete/get/multiplier/reset/set/spend/transfer/update operations. Added `reference-material/CORE_POINTS_REWARDS_CONTRACT_GAPS.md` and linked it from the parity matrix. Current action-definition allowlist and inspected native execution/service layers expose no points sub-actions, durable balance ledger, multiplier store or leaderboard service; no exact or partial native matches were identified. Documented atomic ledger, provider-qualified identity, authorization, multiplier policy, bulk-operation, leaderboard consistency, recovery and committed-event requirements. No runtime code changed and no tests were run.


### Core quotes, signals, audio, system, timer, trigger and user-group audit — 2026-12-24

Reviewed 17 additional Core reference pages covering quote CRUD/retrieval, local signal send/wait, audio playback, keyboard/process/toast operations, timer state, custom-event/trigger state operations and user groups. Added `reference-material/CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md` and linked it from the Core parity matrix. No exact native sub-action matches were identified. Native `timer.interval` scheduling is related but is not a timer-state control action; native provider event routing/manual invocation does not provide generic custom-event dispatch or trigger-state mutation. No native quote store, signal broker, audio backend, host keyboard/process/notification adapter or user-group service was identified. The Clear Users From Group reference is marked work-in-progress and its contract remains unknown. Documented persistence, concurrency, authorization, host capability and resource-safety requirements. No runtime code changed and no tests were run.


### Core voice-control sub-action and trigger audit — 2026-12-24

Reviewed two Core voice-control sub-action pages (Set Voice Control Command and Set Voice Control Command State) and both voice-control trigger pages (Command and Dictation) from the supplied historical archive. Added `reference-material/CORE_VOICE_CONTROL_CONTRACT_GAPS.md` and linked it from the Core parity matrix. Current native action/trigger definitions, router and catalogue contain no voice-command registry, speech engine, microphone input service, dictation event source or voice recognition confidence/alternate-hypothesis context. Chat command matching is not a speech-trigger equivalent. Documented optional host capability, consent, privacy, device/locale lifecycle, phrase matching, confidence, state mutation and synthetic test requirements. No runtime code changed and no tests were run.


### Core trigger catalogue contract audit — 2026-12-24

Inventoried all 37 Core trigger reference pages in the supplied historical archive and compared their categories/contracts with the current native trigger catalogue, normalized event router, timer scheduler and runtime event handling. Added `reference-material/CORE_TRIGGER_CONTRACT_GAPS.md`. The current router supports normalized chat/message-command, follow, subscription, raid, reward-redemption and stream lifecycle events; the catalogue additionally exposes bounded `timer.interval` and guarded `manual` invocation. These are not full equivalents for the 37 Core reference triggers. No native filesystem/file-tail, persistent global/group, keyboard/mouse, MIDI, process, quote, voice, clipboard/toast or generic Core WebSocket trigger source was identified. Command cooldown and cron/timed-actions semantics remain distinct gaps. Documented host-agent permissions, scheduler timezone/DST/overlap semantics, WebSocket security/lifecycle, event schemas and deterministic fixture requirements. No runtime code changed and no tests were run.


### Twitch chat sub-action contract audit — 2026-12-24

Reviewed eight Twitch chat reference pages (send, reply, announcement, clear chat, pin, unpin, get pinned and update pin duration) against current `action_definitions.py` and `twitch_moderation.py`. Added `reference-material/TWITCH_CHAT_SUBACTION_CONTRACT_GAPS.md`. Native schema exposes generic `chat.send`/`chat.reply` plus timeout/ban/unban moderation actions, but the inspected schemas do not express bot/broadcaster selection and fallback, explicit reply target, announcement color, clear-chat, or pinned-message lifecycle operations. The moderation transport is a dedicated bounded/authorized implementation; ambiguous outcomes remain unknown. Full runtime wiring of chat send/reply was not established by this audit, so schema presence is not counted as end-to-end support. No runtime code changed and no tests were run.


### Twitch moderation sub-action contract audit — 2026-12-24

Reviewed all 16 Twitch moderation reference pages against native action definitions, the execution engine and moderation transport. Added `reference-material/TWITCH_MODERATION_SUBACTION_CONTRACT_GAPS.md`. The native schema exposes timeout/ban/unban definitions and the dedicated transport implements those three HTTP operations with moderator-scope checks and verified acknowledgements. But `action_execution.py` explicitly states that the engine is not wired to HTTP/provider events/queues/chat output; schema plus transport is not end-to-end support. No native moderator/VIP membership, chat-mode, shoutout, shield-mode, untimeout or warn action was identified. Documented target-resolution, output-variable, least-privilege, result and unknown-outcome requirements. No runtime source changed and no tests were run.


### Twitch channel sub-action contract audit — 2026-12-24

Reviewed the five Twitch channel reference pages (viewer count, clip creation, stream markers, branded-content state, channel game/category and title) against current action definitions, Helix lookup, EventSub and execution-engine boundaries. Added `reference-material/TWITCH_CHANNEL_SUBACTION_CONTRACT_GAPS.md`. No native channel-management action types or corresponding clip/marker/category/title/branded-content transports were identified. Raid event viewer counts are not current channel concurrent viewer counts. The engine is not wired end-to-end to provider HTTP delivery, so no support is inferred from adjacent schemas or provider helpers. Documented identity, authorization, freshness, side-effect/unknown-outcome, canonical game-ID and executor-test requirements. No runtime source changed and no tests were run.


### Twitch advertising sub-action contract audit — 2026-12-24

Reviewed all four Twitch advertising reference pages (ad schedule, pre-roll-free time, run commercial and snooze ad) against current action definitions, execution engine, Helix helper and EventSub implementation. Added `reference-material/TWITCH_ADVERTISING_SUBACTION_CONTRACT_GAPS.md`. No native advertising action types, schedule queries, commercial transport or snooze transport were identified. Documented exact commercial duration choices, distinct advertising authorization, freshness/output semantics and side-effect-aware unknown outcomes. Provider endpoint/scope contracts must be verified before implementation. No runtime source changed and no tests were run.


### Twitch poll and prediction contract audit — 2026-12-24

Reviewed ten Twitch poll/prediction sub-action pages and ten lifecycle trigger pages from the supplied historical archive against current native action definitions, provider contracts, EventSub and execution-engine boundaries. Added `reference-material/TWITCH_POLLS_PREDICTIONS_CONTRACT_GAPS.md`. No native poll/prediction action definitions, event types, normalizers or subscription specifications were identified in the inspected current source. Documented missing prediction-create inputs, poll choice encoding, duration units, lifecycle distinctions, provider scopes, state reconciliation, output models and event deduplication. No runtime source changed and no tests were run.


### Twitch follower sub-action contract audit — 2026-12-24

Reviewed all three historical follower lookup sub-actions against current Helix, EventSub, action-definition and execution-engine source. Added `reference-material/TWITCH_FOLLOWER_SUBACTION_CONTRACT_GAPS.md`. The three lookup operations (follow age for target, follower count, latest follower) have no identified native query actions/transports. Existing `channel.follow` v2 EventSub subscription, notification normalization and trigger configuration provide partial event infrastructure, but do not implement lookup parity or establish end-to-end execution. Documented target resolution, broadcaster identity, authorization, freshness, age calculations, output compatibility, deduplication and failure semantics. No runtime source changed and no tests were run.


### Twitch subscriber sub-action and trigger audit — 2026-12-24

Reviewed both subscriber lookup actions and all eight subscription lifecycle trigger reference pages against current EventSub, Helix, action-definition, provider-contract and execution-engine source. Added `reference-material/TWITCH_SUBSCRIBER_SUBACTION_TRIGGER_CONTRACT_GAPS.md`. Existing subscription event subscriptions and a generic bounded normalizer provide partial ingestion; a generic subscription trigger config exists, but dedicated legacy classification, complete trigger mappings, gift-bomb aggregation, paid-upgrade/pay-it-forward handling, counter rollover and subscriber lookup actions are not established. Documented authorization, query semantics, event classification, deduplication and end-to-end integration requirements. No runtime source changed and no tests were run.


### Twitch charity and Guest Star sub-action contract audit — 2026-12-24

Reviewed one historical Twitch charity operation and twelve Guest Star operations against current native action definitions, executor registration, provider capabilities, EventSub and Helix source. Added `reference-material/TWITCH_CHARITY_GUEST_STAR_SUBACTION_CONTRACT_GAPS.md`. No native charity campaign lookup or Guest Star session/invite/slot/settings actions or transports were identified; three Guest Star read contracts are themselves WIP. Documented integer-cent handling, verified-provider-contract requirements, identity/scopes, bounded slot/settings validation and unknown mutation outcomes. Documentation/source inspection only; no runtime source changed and no tests were run.


### Twitch raid, sub-counter, channel-tag and user-group contract audit — 2026-12-24

Reviewed eleven historical Twitch operations across outgoing raid control, subscriber counters, channel tags and user groups against current native action definitions, executor registration, EventSub, provider adapter and Helix source. Added `reference-material/TWITCH_RAID_SUB_COUNTER_TAGS_USER_GROUPS_CONTRACT_GAPS.md`. Incoming raid EventSub is a partial implemented foundation, but outgoing start/cancel controls are absent. No native sub-counter, channel-tag or viewer-membership group service/actions were identified. Clarified that historical user groups are Streamer.bot-managed membership lists, not Twitch platform groups, and are distinct from native action groups. Documented counter ownership, durable membership, verified API contracts and mutation reconciliation requirements. Documentation/source inspection only; no runtime source changed and no tests were run.


### Twitch native parity implementation prioritization — 2026-12-24

Added `reference-material/TWITCH_NATIVE_PARITY_IMPLEMENTATION_PRIORITY.md`, consolidating the recent Twitch contract audits into ranked packages. The sequence puts Phase 0 compile/regression/container verification first; then verifies the existing native event-to-action vertical slice; then prioritizes provider-neutral user membership groups and application-owned counter/reward semantics before provider-dependent reads and side effects. It explicitly gates provider work on current official endpoint/scope contracts and rejects inferred presence, fabricated counts and blind mutation retries.

A cross-layer source reinspection also corrected two earlier audit conclusions: `NativeActionService` registers chat send/reply and timeout/ban/unban executors; `HeadlessChatbotRuntime` injects the callbacks and dispatches normalized native events; the active Twitch adapter supplies chat and dedicated moderation transports. The generic execution engine remains transport-agnostic, but the service/runtime integration exists. See the corrected chat and moderation audit files. This is source inspection only; no tests, browser checks, container build or live-provider acceptance were run. Phase 0 remains open.


## V2.0 Phase 1 — expanded native Twitch event-family runtime replay — December 24, 2026

Extended `execute_runtime_event_fixture` so its accepted event boundary is the production `normalized_twitch_event_to_runtime` mapper rather than a chat-only hard-coded restriction. The deterministic HeadlessRuntime harness now admits supported chat, follow, raid, subscription, reward-redemption and stream lifecycle events; unsupported types still fail closed at the mapper boundary.

Added regression coverage for the six online/event families, stream-offline handling, unsupported-event rejection and the existing runtime safety-setting boundary. Fixtures use empty action bodies to verify event normalization, runtime queue/consumer handling, trigger routing and action admission without invoking provider side effects. The fake adapter remains isolated; no real provider transport, inference or moderation callback is used.

This is committed test coverage, not an executed test result. No compile, focused test, full regression, browser, container or live-provider acceptance was performed in this session. Phase 0 remains open and must still be run locally against this exact `develop` HEAD; this Phase 1 replay expansion does not waive that gate.

### Native subscription EventSub replay expansion — 2026-12-24

- Extended deterministic HeadlessRuntime fixtures to cover all four subscription event types accepted by the native mapper: `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end`.
- Strengthened assertions to verify the correct action is dispatched for each event and that all four variants reach the shared `channel.subscription` trigger path.
- Regression coverage is committed but not executed. This is mapper/replay coverage only; gift-bomb aggregation, upgrade/pay-it-forward classification, full subscription semantics and live acceptance remain open.

### Subscription trigger classification and test discovery repair — 2026-12-24

- Source review found that the HeadlessRuntime mapper preserves the original EventSub subscription subtype in `event.data.event_type` while normalizing the shared action event to `channel.subscription`. The trigger router previously inferred gift status only from the normalized event type, so a gift notification without an explicit `is_gift` field could incorrectly fail an `is_gift=true` trigger.
- The router now uses the preserved provider event subtype as the fallback classification, while an explicit boolean `is_gift` remains authoritative.
- The same review found three trigger-router test methods placed inside the `__main__` guard, so unittest discovery on import skipped them. They are restored to the test class, and the guard is moved after all test classes so direct execution also discovers the complete module.
- Added regression assertions for gift subtype metadata, non-gift resubscription, and explicit `is_gift` override. Tests are committed but not executed; Phase 0 compile/test acceptance remains open.

## Trigger range validation hardening — 2026-12-24

A further source review found that malformed persisted raid viewer bounds or reward-cost bounds could reach Python numeric comparisons and raise TypeError instead of failing closed. Trigger matching now validates configured bounds as non-negative integers (excluding booleans), rejects inverted minimum/maximum ranges, and rejects negative/non-integer event values when a range is active. Regression cases cover malformed, boolean, negative and inverted bounds and confirm a malformed definition does not consume the delivery claim. Tests are committed but not executed; Phase 0 compile and regression gates remain open.

## Trigger regression test syntax correction — 2026-12-24

Reviewing the newly added numeric-filter regression uncovered a missing closing parenthesis in its final valid-range assertion. Corrected the assertion so the test module can be parsed. This demonstrates why committed tests still require execution: the previous source-only verification did not catch a syntax defect. The corrected test file is committed, but no local interpreter/test environment was available to execute it. Phase 0 compile and regression gates remain open.

## Chat-command trigger configuration hardening — 2026-12-24

A source review found that malformed `case_sensitive` values (for example the string `"false"`) were silently treated as case-insensitive mode, and empty, padded or multi-token command definitions could be accepted as trigger configuration despite never representing a valid first-token command. The router now requires `case_sensitive`, when present, to be a boolean and requires command definitions to be one non-empty, whitespace-free token with no surrounding whitespace. Added regressions for invalid types and command shapes, including confirmation that malformed filters do not consume delivery claims. Source and tests are committed; tests remain unexecuted. Phase 0 compile and regression gates remain open.

## Malformed trigger-type fail-closed handling — 2026-12-24

A further router review found that a persisted trigger whose `type` was a list or mapping could raise `TypeError` during membership testing against the supported trigger-type set. Trigger matching now requires a string trigger type before set membership. Regression coverage supplies list and mapping values, confirms routing fails closed without consuming the delivery claim, and confirms a valid definition can subsequently route the same delivery. Tests remain unexecuted; Phase 0 compile and regression gates remain open.

### Native trigger filter allowlist correction — 2026-12-24

A source review found that reward-redemption-only filter keys were inadvertently allowed on stream lifecycle triggers because the generic fallback allowlist included them. Since reward-specific comparisons only run for redemption events, a stream trigger carrying a reward filter could otherwise match while silently ignoring that filter. The router now permits reward fields only on channel.reward_redemption; other trigger types accept only their applicable common identity filters. Added regression coverage for reward ID, minimum cost and user-input filters on both stream-online and stream-offline triggers, including confirmation that invalid definitions do not consume delivery claims. Tests remain unexecuted; Phase 0 compile and regression gates remain open.

### Strict normalized-event schema version validation — 2026-12-24

A contract-boundary review found Python numeric equality allowed floating-point `1.0` to pass as schema version 1. The normalized event contract and offline replay fixture parser now require an actual integer version (booleans, floats and strings are rejected). Regression coverage was added for both boundaries. This is input-contract hardening only; exact-HEAD compilation and tests remain unexecuted, and Phase 0 verification stays open.


### Native trigger string-filter validation — 2026-12-24

A router boundary review found that explicitly present null, empty or non-string string filters could be treated as omitted (notably null identity filters), silently broadening a saved trigger. The router now rejects malformed present values for common identity filters, message contains, subscription tier, raid source ID and reward string filters. Added regression cases assert fail-closed routing and that malformed definitions do not consume delivery claims. Source and tests are committed; tests remain unexecuted. Phase 0 compile and regression gates remain open.


### Authoritative subscription subtype matching — 2026-12-24

A trigger-router review found that a payload-level `data.event_type` string could override a more specific normalized event envelope when determining subscription gift status. The router now treats the normalized envelope subtype as authoritative; only the legacy generic `channel.subscription` envelope may use a recognized payload subtype. Malformed generic-envelope subtype metadata, contradictory payload subtype strings and inconsistent explicit `is_gift` flags fail closed. Regression cases cover list/mapping/non-string subtype values and conflicting subtype/gift metadata. Source and tests are committed; tests remain unexecuted. Phase 0 compile and regression gates remain open.


### Normalized-event nesting-depth containment — 2026-12-24

A provider-contract boundary review found that excessively nested JSON-compatible event data could raise an uncaught `RecursionError` during canonical serialization. The normalized-event constructor now translates that condition into the same bounded `ValueError` contract used for other invalid payloads. Added a regression using a 1,500-level nested mapping. This is input-boundary hardening; the focused test, compilation and full regression remain unexecuted.

### Runtime replay scope reconciliation — 2026-12-24

The Phase 1 replay milestone above predates the expanded runtime-mode fixtures. The current `execute_runtime_event_fixture` path accepts the native Twitch event families supported by the mapper: chat message, follow, incoming raid, subscription notifications (all four mapped subscription subtypes), Channel Points reward redemption, and stream online/offline lifecycle. Regression fixtures exercise normalized intake, the runtime queue/consumer, native trigger dispatch and execution using fake/no provider transports. Unsupported normalized event types are rejected. This is deterministic offline source/test coverage only: the tests remain unexecuted, and it does not establish live Twitch contract or provider acceptance. The older chat-only wording is superseded by this clarification; no broader event-family support is implied.

### Subscription gift-filter type validation — 2026-12-24

A router review found `channel.subscription` trigger configuration did not explicitly require `is_gift` to be a boolean. Non-boolean values happened to fail comparison, but were not rejected at the configuration boundary. The router now validates the filter type before matching; regression coverage includes strings, integers, null, lists and mappings, and verifies malformed definitions do not consume the delivery claim. Source and tests are committed; tests remain unexecuted and Phase 0 acceptance is still open.


- [x] Reject unknown string subtype metadata on generic `channel.subscription` envelopes. When `data.event_type` is present it must be one of the four mapper-supported subscription subtypes; malformed and unrecognized values fail closed rather than silently falling back to gift flags. A focused regression verifies delivery-claim preservation. Test is committed but not executed; no live-provider acceptance is implied.


## Offline replay consumer-error visibility — 2026-12-24

A focused review found that the HeadlessRuntime replay harness treated an empty event queue as successful processing even when the consumer had caught an unhandled event exception (the consumer calls `task_done()` in its `finally` block). The harness now fails closed when the runtime records an event-consumer error, and a regression patches the consumer handler to exercise that failure path. This improves the reliability of the P0 replay gate; the regression is committed but not executed. Exact-HEAD compile, focused/full tests and clean container acceptance remain open.


## Offline replay event-error isolation — 2026-12-24

The replay harness now checks a dedicated event-consumer error counter rather than the runtime's general last-error diagnostic. The latter can be populated by unrelated startup/provider diagnostics and could falsely fail an otherwise clean replay. The consumer increments the counter only when event handling raises; replay snapshots it before processing and fails only if the count increases during that replay. Focused regression remains committed but unexecuted; Phase 0 validation remains open.

 
## Offline replay diagnostic-isolation regression — 2026-12-24

Added a regression that seeds HeadlessRuntime's general last-error diagnostic with an unrelated startup message before replay. The fixture must still succeed when its event consumer raises no exception. Together with the injected consumer-failure test, this protects both sides of the dedicated counter contract: genuine replay failures are surfaced and pre-existing unrelated diagnostics do not create false failures. Tests are committed but unexecuted; Phase 0 remains open.

## Event-consumer diagnostic timestamp — 2026-12-24

A source audit found the event-consumer exception handler updated the shared last-error text but not its timestamp, unlike the capability-discovery failure path. The handler now records an ISO-8601 UTC timestamp under the same runtime lock as the error text and dedicated replay-error counter. This keeps the health snapshot's last-error fields coherent. Source inspection only; exact-HEAD tests and runtime acceptance remain open.

## Event-consumer timestamp regression — 2026-12-24

Added a runtime-level regression that drives the actual event-consumer loop with an injected handler exception, waits for queue acknowledgement, stops the worker, and verifies the health snapshot exposes the matching error and a parseable ISO-8601 timestamp alongside one incremented consumer-error count. The test is committed but not executed; Phase 0 remains open.


## Event-consumer timestamp regression hardening — 2026-12-24

The runtime regression now verifies that `last_error_at` is explicitly UTC-aware (zero UTC offset), not merely parseable, and guarantees worker shutdown plus native-action-service cleanup through `finally`. This tightens test quality only; the test remains unexecuted and Phase 0 remains open.


## Capability-discovery diagnostic lock correction — 2026-12-24

A follow-up review of the last-error timestamp paths found the capability-discovery exception handler assigned `_last_error_at` one indentation level outside `self._lock`, while updating the error text and capability status inside it. The timestamp assignment now shares the same lock scope, keeping the health snapshot's error text and timestamp coherent. Added a focused regression that drives a failed capability discovery and checks the snapshot timestamp is UTC-aware. Source and test are committed but unexecuted; Phase 0 remains open.


## Capability refresh after stop guard — 2026-12-24

A lifecycle review found that an in-flight or newly requested capability refresh could still publish a success/failure result while the runtime was stopping, because the discovery result path checked adapter identity and transport connectivity but not the runtime stop signal. `refresh_capabilities` now refuses to start after Stop, and both success and failure publication paths require the runtime to remain active. Added a regression proving a refresh requested after Stop does not launch discovery or overwrite the disconnected status. Tests remain unexecuted; Phase 0 remains open.


## Offline event replay timer isolation — 2026-12-24

The HeadlessRuntime replay harness now starts the native action service with timer safety explicitly denied. Replay is scoped to the supplied provider-event fixtures; unrelated saved `timer.interval` triggers must not enqueue extra work or contaminate event replay results. A focused regression captures the timer safety callback and verifies that the fixture still completes its event-triggered action. The test is committed but not executed. This is harness isolation only and does not change production timer behavior or close Phase 0 validation.


## Timer execution safety callback exception containment — 2026-12-24

A timer's runtime safety guard is evaluated both before queue submission and again by the execution worker. The deferred evaluation previously allowed an exception from the safety callback to escape the guard. It now fails closed, records the exception type in timer diagnostics and returns `False`. A focused regression captures a submitted timer guard, injects a failing safety callback and verifies denial plus diagnostic recording. Test execution remains pending; Phase 0 validation is not closed.


## Timer deferred-safety shutdown fence — 2026-12-24

A lifecycle review found that the deferred timer safety guard checked its generation only before calling the runtime safety callback. If that callback blocked while Stop/restart occurred, it could return `True` after shutdown had begun. The guard now revalidates stop state and generation after callback completion; stale callback exceptions also cannot overwrite diagnostics for a later generation. Added a blocking-callback regression that stops the scheduler while the callback is in flight and expects a denied result. Test is committed but not executed; Phase 0 validation remains open.

- [x] Make native action service startup transactional when the timer component refuses to restart: shut down the newly recreated execution scheduler, restore the stopped lifecycle flag and propagate the timer startup error. Added a focused regression for a timer worker that is still stopping; test execution remains pending.

- [x] Preserve ownership of an injected action queue scheduler when timer startup fails: rollback shuts down only a scheduler owned by NativeActionService. Added a regression proving an injected scheduler remains active and caller-owned; test execution remains pending.

- [x] Limit timer-start rollback to an execution scheduler recreated by the same `start()` call. A timer startup failure during an ordinary repeated start must not shut down an already-running service-owned scheduler. Added a focused regression; execution remains pending.

- [x] Validate NativeActionService shutdown flags and timeout before stopping either worker subsystem. Invalid arguments previously could stop the timer loop before the execution scheduler rejected the same call. Added regressions proving invalid flags and non-finite timeout leave both subsystems running; execution remains pending.

- [x] Reject arbitrarily large integer shutdown timeouts before lifecycle mutation in both NativeActionService and ActionQueueScheduler. Float conversion overflow is normalized to ValueError; regressions verify the service remains running and a directly used queue scheduler still accepts and completes work. Execution remains pending.

- [x] Make ActionQueueScheduler.shutdown safe when invoked by one of its own worker callbacks: skip joining the current worker while still joining other workers within the shared deadline. Added a regression proving self-initiated shutdown completes without `RuntimeError`; execution remains pending.


## Queue pause declaration syntax repair — 2026-12-24

A current-HEAD source inspection found a missing colon on `ActionQueueScheduler.pause`, which made `action_queue.py` fail Python parsing and blocked application import/compilation. Restored the method declaration syntax in commit `5b551d70774aa6dacf0cb0c8a935e16d87acd37e`. This is a source-level repair only: Python compilation and the queue regression suite have not been executed. Phase 0 compile, focused tests and full regression remain open.


## Queue worker-limit diagnostic correction — 2026-12-24

A scheduler review found the invalid-worker-count error claimed a maximum of 32 while `MAX_QUEUE_WORKERS` is 8. The message now reports the actual configured maximum, and a focused regression asserts the boundary text. Commits: source `992173d62b708a6de4fc500ee3e2a8a581c70523`; test `d8b6aee86546b77dac499a0641b4658fb7d4a805`. Tests and compilation remain unexecuted; Phase 0 validation remains open.


## Per-action worker-share minimum correction — 2026-12-24

A scheduler policy review found the configured per-action worker percentage was not strictly honored at its lower boundary: `max(2, configured_worker_limit)` allowed two concurrent workers even when a 1% share on an eight-worker queue rounded up to one. The floor is now one worker, with the queue's configured worker count still acting as the ceiling. Added a concurrency regression that holds the first action worker, verifies a different action can progress, and verifies a second invocation of the restricted action cannot start. Source commit `9b3fb4c6063805168c53663797b891116a031d6d`; test commit `7db828f8ef805495c42d380f458f5c0be6db9b91`. Tests remain unexecuted; Phase 0 validation remains open.


## Queue shutdown retry diagnostic reset — 2026-12-24

A lifecycle review found `last_shutdown_wait_timed_out` remained true after a later successful blocking shutdown retry. The scheduler now clears that diagnostic at the start of each `wait=True` shutdown attempt, then sets it again only if that attempt still has live workers at its deadline. Non-blocking shutdown requests do not erase the result of the most recent wait attempt. Added a regression that forces an immediate timeout, releases the worker and verifies a successful retry clears the stale diagnostic. Source commit `327a5cfd4cf296c17702c29ea4d0db78d943c3f0`; test commit `38dc7869774ef91cb74e76cf3469bfd8ae2360c2`. Tests remain unexecuted; Phase 0 validation remains open.


## Worker-initiated shutdown diagnostic correction — 2026-12-24

A follow-up review found that shutdown correctly skipped joining the calling worker, but then included that same still-running thread in the post-join timeout check. A worker calling shutdown could therefore report a timeout even when every other worker had stopped. The timeout check now excludes the calling worker, which is expected to return naturally after its callback completes. The worker-initiated shutdown regression now asserts that this intentional self-exclusion is not reported as a timeout. Test execution and exact-HEAD validation remain pending.


## Worker-initiated shutdown with another active worker — 2026-12-24

The previous worker-initiated shutdown regression proved that the caller's own thread is not misreported as a timeout, but did not prove that excluding the caller still detects a different worker that exceeds the deadline. Added a two-worker regression: one worker remains blocked while the other requests shutdown, verifies the timeout is reported, then releases the blocked worker and verifies a subsequent successful shutdown clears the diagnostic. Test execution remains pending; exact-HEAD validation remains open.


## Queue cancellation versus terminal-state publication — 2026-12-24

A concurrency review found a race in worker completion: the worker checked the cancellation event and then published a terminal job status outside the scheduler condition lock. A concurrent cancel() could therefore return success after the worker had already observed no cancellation but before it published completion; the job could end as completed despite the accepted cancellation. Terminal-state selection now occurs under the same condition lock used by cancel(), after result-status extraction. The operation that acquires the lock first determines the outcome: cancellation is accepted before terminal publication, or cancellation returns false after terminal publication. Added a deterministic regression that pauses result-status extraction, accepts a concurrent cancellation, and verifies the worker publishes cancelled rather than completed. Test execution remains pending; P0 exact-HEAD validation is still open.


## Queue cancellation during runner exceptions — 2026-12-24

A follow-up concurrency review found that the normal-return path serialized cancellation and terminal-state publication, but the exception handler still selected cancelled/failed status outside the scheduler condition lock. A cancellation accepted while a runner was unwinding from an exception could therefore race with the failed-status assignment. Exception terminal-state selection now uses the same lock as cancel(). Added a regression that holds a runner, accepts cancellation, then releases it to raise and verifies the final state is cancelled. Test execution remains pending; P0 exact-HEAD validation is still open.


## Single-read runner result status — 2026-12-24

Reviewing the committed cancellation regression exposed two issues: its expected terminal status had drifted back to `completed` despite cancellation being accepted, and nested `getattr` defaults caused a property-backed result `status` to be read twice (Python evaluates the default eagerly). The regression now expects `cancelled` and asserts exactly one property read. The worker stores the status attribute once before extracting its optional enum value. Runtime execution remains pending; Phase 0 validation is still open.


## Cancellation error reporting consistency — 2026-12-24

The exceptional runner-exit path correctly selected `cancelled` when cancellation had been accepted, but still attached the generic `Action execution failed.` diagnostic. This made a successfully cancelled job look like an execution failure in snapshots and operator-facing status. The worker now leaves the error field empty for cancelled outcomes and retains the generic diagnostic only for genuine failed outcomes. The controlled cancellation/exception regression now asserts both the cancelled status and absence of a failure diagnostic. Runtime execution remains pending; Phase 0 validation is still open.


## Scheduler progress timestamp validation — 2026-12-24

A boundary review of `update_progress()` found that numeric timestamps were type-checked but not checked for finiteness or float representability. NaN and infinities could enter job snapshots, while sufficiently large integers could raise `OverflowError` during conversion instead of being rejected as invalid progress. The scheduler now converts the timestamp once, rejects conversion failures and non-finite values, and stores the validated float. Added regression coverage for NaN, positive/negative infinity, an unrepresentably large integer and boolean input, while confirming a valid timestamp remains unchanged. Test execution remains pending; Phase 0 validation is still open.


## Scheduler retry job-identifier validation — 2026-12-24

The adjacent `retry_failed()` public API also looked up caller-supplied job IDs without validating their type or length. It now rejects non-string, empty and over-limit identifiers with `ValueError` before dictionary access or retry processing. Regression coverage includes null, empty, unhashable, numeric and overlength values. Explicit operator confirmation remains required for valid retries; no automatic retry behavior was introduced.

## Scheduler cancellation job-identifier validation — 2026-12-24

Reviewing adjacent public scheduler entry points found that `cancel()` also used an untrusted job identifier directly as a dictionary key. It now returns `False` for non-string, empty and over-limit identifiers before lookup, matching the safe rejection behavior of progress updates. Regression coverage includes null, empty, unhashable, numeric and overlength values. Tests remain unexecuted; Phase 0 validation remains open.

## Scheduler progress job-identifier validation — 2026-12-24

A further public-boundary check found that `update_progress()` performed a dictionary lookup using the supplied job identifier without validating its type. Unhashable values such as lists or mappings could raise `TypeError` instead of being rejected as invalid progress input. The method now rejects non-string, empty and over-limit job identifiers before any lookup. Regression coverage exercises null, empty, unhashable, numeric and overlength values. Tests remain unexecuted; Phase 0 validation remains open.

## Scheduler progress identity truncation guard — 2026-12-24

A boundary review found that progress action identity was compared after display-length truncation. An overlength identifier sharing the first 128 characters with a valid job identifier could therefore be accepted as belonging to that job. Identity is now compared in full before any presentation-field truncation. A regression test covers the 129-character prefix-collision case. Test execution remains pending; Phase 0 validation remains open.

## Scheduler progress/action identity consistency — 2026-12-24

A follow-up review found that structurally valid progress could name a different `action_id` from the running job receiving it. That could misattribute execution details in queue snapshots. The scheduler now checks the bounded progress action identity against the job's immutable action identity while holding the scheduler condition lock and rejects mismatches without mutating progress. Added a regression verifying a mismatched identity is rejected and the job retains no progress payload. Tests remain unexecuted; Phase 0 validation is still open.


## Scheduler progress clock ordering — 2026-12-24

The progress timestamp boundary now also rejects finite timestamps later than the scheduler's current monotonic clock. Such a future start time would otherwise be accepted and displayed as zero elapsed time until the clock caught up, concealing invalid progress data. The scheduler samples the current monotonic clock while holding its condition lock, rejects future timestamps before mutation, and reuses that sample for the update time. The timestamp regression now includes a future monotonic value. Tests remain unexecuted; Phase 0 validation is still open.

## Durable invocation journal strict JSON parsing — 2026-12-24

A source review found that the durable invocation journal and its recovery-evidence preview/restore paths used Python's permissive default JSON parser. Duplicate object keys were silently collapsed (last value wins), and non-standard numeric constants such as NaN/Infinity were accepted by the decoder before schema validation. The active journal reader and both evidence validation/restore paths now reject duplicate keys at every object depth and reject non-standard numeric constants. Focused regression tests cover duplicate top-level and nested record keys plus NaN/Infinity in active journal startup and recovery-evidence preview. This is a fail-closed data-integrity hardening; no journal format change or replay behavior change is intended. Tests are committed but not executed; exact-HEAD validation remains part of Phase 0.

## Durable invocation journal parser depth containment — 2026-12-24

A follow-up review identified a second parser boundary: deeply nested JSON can make Python's decoder raise RecursionError even when the file is within the journal's byte limit. Active journal loading and recovery evidence parsing now translate that parser-limit failure into the journal's bounded ValueError validation failure. Regression fixtures exercise 1,500-level nesting for both active journal startup and recovery-evidence preview. This prevents a malformed bounded-size journal from escaping the normal validation error contract. Tests are committed but not executed; Phase 0 exact-HEAD validation remains open.


## Native event replay — admitted-event handling completeness — 2026-12-24

A review of the HeadlessRuntime replay harness found that it treated queue drainage plus absence of consumer exceptions as sufficient evidence of success. The consumer can intentionally return without raising before dispatch accounting (for example, because of a stale-session or ignored-event path), so a fixture could be reported as successful even though an admitted event was never handled. The harness now accounts for explicit duplicate suppressions and requires every other admitted fixture event to increment the runtime handled-event counter. Added a regression that replaces the event handler with a silent no-op and verifies replay fails. This is a replay-harness correctness improvement, not evidence of live Twitch delivery or production runtime acceptance. Tests are committed but not executed; Phase 0 exact-HEAD validation remains open.


## Forensic evidence preservation failure classification — 2026-12-24

A recovery-boundary review found that a permission failure while creating the private evidence directory was classified as `source_unsafe`, even though the source journal itself was a valid regular file and the failure occurred while preparing the destination. Evidence-preservation diagnostics now reserve `source_unsafe` for source validation failures and classify destination/storage permission failures as `preservation_failed`. Added a regression that injects recovery-directory permission denial and verifies the original corrupt journal remains byte-for-byte unchanged, no evidence directory is falsely reported as created, and preservation is explicitly reported as unsuccessful. Test committed but not executed; Phase 0 exact-HEAD validation remains open.


## Startup inventory for unverified forensic evidence remnants — 2026-12-24

A recovery review found that a failed forensic evidence write followed by failed cleanup could leave a partial `.evidence` file that was not represented in startup recovery diagnostics. Added a bounded, read-only inventory for ordinary evidence filenames in the private recovery directory. Startup reports filename, size and an explicitly `unverified`/unsafe category without opening, hashing, modifying or promoting these files; pre-restore backups retain their separate checksum-verification inventory. Added a regression proving a partial evidence remnant is surfaced while its bytes and metadata remain unchanged. Tests committed but not executed; Phase 0 exact-HEAD validation remains open.


### Startup evidence inventory fail-closed boundary — 2026-12-24

- [x] Correct the unavailable-journal sentinel constructor so its unverified-evidence inventory parameter is defined and can be retained in recovery snapshots.
- [x] Add regressions for symlinked evidence entries, symlinked recovery directories, the 16-entry inventory bound/truncation signal, and unavailable-sentinel snapshot propagation.
- [ ] Execute focused journal tests and exact-HEAD full regression; no passing result is claimed.


### Evidence inventory directory-state regressions — 2026-12-24

- [x] Verify the ordinary evidence inventory refuses a recovery directory with broad POSIX permissions and does not enumerate its contents.
- [x] Verify a genuinely absent recovery directory is reported as clear, distinct from an inaccessible or unsafe directory.
- [ ] Execute focused journal tests and exact-HEAD full regression; no passing result is claimed.


### Unavailable journal startup inventory wiring — 2026-12-24

- [x] Route both storage-unavailable and invalid-document startup paths through one inventory builder.
- [x] Preserve the bounded ordinary evidence-file inventory in the fail-closed sentinel, alongside restore-temp, candidate-temp and verified-backup inventories.
- [x] Add webapp regressions for both startup failure categories, asserting the evidence inventory is visible and the underlying artifact remains unchanged.
- [ ] Execute focused webapp/journal tests and exact-HEAD full regression; no passing result is claimed.


### P0 follow-up — startup recovery diagnostics isolation

Unavailable invocation-journal startup now isolates each bounded recovery inventory inspector. An unexpected diagnostic exception or malformed inspector result is represented as an `unavailable` inventory and cannot prevent construction of the fail-closed journal sentinel. The original journal remains unavailable and action admission remains closed. A focused regression covers an unexpected evidence-inventory exception; execution and exact-HEAD validation remain outstanding.


### P0 follow-up — recovery inventory result-shape validation

The isolated startup inventory boundary now validates the shared result envelope before accepting inspector output: status, bounded integer count, bounded item list, count/list agreement, boolean truncation flag and mapping-shaped items. Malformed results degrade to an explicit unavailable inventory rather than being exposed as if trustworthy diagnostics. Added a malformed-count regression. Test execution and exact-HEAD validation remain outstanding.


## Startup recovery inventory semantic validation — 2026-12-24

A follow-up review found that startup inventory validation checked envelope types and count/list consistency but still accepted contradictory status combinations (for example, `clear` with entries, `detected` with no entries, or a truncated inventory below its 16-item cap). The unavailable-journal builder now enforces the inspectors' actual status semantics: clear/unavailable results are empty and non-truncated; detected results contain at least one item; truncated results are capped at 16. Malformed results independently degrade to the canonical unavailable envelope. Regression coverage exercises each contradictory shape. Tests are committed but not executed; Phase 0 exact-HEAD validation remains open.


## Restore-temporary inventory directory pinning — 2026-12-24

A recovery-diagnostics review found that the restore-temporary inventory used path-based `os.scandir(directory)`, unlike the other recovery inventories that pin a no-follow directory descriptor. A symlinked journal parent could therefore redirect this read-only scan to an unintended directory. The inspector now opens the directory with `O_DIRECTORY`/`O_NOFOLLOW` where supported, validates the opened descriptor is a directory, scans through that descriptor, and closes it deterministically. Added a regression proving a symlinked parent is reported unavailable without exposing or modifying the target file. Tests remain committed but unexecuted; Phase 0 exact-HEAD validation remains open.
## Restore-temporary inventory cleanup containment — 2026-12-24

The restore-temp startup inspector now contains an `OSError` raised while closing its pinned directory descriptor. A cleanup diagnostic can no longer escape the read-only inventory boundary and interfere with construction of the unavailable-journal sentinel. Added a regression that closes the descriptor and then injects a close error, verifying the bounded inventory result is still returned. Test committed but not executed; Phase 0 exact-HEAD validation remains open.


## Recovery inventory descriptor cleanup containment — 2026-12-24

Extended the descriptor-close containment to the candidate-temp, unverified-evidence and pre-restore-backup inventories. These diagnostics now cannot escape startup recovery if directory descriptor cleanup reports an `OSError`; per-file backup close errors continue to be classified as unverified/changed rather than trusted. Added focused regression coverage across all three inventory functions. Tests committed but not executed; Phase 0 exact-HEAD validation remains open.


**Forensic backup checksum-mismatch regression:** `tests/test_action_invocation_backup_inventory_cleanup.py` now verifies that a backup whose immutable filename digest does not match its bytes is reported as `checksum_mismatch` / `mismatch`, while preserving the computed digest and leaving the evidence bytes unchanged. Test committed, not executed; no restore or promotion behavior is implied.


**Evidence-preview descriptor cleanup regression:** `inspect_journal_evidence()` now closes an already-open evidence-file descriptor if closing the pinned recovery-directory descriptor raises `OSError`. This prevents a descriptor leak on the exceptional path while preserving fail-closed preview behavior. A focused regression injects the directory-close failure, verifies the evidence descriptor is closed, and confirms evidence bytes remain unchanged. Test committed, not executed.


## Restore recovery-directory close after backup publication — 2026-12-24

A close failure on the caller-owned pinned recovery-directory descriptor after the pre-restore backup helper returns could previously obscure the identity of a complete backup. Restore now raises `JournalRestoreBackupDurabilityUncertain` with filename, size and digest, aborting active-journal replacement. If the backup helper already raised that uncertainty, a secondary directory-close failure cannot mask it. Regression verifies the preserved backup and unchanged active journal. Test committed, not executed; Phase 0 exact-HEAD validation remains open.


## Owned recovery-directory close after forensic backup publication — 2026-12-24

A final backup-helper boundary remained: when `_preserve_active_journal_snapshot()` opened its own recovery-directory descriptor, a close failure after the backup file and directory sync could escape as a plain `OSError`, losing the identity of the complete forensic backup. The helper now raises `JournalRestoreBackupDurabilityUncertain` with filename, size and digest in this case, and preserves an earlier backup-uncertainty exception if directory cleanup also fails. Added a regression that injects the owned-directory close failure and verifies the backup bytes/digest and unchanged active journal. Source and test committed; execution remains pending. Phase 0 exact-HEAD validation remains open.


## Forensic backup sync failure identity — 2026-12-24

Review found that a complete pre-restore backup could be retained after `fsync()` failed while the caller received only a generic `OSError`, losing the artifact identity needed for diagnosis. The backup writer now raises `JournalRestoreBackupDurabilityUncertain` with filename, size and SHA-256 for both backup-file sync and recovery-directory sync failures after complete publication. It retains the evidence and aborts restore before active-journal replacement. Added separate regressions for file-sync and directory-sync failures, asserting exact backup bytes/digest and unchanged active journal. Source and tests committed; not executed. Phase 0 validation remains open.


## Candidate publication descriptor-close uncertainty — 2026-12-24

The candidate-copy path already reported directory `fsync()` failure after atomic rename, but its final pinned recovery-directory descriptor close could still escape as a generic `OSError` after publication. It now raises `JournalCandidateDurabilityUncertain` with the published candidate filename and digest when that late close fails. The uncertainty classification is gated on successful rename, so pre-publication cleanup failures are not mislabeled. Added a regression that injects the final directory-close failure and verifies the candidate bytes, digest and unchanged source evidence. Source/test committed; not executed. Phase 0 validation remains open.


## Candidate publication tracking correction — 2026-12-24

A follow-up exact-source review caught an ordering defect in the newly added late-close reporting path: the candidate digest was referenced before assignment, and the post-rename publication flag was not set. Both are corrected: the digest is computed before publication metadata is recorded, and the durability-uncertain close path is enabled only after `os.rename()` succeeds. The existing injected-close regression exercises the resulting published-candidate identity path. Source correction committed; execution remains pending.


## Candidate descriptor close must not be retried — 2026-12-24

Review of the candidate writer found that a failed `os.close(destination_fd)` left its `descriptor_open` flag true, causing the exception handler to retry the same numeric descriptor. Close failure can leave descriptor ownership ambiguous; retrying may close an unrelated descriptor if the number has been reused. The writer now marks the descriptor as no longer retryable before making the close call. A failed close therefore triggers temporary-file cleanup without a second close attempt, and publication does not proceed. Added a regression that simulates close-after-release, asserts exactly one close attempt, and checks that no candidate or temporary file remains. Source/test committed; execution remains pending.


## Candidate cleanup-error precedence — 2026-12-24

The candidate writer could correctly detect failure to remove an unpublished temporary, but a subsequent recovery-directory descriptor close failure in the outer `finally` could mask the more actionable `JournalCandidateCleanupError`. The writer now retains that cleanup exception and re-raises it if the final directory close also fails; the close error remains chained as its cause, while the temporary filename and original operation/cleanup error types remain available. Added a regression injecting candidate-file sync failure, temporary unlink failure and directory-close failure together, asserting the cleanup exception identity and preserved source evidence. Source/test committed; execution remains pending.


## Candidate source-read error precedence — 2026-12-24

The candidate-copy reader previously allowed an `os.close(source_fd)` failure in its `finally` block to replace an earlier source validation/read error. The source descriptor is still closed only once, but when a primary read/validation exception exists it is now re-raised with the close failure chained, preserving the actionable original failure. Added a regression that injects both a source read error and a close-after-release error, asserting the read error remains primary, close is attempted once, and no candidate/temp is published while source evidence remains unchanged. Source/test committed; execution remains pending.


## Restore candidate source-read error precedence — 2026-12-24

The confirmed restore path had the same exception-precedence gap previously corrected in candidate creation: an error while reading/validating the restore candidate could be replaced by an `os.close(source_fd)` failure in `finally`. The restore reader now closes once and preserves the primary read/validation exception, chaining a close failure as secondary context. Added a regression that allows the preview read, then injects a restore-time candidate read failure followed by close-after-release; it asserts the original error remains primary, the candidate and active journal remain unchanged, and no restore temporary is left behind. Source/test committed; execution remains pending.


## Active-journal preview error precedence — 2026-12-24

`journal_restore_preview()` read the active journal under a file descriptor but allowed a close failure in `finally` to replace an earlier read/validation error. It now preserves the primary preview exception and chains a close error; the descriptor is still closed only once. Added a combined-failure regression using a generated private restore candidate and asserting the active journal remains unchanged. Also corrected the preceding restore-candidate close-precedence regression to capture and compare the candidate's pre-operation bytes explicitly. Source/test committed; execution remains pending.


## Pre-restore backup source-read error precedence — 2026-12-24

`_preserve_active_journal_snapshot()` could allow a source read/validation exception to be replaced by an `os.close(source_fd)` failure. It now preserves the original exception and chains the close failure, while attempting descriptor close once. Added a combined-failure regression that verifies the active journal remains byte-for-byte unchanged and no partial pre-restore backup is published. Source/test committed; execution remains pending.


## Restore active-journal confirmation read hardening — 2026-12-24

The initial active-journal confirmation read in `restore_journal_evidence()` now preserves a read/validation exception if descriptor close also fails, chaining the close error instead of masking the primary failure. It also compares descriptor identity, size, timestamps and mode before/after the bounded read and rejects short or concurrently changed content. Added a combined read/close failure regression asserting one close attempt and unchanged active journal. Source/test committed; tests remain unexecuted and Phase 0 validation remains open.


## Pinned active-journal restore verification hardening — 2026-12-24

The two installation-time active-journal checks now share the same stability expectations: device/inode, size, modification/change timestamps and mode must remain unchanged, and the bounded read must match the initial size. The pinned-directory verification reader also preserves its primary read/validation exception if descriptor close fails, chaining the close error. Added a combined read/close failure regression that verifies one close attempt, unchanged active bytes and removal of the unpublished restore temporary. Tests are committed but unexecuted; Phase 0 validation remains open.


## Evidence-preview read/close error precedence — 2026-12-24

`inspect_journal_evidence()` previously allowed an evidence descriptor close failure to replace an earlier read/validation error. It now attempts close once and preserves the primary error, chaining the close failure as secondary context. Added a combined read/close failure regression that verifies the evidence remains byte-for-byte unchanged. Source/test committed; execution remains pending. Phase 0 validation remains open.


## Evidence-preview directory-open/cleanup precedence — 2026-12-24

`inspect_journal_evidence()` now also preserves a recovery-directory validation or evidence-open failure when closing the pinned directory descriptor fails. If the evidence descriptor was already opened, it is closed best-effort before the primary error is re-raised with the directory-close failure chained. Added a combined evidence-open/directory-close regression, including unchanged evidence bytes and a single directory-close attempt. Source/test committed; execution remains pending. Phase 0 validation remains open.


## Evidence-preview dual descriptor-close failure — 2026-12-24

`inspect_journal_evidence()` now retains both cleanup failures when closing the pinned recovery-directory descriptor fails and best-effort closure of an already-open evidence descriptor also fails. The directory-close failure remains the surfaced cleanup error, with the evidence-descriptor close failure retained as its cause; an earlier validation/open error still remains primary. Added a regression asserting both close attempts occur exactly once and both failures remain in the exception chain. Source/test committed; execution remains pending. Phase 0 validation remains open.


## Active journal parser stream-close error precedence — 2026-12-24

ActionInvocationJournal._read() now closes its owned text stream explicitly and preserves a JSON/parser failure if stream closure also fails, chaining the close error instead of allowing the context-manager close to mask the primary failure. The bounded deep-nesting RecursionError translation remains a ValueError. Added a combined JSON-decode/stream-close regression asserting one close attempt and the primary parser exception. Source/test committed; execution remains pending. Phase 0 validation remains open.


## Active journal raw-descriptor cleanup precedence — 2026-12-24

ActionInvocationJournal._read() now preserves failures that occur before ownership transfers to the text stream (including fdopen and descriptor validation failures) if closing the still-owned raw descriptor also fails. The raw descriptor is closed once, and the original read/setup error remains primary with the close failure chained. Added a combined fdopen/close regression. Source/test committed; execution remains pending. Phase 0 validation remains open.


## Active invocation journal bounded-read race protection — 2026-12-24

A source review found that the active journal reader trusted the initial fstat size and passed the live stream directly to json.load. A concurrently growing journal could therefore exceed the configured byte limit after the initial check. The reader now consumes at most MAX_BYTES + 1 bytes, checks descriptor metadata again after the read, rejects size/content races and decodes strict UTF-8 before JSON parsing. Added regressions for a file growing during the read and for the exact bounded read request. Source and tests are committed; tests remain unexecuted and Phase 0 exact-HEAD validation remains open.


## Active-journal bounded-read regression follow-up — 2026-12-24

Corrected the concurrent-growth regression's expected message to match the reader's earlier size-mismatch rejection path. Added a second race fixture that rewrites the journal with different same-length content during the read, exercising the post-read metadata stability check independently of the size check. The tests are committed but not executed; exact-HEAD validation remains open.


## Journal write temporary-descriptor setup cleanup — 2026-12-24

Review of the atomic journal writer found that failures from fchmod or fdopen occurred before stream ownership transfer and could leave the mkstemp descriptor open. The writer now explicitly transfers ownership only after fdopen succeeds and closes the still-owned raw descriptor in a finally path. If setup/write fails and raw close also fails, the original failure remains primary with the close failure chained. Added regressions for both fchmod and fdopen setup failures, asserting one close attempt, a closed descriptor and removal of the temporary file. Tests are committed but not executed; Phase 0 validation remains open.


- [x] Preserve the primary journal write/flush/fsync exception when temporary-stream close also fails. The writer now closes explicitly and chains the close failure beneath the original error; a regression verifies the target is not published and the temporary file is removed. Test committed; execution remains pending.


- [x] Preserve a directory-fsync failure when closing the pinned parent-directory descriptor also fails after journal replacement. The fsync error remains primary and the close error is chained; regression asserts one close attempt, published target visibility and no leftover temporary file. Test committed; execution remains pending.
