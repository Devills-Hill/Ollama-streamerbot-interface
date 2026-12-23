# V2.0 Master Roadmap — Replace Streamer.bot

> **Canonical roadmap.** This document supersedes V1.3, V1.4 and V1.5 as the authoritative forward plan. The V1.x files remain as historical design and implementation records.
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
- [ ] Browser-test create/edit/reorder/duplicate/group/undo/redo/import/export/backup/restore and failure recovery.
- [ ] Stress-test nested execution, variable scoping, error propagation, cancellation, timeouts, concurrency, fairness and shutdown.
- [ ] Validate timer behavior across process restart and deployment lifecycle.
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

## 4. V2.0 delivery phases

### Phase 0 — Consolidate and verify the baseline

- [ ] Make V2.0 the sole forward-looking roadmap; retain V1.x files as historical records.
- [ ] Reconcile all V1.x implementation notes, open work and limitations into this plan.
- [ ] Build a feature inventory with separate implementation, automated-test, browser-test, live-provider and acceptance statuses.
- [ ] Run clean compile, focused tests and full regression; repair failures before dependent work.
- [ ] Verify clean container build/startup and document reproducible local validation.
- [ ] Audit the supplied Streamer.bot reference archive into an Actions/trigger/sub-action parity matrix.
- [ ] Audit legacy scripts, runtime-reply usage, settings, credentials, listeners and output routes.
- [ ] Reconfirm command invocation identity and reward API/event contract findings against documented contracts and controlled packets.
- [ ] Keep existing supported paths operational until replacements pass acceptance.

**Exit gate:** reproducible baseline, full gap inventory, known provider contracts and evidence-based test plan.

### Phase 1 — Shared application-owned automation platform

- [ ] Finalize provider-neutral identity, capability, event, delivery, error, lifecycle and health contracts.
- [ ] Complete provider registry lifecycle and adapter ownership.
- [ ] Complete normalized event bus, bounded queues, deduplication, backpressure, reconnect and shutdown.
- [ ] Finalize shared identity, variables, permissions, cooldown, rate-limit, RNG, safety, audit and output services.
- [ ] Ensure Actions and Commands & Redeems use the same validated event model and safety/output boundaries.
- [ ] Provide deterministic offline fixtures/replay with no provider side effects.
- [ ] Enforce global emergency stop and final-output authorization at the side-effect boundary.
- [ ] Expose provider, event, queue, execution and output diagnostics.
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

- **V1.3:** event inventory, exact-source event policy work, early Commands & Redeems architecture and anomalous-response investigation.
- **V1.4:** native Commands & Redeems profiles, RNG, subscriptions and dispatch foundations.
- **V1.5:** platform independence, native Twitch foundations and Native Actions workspace/execution engine.
- **V2.0:** unified replacement of the required Streamer.bot instance.

V1.x files remain as historical detail and commit context. V2.0 governs forward scope. Verify implementation and test evidence in source; historical checkbox state is not release acceptance.

## 9. Progress update — 2026-12-23

- [x] Read all three V1.x roadmaps on `develop`.
- [x] Created this canonical V2.0 roadmap and added superseded-roadmap notices to V1.3, V1.4 and V1.5 while preserving their historical contents.
- [x] Carried forward the 539-event inventory and clarified that disposition coverage is not live implementation coverage.
- [x] Carried forward V1.4 profile, RNG, subscription and dispatch foundations plus invocation-identity/reward-contract blockers.
- [x] Carried forward V1.5 provider contracts, registry, Streamer.bot adapter and native Twitch OAuth/EventSub/chat/reward work.
- [x] Consolidated Native Actions editor, reference archive, execution, triggers, sub-actions, variables, history, queues, timers, moderation, import/export, backup/restore and diagnostics.
- [x] Separated implementation records from unexecuted tests and live acceptance.
- [ ] Complete Phase 0 verification and maintain this file as the sole forward-looking roadmap.
- [ ] Update this document whenever implementation, test, browser or live-acceptance evidence changes.

**Roadmap policy:** this file must be updated as project work progresses. No milestone is complete without recorded evidence. Keep the V1.x files intact apart from a superseded-roadmap notice.


### Native Actions — queue policy persistence/live scheduler consistency — December 23, 2026

- [x] If durable queue-policy persistence fails after a live scheduler update, attempt to restore the previous capacity, worker count and per-action shares before returning failure.
- [x] If live rollback also fails because queue activity prevents safe reconfiguration, expose the `live_persistence_mismatch` recovery category and explicit operator-attention response.
- [x] Apply restrictive permissions to the temporary policy file before atomic publication; remove fallible permission changes after the atomic replace.
- [x] Add regression coverage for failed atomic replace preserving the previous policy document and for API rollback/recovery handling.
- [ ] Execute focused queue-policy store and webapp tests; exercise concurrent queue activity during persistence failure and verify recovery status in a running deployment. No GitHub Actions.
